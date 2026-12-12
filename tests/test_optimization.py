"""Compare browser research to SciPy and independently replay the rebalance ledger."""

from pathlib import Path
import subprocess
import json

import numpy as np
import pytest
from etf_lab.core.optimize import estimate, solve

ROOT = Path(__file__).resolve().parents[1]
JS = """
const fs=require('fs'),vm=require('vm'),ctx={};
ctx.self=ctx;
for(const file of ['assets/engine.js','assets/optimizer.js','assets/walk.js','data/market.js'])
 vm.runInNewContext(fs.readFileSync('docs/'+file,'utf8'),ctx);
const db=ctx.Engine.prepare(ctx.marketText);
const rows=['510300','511010','518880'].map((key,i)=>({key,w:[5000,3000,2000][i]}));
const opts={min:0,max:10000,train:252,step:63,rate:0,bps:5,shrink:.1};
const query={start:'2012-01-01',end:db.dates.at(-1),benchmark:'i000300'};
function run(o){return ctx.walk(db,rows,query,{...opts,...o});}
const result=run(),noCost=run({bps:0}),fixed=run({step:0}),bounded=run({min:500,max:7000});
const idx=db.dates.indexOf(result.history[1].asOf);
db.series['510300'][idx+1]*=2;
const changed=run();
console.log(JSON.stringify({result,noCost,fixed,bounded:bounded.first,changed:changed.history.slice(0,2)}));
"""


@pytest.fixture(scope="module")
def sample():
    payload = json.loads(subprocess.check_output(["node", "-e", JS], cwd=ROOT))
    data = json.loads(
        json.loads(
            (ROOT / "docs/data/market.js")
            .read_text(encoding="utf8")
            .split("=", 1)[1]
            .rstrip(";")
        )
    )
    matrix = np.array(
        [data["columns"][k] for k in ["510300", "511010", "518880", "i000300"]], float
    ).T
    panel = matrix[np.isfinite(matrix).all(axis=1)]
    return payload, panel[1:] / panel[:-1] - 1


def test_reference(sample):
    payload, ret = sample
    mean, cov = estimate(ret[:252, :3])
    for first, lo, hi in [
        (payload["result"]["first"], 0, 1),
        (payload["bounded"], 0.05, 0.7),
    ]:
        np.testing.assert_allclose(first["model"]["mean"], mean, atol=1e-12, rtol=1e-12)
        np.testing.assert_allclose(first["model"]["cov"], cov, atol=1e-12, rtol=1e-12)
        for method in ("minimum", "sharpe", "parity"):
            target = first["targets"][method]
            if method == "parity" and hi < 1:
                assert target is None
                continue
            ref = solve(mean, cov, [lo] * 3, [hi] * 3, method)
            delta = max(abs(ref - np.array(target["w"])))
            print(method, hi, "weight error", delta)
            assert delta < 2e-6
        for p in first["curve"][::4]:
            w = solve(mean, cov, [lo] * 3, [hi] * 3, target=p["mu"])
            assert abs(w @ cov @ w - p["vol"] ** 2) < 1e-9


def test_no_lookahead(sample):
    p, _ = sample
    assert p["result"]["history"][:2] == p["changed"]
    assert len(p["fixed"]["history"]) == 1
    assert all(row["traded"] == 0 for row in p["fixed"]["paths"].values())


def test_fee_replay(sample):
    p, ret = sample
    for name, path in p["result"]["paths"].items():
        nav = [1.0]
        holdings = None
        fees = 0.0
        turnover = 0.0
        for i, record in enumerate(p["result"]["history"]):
            target = np.array(record["weights"][name])
            amount = nav[-1]
            if holdings is not None:
                trade = abs(target * amount - holdings).sum()
                turnover += trade / amount
                fees += trade * 0.0005
                amount -= trade * 0.0005
            x = ret[252 + i * 63 : 252 + (i + 1) * 63]
            growth = np.cumprod(
                1 + (x[:, 3:] if name == "benchmark" else x[:, :3]), axis=0
            )
            holdings = amount * target * growth[-1]
            nav.extend(amount * (growth @ target))
        np.testing.assert_allclose(path["nav"], nav, atol=1e-11, rtol=1e-11)
        assert path["cost"] == pytest.approx(fees, abs=1e-12)
        assert path["traded"] == pytest.approx(turnover, abs=1e-11)
        assert nav[-1] <= p["noCost"]["paths"][name]["nav"][-1] + 1e-11
