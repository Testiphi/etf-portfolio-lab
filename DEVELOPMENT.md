# 开发、数据与运行指南

[返回项目首页](README.md) · [RC3 验收](ACCEPTANCE-1.0.0rc3.md) · [RC2 验收](ACCEPTANCE-1.0.0rc2.md) · [RC1 验收](ACCEPTANCE-1.0.0rc1.md) · [数据与分发](DATA-RIGHTS.md)

## 多源研究

| 入口 | 数据与用途 |
|---|---|
| 行情质量 | 14 只 ETF 的首尾日期、有效日和缺口。私有 Tracker 数据仅在本地核验 |
| [持仓与新闻事件](assets/rc1/events-1440.png) | 27 条公告和 4 条历史热榜，筛选持仓、来源与完整事件窗口 |
| [持仓穿透与压力测试](assets/rc1/risk-1440.png) | 合并 8 只权益 ETF 披露的前十股票，修改资产冲击假设，查看当前目标权重下的贡献 |
| 美国指数与汇率归因 | 选择跨境或科技增强组合，查看 513100 / 513500 的固定窗口双因子回归和汇率分解 |
| [股指期货与期权链](assets/rc1/chain-1440.png) | 2026-12-11 中金所 IF 基差、IO 结算价、隐含波动率曲面和敏感性 |

工作台将不同来源的日期分开显示。调节回测日期只会改变组合回测和事件窗口，固定披露、因子和合约快照保留各自日期。[本地更新和数据来源](ACCEPTANCE-v0.9.md)

## 组合优化与样本外验证

打开 [工作台](docs/lab.html)，在指标下方选择「组合优化」，点击「运行优化」。研究使用编辑器中的全部 ETF，包括权重为零的候选。设置单项上下限或锁定指定仓位，比较最小方差、最大夏普和风险平价。若权重约束排除了等风险解，页面会说明原因。

- **首期训练**展示有效前沿、模型年化收益与风险贡献。「复制首期权重并对比」会新建组合，原组合保留。静态对比包含训练期。
- **样本外**使用后续交易日，默认每 63 个交易日用过去 252 个日收益重新估计，逐次扣除交易成本。展开调仓记录可核对每个窗口。研究参数保存在当前标签页会话中，不随组合分享。

[桌面研究截图](assets/rc1/research-1440.png) · [手机研究截图](assets/rc1/research-390.png) · [数值与回测核验](ACCEPTANCE-v0.3.md)

## 从一个问题开始

股票只占组合的一半，会贡献多少风险？打开「股债金」，先看目标权重，再到「风险归因」比较成分 VaR。切换组合时保留当前分区，注意各组样本起止日可能不同。

| 分区 | 可以查看 |
|---|---|
| 概览、风险归因 | 净值与回撤、目标配置、收益贡献、风险集中度和再平衡对比 |
| 定投表现 | 累计投入、期末市值、XIRR 和时间加权收益 |
| 敞口与利率 | RBSA 因子拟合、国债曲线和久期情景。美股因子覆盖有限 |
| 市场回顾 | 带出处的历史财经快照、事件区间内的组合与基准表现 |
| 情景实验 | 波动率、期权理论定价、动态复制与蒙特卡洛模拟 |
| 数据覆盖 | 样本缺口、模块状态和采集校验入口 |

**仅供研究与教学。** 优化结果依赖样本区间、收益假设和约束，不能作为买卖建议。IF 与 IO 页面展示历史日终快照。保护成本、Greeks 和对冲实验不能用于实盘报价或下单。历史结果不代表未来表现，不构成投资建议。

直接打开下载后的 `docs/index.html` 即可离线浏览。图表资源按组合加载，原文链接需要联网。本地分析无需登录，保存组合才需账号。账号数据保存在独立的 `data/users.duckdb` 中。当前登录功能缺少限流和口令找回，面向本地使用。

## 财经快照

