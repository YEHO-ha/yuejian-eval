# P13 验收报告（1.0.0b1）

状态：`COMPLETED`（自动可验收部分）；人工试用 `BLOCKED_NO_REAL_PARTICIPANT`。

## 1. 交付物

- 安装包：`dist_p13/yuejian_eval-1.0.0b1-py3-none-any.whl`，1,234,242 B，SHA256 `84f5652cc6632f2921e8e92e63d6d12c7a9eb853d9084edf75fbc173329b9372`。
- 回滚基线：`dist_p11/yuejian_eval-0.8.0rc1-py3-none-any.whl`，SHA256 `b250cf1825a7707c12eb4c8067b82a6b0a4108cb2582afce4f1cca548013f212`。
- 冻结引擎：`0.6.0rc1`，三个核心文件哈希保持不变（见 `VERSION_HASH_LEDGER.json`）。
- 软件源码：`agent/model_diagnostics.py`、`agent/data_diagnostics.py`、`agent/data_versions.py`、`agent/reliability_eval.py`、`agent/provenance.py`、`agent/feature_catalog.py`。
- UI：`agent/studio_ui.py`（三核心入口）；`agent/studio_server.py`（三报告 API）。
- 点击验收：`tools/ui_click_acceptance.py`；一键复现：`scripts/p13_acceptance.py`。
- 截图：`screenshots/01_home.png` … `05_reliability.png`；`screenshots/click_trace.json`。
- 数据复核队列：`review_queue.jsonl`（10 条真实导出）。
- 机器可读报告：`acceptance.json`。

## 2. 三条核心回路（已安装 wheel 的真实 UI 点击）

> 验收服务由独立 Windows venv 中**已安装的 wheel**（`_tmp/p13_venv`）启动，工作目录在包外，避免源码目录遮蔽；不是 mock API，也不是直接调用内部函数。

| 回路 | 入口 | 真实操作 | 结果 |
|---|---|---|---|
| 模型诊断 | 首页「模型诊断」→ results | 读取两个真实 run；逐样本、配对净收益、高置信错误、薄弱切片 | `COMPLETED`；n=50，lettuce-large .92 vs mDeBERTa .68，Δ=-24.0pp，p=.007538 |
| 数据诊断 | 首页「数据诊断」→ datasets | 真实 RAGTruth 50 行；字段自动映射；重复/污染/标签冲突/来源；导出复核队列 | `COMPLETED`；2 个近似重复组、10 条复核、标签 25/25；源文件字节未动 |
| 可靠性 | 首页「可靠性评测」→ compare | 声明级 run + 字符级 run；错误归类；缺层显式 | `COMPLETED`；claim acc .92；char F1 .64265；error taxonomy 4 条错误；robustness 未提供时 `NOT_PROVIDED` |

## 3. 验证命令与证据

```powershell
python -m unittest discover -p "test_*.py"   # 1391 tests, OK (skipped=1)
python scripts/p13_acceptance.py --config _tmp/p13_accept_config.json `
  --out docs/P13_PRODUCT_1.0.0b1 `
  --model-runs "docs/P2_EVIDENCE_20261229/ragtruth_cls_model,docs/P13_PRODUCT_1.0.0b1/runs/mdeberta_ragtruth50" `
  --dataset ragtruth_dev `
  --reliability-run "docs/P2_EVIDENCE_20261229/ragtruth_cls_model" `
  --reliability-span-run "docs/P2_EVIDENCE_20261229/ragtruth_span_model"
```

Windows：独立 venv 安装 wheel 后真实跑通数据诊断、模型诊断、可靠性三层；Linux：`pip install --target` 后真实跑通数据诊断。详见 `acceptance.json`。

## 4. 未完成与边界

- 人工试用：没有真实参与者，保持 `BLOCKED_NO_REAL_PARTICIPANT`，不写成已完成。
- 插件：`examples/yuejian_plugin/` 为独立可选专项插件，通用软件不依赖其内部路径；默认关闭。
- 未训练、未下载新模型、未使用未授权 GPU；所有模型结果来自服务器真实现有模型的推理或已授权预计算。
- 公开推送：未执行；只做私有归档同步。
