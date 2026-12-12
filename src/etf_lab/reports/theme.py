"""报告展示组件。图表与实算应用共享配色，说明按需展开。"""

from __future__ import annotations

import html
import json
from importlib.resources import files
from typing import Any, Mapping

import plotly.graph_objects as go
import plotly.io as plotly_io

from etf_lab.content import teaching

# 深色配色。低饱和背景 + 高对比文字，避免长时间阅读疲劳。
PALETTE = {
    "bg": "#0b1019", "panel": "#131c29", "panel_alt": "#1d2b3d",
    "line": "#263346", "fg": "#eaf1fa", "muted": "#9dadc3",
    "accent": "#53debf", "warn": "#ff887e", "ok": "#76c9f3",
    "gold": "#f2ba68", "purple": "#b79cff", "blue": "#80aaff",
}
SERIES_COLORS = [PALETTE[k] for k in ("accent", "blue", "gold", "purple", "warn")] + ["#56ccec"]

STYLE = files("etf_lab.reports").joinpath("assets/style.css").read_text(encoding="utf-8")
_SPAN_RULES = "\n".join(f".span-{i} {{ grid-column: span {i}; }}" for i in range(1, 13))
STYLE = STYLE.replace("/*__SPAN_RULES__*/", _SPAN_RULES)


def esc(text: Any) -> str:
    return html.escape(str(text))


def pct(value: Any, digits: int = 2) -> str:
    if value is None:
        return "—"
    try:
        return f"{float(value) * 100:.{digits}f}%"
    except (TypeError, ValueError):
        return "—"


def num(value: Any, digits: int = 2) -> str:
    if value is None:
        return "—"
    try:
        return f"{float(value):.{digits}f}"
    except (TypeError, ValueError):
        return "—"


def bp(value: Any) -> str:
    """基点显示：收益归因用 bp 比 % 更能看出差别。"""
    if value is None:
        return "—"
    try:
        return f"{float(value) * 10000:,.0f} bp"
    except (TypeError, ValueError):
        return "—"


def dark(fig: go.Figure, height: int | None = None) -> go.Figure:
    """给图表套上统一深色样式。"""
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font={"color": PALETTE["fg"], "size": 12},
        margin={"l": 36, "r": 16, "t": 48, "b": 30},
        legend={"orientation": "h", "y": 1.02, "yanchor": "bottom", "x": 0, "bgcolor": "rgba(0,0,0,0)"},
        hoverlabel={"bgcolor": PALETTE["panel_alt"], "font": {"color": PALETTE["fg"]}},
        title={"font": {"size": 13, "color": PALETTE["muted"]}},
    )
    fig.update_xaxes(automargin=True, tickfont={"color": PALETTE["muted"], "size": 11}, gridcolor=PALETTE["line"], zerolinecolor=PALETTE["line"])
    fig.update_yaxes(automargin=True, tickfont={"color": PALETTE["muted"], "size": 11}, gridcolor=PALETTE["line"], zerolinecolor=PALETTE["line"])
    if height:
        fig.update_layout(height=height)
    return fig


def card_html(key: str) -> str:
    """一张知识卡片（展开后显示）。

    可选的 ``story`` 是剧情钩子——先给处境，再给定义；``scope`` 用来标明
    这个工具是否在本组合的可投范围内。把境外/银行间工具当成能买的东西，
    是这类内容最容易犯的错，所以这个徽章是必需的。
    """
    card = teaching.card(key)
    parts = [f'<h3>{esc(card["title"])}']
    scope = card.get("scope")
    if scope == "concept_only":
        parts.append('<span class="badge pending">仅作概念介绍</span>')
    elif scope == "portfolio":
        parts.append('<span class="badge on">场内工具</span>')
    parts.append("</h3>")
    body = "".join(parts)
    if card.get("story"):
        body += f'<p class="story">{esc(card["story"].replace("**", ""))}</p>'
    body += f'<div class="formula">{esc(card["formula"])}</div>'
    body += f'<p><strong>含义</strong> {esc(card["means"].replace("**", ""))}</p>'
    body += f'<p class="mislead"><strong>局限</strong> {esc(card["misleads"].replace("**", ""))}</p>'
    return f'<div class="card">{body}</div>'


def icon(path: str) -> str:
    return (
        '<svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        f'<path d="{path}"/></svg>'
    )


def metric_tile(label: str, value: str, card: str | None = None, note: str | None = None, warn: bool = False) -> str:
    """指标键盘里的一格：默认只有标签与数值，点开才看到公式与陷阱。

    没有关联知识卡片时渲染成普通 ``<div class="tile static">``——
    结构与有卡片的一致，样式因此不会丢（本项目踩过这个坑）。
    """
    mark = '<span class="hintmark"> ?</span>' if card else ""
    value_class = "val warn-val" if warn else "val"
    head = f'<span class="label">{esc(label)}{mark}</span><span class="{value_class}">{esc(value)}</span>'
    icons = {
        "annualized_return": "M3 17l6-6 4 4 8-10m-7 0h7v7",
        "volatility": "M2 12h5l3-9 4 18 3-9h5",
        "sharpe": "M4 20v-5m7 5V9m7 11V4",
        "max_drawdown": "M3 6l6 6 4-4 8 10m-7 0h7v-7",
    }
    if card in icons:
        head += icon(icons[card])
    if not card:
        return f'<div class="tile static">{head}</div>'
    body = card_html(card)
    if note:
        body += f'<p class="note">{esc(note)}</p>'
    return f'<details class="tile"><summary>{head}</summary><div class="body">{body}</div></details>'


