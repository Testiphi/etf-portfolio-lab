"""Public daily observations for the browser lab. No portfolio or account tables."""

from dataclasses import asdict
import json
import math
import shutil
from pathlib import Path

from etf_lab import universe
from etf_lab.content.announcements import public_events
from etf_lab.data import audit
from etf_lab.presets import PRESETS

BENCHMARKS = {
    "000300": "沪深300",
    "000905": "中证500",
    "000852": "中证1000",
    "000016": "上证50",
    "399006": "创业板指",
    "000012": "上证国债指数",
}
ASSETS = (
    "exposure.js",
    "events.js",
    "chain.js",
    "engine.js",
    "optimizer.js",
    "walk.js",
    "research.js",
    "opt.css",
    "runner.js",
    "portfolio.js",
    "plots.js",
    "results.js",
    "studio.js",
    "studio.css",
)


def export(con, out: Path, rf: float, version: str, page, snapshot) -> None:
    assets = Path(__file__).with_name("assets")
    for name in ASSETS:
        shutil.copyfile(assets / name, out / "assets" / name)
    prices = con.execute("""
        SELECT p.symbol, p.date, p.close_adj, m.name, m.asset_class
        FROM etf_price p JOIN etf_meta m USING(symbol)
        WHERE p.close_adj > 0 AND isfinite(p.close_adj) ORDER BY p.date, p.symbol
    """).fetchall()
    days = sorted({d for symbol, d, *_ in prices if symbol in universe.ETF_PRESET})
    positions = {d: i for i, d in enumerate(days)}
    funds, indices, columns = {}, {}, {}
    for symbol, day, value, name, category in prices:
        # Only the maintained public universe belongs in a distributable snapshot.
        if symbol not in universe.ETF_PRESET:
            continue
        if symbol not in funds:
            funds[symbol] = [name or symbol, universe.asset_class_label(category)]
            columns[symbol] = [None] * len(days)
        columns[symbol][positions[day]] = value
    for code, day, value in con.execute(
        "SELECT index_code,date,close FROM index_price ORDER BY date"
    ).fetchall():
        if (
            code in BENCHMARKS
            and day in positions
            and value
            and value > 0
            and math.isfinite(value)
        ):
            key = "i" + code
            if key not in indices:
                indices[key] = BENCHMARKS[code]
                columns[key] = [None] * len(days)
            columns[key][positions[day]] = value
    if not days or any(set(p.weights) - funds.keys() for p in PRESETS):
        raise ValueError("缺少示例 ETF 日线或元数据")
    health = []
    for key in funds:
        ix = [i for i, v in enumerate(columns[key]) if v is not None]
        health.append(
            [
                key,
                str(days[ix[0]]),
                str(days[ix[-1]]),
                len(ix),
                len(days) - ix[0] - len(ix),
            ]
        )
    checks = audit.etf_checks(con)
    events = [
        dict(date=item.day or snapshot.date, kind="热榜", **asdict(item))
        for item in snapshot.items
    ]
    events.extend(public_events())
    events.sort(key=lambda e: (e["date"], e["seen"]), reverse=True)
    revisions = []
    if con.execute(
        "select count(*) from information_schema.tables where table_name='fetch_audit'"
    ).fetchone()[0]:
        for (text,) in con.execute(
            "SELECT DISTINCT report_json FROM fetch_audit WHERE target='etf_price' AND report_json LIKE '%restatement%'"
        ).fetchall():
            record = (json.loads(text).get("quality") or {}).get("restatement")
            if record and record.get("symbol") in funds:
                revisions.append(
                    {
                        k: record[k]
                        for k in [
                            "symbol",
                            "dates",
                            "cash",
                            "checked_days",
                            "raw_differences",
                        ]
                    }
                )
    meta = dict(
        revisions=sorted(revisions, key=lambda r: (r["symbol"], r["dates"])),
        health=health,
        chain=json.loads((assets / "chain.json").read_text(encoding="utf8")),
        types={k: universe.ETF_PRESET[k]["asset_class"] for k in funds},
        factors=json.loads((assets / "factors.json").read_text(encoding="utf8")),
        events=events,
        checks={
            r["symbol"]: {
                k: r[k] for k in ("status", "source", "first", "last", "overlap")
            }
            for r in checks
            if r["symbol"] in funds
        },
        auxiliary={
            table: str(
                con.execute(f"SELECT max(date) FROM {table}").fetchone()[0] or "无数据"
            )
            for table in ("fx_rate", "bond_yield", "fund_nav")
        },
        first=str(days[0]),
        last=str(days[-1]),
        schema=2,
        version=version,
        funds=funds,
        indices=indices,
        rf=rf,
        presets=[dict(key=p.key, name=p.name, weights=p.weights) for p in PRESETS],
    )
    data = dict(schema=2, version=version, dates=list(map(str, days)), columns=columns)
    raw = json.dumps(data, separators=(",", ":"), allow_nan=False)
    (out / "data/market.js").write_text(
        "self.marketText=" + json.dumps(raw) + ";", encoding="utf8"
    )
    body = (assets / "studio.html").read_text(encoding="utf8")
    body = body.replace("__CHAIN__", (assets / "chain.html").read_text(encoding="utf8"))
    body = body.replace(
        "__RESEARCH__", (assets / "opt.html").read_text(encoding="utf8")
    )
    body = body.replace(
        "__EXPOSURE__", (assets / "exposure.html").read_text(encoding="utf8")
    )
    body = body.replace(
        "__EVENTS__", (assets / "events.html").read_text(encoding="utf8")
    )
    body = body.replace(
        "__META__", json.dumps(meta, ensure_ascii=False).replace("<", r"\u003c")
    )
    (out / "lab.html").write_text(
        page(
            "自定义与对比 · ETF Portfolio Lab", body, active="lab", data_version=version
        ),
        encoding="utf8",
    )
