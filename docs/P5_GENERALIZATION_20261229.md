# P5 非粤鉴任务泛化验收（20261229）

## 任务

“设备状态三分类”是一个独立的表格分类夹具，不是粤鉴语料、不是 CFEVER/RAGTruth/SQuAD2、不是粤语任务：

- 3 类：normal / warning / fault；4 个连续特征；180 行均衡数据，固定种子 20261229；120 train / 60 test。
- 基线：最近质心（nearest centroid），只从 train 估计质心；不训练大模型、不访问外部网络。
- 许可：夹具脚本与合成数据采用 CC0-1.0；不包含任何第三方数据或权重。

## 真实运行结果

真实执行 `python run_task.py` 成功：

- accuracy = `0.8000`
- macro-F1 = `0.8047508047508046`
- test rows = `60`
- `P5_ACCEPTANCE.json`：样本 ID 完整、60/60 覆盖、指标由 `predictions.jsonl` 重算且与报告一致，`ok=true`。
- `run/trace.json`：记录命令、耗时与所有文件的 SHA256；没有把旧数字复制到新运行。

边界：这是流程泛化验证，不是外部 benchmark 成绩，也不是模型能力优越性声明。

## 交付物

- 独立候选包：`P5_GENERIC_CANDIDATE_0.2.0rc1.zip`，SHA256 `A41807132FC1F1C9C7FEF8974D1EAEC89A58C1B7D089CA86EC16FA09C2FB001D`。
- 完整 Agent 候选包：`AGENT_CANDIDATE_0.2.0rc1.zip`，SHA256 `7092c08ec43bcb87c88d7c3bc0c60596b7c4a4a18c330254a87dcccdd875e086`；该包在真实 g25 12 行 smoke 中 completed / exit 0 / acceptance 1/1，另有 Studio HTTP smoke 通过。
- 真实运行轨迹：`run/trace.json`（在候选包内；同时保留研究产物目录）。
- 截图：`p5_report.png`（由真实 `run/metrics.json` 渲染的离线报告页）。
- 测试报告：`TEST_REPORT.md` 与 `P5_ACCEPTANCE.json`。
- 源码 SHA：见 `MANIFEST.json` 的 `files` 映射（make_dataset.py、baseline.py、run_task.py 等）。
- 回滚方案：`ROLLBACK.md`；任务目录隔离，不修改冻结引擎、不改 `agent/` 源码、不动 `agent-v0.1.0rc1` 基线。

## 运行

```bash
cd p5_generic_20261229
python run_task.py
```

只依赖 Python 3 标准库。

## 说明

该目录是独立候选包，不是对 YueJian 的替换；它的价值是证明评测产物、验收、trace 和报告机制可以迁移到非粤鉴任务。由于是自建合成夹具，不能用于宣传泛化精度。
