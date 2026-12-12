"""图表构建：每个函数接收 ``compute_preset`` 的结果字典，返回 Plotly 图。

与 ``theme.dark`` 配合统一深色样式。这里只做**排布**，不做计算——
所有数字都来自结果字典，因此同样的图在静态站与 NiceGUI 里完全一致。
"""

from __future__ import annotations

import numpy as np
import plotly.graph_objects as go

from etf_lab.core import dca
from etf_lab.reports import theme

P = theme.PALETTE


def _xy(pairs: list[list]) -> tuple[list, list]:
    return [row[0] for row in pairs], [row[1] for row in pairs]


def fig_nav(result: dict) -> go.Figure:
    dates, values = _xy(result["nav"])
    dd_dates, dd_values = _xy(result["drawdown"])
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=dates, y=values, name="组合净值", mode="lines",
        line={"color": P["accent"], "width": 2},
        fill="tozeroy", fillcolor="rgba(83,222,191,.12)",
        hovertemplate="%{y:.3f}<extra>组合净值</extra>",
    ))
    fig.add_trace(go.Scatter(
        x=dd_dates, y=dd_values, name="回撤", mode="lines", yaxis="y2",
        fill="tozeroy", fillcolor="rgba(255,136,126,.23)",
        line={"color": P["warn"], "width": 1.2},
        hovertemplate="%{y:.2%}<extra>回撤</extra>",
    ))
    theme.dark(fig, height=312)
    fig.update_layout(
        hovermode="x unified",
        xaxis={"anchor": "y2", "nticks": 6, "showgrid": False, "hoverformat": "%Y-%m-%d"},
        yaxis={"domain": [0.34, 1], "nticks": 5, "tickformat": ".1f"},
        yaxis2={"domain": [0, 0.25], "nticks": 3, "tickformat": ".0%",
                "gridcolor": P["line"], "tickfont": {"color": P["muted"], "size": 11},
                "zerolinecolor": P["line"], "automargin": True},
        legend={"font": {"size": 12}},
    )
    return fig


def _chart_labels(result: dict) -> dict:
    """图表用的短名称（不带代码与板块）——长标签会把坐标轴与图例挤爆。"""
    labels = result.get("names") or {}
    return {symbol: str(name) for symbol, name in labels.items()}


def fig_return_contribution(result: dict) -> go.Figure:
    """收益归因：各标的的**对数贡献**（纵条，单位 %）。

    用纵条而不是横条，是因为横条在窄面板里配合长标的代码会把文字拱出画布；
    用对数贡献而不是算术贡献，是因为后者会被各标的自身的波动拖累主导
    （长周期里单一标的能到 +8000bp，而组合实际累计只有 +21%），量级无法解读。
    """
    risk = result.get("risk_contribution") or {}
    contrib = risk.get("log_contribution") or {}
    labels = _chart_labels(result)
    symbols = list(contrib)
    values = [float(contrib[s]) * 100 for s in symbols]
    colors = [P["ok"] if v >= 0 else P["warn"] for v in values]
    fig = go.Figure(
        go.Bar(
            x=[labels.get(s, s) for s in symbols],
            y=values,
            marker_color=colors,
            text=[f"{v:+.1f}%" for v in values],
            textposition="auto",
        )
    )
    note = ""
    if risk.get("log_total_return") is not None:
        note = f"（合计 {theme.pct(risk.get('log_contribution_sum'))}，组合实际对数收益 {theme.pct(risk.get('log_total_return'))}）"
    fig.update_layout(
        title=f"收益归因：对数贡献{note}",
        yaxis={"title": "对数贡献（%）", "ticksuffix": "%"},
    )
    return theme.dark(fig, height=280)


def fig_risk_vs_weight(result: dict) -> go.Figure:
    """权重 vs 风险贡献：两条横条并排，失衡一眼可见。"""
    shares = result.get("risk_contribution", {}).get("component_var_share", {}) or {}
    weights = result.get("weights", {}) or {}
    labels = _chart_labels(result)
    symbols = list(weights)
    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=[float(weights.get(s, 0)) for s in symbols],
            y=[labels.get(s, s) for s in symbols],
            orientation="h",
            name="权重",
            marker_color=P["accent"],
        )
    )
    fig.add_trace(
        go.Bar(
            x=[float(shares.get(s, 0) or 0) for s in symbols],
            y=[labels.get(s, s) for s in symbols],
            orientation="h",
            name="风险贡献",
            marker_color=P["warn"],
        )
    )
    fig.update_layout(
        title="权重 vs 风险贡献（成分 VaR）",
        barmode="group",
        xaxis={"title": "占比", "tickformat": ".0%"},
    )
    return theme.dark(fig, height=260)


