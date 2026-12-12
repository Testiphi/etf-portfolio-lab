import sqlite3
from etf_lab.data import trendradar
from etf_lab.content.announcements import public_events


def test_multiday_first_observation_and_safe_sources(tmp_path):
    for n in [1, 2, 3]:
        db = sqlite3.connect(tmp_path / f"2026-03-0{n}.db")
        db.execute(
            "CREATE TABLE news_items (id INTEGER PRIMARY KEY, rank, first_crawl_time, platform_id, title, url)"
        )
        db.executemany(
            "INSERT INTO news_items VALUES(NULL, 1, '09-30', 'cls-hot', ?,?)",
            [
                ("黄金持续上涨", "https://www.cls.cn/detail/100"),
                (f"利率公告 {n}", f"https://www.cls.cn/detail/{n}"),
                ("A股", "javascript:alert(1)"),
            ],
        )
        db.commit()
        db.close()
    (tmp_path / "portfolio.db").write_bytes(b"unrelated")
    snap = trendradar.read_snapshot(tmp_path)
    assert len(snap.items) == 4
    assert snap.date == "2026-03-03"
    assert next(i.day for i in snap.items if "黄金" in i.title) == "2026-03-01"
    assert all(i.url.startswith("https://www.cls.cn/") for i in snap.items)


def test_public_announcement_dates_and_urls():
    events = public_events()
    assert len(events) == len({e["url"] for e in events}) == 18
    assert all(
        e["kind"] == "公告" and e["url"].startswith("https://") and not e["seen"]
        for e in events
    )
    assert any("515180" in e["symbols"] and e["date"] == "2026-10-13" for e in events)