def insight_html(insight: Mapping[str, Any], cards_lookup: Any = None) -> str:
    """一条洞察条：标题是结论，展开是知识与证据数字。"""
    level = str(insight.get("level", "info"))
    evidence = insight.get("evidence") or {}
    evidence_html = ""
    if evidence:
        rows = "".join(
            f"<tr><td>{esc(k)}</td><td>{esc(_format_evidence(v))}</td></tr>" for k, v in evidence.items()
        )
        evidence_html = f'<table><tbody>{rows}</tbody></table>'
    card_key = str(insight.get("card", ""))
    card_block = card_html(card_key) if card_key else ""
    return (
        f'<details class="insight {esc(level)}"><summary>{esc(insight.get("title", ""))}</summary>'
        f'<div class="body">{card_block}{evidence_html}</div></details>'
    )


def _format_evidence(value: Any) -> str:
    if isinstance(value, float):
        if abs(value) < 1.5 and value != 0:
            return f"{value:.4f}"
        return f"{value:,.2f}"
    return str(value)


def figure_div(fig: go.Figure, div_id: str, figs: dict[str, Any] | None = None) -> str:
    """渲染图表**容器**，并把图的 data/layout 收进 ``figs``（由调用方写出成独立的 .js）。

    为什么要拆出去
    --------------
    三档仪表盘内联在一页时，图表 JSON 占了页面体积的 85%（实测 920 KB 里 785 KB）。
    拆成独立文件后 HTML 变得可读可 diff、浏览器可并行下载并缓存，
    而 **双击离线打开依然可用**——这正是不能简单换成「JSON + fetch()」的原因：
    ``file://`` 下 fetch 会被 CORS 拦，``<script src>`` 不会。
    """
    if figs is not None:
        # 走 plotly 自己的序列化，避免 numpy 标量混进 json.dumps
        # 静态报告已有面板标题。空图保留缺数说明，避免绘制空坐标轴。
        if not fig.data:
            fig.update_layout(xaxis_visible=False, yaxis_visible=False, height=115)
            fig.add_annotation(text=fig.layout.title.text or "样本不足", showarrow=False,
                               x=0.5, y=0.5, xref="paper", yref="paper")
        fig.update_layout(title_text=None, margin_t=12)
        figs[div_id] = json.loads(plotly_io.to_json(fig))
    return f'<div id="{div_id}" style="width:100%"></div>'


def figure_id(prefix: str, figure: Any) -> str:
    """由**图表函数名**机械地推导容器 id，例如 ``figures.fig_nav`` → ``fig-nav``。

    为什么要机械推导而不是手写 id
    ----------------------------
    手写 id 会立刻带来一张需要人工维护的"id ↔ 图表函数"对照表
    （``fig-attrib`` 对应 ``fig_return_contribution``、``fig-expo`` 对应
    ``fig_exposure_heatmap``……）。这类对照表一定会腐烂，而且它是**静默**腐烂：
    新增图时忘了同步，页面照常渲染，只是"路线 A 与路线 C 是否覆盖同一批分析"
    这个不变量再也无法机械核对。
    """
    name = figure if isinstance(figure, str) else getattr(figure, "__name__", str(figure))
    # 只把**第一个**下划线换成连字符：fig_nav → fig-nav、fig_mc_fan → fig-mc_fan。
    # 全换会让 fig_return_contribution 变成 fig-return-contribution，可读性反而下降。
    head, _, tail = name.partition("_")
    return f"{prefix}{head}-{tail}" if tail else f"{prefix}{name}"


def figure_div_for(
    func: Any,
    result: Mapping[str, Any],
    prefix: str = "",
    figs: dict[str, Any] | None = None,
) -> str:
    """调用图表函数并渲染容器，容器 id 由函数名推导（见 :func:`figure_id`）。"""
    return figure_div(func(result), figure_id(prefix, func), figs)


def figure_data_js(figs: Mapping[str, Any]) -> str:
    """把一组图合并成一个可被 ``<script src>`` 装载的数据文件。"""
    payload = json.dumps(dict(figs), ensure_ascii=False, separators=(",", ":"))
    return (
        "window.__LAB_FIGS__ = Object.assign(window.__LAB_FIGS__ || {}, "
        + payload
        + ");\n"
    )


# 独立资源便于 JavaScript 工具检查；保留导出名供站点构建调用。
LAB_JS = files("etf_lab.reports").joinpath("assets/lab.js").read_text(encoding="utf-8")


def panel(title: str, body: str, *, span: int = 6, subtitle: str | None = None) -> str:
    """一个仪表盘面板。"""
    sub = f'<span class="sub">{esc(subtitle)}</span>' if subtitle else ""
    return (
        f'<section class="panel span-{span}"><header><h2>{esc(title)}</h2>{sub}</header>'
        f"<div>{body}</div></section>"
    )


def figure_html(fig: go.Figure, div_id: str) -> str:
    """（已弃用）内联整张图的 HTML。

    保留是为了兼容旧调用；新代码请用 :func:`figure_div`——把图表 JSON 拆成独立
    数据文件后，页面体积从 920 KB 降到几十 KB。
    """
    return fig.to_html(full_html=False, include_plotlyjs=False, div_id=div_id, config={"displaylogo": False, "responsive": True})
