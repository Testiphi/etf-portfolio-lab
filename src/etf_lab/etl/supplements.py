"""Incremental non-price inputs for an isolated, dated release candidate."""

import math
import re
import time
from datetime import date
from email.utils import parsedate_to_datetime
import pandas as pd
import numpy as np
import requests
from lxml import etree, html

from etf_lab import universe
from etf_lab.data import repo
from etf_lab.etl import bond_yield, chain, factors, fx, fund_nav

BROAD = [k for k, v in universe.ETF_PRESET.items() if v["asset_class"] == "broad"]
FEED = "https://www.federalreserve.gov/feeds/press_monetary.xml"


def download(folder, start, end):
    """Fetch only the missing window plus the overlap. Never scrape a login session."""
    folder.mkdir(parents=True, exist_ok=True)
    for name in ("rates", "fx", *universe.ETF_PRESET):
        if name == "rates":
            result = bond_yield.fetch_curve(start=start, end=end)
        elif name == "fx":
            result = fx.fetch_rates(start=start, end=end)
        else:
            result = fund_nav.fetch_nav_history(name, start=start, end=end)
        result.frame.assign(provider=result.source).to_csv(
            folder / (name + ".csv"), index=False
        )
    urls = {
        "chain.xml": f"http://www.cffex.com.cn/sj/hqsj/rtj/{end:%Y%m}/{end:%d}/index.xml",
        "fed.xml": FEED,
    }
    urls.update(
        {
            s + ".csv": f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={s}"
            for s in factors.SOURCES.values()
        }
    )
    urls.update(
        {code + ".html": f"https://fund.eastmoney.com/{code}.html" for code in BROAD}
    )
    for name, url in urls.items():
        response = requests.get(url, timeout=30)
        response.raise_for_status()
        (folder / name).write_bytes(response.content)
        time.sleep(1)


def notices(raw, end):
    tree = etree.fromstring(
        raw,
        parser=etree.XMLParser(no_network=True, resolve_entities=False, load_dtd=False),
    )
    events = {}
    for row in tree.findall("channel/item"):
        link = row.findtext("link", "").strip()
        match = re.fullmatch(
            r"https://www\.federalreserve\.gov/newsevents/pressreleases/monetary(\d{8})[a-z]\.htm",
            link,
        )
        if not match:
            continue
        day = parsedate_to_datetime(row.findtext("pubDate")).date()
        if day > end or day.strftime("%Y%m%d") != match[1]:
            continue
        title = row.findtext("title", "")
        topic = next(
            (
                label
                for word, label in [
                    ("economic projections", "经济预测"),
                    ("discount rate meetings", "贴现率会议纪要"),
                    ("Minutes of the Federal Open Market", "议息会议纪要"),
                    ("issues FOMC statement", "议息声明"),
                ]
                if word in title
            ),
            None,
        )
        if topic:
            events[link] = dict(
                date=str(day),
                platform="美联储",
                topic="利率",
                title=f"美联储发布{day.month}月{topic}",
                url=link,
                kind="公告",
                seen="",
            )
    if not events:
        raise ValueError("美联储公告源无有效记录")
    return list(events.values())


def load(folder, name, columns, end):
    frame = pd.read_csv(folder / (name + ".csv"), parse_dates=["date"])
    if frame.empty or not set(columns + ["date", "provider"]).issubset(frame.columns):
        raise ValueError(f"{name} 缺少数据列")
    frame = frame[frame.date <= pd.Timestamp(end)].copy()
    if frame.empty or frame.date.isna().any() or frame.provider.nunique() != 1:
        raise ValueError(f"{name} 来源或日期无效")
    return frame.sort_values("date")


def validate(old, new, field, calendar, lag=0):
    """Reject silent revisions and internal gaps. A missing tail has a bounded tolerance."""
    dates = new.date.dt.date
    if dates.duplicated().any() or not np.isfinite(new[field]).all():
        raise ValueError(f"{field} 日期重复或数值异常")
    if field == "yield":
        if not new[field].between(-5, 30).all():
            raise ValueError("收益率单位异常")
    elif (new[field] <= 0).any():
        raise ValueError("价格必须为正")
    values = dict(zip(dates, new[field]))
    if old:
        common = old.keys() & values.keys()
        if max(old) not in common or any(
            not math.isclose(old[d], values[d], rel_tol=1e-9, abs_tol=1e-10)
            for d in common
        ):
            raise ValueError(f"{field} 无法衔接或历史修订")
    missing = [d for d in calendar if d not in values and (not old or d > max(old))]
    if len(missing) > lag or any(d <= max(values) for d in missing):
        raise ValueError(f"{field} 存在缺口 {missing[:3]}")
    return new[dates > max(old)] if old else new


