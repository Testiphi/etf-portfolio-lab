"""LaTeX sources shared by reports, NiceGUI and the standalone browser demo."""

from functools import cache
from html import escape
import json
from pathlib import Path

# Short name, notation guide and one or more independently typeset lines.
FORMULAS = {
    "annualized_return": (
        "年化收益",
        "V 为净值，d 为首尾相隔的自然日数。",
        r"R_{\rm ann}=\left(\frac{V_T}{V_0}\right)^{365.25/d}-1",
    ),
    "volatility": (
        "年化波动率",
        "r 为日简单收益，s 为样本标准差。",
        r"\sigma_{\rm ann}=\sqrt{252}\,s(r)",
        r"s(r)=\sqrt{\frac{\sum_{t=1}^n(r_t-\bar r)^2}{n-1}}",
    ),
    "sharpe": (
        "夏普比率",
        "年无风险利率先折为日利率，e 为日超额收益。",
        r"e_t=r_t-\big[(1+r_f)^{1/252}-1\big]",
        r"\mathrm{SR}=\sqrt{252}\,\frac{\bar e}{s(e)}",
    ),
    "sortino": (
        "索提诺比率",
        "分子用全部日超额收益的均值，分母仅计负超额日。",
        r"e_t=r_t-\big[(1+r_f)^{1/252}-1\big]",
        r"\mathrm{Sortino}=\frac{\sqrt{252}\,\bar e}{\sqrt{\operatorname{mean}_{e_t<0}(e_t^2)}}",
    ),
    "max_drawdown": (
        "最大回撤",
        "每个时点只与此前及当日的最高净值比较。",
        r"\mathrm{MDD}=\min_t\left(\frac{V_t}{\max_{u\le t}V_u}-1\right)",
    ),
    "calmar": (
        "卡玛比率",
        "用最大回撤的绝对值衡量下行风险。",
        r"\mathrm{Calmar}=\frac{R_{\rm ann}}{|\mathrm{MDD}|}",
    ),
    "var": (
        "风险价值",
        "95% 置信水平。先取左尾分位，再取负号报告损失。",
        r"\mathrm{VaR}_{\rm hist}=-Q_{0.05}(r)",
        r"\mathrm{VaR}_{\rm norm}=-\mu-\sigma\Phi^{-1}(0.05)",
    ),
    "cvar": (
        "条件风险价值",
        "历史法取分位点及以下样本。φ 为标准正态密度。",
        r"\mathrm{ES}_{\rm hist}=-\mathbb E[r\mid r\le Q_{0.05}(r)]",
        r"\mathrm{ES}_{\rm norm}=-\mu+\sigma\frac{\phi(\Phi^{-1}(0.05))}{0.05}",
    ),
    "xirr": (
        "资金加权年化",
        "CF 为带符号的现金流，d 为距首笔的天数。求使现值合计为零的年利率。",
        r"\sum_{i=0}^n\frac{\mathrm{CF}_i}{(1+r)^{d_i/365}}=0",
    ),
    "correlation": (
        "相关系数",
        "X、Y 为同一组交易日上的两列收益。",
        r"\rho_{XY}=\frac{\operatorname{Cov}(X,Y)}{\sigma_X\sigma_Y}",
    ),
    "diversification_ratio": (
        "分散化比率",
        "分子为资产波动率的加权平均，分母为组合波动率。",
        r"\mathrm{DR}=\frac{\sum_i w_i\sigma_i}{\sqrt{w^\top\Sigma w}}",
    ),
    "beta": (
        "单基准回归",
        "p 为组合，b 为基准，ε 为未解释的日收益。",
        r"r_{p,t}=\alpha+\beta r_{b,t}+\varepsilon_t",
    ),
    "tracking_error": (
        "跟踪误差",
        "对组合与基准的日收益差计算样本标准差。",
        r"\mathrm{TE}=\sqrt{252}\,s(r_p-r_b)",
    ),
    "adjustment": (
        "前复权价",
        "P 为原收盘价，A 为当日对应的累计复权因子。",
        r"P_t^{\rm adj}=P_t A_t",
    ),
    "tail_crossover": (
        "厚尾分位",
        "以自由度为 5 的单位方差 t 分布和标准正态 Z 为例。",
        r"X=\sqrt{3/5}\,t_5",
        r"Q_{0.05}(X)>Q_{0.05}(Z)",
        r"Q_{0.01}(X)<Q_{0.01}(Z)",
    ),
    "delta_gamma_replication": (
        "离散复制误差",
        "Δt 为调仓间隔，Γ 为 Gamma，σ 为年化波动率。成本按单边费率 c 和每次成交额累加。",
        r"\operatorname{Var}(E)\approx\frac12\sum_i\Gamma_i^2\sigma^4S_i^4(\Delta t)^2",
        r"\sigma_E\propto\sqrt{\Delta t},\quad C=c\sum_i S_i|\Delta q_i|",
    ),
    "monte_carlo": (
        "模拟路径",
        "第 j 条路径按抽取的日对数收益 ℓ 逐日复利。",
        r"V_T^{(j)}=V_0\exp\left(\sum_{t=1}^T\ell_t^{(j)}\right)",
    ),
    "hedging": (
        "对冲成本",
        "h 为对冲比率。以指数收益近似期货腿，再单列基差与展期影响。",
        r"r_h\approx r_p-h r_{\rm index}-c_{\rm basis}-c_{\rm roll}",
    ),
    "risk_contribution": (
        "成分 VaR",
        "Σ 为日收益协方差矩阵。忽略均值，各项合计为正态波动项。",
        r"C_i=\Phi^{-1}(0.95)\frac{w_i(\Sigma w)_i}{\sqrt{w^\top\Sigma w}}",
    ),
    "fx_exposure": (
        "跨境收益归因",
        "ℓ 为同窗对数收益。残差包含溢价、时差和跟踪偏差。",
        r"\ell_{\rm ETF}=\ell_{\rm index}+\ell_{\rm FX}+\varepsilon",
    ),
    "duration": (
        "久期",
        "D 为估计久期，收益率变动以小数计。",
        r"\frac{\Delta P}{P}\approx-D\,\Delta y",
    ),
    "premium_discount": (
        "折溢价率",
        "使用未复权收盘价和对应单位净值。",
        r"\pi_t=\frac{P_t^{\rm close}}{\mathrm{NAV}_t}-1",
    ),
    "arithmetic_vs_geometric": (
        "波动拖累",
        "d 为自然日数。最后一行只在小收益且年化尺度相近时近似成立。",
        r"R_a=252\,\bar r",
        r"R_g=(V_T/V_0)^{365.25/d}-1",
        r"R_a-R_g\approx\frac{\sigma_{\rm ann}^2}{2}",
    ),
    "leverage_unwind": (
        "维持担保比例",
        "简化模型中 A 表示担保总资产，L 表示总负债。",
        r"M=\frac{A}{L}",
    ),
    "liquidity_spiral": (
        "流动性螺旋",
        "方向示意。价格下跌引发被动卖出，进一步压低价格。",
        r"P\downarrow\ \Longrightarrow\ Q_{\rm sell}\uparrow\ \Longrightarrow\ P\downarrow",
    ),
    "implied_volatility": (
        "期权价值",
        "以认沽为例，K 为行权价，S 为标的价格，TV 为时间价值。",
        r"V_{\rm put}=\max(K-S,0)+\mathrm{TV}",
    ),
    "credit_spread_cds": (
        "信用利差",
        "比较相同期限的公司债和国债收益率。",
        r"s_T=y_{\rm corp}(T)-y_{\rm gov}(T)",
    ),
    "protection_cost": (
        "年化保护成本",
        "认沽权利金除以标的现价，再按期限 T（年）简单年化。",
        r"c_{\rm ann}=\frac{V_{\rm put}}{S_0 T}",
    ),
    "greeks": (
        "期权敏感性",
        "V 为期权价值，S 为标的价格，其余输入保持不变。",
        r"\Delta=\frac{\partial V}{\partial S},\qquad\Gamma=\frac{\partial^2 V}{\partial S^2}",
    ),
    "total": (
        "累计与超额收益",
        "p 与 b 使用共同起止日，超额按累计收益相减。",
        r"R=\frac{V_T}{V_0}-1",
        r"R_{\rm excess}=R_p-R_b",
    ),
    "shrink": (
        "协方差收缩",
        "α 越大，非对角元素越接近零。",
        r"\Sigma_\alpha=(1-\alpha)\Sigma+\alpha\operatorname{diag}(\Sigma)",
    ),
    "frontier": (
        "有效前沿",
        "μ 为算术年化收益向量。λ 取零得到最小方差组合。",
        r"\min_w\left(\tfrac12 w^\top\Sigma_\alpha w-\lambda\mu^\top w\right)",
    ),
    "tangency": (
        "最大夏普",
        "训练期以算术年化超额收益为分子，利率先折日再算术年化。",
        r"\max_w\frac{\mu^\top w-r_f^*}{\sqrt{w^\top\Sigma_\alpha w}}",
        r"r_f^*=252\big[(1+r_f)^{1/252}-1\big]",
    ),
    "parity": (
        "风险平价",
        "每个资产贡献相同的组合方差份额。",
        r"\frac{w_i(\Sigma_\alpha w)_i}{w^\top\Sigma_\alpha w}=\frac1n",
    ),
    "turnover": (
        "双边换手",
        "目标权重与调仓前漂移权重逐项相减，按绝对值合计。",
        r"\tau_t=\sum_i|w_{i,t}^{*}-w_{i,t}^{-}|",
    ),
    "basis": (
        "基差与隐含远期",
        "基差用期货收盘与现货收盘。每对同执行价的期权用结算价推算远期。",
        r"B=F_{\rm close}-S_{\rm close}",
        r"F_K=K+e^{rT}(C_K-P_K)",
        r"q=r-\frac{\ln(F/S)}{T}",
    ),
    "mc_goal": (
        "达标与收敛",
        "g 为年化目标，Y 为模拟年数，N 为独立路径数。",
        r"\hat p=\frac1N\sum_{j=1}^N\mathbf1\{V_T^{(j)}\ge V_0(1+g)^Y\}",
        r"\mathrm{SE}(\bar X)=\frac{s(X)}{\sqrt N}",
    ),
    "attribution": (
        "对数收益贡献",
        "按目标权重累加各资产的日对数收益。",
        r"A_i=\sum_t w_i\ln(1+r_{i,t})",
    ),
}