工作台收录 18 条精选公告，并从[美联储货币政策 RSS](https://www.federalreserve.gov/feeds/press_monetary.xml)自动补充公告，按链接去重。默认热榜示例摘自 [Testiphi/TrendRadar 的 2025-12-26 日库](https://github.com/Testiphi/TrendRadar/blob/5f164d47a9ed2a98fed6eb304021441218305411/output/news/2025-12-26.db)，保留四条简写标题与原文链接。可选参数 `--news-db` 支持指定单个日库或包含多个日库的目录，需先按下方步骤准备依赖和行情库。

```powershell
.venv\Scripts\python.exe -m etf_lab.cli build-site --current --news-db ..\TrendRadar\output\news\2025-12-27.db
```

适配器按 [TrendRadar 的热榜表结构](https://github.com/sansan0/TrendRadar/blob/master/trendradar/storage/schema.sql) 只读查询。日期来自文件名，时刻为当日首次抓取时间，不代表文章发布时间。仅从财联社和华尔街见闻筛选财经关键词，按标题或链接去重。最多读取最近 31 个日库，每日最多选取 24 条，工作台保留最新 96 条，示例报告预览六条。无匹配时显示空状态。快照不进入估值、回测或因果分析，不代用户运行 TrendRadar 或发送邮件。

## 发布候选演示

运行 `python scripts/build_demo.py` 生成单文件和 ZIP。构建器只读取许可、版本、选定模板、样式和原生脚本。模拟路径使用固定随机种子 117，按周一至周五生成 1566 个点，含六个模拟资产和一个模拟基准。演示版使用独立浏览器存储键，不读取真实行情或研究版的已保存组合。ZIP 只含 index.html 和 LICENSE。

## 更新与复现

浏览器端使用仓库中的静态快照。维护数据需要本地价格基线，核验副本、运行缓存和账户库均不随仓库分发。操作前可查阅[验收和数据边界](ACCEPTANCE-v0.9.md)。

```powershell
# 本地批次。先核验行情，再补净值、利率、汇率、披露、研究与事件数据
.venv\Scripts\python.exe -m etf_lab.pipeline
# 从上次成功批次重建 docs，无需联网
.venv\Scripts\python.exe -m etf_lab.cli build-site --current
# 在提交前核对公开文件、摘要、数据日期及受跟踪路径
.venv\Scripts\python.exe scripts\release_check.py
```

可选参数 `--tracker` 指向 Tracker 的 SQLite 库，`--news-db` 指向 TrendRadar 日库或目录。前者只生成本地核对记录。要在前台循环更新可附加 `--watch-hours 24`。默认输出为独立批次，更新不会推送或触发部署。请保留最近一次成功批次及 `data/monitor/current.json`。

### 持续集成和浏览器回归

[verify.yml](.github/workflows/verify.yml) 在推送、拉取请求或手动触发时运行 Windows 测试与公开包检查，再在 Linux 上分别测试 Chromium、Firefox 和 WebKit。使用只读仓库权限，不依赖市场库和个人凭据。浏览器验收脚本可单独使用装有 Playwright 的 Python 环境运行。

```powershell
python -m playwright install chromium firefox webkit
python scripts/check_browsers.py all
```

[Chromium 手机宽度](assets/rc1/chromium-390.png) · [Firefox 手机宽度](assets/rc1/firefox-390.png) · [WebKit 手机宽度](assets/rc1/webkit-390.png)

## 运行方式

| 路线 | 形态 | 运行方式 | 适用场景 |
|---|---|---|---|
| **A** | 静态交互报告站 | Python 引擎离线算出结果 → 生成自包含 Plotly HTML → GitHub Pages | 离线查看或分享 |
| **B** | 浏览器内计算 | 原生 JS、Web Worker、Canvas | 在静态站自选权重并重算核心指标 |
| **C** | 实算应用 | NiceGUI 单进程 + 计算/界面分离 + 进程池 + DuckDB | 本地调参重算 |

[GitHub Pages](https://testiphi.github.io/etf-portfolio-lab/) 使用 main 分支的 docs 目录。在线站点可能落后于本地版本。

示例报告与 NiceGUI 共用 Python 核心。浏览器引擎按相同口径独立实现，通过 Node 逐点对照。自定义结果不包含示例深度分析。

---

## 快速开始

```powershell
# 1) Windows / Python 3.12：安装锁定的运行与开发依赖（含 NiceGUI 和 pytest）
uv venv .venv --python 3.12
uv pip install --python .venv\Scripts\python.exe --require-hashes -r requirements.lock `
  --index-url https://pypi.org/simple/
# 安装本项目及 etf-lab 入口；依赖已经由锁定文件安装，不重复解析。
uv pip install --python .venv\Scripts\python.exe --no-deps -e . `
  --index-url https://pypi.org/simple/

# 2) 数值与渲染测试，跨语言对照需要 Node.js（验收用 v24）
.venv\Scripts\python.exe -m pytest -q

# 3) 采集数据到本地 DuckDB（生成 data/lab.duckdb，已 gitignore）
#    腾讯接口有限流，脚本内置 1 秒/次全局限速，一次完整采集需要几分钟
.venv\Scripts\python.exe -m etf_lab.cli fetch --preset core
#    国债收益率曲线（无风险利率与久期的来源），中债主源 + 新浪兜底
.venv\Scripts\python.exe -m etf_lab.cli fetch --preset macro --start 2015-01-01

#    可选：建一个账号用于保存组合（不建也能用全部功能，仅本地实算应用保存组合时需要）
.venv\Scripts\python.exe -m etf_lab.cli user add 你的用户名

# 4) 具备完整基线后再生成全源候选。若只需浏览，可直接打开 docs/lab.html
.venv\Scripts\python.exe -m etf_lab.pipeline
.venv\Scripts\python.exe -m etf_lab.cli build-site --current

# 5) 启动实算应用（C 路线）→ http://127.0.0.1:8080
.venv\Scripts\python.exe -m etf_lab.cli app

# 数据源可用性探测 / 入库数据交叉校验
.venv\Scripts\python.exe -m etf_lab.cli probe
.venv\Scripts\python.exe scripts\verify_stored_data.py
```

`pyproject.toml` 是依赖声明的唯一入口；`requirements.lock` 是从它生成的 **Windows / Python 3.12** 运行与测试环境快照，包含固定版本与分发文件 SHA-256。锁定范围不包括 editable 安装时的构建工具。其他系统或 Python 版本可使用 `uv pip install -e ".[app,dev]"` 解析依赖，但不视作已验证的同一环境。

前端故障路径测试使用 Node.js 内置测试运行器，无需 npm 安装依赖：

```powershell
node --test tests/*.cjs
```

维护依赖声明后，在 Windows / Python 3.12 下重新生成锁定文件并运行测试。保留已有版本的命令如下；有意升级时移除 `--constraints requirements.lock`：

```powershell
uv pip compile pyproject.toml --extra app --extra dev --python-version 3.12 --python-platform windows `
  --constraints requirements.lock --generate-hashes --no-annotate --output-file requirements.lock
```

每次构建会生成 `docs/build-manifest.json`，记录源码摘要、行情库摘要、实际依赖版本、组合参数、无风险利率与模拟设置，并从口径页提供下载入口。完整复现仍需自行保留对应行情库快照；版本号或摘要不能代替原始数据。清单不包含账号库或本地文件路径。

静态站先在输出目录旁的临时目录生成，并检查页面 ID、页内导航、本地资源与组合图表文件。任一组合计算失败或资源缺失都会使构建失败，原站点不被替换；全部检查通过后才逐文件发布，并保留输出目录中的无关文件（如 `CNAME`）。普通写入错误会恢复已替换的文件；若恢复本身也失败，终端会报告保留下来的备份路径。该机制不保证断电或进程被强杀时的整目录原子切换。

图表加载失败或超时会在页面显示提示与“重试图表”按钮；成功加载的组合数据保留缓存，单张图绘制失败只重试尚未成功的图表。静态站仍支持双击离线打开。

---

## 架构约定

计算、数据访问和展示分层维护。

1. **`core/` 是纯函数区**：不读数据库、不写文件、不 import 任何 UI、随机过程必须显式传 `seed`。
   取数由 `data/repo.py` 完成后把 DataFrame 传进来。
2. **`app/` 不做计算**：只收集输入、展示输出。任何超过约 1 秒的计算走 `services/` 的进程池。
3. **缓存键 = `sha256(规范化JSON(模块+函数+参数+data_version+code_version))`**，浮点统一舍入到 `1e-10`。
4. **不静默填充**：缺失值保留 `NaN` 并显式报告，禁止 `ffill`/`fillna(0)` 隐藏数据问题。
5. **数值改动必须附对照测试**：见下方「数值验收标准」。
6. **复权口径全项目固定一种**，跨数据源拼接复权价必错。

```
src/etf_lab/
├── core/          # 纯计算（本仓库的价值核心，可独立测试）
│   ├── returns.py     # 复权收益、净值曲线、费率
│   ├── metrics.py     # 年化/波动/回撤/Sharpe/Sortino/Calmar/VaR/CVaR
│   ├── dca.py         # 定投与 XIRR
│   ├── correlation.py # 相关性、成分 VaR、加入新板块的边际影响
│   ├── exposure.py    # RBSA 收益法敞口（约束回归）
│   ├── simulate.py    # 蒙特卡洛（四模型 + 收敛诊断）
│   ├── derivatives.py # 期权定价、Greeks、隐含波动率反解
│   ├── rates.py       # 无风险利率、久期回归、利率冲击情景
│   ├── episodes.py    # 历史情节重放（区间统计与覆盖度）
│   ├── optimize.py    # 组合优化的独立数值参照
│   └── hedge.py       # Delta-Gamma 复制与再平衡频率（Boyle–Emanuel 标度律）
├── data/          # DuckDB 读写与 TrendRadar 日库只读适配
├── etl/           # 采集：tencent（主）/ sohu（校验）/ fund_nav / bond_yield / eastmoney（备用）
├── reports/       # A 路线：分析/渲染 static_site，文件构建 site_builder，复现清单 manifest，前端 assets/
├── app/           # C 路线：NiceGUI 界面
├── services/      # 缓存、进程池封装、可 pickle 的作业函数
├── content/       # 教学卡片文案（怎么算/说明什么/何时会误导）
├── tests/         # 数值对照测试（含采集解析与防呆）
└── cli.py         # 统一命令入口
```

---

## 数据来源与口径

| 数据 | 来源 | 口径说明 |
|---|---|---|
| ETF 行情 | 腾讯公开接口（主源） | **前复权**用于一切收益计算；同时保留未复权价与复权因子 |
| ETF 行情校验 | 搜狐公开接口（未复权） | 逐日交叉比对，中位差异为 0 |
| 指数行情 | 腾讯公开接口 | 指数不可直接交易，用于补 ETF 上市时间短的样本不足，以及作为 RBSA 因子。港股指数（恒生/恒生科技）可采；**美股指数这个接口没有日线** |
| 基金净值 | 天天基金（`f10/lsjz`）+ 新浪兜底 | 折溢价 $\pi_t=\frac{P_t^{\rm close}}{\mathrm{NAV}_t}-1$；QDII 净值有披露滞后 |
| 国债收益率曲线 | **中债官方（主源）** + 新浪（兜底） | 8 个期限。固定无风险利率取快照 1 年期，**页面显示所用值**；久期由收益对收益率变动的回归反推 |
| 汇率 | **新浪中行牌价（取央行中间价）** | USDCNY 历史序列。用中间价而非牌价：牌价含买卖价差，拿它算收益会把价差当成汇率波动。**美元现金也有它才能构造** |
| 现金与美元 | 合成资产（不来自采集） | 人民币现金按国债曲线短端逐日计息；美元现金 = 汇率变动 +（可选）利率假设，**默认不生息**（美债利率历史只有近 4 年，套用会高估早期年份） |
| 股指期货 | 中金所 IF 单日快照 | 同日收盘基差，未模拟连续展期 |
| 股指期权 | 中金所 IO 单日快照 | 结算价反解 IV，未接入盘中盘口 |
| ETF 期权 | 待接入 | 拿不到完整期权链时退化为「历史波动率下的理论定价 + Greeks 演示」 |

静态站的「数据质量快照」由本地数据库自动生成，显示各数据集的起止日期、行数和关键值缺失比例。
这里的缺失比例只统计已入库记录的空值与非有限值，不代表交易日完整率；来源列表示采集配置，不是逐条来源证明。
采集报告写入本地 `fetch_audit` 表；ETF 校验记录与当时库存价格指纹关联，页面区分未执行、失败、未完成、差异、重叠区间一致及库存变化后的过期状态。校验仅覆盖当次与搜狐重叠日期的未复权收盘价，不证明整段历史或复权收益已验证。旧库没有记录时保持未知，不补造历史结果；下一次正常采集会自动创建审计表。
各组合另有「样本覆盖」：按请求区间内标的观测日期并集，显示对齐后保留与排除的日期数及每只标的的缺失情况（包括上市前空缺）。
口径页同时列出本次生成各组合实际使用的无风险利率与来源，避免把默认假设写成实际参数。

数据源实测细节（谁可用、谁被限流、复权口径如何验证）见 [ARCHITECTURE.md](ARCHITECTURE.md) §2。

**示例报告的历史因子估计**使用 RBSA。工作台另有按期末披露的部分持仓穿透。免费源缺少可靠的历史时点成分名单，本项目改用
**收益法风格分析（RBSA，Sharpe 1992）**——用宽基与行业指数的收益做约束回归来估计敞口，
并如实标注这是近似。

因子集（7 个）里有两条是**实测补充**的，不是拍脑袋加的：

| 因子 | 为什么要加 | 实测效果 |
|---|---|---|
| 科创50 | 不加时，科创50 持仓的敞口被误记到创业板指头上 | 科创50ETF 的 R² 0.721 → **0.987**，β 从"创业板 0.62"变成"科创50 0.99" |
| 恒生指数 | 不加时两跨境持仓被拿 A 股因子解释 | 恒生ETF 的 R² 0.375 → **0.870**（恒生 β 0.76） |

**原 RBSA 仍缺美股因子**（腾讯接口无美股指数日线），所以标普500/纳指 ETF 的 R² 依旧很低
（0.14 / 0.19）。页面对低 R² 会明确警告——**不假装能解释**。

---

## 数值验收标准（CI 必须通过）

| 模块 | 门槛 |
|---|---|
| 期权定价 | BS 对齐标准算例；Greeks 与有限差分误差 < 1e-4；IV 反解残差 < 1e-6 |
| 蒙特卡洛 | 欧式看涨 MC 价格与 BS 闭式解一致；标准误按 $1/\sqrt N$ 收敛 |
| 回测引擎 | 已知构造序列（恒定收益、单次分红）偏差为 0 |
| 定投 | XIRR 用已知现金流算例校验 |
| 优化 | 权重和为 1、约束生效、极端输入（单资产/全相关/缺失）不崩 |

---

## 路线图

- [x] M0-1 仓库骨架、契约冻结、`core/` 最小集（收益/指标/定投/相关性）
- [x] M0-2 多源采集 → DuckDB：**14 只 ETF**（宽基含沪深300/中证500/中证1000/创业板/红利/科创50，
      债券含短久期与十年期，跨境含恒生/纳指/**标普500**，另有黄金与两只**指数增强ETF**）
      + 指数（含恒生指数）+ 基金净值 + 国债收益率 + 汇率
- [x] A-1 静态站生成器 + **四个示例组合** + 概念页 + 口径页（`docs/`），已上线 GitHub Pages
      （四组各对应一个教学问题：股债金三分法、宽基+行业卫星、加入跨境、
      **科技、增强与全球化**——最后一组用来回答「指数增强ETF 的超额是真 alpha 还是额外风险」）
- [x] C-1 NiceGUI 应用 + 进程池 + 缓存骨架（实测 `cpu_bound` 生效）
- [x] B-1 浏览器组合编辑、共同区间回测与分享（见 [架构 §5](ARCHITECTURE.md)）
- [x] M3 蒙特卡洛：四个模型并排 + 收敛诊断 + 1% 分位
- [x] M4 期权 Greeks + 保护成本 + 历史波动率期限结构
- [x] M5 RBSA 敞口矩阵 + 加入板块的边际影响
- [x] M6 登录保存组合（**匿名可用全部功能，登录只用于保存**；账号与组合存在独立的
      `data/users.duckdb`，与只读的行情库分开——原因见 ARCHITECTURE §10）
- [x] 市场回顾，支持 TrendRadar 财经日库快照与历史事件区间对比
- [x] 只读对接 [etf-tracker](https://github.com/Testiphi/etf-tracker)，记录来源与采集日匹配状态，独立更新行情副本
- [x] 美股指数双因子、汇率归因、IF 与 IO 日报快照
- [ ] 连续到期日历、盘中期权报价、全量时点持仓和跨市场历史因子
- [x] 自定义资产价格与汇率冲击
- [x] M7 组合优化、有效前沿、等风险贡献和滚动样本外评估
- [x] M8 Delta-Gamma 复制与再平衡频率（`core/hedge.py`）：误差 $\sigma_E\propto\sqrt{\Delta t}$，成本 $C=c\sum_i S_i\lvert\Delta q_i\rvert$，
      模拟与 Boyle–Emanuel 解析预期的比值 1.06~1.15，最优频率随成本水平移动
- [x] M9 现金与外币现金：人民币现金（按曲线计息）、美元现金（汇率 + 可选利率假设），
      以及可配置的**再平衡规则**（日/月/季/年/买入持有/偏离阈值）与完整定投选项
- [x] M10 评估并纳入科创50、标普500 与指数增强ETF（量化）；RBSA 补入科创50 与恒生指数因子
- [x] 数据补全：国债收益率曲线（无风险利率不再靠假设）

**决策依据、数据源实测结论与已修复缺陷的留档见 [ARCHITECTURE.md](ARCHITECTURE.md)。**

---

## 许可证

自有代码采用 [MIT](LICENSE)。完整行情库不随仓库分发，静态站与安装包包含第三方数据或衍生结果。公开范围见 [数据与分发](DATA-RIGHTS.md)。

## 离线公式排版

修改 `src/etf_lab/content/formulas.py` 中的 LaTeX 原文与符号说明后，在仓库根目录重新生成 `mathml.json`。只有修改公式时需要 Node 和 KaTeX，静态站、NiceGUI 和模拟包均直接使用预编译结果。以下为 PowerShell 示例。

```powershell
npm.cmd install --prefix .cache/math --no-audit --no-fund --ignore-scripts katex@0.16.22
$env:NODE_PATH = "$PWD/.cache/math/node_modules"
python scripts/build_math.py
python scripts/build_math.py --check
python -m pytest tests/test_math.py
python scripts/build_demo.py
```

发布前按数据批次流程重建完整站点。公式仅接受仓库中的表达式，编译时关闭信任模式并拒绝语法错误。静态页面中每条 MathML 的 `annotation` 保留 LaTeX 源码，NiceGUI 默认清洗 HTML 后显示数学结构。使用支持 MathML 的现代浏览器。
