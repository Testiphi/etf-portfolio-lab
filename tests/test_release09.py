"""Offline quality gates, date alignment and last-good preservation."""

from datetime import date
from pathlib import Path
import json
import pandas as pd
import pytest

from etf_lab import pipeline
from etf_lab.etl import supplements
from etf_lab.reports import manifest, site_builder
from etf_lab.data import repo


DAYS = [date(2026, 12, d) for d in (9, 10, 11)]


def test_nav_lag_only_at_tail():
    frame = pd.DataFrame({"date": pd.to_datetime(DAYS[:2]), "nav": [1.0, 1.02]})
    assert len(supplements.validate({DAYS[0]: 1}, frame, "nav", DAYS, 1)) == 1
    with pytest.raises(ValueError):
        supplements.validate({}, frame, "nav", DAYS)
    bad = frame.copy()
    bad.loc[1, "date"] = pd.Timestamp(DAYS[2])
    with pytest.raises(ValueError):
        supplements.validate({}, bad, "nav", DAYS, 1)
    with pytest.raises(ValueError):
        supplements.validate({DAYS[0]: 2}, frame, "nav", DAYS, 1)


@pytest.mark.parametrize("values", [[0, 1], [1, float("nan")], [float("inf"), 1]])
def test_invalid_observations(values):
    frame = pd.DataFrame({"date": pd.to_datetime(DAYS[:2]), "nav": values})
    with pytest.raises(ValueError):
        supplements.validate({}, frame, "nav", DAYS[:2])


def test_feed_domain_date_and_dedup():
    item = """<item><title>Federal Reserve issues FOMC statement</title>
    <link>https://www.federalreserve.gov/newsevents/pressreleases/monetary20261209a.htm</link>
    <pubDate>Wed, 9 Dec 2026 19:00:00 GMT</pubDate></item>"""
    raw = (
        "<rss><channel>"
        + item * 2
        + item.replace("www.federalreserve.gov", "bad.example")
        + "</channel></rss>"
    ).encode()
    assert len(supplements.notices(raw, DAYS[2])) == 1
    with pytest.raises(ValueError):
        supplements.notices(raw, date(2026, 12, 8))


def test_bad_digest_and_rollback_date(tmp_path):
    folder = tmp_path / "runs" / "first"
    folder.mkdir(parents=True)
    db = folder / "complete.duckdb"
    db.write_bytes(b"before")
    pipeline.write_json(
        tmp_path / "current.json",
        dict(run="first", through=str(DAYS[1]), sha256=manifest.file_digest(db)),
    )
    assert pipeline.previous(tmp_path, DAYS[2]) == db
    with pytest.raises(ValueError):
        pipeline.previous(tmp_path, DAYS[0])
    db.write_bytes(b"after")
    with pytest.raises(ValueError):
        pipeline.previous(tmp_path, DAYS[2])


def test_failed_build_keeps_last_good_pointer(tmp_path, monkeypatch):
    original = tmp_path / "market.duckdb"
    with repo.connect(original) as con:
        con.execute("INSERT INTO bond_yield VALUES ('2026-12-09','CN1Y','1Y',1)")
    first = tmp_path / "runs" / "previous"
    first.mkdir(parents=True)
    db = first / "complete.duckdb"
    db.write_bytes(original.read_bytes())
    pointer = tmp_path / "current.json"
    pipeline.write_json(
        pointer,
        dict(run="previous", through=str(DAYS[0]), sha256=manifest.file_digest(db)),
    )
    before = pointer.read_bytes()
    monkeypatch.setattr(pipeline.verified, "update", lambda *a: None)
    monkeypatch.setattr(supplements, "append", lambda *a: {})
    monkeypatch.setattr(supplements, "research", lambda *a: {})
    (tmp_path / "aux-20261211").mkdir()

    def broken(*args, **kwargs):
        raise RuntimeError("failed build")

    monkeypatch.setattr(site_builder, "build", broken)
    with pytest.raises(RuntimeError, match="failed build"):
        pipeline.run(DAYS[2], offline=True, root=tmp_path)
    assert pointer.read_bytes() == before
    assert len(list(tmp_path.glob("runs/*/failed.json"))) == 1


def test_reported_dates_and_sources():
    docs = Path(__file__).resolve().parents[1] / "docs"
    meta = json.loads((docs / "build-manifest.json").read_text("utf8"))
    summary = meta["research"]
    assert len(summary["nav_dates"]) == 14
    assert (
        summary["dates"]["prices"]
        == summary["dates"]["factors"]
        == summary["dates"]["chain"]
    )
    assert summary["dates"]["holdings"] <= summary["dates"]["prices"]
    for name, digest in meta["artifacts"].items():
        assert manifest.text_digest(docs / name) == digest


def test_current_checks_study_hashes(tmp_path):
    folder = tmp_path / "runs" / "verified"
    folder.mkdir(parents=True)
    db = folder / "complete.duckdb"
    db.write_bytes(b"snapshot")
    digests = {}
    for key in ("chain", "factors", "feed"):
        path = folder / (key + ".json")
        path.write_text("{}")
        digests[key] = manifest.file_digest(path)
    pipeline.write_json(
        tmp_path / "current.json",
        dict(
            through="2026-01-01",
            run="verified",
            sha256=manifest.file_digest(db),
            study_hashes=digests,
        ),
    )
    assert pipeline.current(tmp_path)[0] == db
    (folder / "feed.json").write_text("[]")
    with pytest.raises(ValueError, match="摘要"):
        pipeline.current(tmp_path)


def test_release_audit_rejects_tampering_and_private_files(tmp_path):
    import importlib.util
    import shutil

    root = Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location(
        "release_check", root / "scripts/release_check.py"
    )
    release = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(release)
    for f in ("requirements.lock", "pyproject.toml"):
        shutil.copyfile(root / f, tmp_path / f)
    shutil.copytree(root / "docs", tmp_path / "docs")
    shutil.copytree(
        root / "src", tmp_path / "src", ignore=shutil.ignore_patterns("__pycache__")
    )
    assert release.check(tmp_path) > 0
    private = tmp_path / "docs" / "session.db"
    private.write_bytes(b"test")
    with pytest.raises(ValueError, match="unexpected"):
        release.check(tmp_path)
    private.unlink()
    (tmp_path / "docs" / "assets" / "events.js").write_text("tampered")
    with pytest.raises(ValueError, match="changed artifact"):
        release.check(tmp_path)
