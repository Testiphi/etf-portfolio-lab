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
    src, dest=tmp_path/"s.db", tmp_path/"t.db"
    with repo.connect(src) as con:
        con.execute("insert into etf_price(symbol,date,close_adj) values ('510300',current_date,1)")
    initial=src.read_bytes()
    refresh(src,dest,loader=lambda con,start: None)
    previous=dest.read_bytes()
    with pytest.raises(ValueError):
        refresh(src,dest,loader=lambda con,start: con.execute("update etf_price set close_adj=2"))
    assert src.read_bytes()==initial and dest.read_bytes()==previous
