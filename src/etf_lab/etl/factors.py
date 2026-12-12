"""Build a dated, aggregate-only research snapshot from public inputs."""

from __future__ import annotations
from contextlib import closing
from pathlib import Path
import argparse, hashlib, json, re, time
from datetime import date
import requests
import numpy as np
import pandas as pd
from lxml import html
from etf_lab.data import repo
from etf_lab.universe import ETF_PRESET

SOURCES = {"513100": "NASDAQ100", "513500": "SP500"}


def holdings(raw, asof):
    root = html.fromstring(raw.decode("utf-8-sig"))
    block = root.xpath('//li[@class="position_shares"]')[0]
    day = re.search(r"持仓截止日期[:：]\s*(\d{4}-\d\d-\d\d)", block.text_content())[1]
    if day != asof:
        raise ValueError("持仓披露与研究快照日期不同")
    rows = {}
    for tr in block.xpath(".//tr[td]"):
        cell = tr.xpath("./td")
        name = cell[0].text_content().strip()
        code = cell[0].xpath(".//a/@href")[0].split("/")[-1]
        if not re.fullmatch(r"[01]\.\d{6}", code):
            continue
        w = float(cell[1].text_content().strip().removesuffix("%")) / 100
        if 0 < w <= 1:
            rows[code] = [name, w]
    if not rows or sum(v[1] for v in rows.values()) > 1.00001:
        raise ValueError("持仓字段异常")
    return rows


def attribution(frame):
    # Log returns are additive, including tracking error and premium changes.
    r = np.log(frame[["etf", "index", "fx"]]).diff().dropna()
    if len(r) < 60:
        raise ValueError("样本不足")
    X = np.column_stack((np.ones(len(r)), r["index"], r.fx))
    beta, _, rank, _ = np.linalg.lstsq(X, r.etf, rcond=None)
    if rank != 3 or r.etf.var() == 0:
        raise ValueError("因子不可识别")
    r2 = 1 - float(
        np.square(X @ beta - r.etf).sum() / np.square(r.etf - r.etf.mean()).sum()
    )
    return dict(
        start=str(frame.date.iloc[0].date()),
        end=str(frame.date.iloc[-1].date()),
        n=len(r),
        equity=float(r["index"].sum()),
        fx=float(r.fx.sum()),
        etf=float(r.etf.sum()),
        residual=float((r.etf - r["index"] - r.fx).sum()),
        beta=beta[1:].tolist(),
        r2=r2,
    )


def align(local, us):
    return (
        pd.merge_asof(
            local.sort_values("date"),
            us.sort_values("observed"),
            left_on="date",
            right_on="observed",
            allow_exact_matches=False,
            direction="backward",
            tolerance=pd.Timedelta("6D"),
        )
        .dropna()
        .tail(253)
    )


def build(folder, asof, db_path=None, disclosure=None):
    out = dict(date=asof, models={}, holdings={}, hashes={})
    with closing(repo.connect(db_path, read_only=True)) as con:
        for key, series in SOURCES.items():
            path = folder / (series + ".csv")
            us = (
                pd.read_csv(path, parse_dates=["observation_date"])
                .rename(columns={"observation_date": "observed", series: "index"})
                .dropna()
            )
            local = con.execute(
                """select p.date,p.close_adj as etf,f.close as fx from etf_price p join fx_rate f using(date)
              where p.symbol=? and f.pair='USDCNY' and p.date<=? order by p.date""",
                [key, asof],
            ).df()
            local["date"] = local.date.astype("datetime64[ns]")
            us.observed = us.observed.astype("datetime64[ns]")
            if us.observed.duplicated().any() or (us["index"] <= 0).any():
                raise ValueError("美股因子日期重复或价格无效")
            model = attribution(align(local, us))
            if model["end"] != asof:
                raise ValueError("因子尾日缺失")
            out["models"][key] = dict(series=series, **model)
            out["hashes"][series] = hashlib.sha256(path.read_bytes()).hexdigest()
    out["holdings_date"] = disclosure or asof
    for key in ETF_PRESET:
        path = folder / (key + ".html")
        if path.exists():
            raw = path.read_bytes()
            try:
                out["holdings"][key] = holdings(raw, out["holdings_date"])
            except (ValueError, IndexError, TypeError):
                continue
            out["hashes"][key] = hashlib.sha256(raw).hexdigest()
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--date", type=date.fromisoformat, required=True)
    parser.add_argument("--download", action="store_true")
    args = parser.parse_args()
    folder = Path("data/monitor")
    folder.mkdir(parents=True, exist_ok=True)
    if args.download:
        sources = {
            s + ".csv": "https://fred.stlouisfed.org/graph/fredgraph.csv?id=" + s
            for s in SOURCES.values()
        }
        sources.update(
            {
                k + ".html": "https://fund.eastmoney.com/" + k + ".html"
                for k in ETF_PRESET
                if ETF_PRESET[k]["asset_class"] == "broad"
            }
        )
        for file, url in sources.items():
            try:
                r = requests.get(url, timeout=15)
                r.raise_for_status()
                (folder / file).write_bytes(r.content)
            except requests.RequestException:
                print("未下载", file)
            time.sleep(1)
    out = build(folder, args.date.isoformat())
    print(len(out["holdings"]), "funds", out["models"])
    (folder / "factors.json").write_text(
        json.dumps(out, ensure_ascii=False, allow_nan=False, indent=2), encoding="utf8"
    )
