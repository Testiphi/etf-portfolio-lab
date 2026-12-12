"""Opt-in local refresh. Keep the original warehouse and tracker immutable."""

import argparse
from contextlib import closing
from datetime import date, timedelta
import json, math, sqlite3, tempfile, time
from pathlib import Path
from etf_lab import universe
from etf_lab.data import repo
from etf_lab.etl import fetch
from etf_lab.reports import site_builder


def tracker(path, con):
    # Tracker keys dates by collection day, so comparisons are diagnostics only.
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        rows = db.execute(
            "SELECT category,code,date,net_value,source FROM nav_history ORDER BY date,category,code"
        ).fetchall()
    records = []
    for kind, code, day, value, source in rows:
        if kind not in ("fund", "index"):
            continue
        day = date.fromisoformat(day)
        if kind == "index" and code.startswith(("sh", "sz")):
            code = code[2:]
        sql = (
            "SELECT nav FROM fund_nav WHERE symbol=? AND date=?"
            if kind == "fund"
            else "SELECT close FROM index_price WHERE index_code=? AND date=?"
        )
        row = con.execute(sql, [code, day]).fetchone()
        ref = row[0] if row else None
        valid = lambda x: isinstance(x, (float, int)) and math.isfinite(x) and x > 0
        diff = abs(value / ref - 1) if valid(ref) and valid(value) else None
        records.append(
            dict(
                kind=kind,
                code=code,
                observed=str(day),
                source=source,
                value=value if valid(value) else None,
                relative_gap=diff,
                status="invalid"
                if not valid(value)
                else "unmatched"
                if diff is None
                else "review"
                if diff > 0.01
                else "close",
            )
        )
    return records


def check_tail(old, new):
    if not old or not new:
        raise ValueError("空行情")
    common = old.keys() & new.keys()
    if max(old) not in common or max(new) < max(old):
        raise ValueError("缺少衔接交易日")
    if any(not math.isfinite(x) or x <= 0 for x in new.values()):
        raise ValueError("异常价格")
    if any(not math.isclose(old[d], new[d], rel_tol=1e-9) for d in common):
        raise ValueError("历史价格发生修订，禁止直接拼接")


def verify_extension(con, code, cutoff):
    """Strict comparison of every newly admitted day, independent of old discrepancies."""
    raw = con.execute(
        "SELECT date,close FROM etf_price WHERE symbol=? AND date>? ORDER BY date",
        [code, cutoff],
    ).df()
    if raw.empty:
        raise ValueError(f"{code} 缺少新增行情")
    import pandas as pd

    raw["date"] = pd.to_datetime(raw["date"])
    with fetch._session() as session:
        q = fetch.verify_against_sohu(
            code, raw, cutoff + timedelta(days=1), None, session
        )
    if not q.get("checked") or q.get("warning") or q.get("overlap") != len(raw):
        raise ValueError(f"{code} 新增日期未全部通过校验：{q}")
    return q


def rebuild_adjusted(con, source, code):
    """Refresh only a restated adjusted series. Require full calendar and raw-close agreement."""
    previous = dict(
        source.execute(
            "SELECT date,close FROM etf_price WHERE symbol=?", [code]
        ).fetchall()
    )
    cutoff = max(previous)
    reports = fetch.fetch_etf_prices(con, symbols=[code], start=min(previous))
    record = reports[0]
    quality = record.quality or {}
    if not record.ok or not quality.get("checked"):
        raise ValueError(f"{code} 修订未通过独立源核验")
    actual = dict(
        con.execute(
            "SELECT date,close FROM etf_price WHERE symbol=?", [code]
        ).fetchall()
    )
    if record.rows != len(actual) or any(
        not math.isclose(actual[d], x, abs_tol=1e-9) for d, x in previous.items()
    ):
        raise ValueError(f"{code} 原始收盘价修订或复权数据不完整")
    if not any(d > cutoff for d in actual):
        raise ValueError(f"{code} 缺少新行情")
    extension = verify_extension(con, code, cutoff)
    print("Verified adjusted series", code, record.rows, extension, flush=True)
    if quality.get("warning"):
        print(
            "Historical raw quote warning retained",
            code,
            quality["warning"],
            flush=True,
        )
    return dict(
        symbol=code, previous_end=str(cutoff), full_history=quality, extension=extension
    )


