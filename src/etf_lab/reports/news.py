"""市场回顾所用的历史样例与展示组件。"""

from etf_lab.data.trendradar import Item, Snapshot
from etf_lab.reports import theme


# 对公开样例中的四条标题做简写。只保留主题、出处、当日首见时刻及原文地址。
ARCHIVE = "https://github.com/Testiphi/TrendRadar/blob/5f164d47a9ed2a98fed6eb304021441218305411/output/news/2025-12-26.db"
SAMPLE = Snapshot(
    "2025-12-26",
    (
        Item(
            "21:50",
            "财联社",
            "A股",
            "央行报告关注中长期资金入市",
            "https://www.cls.cn/detail/2241471",
        ),
        Item(
            "16:50",
            "华尔街见闻",
            "贵金属",
            "贵金属与有色板块走强，白银 LOF 波动加剧",
            "https://wallstreetcn.com/articles/3762115",
        ),
        Item(
            "10:28",
            "财联社",
            "利率",
            "市场关注美联储独立性与人事变化",
            "https://www.cls.cn/detail/2240387",
        ),
        Item(
            "00:50",
            "华尔街见闻",
            "海外",
            "美股、黄金与人民币的节前走势",
            "https://wallstreetcn.com/articles/3761989",
        ),
    ),
)


def panel(snapshot: Snapshot) -> str:
    rows = "".join(
        f'<li><a href="{theme.esc(item.url)}" target="_blank" rel="noopener noreferrer">'
        f"<time>{theme.esc((item.day[5:] + ' ' if item.day else '') + item.seen)}</time><b>{theme.esc(item.topic)}</b>"
        f"<small>{theme.esc(item.platform)}</small><span>{theme.esc(item.title)}</span><em>↗</em></a></li>"
        for item in snapshot.items[:6]
    )
    source = (
        f'<a href="{ARCHIVE}">TrendRadar 历史样例</a> · 标题简写'
        if snapshot is SAMPLE
        else "TrendRadar 日库 · 标题关键词筛选"
    )
    content = (
        f'<ul class="news-list">{rows}</ul>'
        if rows
        else "<p>当日未匹配到可链接的财经报道。</p>"
    )
    content += '<p class="note"><a href="lab.html?view=events">查看公告、持仓匹配与事件收益 →</a></p>'
    return theme.panel(
        "财经快照",
        content
        + f'<p class="note">{source} · 最多展示六条，时间为日库首次抓取时间，仅供回顾，不参与回测。</p>',
        span=12,
        subtitle=f"{snapshot.date} · 非实时",
    )