def fig_dca(result: dict) -> go.Figure:
    fig = go.Figure()
    labels = {mode: f"{label}定投：市值" for mode, label in dca.MODE_LABELS.items()}
    for index, (mode, payload) in enumerate(result["dca"].items()):
        if "error" in payload:
            continue
        dates, values = _xy(payload["value"])
        fig.add_trace(
            go.Scatter(x=dates, y=values, name=labels.get(mode, mode), line={"color": theme.SERIES_COLORS[index % len(theme.SERIES_COLORS)], "width": 2})
        )
    first = next((p for p in result["dca"].values() if "error" not in p), None)
    if first is not None:
        dates, values = _xy(first["invested"])
        fig.add_trace(go.Scatter(x=dates, y=values, name="累计投入本金", line={"color": P["muted"], "width": 2, "dash": "dash"}))
    fig.update_layout(title="定投：市值 vs 累计投入", yaxis={"title": "金额（元）"})
    return theme.dark(fig, height=280)


def fig_exposure_heatmap(result: dict) -> go.Figure:
    """因子敞口矩阵：行是各标的与组合，列是因子，格子里是受约束回归的 β。"""
    block = result.get("exposure") or {}
    rows = [r for r in (block.get("rows") or []) if r.get("betas")]
    factors = list(block.get("factors") or [])
    if not rows or not factors:
        fig = go.Figure()
        fig.update_layout(title="因子敞口矩阵（数据不足）")
        return theme.dark(fig, height=220)

    z = [[float(r["betas"].get(f, 0.0)) for f in factors] for r in rows]
    labels = [[f"{v:.2f}" for v in row] for row in z]
    # 把 R² 写进行标签：R² 很低时 β 本身没有意义，让不可靠一眼可见（表格里也有同样信息）
    row_labels = [f'{r["name"]} · R²{r["r_squared"]:.2f}' for r in rows]
    fig = go.Figure(
        go.Heatmap(
            z=z,
            x=factors,
            y=row_labels,
            colorscale="Blues",
            text=labels,
            texttemplate="%{text}",
            colorbar={"title": "β", "thickness": 12, "outlinewidth": 0},
        )
    )
    fig.update_layout(title="因子敞口矩阵（β，受约束回归）")
    return theme.dark(fig, height=max(220, 70 + 26 * len(rows)))


def fig_episodes(result: dict) -> go.Figure:
    """把几个历史情节里的组合收益与市场收益并排放，落差一眼可见。"""
    items = [e for e in (result.get("episodes") or []) if e.get("portfolio") or e.get("market")]
    if not items:
        fig = go.Figure()
        fig.update_layout(title="历史情节（数据不足）")
        return theme.dark(fig, height=200)
    titles = [e["title"] for e in items]
    portfolio = [float(e["portfolio"]["total_return"]) if e.get("portfolio") else None for e in items]
    market = [float(e["market"]["total_return"]) if e.get("market") else None for e in items]
    fig = go.Figure()
    fig.add_trace(go.Bar(x=titles, y=portfolio, name="组合", marker_color=P["accent"]))
    fig.add_trace(go.Bar(x=titles, y=market, name="沪深300", marker_color=P["muted"]))
    fig.update_layout(title="历史情节重放：组合 vs 市场", barmode="group", yaxis={"tickformat": ".0%"})
    return theme.dark(fig, height=300)


