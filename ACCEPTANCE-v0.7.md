# ETF Portfolio Lab · v0.4–v0.7 本地验收

2026-12-12 · 本地开发，未推送或发布。主报告沿用 2026-09-30 行情基线，保留 [v0.3 数值对照](ACCEPTANCE-v0.3.md)。以下快照用于验证计算与展示，不能据此进行实盘交易。

[工作台](docs/lab.html) · [桌面编辑](assets/v07/editor.png) · [移动端](assets/v07/phone.png) · [对比](assets/v07/compare.png) · [计时记录](assets/v07/measurements.json)

## 验收结论

本地 Python 308 项、Node.js 17 项全部通过。工作台核心资源按未压缩磁盘文件去重为 687,336 字节。已验证版本号、源码摘要、行情库摘要、依赖锁摘要、四组报告参数、离线资源和本地子路径。原库和既有报告参数与 14602df 一致。真实增量更新未通过全批数据质量检查，当前版本不可宣称行情已经更新。没有部署、发布或启用持续采集任务。

## v0.4 · 数据更新与核验

[ETF Tracker](https://github.com/Testiphi/etf-tracker) 本机 SQLite 只读接入。源表按运行日期保存。本次只有 2026-09-04 的 9 条基金及 6 条指数记录，14 条缺少同日同类对照，1 条相对差异超过 1%。未把采集日用作净值生效日。无账户、配置、来源记录或私人持仓写入 docs。前端独立显示公开 ETF 的区间、有效日、日期并集缺口和超过七天的提示。

以下命令从仓库根目录运行。第一条只读核验，第二条按需更新本地候选库并生成独立站点。可附加 `--watch-hours 24` 在当前进程持续运行，未安装开机任务或启用常驻服务。

```powershell
.venv\Scripts\python.exe -m etf_lab.refresh --tracker ..\etf_tracker\data\portfolio.db
.venv\Scripts\python.exe -m etf_lab.refresh --tracker ..\etf_tracker\data\portfolio.db --update --build
```

输出位于已忽略的 `data/monitor/`。status.json 为核验记录，market.duckdb 为更新副本，restatements.jsonl 记录通过的历史调整，site 为独立站。数据源使用原有 ETF 与指数接口。国债、汇率、新闻、穿透与期权快照自有日期，不由此命令刷新。候选库不会写回原库。测试覆盖 SQLite 不变、采集口径隔离、无效值、衔接失败、独立源缺报、警告与回滚。

### 本次真实增量运行

单只 510300 的短窗口实测获得 5 条数据且完成独立核验。整批更新被阻止。515180 在 2026-09-30 的前复权值从 1.417 修订为 1.356。重新读取该标的历史时，2020-03-31 的未复权收盘价在原库与腾讯均为 0.925，搜狐为 0.92，差异约 0.5435%，超过既有 0.1% 阈值。后续重试独立源校验仍未通过。没有用截断序列覆盖旧历史，没有获得新的可用整库快照。

修订处理只对发生冲突的 ETF 重新读取整段序列，要求原库全部日期的原始收盘价一致、重取行数覆盖副本、独立核验可用且新增日期全部通过核验。历史差异不清除，单次修复超过七只则停止。修复通过和拒绝路径均有隔离测试。失败详情记录在本地 failures.jsonl。定期运行仅在显式启动后生效。本次未启动后台任务，未改动 ETF Tracker 仓库。

## v0.5 · 新闻与持仓

[桌面截图](assets/v07/events-1440.png) · [手机截图](assets/v07/events-390.png)

默认沿用 [TrendRadar 历史样例](https://github.com/Testiphi/TrendRadar/blob/5f164d47a9ed2a98fed6eb304021441218305411/output/news/2025-12-26.db)。沿用 `build-site --news-db` 可替换单日日库。原始数据保留在本地，静态快照最多六条标题和来源。工作台用词典、否定词和主题向量完成中文标题分类与查询。没有部署嵌入模型、训练分类器或评测准确率。主题重叠可能误匹配，不构成个股事实核查。收益窗口以当前组合及所选基准的共同样本为限，缺少完整窗口时不计算。财联社、华尔街见闻原文通过链接查看。

## v0.6 · 穿透、跨境归因和冲击

[桌面截图](assets/v07/risk-1440.png) · [手机截图](assets/v07/risk-390.png)

- [天天基金示例](https://fund.eastmoney.com/510300.html) 同报告期股票前十，共 8 只境内权益 ETF 各十条记录。前十权重不放大。默认股债金组合仅约 11.25% 权重可被这些条目覆盖。快照披露日不能当作历史可知日，不输入优化器。
- [NASDAQ100](https://fred.stlouisfed.org/series/NASDAQ100) 对应 513100，[SP500](https://fred.stlouisfed.org/series/SP500) 对应 513500。使用 FRED 美元价格指数、库内 USDCNY 和 ETF 前复权价。保留聚合计算结果与输入摘要，不将 FRED 原始历史序列加入仓库。2025-09-15 至 2026-09-30 共 252 段日收益，两个回归 R² 分别约 0.328、0.332，低拟合度和较大残差限制了解读。未替换历史 RBSA。
- 压力测试使用当前目标比例，支持境内股票、债券价格、黄金、其他跨境、美股及汇率六项。验证同股合并、币种交叉项与滞后日历。压力结果不代表预测概率或亏损上限。

## v0.7 · 衍生品研究

[桌面截图](assets/v07/chain-1440.png) · [手机截图](assets/v07/chain-390.png)

[中金所 2026-09-30 日报 XML](http://www.cffex.com.cn/sj/hqsj/rtj/202609/30/index.xml) 的 IF 与 IO 记录，原文件 SHA-256 为 `c677c15f0db690733f7971dfdddb9420b47af75293ddf95b94da72d29259ce6a`。该次使用 HTTP 获取，摘要仅标识输入，未独立核验数字签名或另一个报价源。

同日沪深 300 收盘点位 4357.62。4 只 IF，6 个到期月、236 个 IO 合约，其中 26 个零成交。使用 2% 固定连续年利率、ACT/365 和看涨看跌平价隐含远期。228 个合约成功反解 IV，回代结算价最大绝对误差 4.06e-10 点以内。8 个无有效解，保持缺失。回代仅检验内部数值一致性。期限采用[合约规则](https://www.investor.org.cn/xxzx/tjzl/tjnrgmjytx/bk/kj/jyxl_3469/202302/P020230227570137377618.pdf)的第三个星期五估计，尚未逐期核验休市顺延。热力图按价内外程度和到期月展示，默认过滤零成交的曲面采样点，但估算远期使用近现货成对结算价。仅单日历史，并非 ETF 期权、连续展期、实时盘口或可执行报价。

## 数据更新与复测

```powershell
.venv\Scripts\python.exe -m etf_lab.etl.factors --download --date 2026-09-30
.venv\Scripts\python.exe -m etf_lab.etl.chain data\monitor\cffex2.xml --date 2026-09-30 --rate 0.02
.venv\Scripts\python.exe -m etf_lab.cli build-site
.venv\Scripts\python.exe -m pytest
node --test tests/*.cjs
uv run --no-project --with playwright python scripts/check_studio.py
```

重建当前站点只需已准备的行情库与仓库自带的研究快照。前两条命令仅用于更新候选研究数据，需另备同日 XML。实时网页会滚动变更，历史日期不可保证再次下载。先核对 `data/monitor/factors.json` 和 `chain.json` 的日期、覆盖和来源，再用审核过的文件替换 `src/etf_lab/reports/assets/` 中的同名文件并构建。公开再分发前需核对各源使用条款。

浏览器验收使用 Windows、i9-13900H、Chromium 158.0.8127.18、本地子路径和离线文件。320、375、390、768、1024、1366、1440 像素检查通过，包括查询、筛选、调权、压力参数、优化复制及 320 像素模拟触摸。未测试实体手机和非 Chromium 浏览器。默认优化 12 次点击至显示 P50/P95 为 103.43/136.70 ms。单组合与四组合各 50 次计算 P95 为 4.8/5.1 ms。突发编辑与拖动未观察到至少 50 ms 的主线程长任务，前后监听器均为 90。完整记录见上方计时文件。
