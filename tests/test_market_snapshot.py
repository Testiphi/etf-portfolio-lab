import hashlib
import sqlite3
from contextlib import closing

from etf_lab.data import trendradar
from etf_lab.reports import news


def test_readonly_archive_filters_links_and_escapes_text(tmp_path):
    path = tmp_path / "2025-12-26.db"
    with closing(sqlite3.connect(path)) as db:
        db.execute("CREATE TABLE news_items (id INTEGER PRIMARY KEY, rank, first_crawl_time, platform_id, title, url)")
        db.executemany("INSERT INTO news_items VALUES (NULL, 1, ?, 'cls-hot', ?, ?)", [
            ("12-00", "黄金 <script>", "https://www.cls.cn/detail/1"),
            ("11-00", "黄金 <script>", "https://www.cls.cn/detail/2"),
            ("10-20", "A股消息", "https://www.cls.cn/detail/1"),
            ("10-10", "ETF", "javascript:alert(1)"),
            ("10-05", "ETF", "https://www.cls.cn.example.com/detail/5"),
            ("10-00", "娱乐", "https://www.cls.cn/detail/4"),
            ("99-00", "黄金", "https://www.cls.cn/detail/6"),
        ])
        db.commit()
    before = hashlib.sha256(path.read_bytes()).digest()
    snapshot = trendradar.read_snapshot(path)
    assert hashlib.sha256(path.read_bytes()).digest() == before
    assert len(snapshot.items) == 1
    html = news.panel(snapshot)
    assert "2025-12-26" in html and "12:00" in html and "首次抓取" in html
    assert "&lt;script&gt;" in html and "<script>" not in html
    assert "javascript:" not in html and "example.com" not in html


def test_empty_archive_does_not_fall_back_to_sample():
    html = news.panel(news.Snapshot("2026-01-01", ()))
    assert "当日未匹配" in html and "2026-01-01" in html
    assert news.SAMPLE.date not in html