def fig_vol_term_structure(result: dict) -> go.Figure:
    """历史波动率的"期限结构"：各标的在不同回看窗口下的年化波动率。"""
    block = result.get("derivatives") or {}
    per_asset = block.get("per_asset") or {}
    labels = _chart_labels(result)
    fig = go.Figure()
    for index, (symbol, term) in enumerate(per_asset.items()):
        windows = sorted(int(k) for k in term)
        fig.add_trace(
            go.Scatter(
                x=windows,
                y=[term[str(w)] for w in windows],
                name=labels.get(symbol, symbol),
                mode="lines+markers",
                line={"color": theme.SERIES_COLORS[index % len(theme.SERIES_COLORS)]},
            )
        )
    overall = block.get("term_structure") or {}
    if overall:
        windows = sorted(int(k) for k in overall)
        fig.add_trace(
            go.Scatter(
                x=windows,
                y=[overall[str(w)] for w in windows],
                name="组合",
                mode="lines+markers",
                line={"color": P["fg"], "width": 3, "dash": "dot"},
            )
        )
    fig.update_layout(
        title="历史波动率期限结构",
        xaxis={"title": "回看交易日"},
        yaxis={"title": "年化波动率", "tickformat": ".0%"},
    )
    return theme.dark(fig, height=300)


def fig_protection_curve(result: dict) -> go.Figure:
    """保护成本曲线：买入认沽期权的权利金占标的价值的比例。"""
    rows = (result.get("derivatives") or {}).get("protection") or []
    fig = go.Figure()
    for index, tenor in enumerate(sorted({row["tenor_years"] for row in rows})):
        subset = sorted([row for row in rows if row["tenor_years"] == tenor], key=lambda row: row["moneyness"])
        fig.add_trace(
            go.Scatter(
                x=[row["moneyness"] for row in subset],
                y=[row["cost_pct"] for row in subset],
                name=f"{tenor * 12:.0f} 个月",
                mode="lines+markers",
                line={"color": theme.SERIES_COLORS[index % len(theme.SERIES_COLORS)]},
            )
        )
    fig.update_layout(
        title="保护成本：买入认沽期权要花多少",
        xaxis={"title": "行权价 / 现价", "tickformat": ".0%"},
        yaxis={"title": "成本（占标的价值）", "tickformat": ".1%"},
    )
    return theme.dark(fig, height=300)


def _mc_default(result: dict) -> dict:
    block = result.get("monte_carlo") or {}
    models = block.get("models") or {}
    return models.get(str(block.get("default_model", "bootstrap"))) or {}


def fig_mc_fan(result: dict) -> go.Figure:
    """扇形图：分位带随时间展开，把"一个点估计"变成"一个分布"。"""
    model = _mc_default(result)
    percentiles = model.get("percentiles") or {}
    horizon = int((model or {}).get("horizon_days", 0) or 0)
    if not percentiles or horizon <= 0:
        fig = go.Figure()
        fig.update_layout(title="蒙特卡洛（数据不足）")
        return theme.dark(fig, height=300)

    steps = list(range(model.get("record_every", 21), horizon + 1, model.get("record_every", 21)))
    if not steps or steps[-1] != horizon:
        steps.append(horizon)
    years = [step / 252 for step in steps]

    def series(key: str) -> list[float]:
        values = percentiles.get(key) or []
        return values[: len(years)]

    fig = go.Figure()
    # 5%~95% 带
    fig.add_trace(go.Scatter(x=years, y=series("p95"), name="95% 分位", line={"color": P["accent"], "width": 1, "dash": "dot"}))
    fig.add_trace(
        go.Scatter(
            x=years,
            y=series("p5"),
            name="5% 分位",
            line={"color": P["accent"], "width": 1, "dash": "dot"},
            fill="tonexty",
            fillcolor="rgba(77,163,255,0.15)",
        )
    )
    fig.add_trace(go.Scatter(x=years, y=series("p50"), name="中位路径", line={"color": P["fg"], "width": 2.5}))
    fig.add_trace(go.Scatter(x=years, y=series("p25"), name="25% 分位", line={"color": P["ok"], "width": 1}))
    fig.add_trace(go.Scatter(x=years, y=series("p75"), name="75% 分位", line={"color": P["ok"], "width": 1}))
    fig.update_layout(
        title=f"净值分位带（{model.get('label') or ''}）",
        xaxis={"title": "年"},
        yaxis={"title": "净值倍数（起点 1.0）"},
    )
    return theme.dark(fig, height=320)


