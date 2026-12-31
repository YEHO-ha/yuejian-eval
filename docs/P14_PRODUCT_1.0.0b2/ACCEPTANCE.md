# P14 验收摘要

状态：`COMPLETED_FOR_PRIVATE_BETA_CANDIDATE`；公开发布仍需用户明确确认。

## 真实 Chrome 验收

- 使用真实 Google Chrome（`C:\Program Files\Google\Chrome\Application\chrome.exe`）headless + DevTools 协议。
- 真实页面 URL：`http://127.0.0.1:8899`，真实 Studio handler，不是 HTML 模拟。
- 通过 `<input type=file>` 真正上传数据集和预测文件，浏览器内执行 `fetch`；不是只调用后端函数。
- 步骤：home → dataset_import → data_diagnostics → prediction_import → workbench_run → model_diagnostics → claim_check → review_queue。
- 7 张截图：`screenshots/01_home.png` … `07_review_queue.png`。
- 机器结果：`screenshots/acceptance.json`（同一文件副本在根目录 `acceptance.json`）。

## 实测摘要

| 项目 | 结果 |
|---|---|
| 数据集导入 | 12 行，SHA `3dbdeed18c…` |
| 数据治理 | 11 个复核项，含重复 ID/内容、近重复、缺字段、标签冲突、冲突信号 |
| 预测导入 | coverage `100.00%` |
| 工作台运行 | 生成真实 `run.json` / `predictions.jsonl` / `metrics.json` |
| 模型诊断 | 3 个运行，比较协议 `COMPARABLE`；高置信错误可见；逐样本表可见 |
| claim 核验 | `refutes`，疑点定位到 `6.8%` |
| 复核队列 | 真实读取 11 项，操作按钮可用 |

## 依赖与平台

- Windows venv 注册安装 P14 wheel：`agent.__version__ == 1.0.0b2`；真实数据诊断 12 行通过。
- Linux `pip install --target` 安装 P14 wheel；`http_check_linux.json` 全部 8 步 `COMPLETED`（真实 HTTP，不是导入测试）。
- 冻结引擎 `0.6.0rc1` 未改；P13 b1 wheel 保留。

## 测试

- `python -m unittest discover -s . -p 'test_*.py'`：`1409 tests`，`OK (skipped=1)`。
- 新增 P14 测试：workbench、data governance、reliability、UI/API、security 共 18 个。
- 原有 P13 核心/接口测试保持通过（名称兼容，`claim_level` 不再误用为分类层）。

## 未完成/阻塞

- 人工试用：`BLOCKED_NO_REAL_PARTICIPANT`。
- claim 级真实模型核验：未配置本地 NLI 模型时只提供 `EXPERIMENTAL_HEURISTIC`，不声称准确率。
- 公开发布：`PUBLIC_RELEASE_PENDING_USER_CONFIRMATION`。
