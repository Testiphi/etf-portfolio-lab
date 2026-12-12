"""Resumable, end-dated public quote batches. No writes to the source warehouse."""

from contextlib import closing
from datetime import date, timedelta
from io import StringIO
from pathlib import Path
import hashlib
import json
import shutil
import tempfile
import time

import numpy as np
import pandas as pd
import requests

from etf_lab import universe
from etf_lab.data import repo, audit
from etf_lab.etl import eastmoney, sohu, fetch

# A cash distribution is additive only for this specific series and time span.
# Confirm the full repricing against the independent vendor before applying it.
CASH = {("515180", date(2026, 10, 16)): 0.061}
INDEX = {k: v for k, v in universe.INDEX_PRESET.items() if k != "hkHSTECH"}


def latest_session():
    # Exclude an unfinished session. Require a recent completed close.
    from datetime import datetime, timezone

    now = datetime.now(timezone(timedelta(hours=8)))
    limit = now.date() if now.hour >= 18 else now.date() - timedelta(days=1)
    frame = sohu.fetch_daily(
        "510300", start=limit - timedelta(days=16), end=limit
    ).frame
    day = frame.date.max().date()
    if not limit - timedelta(days=7) <= day <= limit:
        raise ValueError("沪深市场参考日不在近七天，拒绝自动更新")
    return day


def check_series(s, key):
    if (
        s.empty
        or s.index.has_duplicates
        or not s.index.is_monotonic_increasing
        or s.index.hasnans
    ):
        raise ValueError(f"{key} 日期空缺、重复或乱序")
    if not np.isfinite(s).all() or (s <= 0).any():
        raise ValueError(f"{key} 非正或非有限价格")


def match(raw, other, days, key):
    check_series(raw, key)
    check_series(other, key)
    a, b = raw.reindex(days), other.reindex(days)
    if len(days) == 0 or a.isna().any() or b.isna().any():
        raise ValueError(f"{key} 日期覆盖不完整")
    diff = abs(a / b - 1)
    if diff.max() > fetch.VERIFY_TOLERANCE:
        raise ValueError(f"{key} {diff.idxmax().date()} 原价差异 {diff.max():.4%}")
    return dict(
        checked=True,
        source="sohu",
        first=str(days[0].date()),
        last=str(days[-1].date()),
        overlap=len(days),
        max_rel_diff=float(diff.max()),
        median_rel_diff=float(diff.median()),
        tolerance=fetch.VERIFY_TOLERANCE,
    )


def rebase(code, old, raw, adj, through):
    """Never replace a historical unadjusted close. Reject unexplained revisions."""
    cutoff = old.index[-1]
    actions = [
        (d, a)
        for (k, d), a in CASH.items()
        if k == code and cutoff.date() < d <= through
    ]
    overlap = old.index.intersection(raw.index)
    if len(overlap) < 2 or cutoff not in overlap:
        raise ValueError(f"{code} 无充分衔接日")
    if not actions:
        if not np.allclose(
            old.close.loc[overlap], raw.loc[overlap], atol=1e-9, rtol=0
        ) or not np.allclose(
            old.close_adj.loc[overlap], adj.loc[overlap], atol=1e-9, rtol=0
        ):
            raise ValueError(f"{code} 发现未核准的历史修订")
        return None
    if not overlap.equals(old.index):
        raise ValueError(f"{code} 需要完整历史对照")
    match(old.close, raw, overlap, code)
    delta = sum(a for _, a in actions)
    # Cancel provider-specific raw-price differences on the same day.
    implied = (raw - adj).loc[overlap] - (old.close - old.close_adj)
    if not np.allclose(implied, delta, atol=1e-9, rtol=0):
        raise ValueError(f"{code} 除息差额无法逐日复核")
    expected = pd.Series(
        [sum(a for d, a in actions if t.date() < d) for t in raw.index if t >= cutoff]
    )
    if not np.allclose(
        (raw - adj).loc[cutoff:].to_numpy(), expected, atol=1e-9, rtol=0
    ):
        raise ValueError(f"{code} 除息生效日不符")
    changed = int((abs(raw.loc[overlap] - old.close) > 1e-9).sum())
    return dict(
        symbol=code,
        cutoff=str(cutoff.date()),
        cash=delta,
        checked_days=len(old),
        raw_differences=changed,
        dates=[str(d) for d, _ in actions],
        raw_max_gap=float(abs(raw.loc[overlap] - old.close).max()),
    )


def tick(code):
    return ("sh" if code.startswith("5") else "sz") + code