def fig_mc_histogram(result: dict) -> go.Figure:
    """终值分布直方图：只看分位会丢掉"分布长什么样"。"""
    model = _mc_default(result)
    histogram = model.get("histogram") or {}
    counts, edges = histogram.get("counts"), histogram.get("edges")
    if not counts or not edges:
        fig = go.Figure()
        fig.update_layout(title="终值分布（数据不足）")
        return theme.dark(fig, height=280)
    centers = [(edges[i] + edges[i + 1]) / 2 for i in range(len(counts))]
    fig = go.Figure(go.Bar(x=centers, y=counts, marker_color=P["accent"], name="路径数"))
    fig.update_layout(
        title="终值分布",
        xaxis={"title": "终值（净值倍数）"},
        yaxis={"title": "路径数"},
        bargap=0.02,
    )
    return theme.dark(fig, height=280)


def fig_mc_convergence(result: dict) -> go.Figure:
    """收敛诊断：标准误随路径数的下降，双对数图上应接近斜率 −0.5。"""
    model = _mc_default(result)
    convergence = model.get("convergence") or []
    fig = go.Figure()
    if convergence:
        xs = [row["n_paths"] for row in convergence]
        ys = [row["standard_error"] for row in convergence]
        fig.add_trace(go.Scatter(x=xs, y=ys, name="实际标准误", mode="lines+markers", line={"color": P["gold"], "width": 2}))
        if xs and ys and ys[0] > 0:
            ideal = [ys[0] * np.sqrt(xs[0] / x) for x in xs]
            fig.add_trace(
                go.Scatter(x=xs, y=ideal, name="理想 1/√N", mode="lines", line={"color": P["muted"], "dash": "dash", "width": 1})
            )
    fig.update_layout(
        title="收敛诊断：标准误 vs 路径数",
        xaxis={"title": "路径数", "type": "log"},
        yaxis={"title": "标准误", "type": "log"},
    )
    return theme.dark(fig, height=280)


TENOR_YEARS: dict[str, float] = {
    "CN3M": 0.25,
    "CN6M": 0.5,
    "CN1Y": 1.0,
    "CN2Y": 2.0,
    "CN3Y": 3.0,
    "CN5Y": 5.0,
    "CN7Y": 7.0,
    "CN10Y": 10.0,
    "CN30Y": 30.0,
}


def fig_yield_curve(result: dict) -> go.Figure:
    """当前国债收益率曲线 vs 一年前——期限结构一眼可见。"""
    env = (result.get("rates") or {}).get("environment") or {}
    curve = env.get("curve") or {}
    last_year = env.get("curve_last_year") or {}
    codes = sorted([c for c in curve if c in TENOR_YEARS], key=lambda c: TENOR_YEARS[c])
    fig = go.Figure()
    if codes:
        fig.add_trace(
            go.Scatter(
                x=[TENOR_YEARS[c] for c in codes],
                y=[curve[c] for c in codes],
                mode="lines+markers",
                name=f"当前（{env.get('as_of')}）",
                line={"color": P["accent"], "width": 2.5},
            )
        )
    previous = [c for c in codes if c in last_year]
    if previous:
        fig.add_trace(
            go.Scatter(
                x=[TENOR_YEARS[c] for c in previous],
                y=[last_year[c] for c in previous],
                mode="lines+markers",
                name="一年前",
                line={"color": P["muted"], "dash": "dash"},
            )
        )
    fig.update_layout(
        title="国债收益率曲线",
        xaxis={"title": "期限（年）", "type": "log"},
        yaxis={"title": "收益率", "ticksuffix": "%"},
    )
    return theme.dark(fig, height=300)


def fig_yield_history(result: dict) -> go.Figure:
    """1 年与 10 年期收益率的历史（月度抽样）。"""
    history = (result.get("rates") or {}).get("history") or {}
    fig = go.Figure()
    for index, (code, pairs) in enumerate(history.items()):
        if not pairs:
            continue
        fig.add_trace(
            go.Scatter(
                x=[row[0] for row in pairs],
                y=[row[1] for row in pairs],
                name=code,
                line={"color": theme.SERIES_COLORS[index % len(theme.SERIES_COLORS)], "width": 2},
            )
        )
    fig.update_layout(title="国债收益率历史", yaxis={"title": "收益率", "ticksuffix": "%"})
    return theme.dark(fig, height=300)