def refresh(src, target, loader=None):
    if src.resolve() == target.resolve():
        raise ValueError("输出不能覆盖原库")
    base = target if target.exists() else src
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        stage = Path(tmp) / "candidate.duckdb"
        with closing(repo.connect(base, read_only=True)) as source:
            if Path(str(base) + ".wal").exists():
                raise ValueError("存在未合并日志")
            import shutil

            shutil.copyfile(base, stage)
            with closing(repo.connect(stage)) as con:
                rows = []
                for table, key, field, codes in [
                    ("etf_price", "symbol", "close_adj", universe.ETF_PRESET),
                    ("index_price", "index_code", "close", universe.INDEX_PRESET),
                ]:
                    for code in codes:
                        sql = f"SELECT date,{field} FROM {table} WHERE {key}=? ORDER BY date DESC LIMIT 1"
                        last = source.execute(sql, [code]).fetchone()
                        if not last:
                            continue
                        rows.append((table, key, field, code, last[0]))
                if not rows:
                    raise ValueError("没有可更新标的")
                start = min(r[-1] for r in rows) - timedelta(days=14)
                if start < date.today() - timedelta(days=180):
                    raise ValueError("增量窗口超过 180 日，请先核对数据")
                if loader:
                    loader(con, start)
                else:
                    reports = fetch.fetch_etf_prices(
                        con, start=start
                    ) + fetch.fetch_index_prices(con, start=start)
                    latest = {(table, k): d for table, _, _, k, d in rows}
                    problems = []
                    for r in reports:
                        quality = r.quality or {}
                        reason = None
                        if not r.ok or not r.start or not r.end:
                            reason = "采集失败"
                        elif date.fromisoformat(r.start) > latest.get(
                            (r.target, r.key), date.today()
                        ):
                            reason = "缺少重叠日"
                        elif r.target == "etf_price":
                            if not quality.get("checked"):
                                reason = "校验源不可用"
                            elif quality.get("warning"):
                                reason = quality["warning"]
                            elif quality.get("last") != r.end:
                                reason = "校验源未覆盖末日"
                        if reason:
                            problems.append(f"{r.key} {reason}")
                    if problems:
                        raise ValueError("；".join(problems))
                # Restore original listing metadata after fetching only a tail.
                ends = set()
                repaired = []
                for table, key, field, code, last in rows:
                    sql = f"SELECT date,{field} FROM {table} WHERE {key}=? AND date>=?"
                    old = dict(source.execute(sql, [code, start]).fetchall())
                    new = dict(con.execute(sql, [code, start]).fetchall())
                    try:
                        check_tail(old, new)
                    except ValueError as exc:
                        if (
                            loader
                            or table != "etf_price"
                            or max(old) not in new
                            or len(repaired) >= 7
                        ):
                            raise ValueError(f"{code}: {exc}") from exc
                        print("Restatement", code, old[last], new[last], flush=True)
                        repaired.append(rebuild_adjusted(con, source, code))
                        new = dict(con.execute(sql, [code, start]).fetchall())
                        check_tail({last: new[last]}, new)
                        if con.execute(
                            "SELECT count(*) FROM etf_price WHERE symbol=? AND (close_adj IS NULL OR close_adj<=0 OR NOT isfinite(close_adj))",
                            [code],
                        ).fetchone()[0]:
                            raise ValueError(f"{code} 异常复权价格")
                    if max(new) > date.today():
                        raise ValueError("未来日期")
                    if table == "etf_price":
                        ends.add(max(new))
                        listing = source.execute(
                            "SELECT list_date FROM etf_meta WHERE symbol=?", [code]
                        ).fetchone()
                        if listing:
                            con.execute(
                                "UPDATE etf_meta SET list_date=? WHERE symbol=?",
                                [listing[0], code],
                            )
                    elif (
                        not code.startswith("hk") and (date.today() - max(new)).days > 7
                    ):
                        raise ValueError(f"{code} 指数已过期")
                if len(ends) != 1 or (date.today() - max(ends)).days > 7:
                    raise ValueError("ETF 尾日不一致或已过期")
        stage.replace(target)
        return repaired


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--tracker", type=Path)
    parser.add_argument(
        "--update", action="store_true", help="按最近完整交易日核验并追加"
    )
    parser.add_argument(
        "--legacy", action="store_true", help="保留旧腾讯采集路径，仅供排查"
    )
    parser.add_argument(
        "--through", type=date.fromisoformat, help="核对并追加至指定收盘日，缓存可续用"
    )
    parser.add_argument(
        "--offline", action="store_true", help="仅使用指定收盘日的已缓存数据"
    )
    parser.add_argument("--watch-hours", type=int, default=0)
    parser.add_argument("--build", action="store_true")
    args = parser.parse_args()
    if args.offline and not args.through:
        parser.error("--offline 需要 --through")
    if sum(map(bool, [args.update, args.through, args.legacy])) > 1:
        parser.error("--update、--through 和 --legacy 只能选一项")
    if args.watch_hours < 0:
        parser.error("周期必须为正")
    root = Path("data/monitor")
    root.mkdir(parents=True, exist_ok=True)
    target = root / "market.duckdb"
    while True:
        try:
            if args.update or args.through or args.legacy:
                if args.legacy:
                    repairs = refresh(repo.DEFAULT_DB_PATH, target)
                else:
                    from etf_lab.etl.verified import update, latest_session

                    repairs = update(
                        repo.DEFAULT_DB_PATH,
                        target,
                        args.through or latest_session(),
                        args.offline,
                    )
                if repairs:
                    with (root / "restatements.jsonl").open(
                        "a", encoding="utf8"
                    ) as file:
                        file.write(
                            json.dumps(
                                dict(day=str(date.today()), repairs=repairs),
                                ensure_ascii=False,
                            )
                            + "\n"
                        )
            base = target if target.exists() else repo.DEFAULT_DB_PATH
            with closing(repo.connect(base, read_only=True)) as con:
                records = tracker(args.tracker, con) if args.tracker else []
                report = dict(
                    checked=str(date.today()),
                    latest=str(
                        con.execute("SELECT max(date) FROM etf_price").fetchone()[0]
                    ),
                    observations=records,
                )
            if args.build:
                site_builder.build(root / "site", db_path=base)
            (root / "status.json").write_text(
                json.dumps(report, ensure_ascii=False, indent=2), encoding="utf8"
            )
            print(
                "Local check:",
                report["latest"],
                len(records),
                "tracker records",
                flush=True,
            )
        except Exception as exc:
            with (root / "failures.jsonl").open("a", encoding="utf8") as log:
                log.write(
                    json.dumps(
                        dict(day=str(date.today()), error=str(exc)[:800]),
                        ensure_ascii=False,
                    )
                    + "\n"
                )
            if not args.watch_hours:
                raise
            print("Refresh failed:", type(exc).__name__, flush=True)
        if not args.watch_hours:
            break
        time.sleep(3600 * args.watch_hours)


if __name__ == "__main__":
    main()