OUTPUT = Path(__file__).with_name("mathml.json")


@cache
def _compiled():
    return json.loads(OUTPUT.read_text(encoding="utf8"))


def block(key: str) -> str:
    """Only bundled expressions can supply markup. Never interpolate user data."""
    _, guide, *lines = FORMULAS[key]
    equations = "".join(
        f'<div class="equation">{_compiled()[tex]}</div>' for tex in lines
    )
    return f'<div class="formula" data-formula="{key}">{equations}<small>{escape(guide)}</small></div>'


def details(*keys: str) -> str:
    sections = "".join(
        f"<div><strong>{escape(FORMULAS[k][0])}</strong>{block(k)}</div>" for k in keys
    )
    return f'<details class="math-notes"><summary>查看公式</summary><div class="math-grid">{sections}</div></details>'


def studio(html: str) -> str:
    return (
        html.replace(
            "__METRICS__",
            details(
                "total",
                "annualized_return",
                "volatility",
                "sharpe",
                "max_drawdown",
                "correlation",
            ),
        )
        .replace(
            "__OPTIMIZATION__",
            details("shrink", "frontier", "tangency", "parity", "turnover"),
        )
        .replace("__BASIS__", details("basis", "greeks"))
        .replace("__FX__", details("fx_exposure"))
    )