def sina(code, start, end):
    symbol = tick(code)
    length = (end - start).days + 15
    root = "https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/CN_MarketData.getKLineData"
    r = requests.get(
        root, params=dict(symbol=symbol, scale=240, ma="no", datalen=length), timeout=15
    )
    r.raise_for_status()
    frame = pd.DataFrame(r.json()).rename(columns={"day": "date"})
    frame["date"] = pd.to_datetime(frame.date)
    frame = frame.loc[frame.date.between(pd.Timestamp(start), pd.Timestamp(end))].copy()
    r = requests.get(
        f"https://finance.sina.com.cn/realstock/company/{symbol}/qfq.js", timeout=15
    )
    r.raise_for_status()
    actions = json.JSONDecoder().raw_decode(r.text.split("=", 1)[1])[0]["data"]
    latest = max(actions, key=lambda a: a["d"])
    if (
        float(latest["s"]) != 1
        or float(latest["u"]) != 0
        or date.fromisoformat(latest["d"]) > end
    ):
        raise ValueError(f"{code} 无法确认复权口径")
    frame = frame[frame.date >= pd.Timestamp(latest["d"])].copy()
    # Only the most recent segment, after the last action, has identity adjustment.
    frame["close_adj"] = frame.close
    return frame


class Batch:
    def __init__(self, folder, through, offline):
        self.folder = folder
        self.end = through
        self.offline = offline
        folder.mkdir(parents=True, exist_ok=True)
        self.hashes = {}

    def cached(self, key, download):
        path = self.folder / (key + ".json")
        if not path.exists():
            if self.offline:
                raise ValueError(f"缓存缺失 {key}")
            time.sleep(1.5)
            source, frame = download()
            frame = frame.copy()
            frame["date"] = pd.to_datetime(frame.date)
            check_series(frame.set_index("date").close.astype(float), key)
            if frame.date.iloc[-1].date() != self.end:
                raise ValueError(f"{key} 数据源尚未覆盖目标日")
            data = frame.to_csv(index=False)
            payload = dict(
                key=key,
                source=source,
                through=str(self.end),
                csv=data,
                sha256=hashlib.sha256(data.encode()).hexdigest(),
            )
            with tempfile.NamedTemporaryFile(
                "w", dir=self.folder, delete=False, encoding="utf8"
            ) as tmp:
                json.dump(payload, tmp)
            Path(tmp.name).replace(path)
        payload = json.loads(path.read_text("utf8"))
        digest = hashlib.sha256(payload["csv"].encode()).hexdigest()
        if (
            payload["key"] != key
            or payload["through"] != str(self.end)
            or digest != payload["sha256"]
        ):
            raise ValueError("缓存标识或摘要不符")
        self.hashes[key] = digest
        frame = pd.read_csv(StringIO(payload["csv"]), parse_dates=["date"]).set_index(
            "date"
        )
        check_series(frame.close, key)
        if frame.index[-1].date() != self.end:
            raise ValueError(f"{key} 行情未覆盖目标日")
        return payload["source"], frame

    def etf(self, code, start, full):
        def download():
            try:
                opts = dict(start=start, end=self.end, retries=1, timeout=15)
                raw = eastmoney.fetch_kline(code, adjust="none", **opts).frame
                time.sleep(1.5)
                adj = eastmoney.fetch_kline(code, adjust="qfq", **opts).frame
                return "eastmoney", combine(raw, adj)
            except eastmoney.EastmoneyError:
                if full:
                    raise
                return "sina", sina(code, start, self.end)

        return self.cached(code + "-quotes", download)

    def reference(self, code, start):
        return self.cached(
            code + "-reference",
            lambda: ("sohu", sohu.fetch_daily(code, start=start, end=self.end).frame),
        )[1].close

    def index(self, code, start):
        def download():
            if code == "hkHSI":
                params = dict(
                    secid="100.HSI",
                    fields1=eastmoney.FIELDS1,
                    fields2=eastmoney.FIELDS2,
                    klt=101,
                    fqt=0,
                    beg=start.strftime("%Y%m%d"),
                    end=self.end.strftime("%Y%m%d"),
                    rtntype=6,
                )
                r = requests.get(eastmoney.KLINE_URL, params=params, timeout=15)
                r.raise_for_status()
                return "eastmoney", hsi(r.json()["data"])
            return "eastmoney", eastmoney.fetch_kline(
                code, kind="index", adjust="none", start=start, end=self.end
            ).frame

        return self.cached(code + "-index", download)[1].close


def combine(raw, adj):
    if not raw.date.equals(adj.date):
        raise ValueError("原始与复权日期不一致")
    return raw.assign(close_adj=adj.close)


def hsi(data):
    if data["code"] != "HSI" or data["market"] != 100:
        raise ValueError("恒生指数代码错误")
    return pd.DataFrame(
        [line.split(",") for line in data["klines"]], columns=eastmoney.KLINE_COLUMNS
    )


