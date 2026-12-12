"""Parse the public CFFEX daily XML. Repriceable, dated research data only."""

import argparse, hashlib, json, math, re, statistics
from contextlib import closing
from datetime import date, timedelta
from pathlib import Path
from lxml import etree
from etf_lab.data import repo
from etf_lab.core.derivatives import bs_greeks, implied_vol


def expiry(month):
    start = date(2000 + int(month[:2]), int(month[2:]), 1)
    return start + timedelta(days=14 + (4 - start.weekday()) % 7)


def positive(value):
    x = float(value)
    if not math.isfinite(x) or x <= 0:
        raise ValueError("价格无效")
    return x


def parse(raw, day, spot, rate):
    tree = etree.fromstring(
        raw,
        parser=etree.XMLParser(no_network=True, resolve_entities=False, load_dtd=False),
    )
    futures, by_month = {}, {}
    seen = set()
    for row in tree.findall("dailydata"):
        code = (row.findtext("instrumentid") or "").strip()
        match = re.fullmatch(r"(IF|IO)([0-9]{4})(?:-([CP])-([0-9]+))?", code)
        if not match:
            continue
        if row.findtext("tradingday") != day.strftime("%Y%m%d") or code in seen:
            raise ValueError("重复合约或交易日不符")
        seen.add(code)
        product, month, side, strike = match.groups()
        if (product == "IF") != (side is None):
            raise ValueError("合约字段不符")
        quote = dict(
            code=code,
            settle=positive(row.findtext("settlementprice")),
            volume=int(row.findtext("volume")),
            oi=int(row.findtext("openinterest")),
        )
        if min(quote["volume"], quote["oi"]) < 0:
            raise ValueError("成交或持仓无效")
        if product == "IF":
            quote["close"] = positive(row.findtext("closeprice"))
            quote["basis"] = quote["close"] - spot
            futures[month] = quote
        else:
            by_month.setdefault(month, {}).setdefault(int(strike), {})[side] = quote
    if not futures or not by_month:
        raise ValueError("缺少 IF 或 IO 日报")
    terms = []
    for month, chain in sorted(by_month.items()):
        end = expiry(month)
        T = (end - day).days / 365
        if T == 0:
            continue
        if T < 0:
            raise ValueError("到期日无效，请确认节假日调整")
        pairs = [k for k, v in chain.items() if len(v) == 2]
        if len(pairs) < 3:
            raise ValueError("可用平价对不足")
        near = sorted(pairs, key=lambda k: abs(k - spot))[:5]
        forward = statistics.median(
            k + math.exp(rate * T) * (chain[k]["C"]["settle"] - chain[k]["P"]["settle"])
            for k in near
        )
        q = rate - math.log(positive(forward) / spot) / T
        options = []
        for k, pair in sorted(chain.items()):
            for side, quote in pair.items():
                typ = "call" if side == "C" else "put"
                sigma = implied_vol(quote["settle"], spot, k, T, rate, typ, q)
                quote.update(strike=k, side=side, iv=None)
                if math.isfinite(sigma) and 0.0001 < sigma < 5:
                    g = bs_greeks(spot, k, T, rate, sigma, typ, q)
                    if abs(g.price - quote["settle"]) < 1e-6:
                        quote.update(
                            iv=sigma,
                            delta=g.delta,
                            gamma=g.gamma,
                            vega=g.vega,
                            theta=g.theta,
                        )
                options.append(quote)
        terms.append(
            dict(month=month, end=str(end), forward=forward, q=q, options=options)
        )
    if not terms:
        raise ValueError("缺少未到期合约")
    return dict(
        date=str(day),
        spot=spot,
        rate=rate,
        futures=list(futures.values()),
        terms=terms,
        source=f"http://www.cffex.com.cn/sj/hqsj/rtj/{day:%Y%m}/{day:%d}/index.xml",
        sha256=hashlib.sha256(raw).hexdigest(),
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("xml", type=Path)
    parser.add_argument("--date", required=True, type=date.fromisoformat)
    parser.add_argument("--rate", type=float, default=0.02)
    args = parser.parse_args()
    if not -0.1 <= args.rate <= 0.5:
        parser.error("请使用连续复利年利率小数")
    with closing(repo.connect(read_only=True)) as con:
        row = con.execute(
            "SELECT close FROM index_price WHERE index_code='000300' AND date=?",
            [args.date],
        ).fetchone()
    if not row:
        raise ValueError("缺少同日沪深300收盘价")
    data = parse(args.xml.read_bytes(), args.date, positive(row[0]), args.rate)
    out = Path("data/monitor/chain.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(data, allow_nan=False, separators=(",", ":")), encoding="utf8"
    )
    options = [r for t in data["terms"] for r in t["options"]]
    print(
        len(data["futures"]),
        len(options),
        sum(r["iv"] is not None for r in options),
        sum(r["volume"] == 0 for r in options),
    )


if __name__ == "__main__":
    main()
