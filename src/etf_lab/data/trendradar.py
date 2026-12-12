"""TrendRadar 日库只读适配。快照仅供回顾，禁止作为回测输入。"""

from __future__ import annotations

import datetime as dt
import re
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Item:
    seen: str
    platform: str
    topic: str
    title: str
    url: str
    day: str = ""


@dataclass(frozen=True)
class Snapshot:
    date: str
    items: tuple[Item, ...]


_SOURCES = {
    "cls-hot": ("财联社", r"https://www\.cls\.cn/detail/[0-9]+"),
    "wallstreetcn-hot": ("华尔街见闻", r"https://wallstreetcn\.com/articles/[0-9]+"),
}
_TOPICS = {
    "利率": ("美联储", "利率", "降息", "加息", "国债", "债市"),
    "贵金属": ("金价", "黄金", "贵金属", "白银"),
    "海外": ("纳指", "美股", "标普", "港股", "恒指", "汇率", "人民币"),
    "科技": ("半导体", "科创", "芯片", "算力"),
    "A股": ("A股", "沪指", "沪深", "创业板", "ETF", "上证"),
}


def daily_files(path: Path) -> list[Path]:
    if not path.is_dir():
        return [path]
    files = sorted(
        p
        for p in path.glob("*.db")
        if p.is_file()
        and not p.is_symlink()
        and re.fullmatch(r"\d{4}-\d{2}-\d{2}\.db", p.name)
    )[-31:]
    if not files:
        raise ValueError("目录中没有 YYYY-MM-DD.db")
    return files


def read_snapshot(path: Path) -> Snapshot:
    """Up to 31 day files. First observation wins within the imported range."""
    files = daily_files(path)
    entries, links, titles = [], set(), set()
    for file in files:
        for item in _daily(file).items:
            title = "".join(item.title.split()).casefold()
            if item.url in links or title in titles:
                continue
            links.add(item.url)
            titles.add(title)
            entries.append(item)
    entries.sort(key=lambda r: (r.day, r.seen), reverse=True)
    return Snapshot(files[-1].stem, tuple(entries[:96]))


def _daily(path: Path) -> Snapshot:
    """读取一份 YYYY-MM-DD.db。仅接收可回溯到财经媒体原文的条目。"""
    day = dt.datetime.strptime(path.stem, "%Y-%m-%d").date().isoformat()
    items: list[Item] = []
    links, titles = set(), set()
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        rows = db.execute("""
            SELECT first_crawl_time, platform_id, title, url FROM news_items
            WHERE platform_id IN ('cls-hot', 'wallstreetcn-hot')
            ORDER BY replace(first_crawl_time,'-',':') DESC, rank, id
        """)
        for seen, platform, title, url in rows:
            name, pattern = _SOURCES[platform]
            if not re.fullmatch(pattern, url or "") or url in links:
                continue
            if not re.fullmatch(r"(?:[01][0-9]|2[0-3])[-:][0-5][0-9]", seen or ""):
                continue
            title = " ".join(title.split())
            if title in titles:
                continue
            topic = next(
                (
                    key
                    for key, words in _TOPICS.items()
                    if any(w in title for w in words)
                ),
                None,
            )
            if topic:
                items.append(Item(seen.replace("-", ":"), name, topic, title, url, day))
                titles.add(title)
                links.add(url)
            if len(items) == 24:
                break
    return Snapshot(day, tuple(items))