def apply(con, batch):
    reports = []
    repairs = []

    def existing(table, field, k, cols):
        f = (
            con.execute(
                f"select date,{cols} from {table} where {field}=? order by date", [k]
            )
            .df()
            .set_index("date")
        )
        f.index = f.index.astype("datetime64[ns]")
        if f.empty or (batch.end - f.index[-1].date()).days not in range(0, 181):
            raise ValueError(f"{k} 基线缺失、过期或日期倒退")
        return f

    calendar = None
    for k, name in INDEX.items():
        old = existing("index_price", "index_code", k, "close")
        last = old.index[-1]
        price = batch.index(k, last.date() - timedelta(days=14))
        overlap = old.index.intersection(price.index)
        if last not in price or not np.allclose(
            price.loc[overlap], old.close.loc[overlap], atol=1e-7, rtol=0
        ):
            raise ValueError(f"{k} 指数衔接失败")
        tail = price.loc[price.index > last]
        if k == "000300":
            calendar = price.index
        if not k.startswith("hk") and not tail.index.equals(calendar[calendar > last]):
            raise ValueError(f"{k} 指数交易日缺失")
        if len(tail):
            frame = tail.rename("close").reset_index().assign(index_code=k, name=name)
            repo.upsert(
                con, "index_price", frame, ["index_code", "name", "date", "close"]
            )
    for k in universe.ETF_PRESET:
        old = existing("etf_price", "symbol", k, "close,close_adj")
        last = old.index[-1]
        start = last.date() - timedelta(days=14)
        full = any(c == k and last.date() < d <= batch.end for c, d in CASH)
        source, quote = batch.etf(k, old.index[0].date() if full else start, full)
        check_series(quote.close_adj, k)
        check_series(old.close, k)
        check_series(old.close_adj, k)
        if source not in {"sina", "eastmoney"}:
            raise ValueError("未知行情源")
        reference = batch.reference(k, start)
        days = calendar[calendar > last]
        tail = quote.loc[quote.index > last].copy()
        if not len(days) or not tail.index.equals(days):
            raise ValueError(f"{k} 新增交易日不一致")
        # A complete close calendar alone does not guarantee valid OHLC bars.
        for field in ("open", "high", "low"):
            check_series(tail[field], k)
        if (tail.low > tail[["open", "close"]].min(axis=1)).any() or (
            tail.high < tail[["open", "close"]].max(axis=1)
        ).any():
            raise ValueError(f"{k} 最高或最低价与开收盘价冲突")
        q = match(quote.close, reference, days, k)
        if not reference.loc[reference.index > last].index.equals(days):
            raise ValueError(f"{k} 校验源日期不一致")
        change = rebase(k, old, quote.close, quote.close_adj, batch.end)
        if change:
            con.execute(
                "update etf_price set close_adj=round(close_adj-?,9), adj_factor=round(close_adj-?,9)/close where symbol=?",
                [change["cash"], change["cash"], k],
            )
            repairs.append(change)
            q["restatement"] = change
        if source == "sina" and not np.allclose(
            quote.close_adj, quote.close, rtol=0, atol=1e-9
        ):
            raise ValueError("新浪直连段需无复权调整")
        # Persist prices only: vendor volume/amount units are not interchangeable.
        tail = tail.reset_index().assign(
            symbol=k,
            volume=None,
            amount=None,
            adj_factor=lambda f: f.close_adj / f.close,
        )
        repo.upsert(
            con,
            "etf_price",
            tail,
            [
                "symbol",
                "date",
                "open",
                "high",
                "low",
                "close",
                "volume",
                "amount",
                "adj_factor",
                "close_adj",
            ],
        )
        reports.append(
            dict(
                target="etf_price",
                key=k,
                ok=True,
                source=source,
                quality=q,
                rows=len(days),
                start=q["first"],
                end=q["last"],
            )
        )
    if con.execute(
        "select count(*) from etf_price where not isfinite(close_adj) or close_adj<=0 or close_adj is null"
    ).fetchone()[0]:
        raise ValueError("复权结果异常")
    version = repo.log_data_version(
        con, source="verified", notes=f"ETF + CN indices + HSI to {batch.end}"
    )
    audit.record_reports(con, reports, version)
    return dict(
        version=version,
        through=str(batch.end),
        repairs=repairs,
        reports=reports,
        inputs=batch.hashes,
    )


def update(src, target, through, offline=False):
    src, target = map(Path, (src, target))
    if src.resolve() == target.resolve() or through > date.today():
        raise ValueError("不可覆盖原库或使用未来日期")
    base = target if target.exists() else src
    batch = Batch(target.parent / "cache" / through.isoformat(), through, offline)
    with tempfile.TemporaryDirectory(dir=target.parent) as folder:
        stage = Path(folder) / "market.duckdb"
        with closing(repo.connect(base, read_only=True)) as source:
            if Path(str(base) + ".wal").exists():
                raise ValueError("行情库存在未合并日志")
            last = source.execute("select max(date) from etf_price").fetchone()[0]
            if last == through and target.exists():
                receipt_path = batch.folder / (
                    "evidence-"
                    + hashlib.sha256(base.read_bytes()).hexdigest()
                    + ".json"
                )
                if not receipt_path.is_file():
                    raise ValueError("缺少相应更新批次证据")
                receipt = json.loads(receipt_path.read_text("utf8"))
                if receipt["version"] != repo.latest_data_version(source):
                    raise ValueError("行情版本与证据不一致")
                return []
            shutil.copyfile(base, stage)
        with closing(repo.connect(stage)) as con:
            result = apply(con, batch)
        digest = hashlib.sha256(stage.read_bytes()).hexdigest()
        result["database_sha256"] = digest
        (batch.folder / ("evidence-" + digest + ".json")).write_text(
            json.dumps(result, ensure_ascii=False, indent=2), encoding="utf8"
        )
        stage.replace(target)
    return result["repairs"]