def fig_rate_scenarios(result: dict) -> go.Figure:
    """利率冲击情景：收益率平行移动时组合受多大影响。"""
    scenarios = (result.get("rates") or {}).get("scenarios") or []
    fig = go.Figure()
    if scenarios:
        ordered = sorted(scenarios, key=lambda row: row["shock_bp"])
        fig.add_trace(
            go.Bar(
                x=[f"{row['shock_bp']:+.0f}bp" for row in ordered],
                y=[row["portfolio_impact"] for row in ordered],
                marker_color=[P["warn"] if row["portfolio_impact"] < 0 else P["ok"] for row in ordered],
                text=[f"{row['portfolio_impact']:.2%}" for row in ordered],
                textposition="auto",
            )
        )
    fig.update_layout(title="利率冲击：组合影响", yaxis={"title": "组合净值影响", "tickformat": ".1%"})
    return theme.dark(fig, height=260)


def fig_hedge_tradeoff(result: dict) -> go.Figure:
    """频率权衡：双对数图上误差 ∝ √Δt、成本 ∝ 1/Δt，交点就是最优频率。

    这张图是整个复制实验的核心——两条方向相反的幂律线，把"多久调一次仓"
    从经验问题变成可计算的交叉点。
    """
    runs = (result.get("hedge") or {}).get("runs") or []
    fig = go.Figure()
    if runs:
        xs = [row["rebalance_days"] for row in runs]
        fig.add_trace(
            go.Scatter(
                x=xs,
                y=[row["error_std"] for row in runs],
                name="复制误差标准差（∝ √Δt）",
                mode="lines+markers",
                line={"color": P["accent"], "width": 2},
            )
        )
        fig.add_trace(
            go.Scatter(
                x=xs,
                y=[row["mean_cost"] for row in runs],
                name="累计交易成本（∝ 1/Δt）",
                mode="lines+markers",
                line={"color": P["warn"], "width": 2},
            )
        )
        fig.add_trace(
            go.Scatter(
                x=xs,
                y=[row["total_burden"] for row in runs],
                name="总负担（两者之和）",
                mode="lines+markers",
                line={"color": P["ok"], "width": 2, "dash": "dot"},
            )
        )
        best = (result.get("hedge") or {}).get("best") or {}
        if best:
            fig.add_vline(
                x=best.get("rebalance_days"),
                line={"color": P["gold"], "dash": "dash", "width": 1},
                annotation_text=f"最优 {best.get('rebalance_days')} 日",
                annotation_position="top",
            )
    fig.update_layout(
        title="再平衡频率权衡（双对数）",
        xaxis={"title": "再平衡间隔（交易日）", "type": "log"},
        yaxis={"title": "占组合比例", "type": "log", "tickformat": ".1%"},
    )
    return theme.dark(fig, height=340)


def fig_per_asset(result: dict) -> go.Figure:
    labels = _chart_labels(result)
    symbols = list(result["per_asset"])
    titles = [labels.get(s, s) for s in symbols]
    fig = go.Figure()
    fig.add_trace(go.Bar(x=titles, y=[result["per_asset"][s]["annualized_return"] for s in symbols], name="年化收益", marker_color=P["accent"]))
    fig.add_trace(go.Bar(x=titles, y=[result["per_asset"][s]["max_drawdown"] for s in symbols], name="最大回撤", marker_color=P["warn"]))
    fig.update_layout(title="各标的单独持有：年化收益 vs 最大回撤", barmode="group", yaxis={"tickformat": ".0%"})
    return theme.dark(fig, height=260)


def fig_rolling_sharpe(result: dict) -> go.Figure:
    """滚动 1 年夏普：让"指标本身在飘"这件事可见。"""
    series = result.get("rolling_sharpe") or []
    fig = go.Figure()
    if series:
        dates, values = _xy(series)
        fig.add_trace(go.Scatter(x=dates, y=values, name="滚动 252 日夏普", line={"color": P["gold"], "width": 1.6}))
    fig.update_layout(title="滚动一年夏普（无风险利率见口径页）", yaxis={"title": "夏普"})
    return theme.dark(fig, height=260)