def append(con, folder, end, start):
    days = [
        r[0]
        for r in con.execute(
            "select date from index_price where index_code='000300' and date between ? and ? order by date",
            [start, end],
        ).fetchall()
    ]
    if not days or days[-1] != end:
        raise ValueError("缺少参考交易日")
    report = {}

    def merge(df, table, key, symbol, field, cols, lag=0):
        old = dict(
            con.execute(
                f"SELECT date,{field} FROM {table} WHERE {key}=?", [symbol]
            ).fetchall()
        )
        try:
            tail = validate(old, df, field, days, lag)
        except ValueError as exc:
            raise ValueError(f"{symbol} {exc}") from exc
        if len(tail):
            repo.upsert(con, table, tail, cols)
        report[symbol] = dict(
            end=str(df.date.max().date()),
            added=len(tail),
            source=str(df.provider.iloc[0]),
        )

    rates = load(folder, "rates", ["tenor", "code", "yield"], end)
    codes = {
        row[0] for row in con.execute("select distinct code from bond_yield").fetchall()
    }
    if not codes or not codes.issubset(set(rates.code)):
        raise ValueError("国债期限不全")
    for code in sorted(codes):
        merge(
            rates[rates.code == code],
            "bond_yield",
            "code",
            code,
            "yield",
            ["date", "code", "tenor", "yield"],
        )
    pair = load(folder, "fx", ["pair", "close"], end)
    if not (pair.pair == "USDCNY").all() or not pair.close.between(3, 12).all():
        raise ValueError("汇率方向或单位异常")
    merge(pair, "fx_rate", "pair", "USDCNY", "close", ["pair", "date", "close"])
    for k in universe.ETF_PRESET:
        frame = load(folder, k, ["nav", "acc_nav", "daily_change_pct"], end)
        frame = frame.assign(
            symbol=k, dividend=None, daily_change=frame.daily_change_pct
        )
        merge(
            frame,
            "fund_nav",
            "symbol",
            k,
            "nav",
            ["symbol", "date", "nav", "acc_nav", "dividend", "daily_change"],
            1 if k in factors.SOURCES else 0,
        )
    return report


def research(db, folder, end):
    periods = set()
    for key in BROAD:
        root = html.fromstring((folder / (key + ".html")).read_text("utf-8-sig"))
        block = root.xpath('//li[@class="position_shares"]')[0]
        periods.add(
            date.fromisoformat(
                re.search(
                    r"持仓截止日期[:：]\s*(\d{4}-\d\d-\d\d)", block.text_content()
                )[1]
            )
        )
    if len(periods) != 1 or max(periods) > end or (end - min(periods)).days > 180:
        raise ValueError("股票披露日期不齐、过期或晚于行情日")
    model = factors.build(folder, str(end), db, str(min(periods)))
    if set(model["holdings"]) != set(BROAD) or any(
        len(v) != 10 for v in model["holdings"].values()
    ):
        raise ValueError("披露前十覆盖不完整")
    with repo.connect(db, read_only=True) as con:
        spot = con.execute(
            "SELECT close FROM index_price WHERE index_code='000300' AND date=?", [end]
        ).fetchone()[0]
        annual = (
            con.execute(
                "SELECT yield FROM bond_yield WHERE code='CN1Y' AND date=?", [end]
            ).fetchone()[0]
            / 100
        )
    quotes = chain.parse(
        (folder / "chain.xml").read_bytes(),
        end,
        chain.positive(spot),
        math.log1p(annual),
    )
    if not all(any(o["iv"] is not None for o in t["options"]) for t in quotes["terms"]):
        raise ValueError("无有效隐含波动率的期限")
    return dict(
        chain=quotes,
        factors=model,
        feed=notices((folder / "fed.xml").read_bytes(), end),
    )
