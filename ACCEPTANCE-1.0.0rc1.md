# 1.0.0rc1 · 本地发布候选验收

2026-12-12 · Windows · Python 3.12.13 · Node 24 · 基线 a1eea55

**结论**　技术回归通过。保留完整本地研究站，另行生成模拟演示包。真实行情再分发、Git 历史及托管 CI 仍待核对。没有推送 main、创建远端发布、部署或启用后台任务。

## 使用体验

1. 打开 [研究工作台](docs/lab.html)，在当前组合标题旁选择「复制并对比」。原组合成为第一组，试调副本为第二组。把第一项改成 35%，可检查原组合的指标未变。
2. [实际截图](assets/rc1/trial.png)展示了该操作的一个例子。默认股债金组合的股票权重由 50% 改到 35%，其余两项按比例变为 39% 和 26%。在相同区间内累计收益少 18.19 个百分点，最大回撤幅度减少 8.05 个百分点。历史对比不构成配置建议。
3. 选择「新建组合」后自动打开搜索。恢复全部示例需二次确认，可以取消。撤销与恢复仅限当前页面。损坏的浏览器配置会尝试在本机留存原始内容；存储被禁用时仅本页可用。
4. [独立演示](assets/rc1/demo.png)可运行编辑、试调、比较与优化，关闭真实行情专属研究页及分享。模拟资产、基准、日期和结果始终与研究数据隔离。

## 验收结果

| 项目 | 本机结果 |
|---|---|
| Python 全量测试 | 326 项通过，含模拟包资源隔离与许可检查 |
| Node 单元测试 | 17 项通过 |
| 发布文件 | 34 个公开目录文件经清单、摘要和路径检查 |
| 打包 | wheel 构建通过，包含研究快照和 Plotly 许可，无数据库及日志 |
| 三种浏览器 | Chromium 158、Firefox 162、WebKit 27.2 通过 |
| 视口 | 320、375、390、768、1024、1366、1440 像素 |
| CI | actionlint 1.7.9 通过，未运行 GitHub 托管作业 |

浏览器测试覆盖子路径、文件直开、复制调权、原组合保持、恢复确认与取消、手动新建、刷新、匿名分享、优化和研究视图。独立模拟页在三种内核中均完成对比与优化，未观察到额外资源请求。移动端为浏览器模拟，未作实体设备验收。

[桌面编辑](assets/rc1/editor.png) · [组合对比](assets/rc1/compare.png) · [手机](assets/rc1/phone.png) · [研究面板](assets/rc1/research-1440.png) · [计时记录](assets/rc1/measurements.json)

本机 Chromium 实测，单组合 3252 个交易日、四组合 1211 个交易日，各调权 50 次。核心计算 P95 为 3.0 / 4.2 毫秒，下一帧回调 P95 为 18.2 / 21.9 毫秒。默认优化点击到显示 P95 为 125.59 毫秒。短时压力测试前后监听器均为 105，未记录到 50 毫秒以上主线程长任务。浏览器回调与实际屏幕出帧有差异。

## 演示包与复现

在仓库根目录运行 `python scripts/build_demo.py`。输出位于忽略目录 dist，可随时从源码重新生成。ZIP 只含 index.html 和 LICENSE。以下摘要对应本次本机产物。

| 文件 | SHA-256 |
|---|---|
| ETF-Lab-Demo.html | `90131ecb206f7a334084aed199da716e1d4d2d4321704d0a9b97f0184179130c` |
| ETF-Lab-Demo.zip | `265eb1a06bea18f7a35bcdce8ed562b62d754991f01d0ca1a76fcfe25061dab3` |

```powershell
.venv\Scripts\python.exe -m pytest
node --test tests/*.cjs
.venv\Scripts\python.exe scripts/release_check.py
python scripts/build_demo.py
python scripts/check_browsers.py all --capture
python scripts/check_studio.py
```

浏览器测试使用装有 Playwright 和三个内核的独立 Python 环境。完整站点从最近一次成功批次重建，未重新采集行情，具体日期和旧数据限制见 [v0.9 验收](ACCEPTANCE-v0.9.md)。

## 上线前待处理

- [数据与分发审查](DATA-RIGHTS.md)列明真实行情、衍生结果、安装包和历史截图的授权缺口。模拟包仅用于独立演示。
- 本地未推送历史中有 5 个旧提交使用非 GitHub noreply 地址，推送前需处理邮箱可见性。未改写既有历史，未调整账户隐私。
- GitHub 托管执行结果、实体机体验与正式部署回滚尚未验证。
