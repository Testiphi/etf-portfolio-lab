"""Dated public event index. Local publication dates, concise editorial titles, no inferred timestamps."""


def public_events():
    rows = []

    def add(day, source, topic, title, url, keys=()):
        rows.append(
            dict(
                date="2026-" + day,
                platform=source,
                topic=topic,
                title=title,
                url=url,
                kind="公告",
                seen="",
                symbols=list(keys),
            )
        )

    for month, day, change in [
        ("01", "28", False),
        ("03", "18", False),
        ("04", "29", False),
        ("06", "17", False),
        ("07", "29", False),
        ("09", "16", True),
        ("10", "28", False),
        ("12", "09", True),
    ]:
        action = "上调目标利率区间 25 个基点" if change else "维持目标利率区间"
        add(
            f"{month}-{day}",
            "美联储",
            "利率",
            f"美联储 {int(month)} 月议息：{action}",
            f"https://www.federalreserve.gov/newsevents/pressreleases/monetary2026{month}{day}a.htm",
        )
    add(
        "02-03",
        "上海黄金交易所",
        "贵金属",
        "部分黄金合约保证金与涨跌幅限制将上调",
        "https://www.sge.com.cn/h5_news/wzxq/10007187?a=jjsnotice",
    )
    add(
        "05-29",
        "上海黄金交易所",
        "贵金属",
        "交易所下调部分黄金与白银合约保证金比例",
        "https://www.sge.com.cn/jjsnotice/10007379",
    )
    add(
        "11-23",
        "上海黄金交易所",
        "贵金属",
        "贵金属波动加剧，交易所提示风险",
        "https://www.sge.com.cn/h5_news/wzxq/10007674?a=jjsnotice",
    )
    for day, sz, sh in [
        ("05-29", "620819", "10820183"),
        ("11-27", "624123", "10839235"),
    ]:
        code = "2026" + day.replace("-", "")
        add(
            day,
            "深交所",
            "A股",
            "创业板指、深证成指等公布新一轮样本调整",
            f"https://www.szse.cn/disclosure/notice/t{code}_{sz}.html",
            ["159915"],
        )
        add(
            day,
            "上交所",
            "科技",
            "科创 50、上证 50 等公布指数样本调整",
            f"https://www.sse.com.cn/market/sseindex/diclosure/c/c_{code}_{sh}.shtml",
            ["588000"],
        )
    add(
        "09-04",
        "标普道琼斯指数",
        "海外",
        "标普 500 公布 9 月季度调整安排",
        "https://press.spglobal.com/2026-09-04-Bloom-Energy%2C-Illumina%2C-and-Everpure-Set-to-Join-S-P-500-Others-to-Join-S-P-100%2C-S-P-MidCap-400%2C-and-S-P-SmallCap-600",
        ["513500"],
    )
    add(
        "10-13",
        "易方达基金",
        "A股",
        "515180 公告每份分红 0.061 元，10 月 16 日除息",
        "https://pdf.dfcfw.com/pdf/H2_AN202610131830374777_1.pdf",
        ["515180"],
    )
    add(
        "12-03",
        "纳斯达克",
        "海外",
        "纳斯达克 100 公告 12 月样本变动计划",
        "https://www.nasdaq.com/press-release/anthropic-pbc-join-nasdaq-100-indexr-inclusion-coincide-annual-december",
        ["513100"],
    )
    return rows
