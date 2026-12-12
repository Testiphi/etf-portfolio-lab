# 数据来源与分发审查 · 1.0.0rc3

审查日期 2026-12-12。本文件记录查到的公开声明和项目处理决定。未取得的许可不按已授权处理，公开声明也不能替代具体的数据合同审查。

## 产物范围

| 对象 | 当前结论 |
|---|---|
| 自有代码 | 见 [MIT](LICENSE)。第三方软件遵循各自许可 |
| 独立模拟 ZIP | 仅含程序生成的模拟路径、选定自有代码及 LICENSE。未夹带研究快照、账户、第三方图表库或外部链接 |
| GitHub Pages 与 docs | 包含日线序列、指数点位、期权链、持仓、事件与衍生统计。已随仓库公开，第三方再分发许可待核实。RC3 沿用 RC2 数据，不新增行情文件 |
| Python wheel | 虽无 DuckDB 及日志，仍内含研究 JSON，待核权 |
| 仓库与历史提交 | 包含静态站、历史图表、旧快照和真实行情截图，不能按纯代码包处理。已有线上版本也应纳入复核 |
| 原始库、账户、Tracker、临时缓存 | 留在本地，不随演示包提供 |

## 审查记录

- **沪深行情与指数**　[上交所交易规则第 5 章](https://www.sse.com.cn/lawandrules/sselawsrules2025/stocks/exchange/c/c_20260424_10816482.shtml)、[上交所法律声明](https://www.sse.com.cn/home/legal/)与[深交所法律声明](https://www.szse.cn/application/laws/)均涉及信息使用或知识产权。需核实历史价格、指数、衍生指标、拖动重算和可下载序列各自的覆盖范围。
- **行情与披露提供方**　[东方财富法律声明](https://about.eastmoney.com/home/disclaimer)对内容复制和传播有书面许可要求。还需逐项核对天天基金、腾讯、[新浪](https://finance.sina.com.cn/roll/2021-05-12/doc-ikmxzfmm2033220.shtml)、搜狐及其上游提供方。多个价格源互相验证只说明数值关系。
- **利率与衍生品**　[中债曲线](https://yield.chinabond.com.cn/cbweb-czb-web/czb/moreInfo?locale=cn_ZH&nameType=1)与[中金所日报](http://www.cffex.com.cn/sj/hqsj/rtj/202612/11/index.xml)可供溯源。本次未确认对外批量提供数据、结算价与重算曲面的授权。
- **美国指数**　[FRED 使用条款](https://fred.stlouisfed.org/legal/)要求逐序列核对权利人。[SP500](https://fred.stlouisfed.org/series/SP500) 与 [NASDAQ100](https://fred.stlouisfed.org/series/NASDAQ100) 原始 CSV 不随仓库分发。回归与归因输出仍需核对衍生使用和署名要求。
- **市场事件**　[美联储声明](https://www.federalreserve.gov/disclaimer.htm)区分自有和第三方材料。工作台保留简写标题及链接。其他公告与热榜按各发布方条款审查，TrendRadar 的软件许可不代表各媒体内容的许可。
- **Plotly.js**　研究站使用 4.1.1，保留发行文件头，在页脚提供[对应版本许可证](docs/assets/plotly.LICENSE.txt)。[上游许可](https://github.com/plotly/plotly.js/blob/v4.1.1/LICENSE)可供对照。模拟包不使用此库。

## 正式发行前

1. 对照拟发布的具体文件，记录权利人、合同或书面授权、允许的展示和下载方式、期限及署名。未覆盖部分移除或替换。
2. 若仅展示模拟版，使用构建出的独立 ZIP 解压内容和独立部署目录。现有 main 和历史提交均包含真实研究数据。
3. 复核既有线上内容、仓库历史和截图。技术检查仅能检查现有文件清单，不能确认历史数据许可或替代人工审查。
4. 运行本地检查，核实托管 CI 和部署回滚方式，再单独决定是否发布。
