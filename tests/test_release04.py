import sqlite3
from datetime import date
import duckdb, pytest
from etf_lab.refresh import tracker, check_tail


def test_tracker(tmp_path):
    p = tmp_path / "nav.db"
    db = sqlite3.connect(p)
    db.execute("create table nav_history(category,code,date,net_value,source)")
    db.executemany(
        "insert into nav_history values(?,?,?,?,?)",
        [(k, "123", "2026-01-01", 1, "provider") for k in ("fund", "index")],
    )
    db.commit()
    db.close()
    before = p.read_bytes()
    with duckdb.connect() as con:
        con.execute(
            "create table fund_nav as select '123' symbol, date '2026-01-01' as date, 1 as nav"
        )
        con.execute(
            "create table index_price as select '123' index_code, date '2026-01-01' as date, 2 as close"
        )
        assert [r["status"] for r in tracker(p, con)] == ["close", "review"]
    assert p.read_bytes() == before


def test_restatement():
    check_tail({1: 3}, {1: 3, 2: 4})
    for x in ({1: 2}, {2: 4}, {1: 3, 2: 0}):
        with pytest.raises(ValueError):
            check_tail({1: 3}, x)


def test_refresh_isolated(tmp_path):
    from etf_lab.data import repo
    from etf_lab.refresh import refresh

    src, dest = tmp_path / "s.db", tmp_path / "t.db"
    with repo.connect(src) as con:
        con.execute(
            "insert into etf_price(symbol,date,close_adj) values ('510300',current_date,1)"
        )
    initial = src.read_bytes()
    refresh(src, dest, loader=lambda con, start: None)
    previous = dest.read_bytes()
    with pytest.raises(ValueError):
        refresh(
            src,
            dest,
            loader=lambda con, start: con.execute("update etf_price set close_adj=2"),
        )
    assert src.read_bytes() == initial and dest.read_bytes() == previous


def test_new_dates_require_full_independent_coverage(monkeypatch):
    from etf_lab.refresh import verify_extension, fetch

    with duckdb.connect() as db:
        db.execute(
            "create table etf_price as select '515180' symbol, date '2026-10-12' as date, 1.2 as close"
        )
        for q in [
            dict(checked=True, overlap=0),
            dict(checked=True, overlap=1, warning="gap"),
        ]:
            monkeypatch.setattr(fetch, "verify_against_sohu", lambda *a: q)
            with pytest.raises(ValueError):
                verify_extension(db, "515180", date(2026, 9, 30))
        monkeypatch.setattr(
            fetch, "verify_against_sohu", lambda *a: dict(checked=True, overlap=1)
        )
        assert verify_extension(db, "515180", date(2026, 9, 30))["overlap"] == 1


def test_repair_requires_unchanged_history_and_audited_new_rows(monkeypatch):
    from etf_lab.refresh import rebuild_adjusted, fetch
    from types import SimpleNamespace

    with duckdb.connect() as old, duckdb.connect() as fresh:
        for db in [old, fresh]:
            db.execute(
                "create table etf_price as select '515180' symbol, date '2020-03-31' as date, 0.925 as close"
            )
        fresh.execute("insert into etf_price values ('515180','2020-04-01',1)")

        def collect(*args, **kwargs):
            return [
                SimpleNamespace(
                    quality=dict(checked=True, warning="historical warning"),
                    ok=True,
                    rows=2,
                )
            ]

        monkeypatch.setattr(fetch, "fetch_etf_prices", collect)
        monkeypatch.setattr(
            fetch, "verify_against_sohu", lambda *args: dict(checked=True, overlap=1)
        )
        audit = rebuild_adjusted(fresh, old, "515180")
        assert audit["full_history"]["warning"] and audit["extension"]["overlap"] == 1
        fresh.execute("update etf_price set close=0.920 where date='2020-03-31'")
        with pytest.raises(ValueError, match="原始收盘"):
            rebuild_adjusted(fresh, old, "515180")
