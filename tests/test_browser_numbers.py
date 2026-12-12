"""Run the shipped JS against the independent Python core, without network or the private DB."""

import json
from pathlib import Path
import subprocess

import numpy as np
import pandas as pd
from etf_lab.core import metrics, returns

ROOT = Path(__file__).resolve().parents[1]
JS = """
const {Engine:E}=require('./src/etf_lab/reports/assets/engine.js');
const input=JSON.parse(require('fs').readFileSync(0,'utf8'));
const db=E.prepare(JSON.stringify(input.data));
console.log(JSON.stringify(input.jobs.map(q=>E.compute(db,q)),
 (k,v)=>ArrayBuffer.isView(v)?Array.from(v):v));
"""


def test_browser_parity():
    raw = (ROOT / "docs/data/market.js").read_text(encoding="utf8")
    data = json.loads(json.loads(raw.split("=", 1)[1].rstrip(";")))
    n = len(data["dates"])
    data["columns"].update(
        flat=[1] * n,
        twin=data["columns"]["510300"],
        gaps=[v if i % 7 else None for i, v in enumerate(data["columns"]["510300"])],
    )
    df = pd.DataFrame(data["columns"], index=pd.to_datetime(data["dates"]))
    jobs = []
    for policy in ("daily", "never"):
        for a, b, weights in [
            (
                "2012-01-01",
                "2026-09-30",
                [{"510300": 5, "511010": 3, "518880": 2}, {"510300": 1}],
            ),
            (
                "2023-01-01",
                "2026-01-01",
                [{"gaps": 1}, {"510300": 1}, {"twin": 1}, {"flat": 1}],
            ),
            (
                "2025-03-02",
                "2025-05-01",
                [{"510300": 9999, "511010": 1, "flat": 0}, {"588000": 1}],
            ),
            ("2026-09-29", "2026-09-30", [{"510300": 1}]),
            ("2026-09-30", "2026-09-30", [{"flat": 1}]),
        ]:
            jobs.append(
                dict(
                    policy=policy,
                    start=a,
                    end=b,
                    portfolios=weights,
                    benchmark="i000300",
                    rf=0.012197,
                )
            )
    jobs.append(
        dict(
            policy="daily",
            start="2026-09-01",
            end=data["dates"][-1],
            portfolios=[{"515180": 1}, {"511260": 1, "518880": 1}],
            benchmark="i000300",
            rf=0.012197,
        )
    )
    results = json.loads(
        subprocess.check_output(
            ["node", "-e", JS],
            cwd=ROOT,
            input=json.dumps(dict(data=data, jobs=jobs)).encode(),
        )
    )
    maxima = {}

    def close(key, actual, expected):
        x, y = np.asarray(actual, float), np.asarray(expected, float)
        np.testing.assert_allclose(
            x, y, atol=1e-11, rtol=1e-10, equal_nan=True, err_msg=key
        )
        maxima[key] = max(maxima.get(key, 0), float(np.max(np.nan_to_num(abs(x - y)))))

    for job, out in zip(jobs, results):
        portfolios = [{k: v for k, v in w.items() if v} for w in job["portfolios"]] + [
            {"i000300": 1}
        ]
        aligned = df.loc[
            job["start"] : job["end"], list(set().union(*portfolios))
        ].dropna()
        if len(aligned) < 2:
            assert out["error"]
            continue
        assert out["days"] == aligned.index.strftime("%Y-%m-%d").tolist()
        curves = []
        for weights, r in zip(portfolios, out["rows"], strict=True):
            nav = returns.nav_from_prices(
                aligned[list(weights)], weights=weights, policy=job["policy"]
            )
            curves.append(nav)
            ret = nav.pct_change().dropna()
            dd = metrics.max_drawdown(nav)
            assert [r["peak"], r["trough"]] == [
                str(dd.peak_date.date()),
                str(dd.trough_date.date()),
            ]
            for k, v in dict(
                nav=nav,
                dd=metrics.drawdown_series(nav),
                depth=dd.depth,
                total=returns.total_return(nav),
                annual=metrics.annualized_return(nav),
                vol=metrics.annualized_volatility(ret),
                sharpe=metrics.sharpe_ratio(ret, rf_annual=job["rf"]),
            ).items():
                close(k, r[k], v)
        for i, r in enumerate(out["rows"][:-1]):
            close(
                "excess",
                r["excess"],
                returns.total_return(curves[i]) - returns.total_return(curves[-1]),
            )
        close("corr", out["corr"], pd.concat(curves, axis=1).pct_change().corr())
    print("max absolute errors", maxima)
