# v7 Pairwise 两阶段 · 快速上手与复现

本工作台支持把**两阶段关系判断**（v7 候选）作为可替换后端接入：Stage-1 二分类「insufficient vs 有证据」，Stage-2 二分类「supports vs refutes」。相对单 3 类模型，实测大幅降低 sup→ref 混淆（合法粤语 macro 单 3 类 .776 → 两阶段 .838）。

## 1. 安装
```bash
# 核心评测/审计/报告：零第三方依赖
pip install -e .
# 如需本地模型推理后端：
pip install torch transformers
```
Python 3.10+。

## 2. 模型目录约定
两阶段需要两个 HF 序列分类目录（各 2 类，位置序）：
- `stage1/`：`[has_evidence, insufficient]`，即 probs[1]=P(insufficient)
- `stage2/`：`[supports, refutes]`，即 probs[0]=P(supports)、probs[1]=P(refutes)

> ⚠️ 位置序约定：本项目历史模型 `config.id2label` 可能过时，一律按**训练时的位置顺序**解释，不要按 id2label 名字映射。

## 3. 命令行用法
```bash
yuejian samples.jsonl \
  --pairwise-stage1 ./stage1 --pairwise-stage2 ./stage2 \
  --pairwise-threshold 0.5 --max-length 256 \
  --baseline-local-model ./model_v4 --label-order supports,refutes,insufficient \
  --report report.json --html report.html --save-predictions preds.jsonl
```
- `--pairwise-threshold`：Stage-1 insuff 阈值（.3–.8 实测平稳）。
- `--baseline-local-model`：可选，给出则输出**版本回归**（保持/修复/退化/持续错误）。
- 报告含 **macro-F1 / 逐类 P·R·F1 / ECE 校准 / selective 覆盖-准确率 / 弃判策略 / 回归**。
- 也可用 **profile** 一次性加载：`--profile profiles/v7_pairwise.json`（stage1/stage2/threshold/max_length 路径相对 profile 文件解析）。
- 可选 **软分档**：`--soft-band`（或 profile `soft_band`）在硬三类之外附加 `partially_supported`/`abstain` 辅助标注（依据证据强度阶梯：p_sup≥.7 支持、.3–.7 部分支持、p_insuff≥.7 不足）。`--soft-band-weak-refutes` 追加对称的 `partially_refutes`。**仅辅助标注，不改变金标三类指标**。

## 4. Python API
```python
from local_backend import PairwiseTwoStageAdapter
adapter = PairwiseTwoStageAdapter("stage1", "stage2", threshold=0.5, max_length=256)
out = adapter.predict({"answer": "claim text", "evidence": [{"id": "e0", "text": "..."}]})
# out = {"status": "completed", "relation": "supports|refutes|insufficient",
#        "evidence_ids": [], "spans": [], "scores": [p_sup, p_ref, p_insuff]}
```

## 5. 复现随附示例
`examples/v7_pairwise/` 是一次**真实合法粤语运行**的产物（`samples.jsonl` + `report_v7.json` + `report_v7.html` + `predictions_v7.jsonl`）：n=123，macro .8208 vs v4 基线 .6378（+18.3pp），版本回归修复25/退化12。
> 模型权重不随仓库分发（体积/许可）。复现需自备 stage1/stage2 目录（或按 research 仓食谱重训），再执行第 3 节命令。

## 6. 成本
两阶段约为单模型 **2× 延迟**（两次前向；实测逐样本 7.18→14.47ms）。适合离线/批量核验；实时单条延迟敏感可回退单模型。

## 7. 自检（无需 ML 依赖）
```bash
python tools/quickstart_check.py     # 核心逻辑自检（无 ML 依赖）
python tools/smoke_ci.py             # 端到端评测流水线冒烟（用随附样例，无 ML 依赖，CI 用）
python tools/regression_summary.py   # 版本回归摘要（对比基线 macro/acc/ECE，漂移超 ±0.02 报红）
```

## 8. 边界
受控非自然、机器弱标；**不得**据此自动判定真实事实真伪或内容来源；粤语三态正式合格样本=0。指标仅用于方法对比与工程验证，不构成生产级核验结论。
