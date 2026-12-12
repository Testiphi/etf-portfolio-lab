"""Local end-of-day pipeline. Only a complete candidate may replace the last successful pointer."""

import argparse
from contextlib import closing
from datetime import date, timedelta
import json
from pathlib import Path
import shutil
import tempfile
import time
from uuid import uuid4

from etf_lab.data import repo
from etf_lab.etl import supplements, verified
from etf_lab.refresh import tracker
from etf_lab.reports import site_builder, manifest

ROOT = Path("data/monitor")


def write_json(path, data):
    text = json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False)
    with tempfile.NamedTemporaryFile(
        mode="w", dir=path.parent, encoding="utf8", delete=False
    ) as f:
        f.write(text + "\n")
    Path(f.name).replace(path)


def previous(root, end):
    pointer = root / "current.json"
    if not pointer.exists():
        return None
    info = json.loads(pointer.read_text("utf8"))
    if date.fromisoformat(info["through"]) > end:
        raise ValueError("不能回退已验收日期")
    db = (root / "runs" / info["run"] / "complete.duckdb").resolve()
    if (
        not db.is_relative_to((root / "runs").resolve())
        or manifest.file_digest(db) != info["sha256"]
    ):
        raise ValueError("上次全源快照摘要不匹配")
    return db


def current(root=ROOT):
    """Verify the private DB and the three derived JSON files before a rebuild."""
    info = json.loads((root / "current.json").read_text("utf8"))
    db = previous(root, date.fromisoformat(info["through"]))
    study = {}
    for key in ("chain", "factors", "feed"):
        path = db.with_name(key + ".json")
        if manifest.file_digest(path) != info["study_hashes"][key]:
            raise ValueError("研究快照摘要不匹配")
        study[key] = json.loads(path.read_text("utf8"))
    return db, study


def carry_forward(con, prior):
    if prior:
        with closing(repo.connect(prior, read_only=True)) as source:
            for table in ("fund_nav", "bond_yield", "fx_rate"):
                frame = source.execute(f"select * from {table}").df()
                repo.upsert(con, table, frame, list(frame.columns))
    last = con.execute("""select min(d) from (
        select max(date) d from bond_yield group by code union all
        select max(date) from fx_rate where pair='USDCNY' union all
        select max(date) from fund_nav group by symbol)""").fetchone()[0]
    if not last:
        raise ValueError("需要已初始化的宏观行情基线")
    return last - timedelta(days=6)


def run(end, *, offline=False, news=None, tracker_db=None, out=None, root=ROOT):
    if out and (
        out.resolve() == root.resolve() or root.resolve().is_relative_to(out.resolve())
    ):
        raise ValueError("不能将站点输出到监控库或其上级目录")
    if end > date.today():
        raise ValueError("截止日不能在未来")
    prior = previous(root, end)
    price = root / "market.duckdb"
    verified.update(repo.DEFAULT_DB_PATH, price, end, offline)
    runs = root / "runs"
    runs.mkdir(parents=True, exist_ok=True)
    run_id = f"{end}-{uuid4().hex[:12]}"
    folder = runs / run_id
    folder.mkdir()
    db = folder / "complete.duckdb"
    try:
        with closing(repo.connect(price, read_only=True)):
            if Path(str(price) + ".wal").exists():
                raise ValueError("原始行情存在未合并日志")
            shutil.copyfile(price, db)
        inputs = root / f"aux-{end:%Y%m%d}" if offline else folder / "inputs"
        with closing(repo.connect(db)) as con:
            start = carry_forward(con, prior)
            if (end - start).days > 180:
                raise ValueError("辅助数据增量窗口过长，请先补齐基线")
            if not offline:
                supplements.download(inputs, start, end)
            coverage = supplements.append(con, inputs, end, start)
            if tracker_db:
                write_json(folder / "private-tracker.json", tracker(tracker_db, con))
            version = repo.log_data_version(
                con, source="multi-source", notes=f"verified daily snapshot {end}"
            )
        study = supplements.research(db, inputs, end)
        for name, value in study.items():
            write_json(folder / (name + ".json"), value)
        evidence = dict(
            run=run_id,
            through=str(end),
            version=version,
            coverage=coverage,
            study_hashes={
                key: manifest.file_digest(folder / (key + ".json")) for key in study
            },
            sha256=manifest.file_digest(db),
            input_hashes={
                p.name: manifest.file_digest(p)
                for p in sorted(inputs.iterdir())
                if p.suffix in {".csv", ".html", ".xml"}
            },
        )
        write_json(folder / "audit.json", evidence)
        site_builder.build(
            out or folder / "site", db_path=db, news_db=news, study=study
        )
        write_json(root / "current.json", evidence)
        return folder
    except Exception as exc:
        write_json(
            folder / "failed.json", dict(through=str(end), reason=str(exc)[:800])
        )
        raise


def main():
    p = argparse.ArgumentParser(description="全源更新和离线验收，仅在本机生成候选")
    p.add_argument("--through", type=date.fromisoformat)
    p.add_argument("--offline", action="store_true")
    p.add_argument("--tracker", type=Path)
    p.add_argument("--news-db", type=Path)
    p.add_argument("--out", type=Path)
    p.add_argument("--watch-hours", type=int, default=0)
    a = p.parse_args()
    if a.offline and not a.through:
        p.error("离线模式请指定 --through")
    if a.watch_hours < 0 or (a.watch_hours and a.through):
        p.error("循环模式不能固定日期")
    while True:
        try:
            end = a.through or verified.latest_session()
            print(
                run(
                    end,
                    offline=a.offline,
                    tracker_db=a.tracker,
                    news=a.news_db,
                    out=a.out,
                ),
                flush=True,
            )
        except Exception as exc:
            if not a.watch_hours:
                raise
            print("全源更新失败", str(exc)[:300], flush=True)
        if not a.watch_hours:
            break
        time.sleep(a.watch_hours * 3600)


if __name__ == "__main__":
    main()
