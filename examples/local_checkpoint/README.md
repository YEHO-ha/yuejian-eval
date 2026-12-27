# local_checkpoint — 本地 checkpoint 适配示例（模型适配）

把**任意本地 HuggingFace 序列分类 checkpoint**接进工作台的统一评测通道。核心工具：
`yuejian_tools.local_checkpoint_backend`（离线 `--demo` / `--selftest` 自校验；真权重 `--ckpt` 模式需 torch+transformers+GPU）。

## 契约
输入 rows JSONL（`id`, `claim`/`question`, `evidence`, 可选 `gold`）→ 输出 workbench 预测 JSONL
（`{id,status,relation,evidence_ids,spans}`；relation ∈ supports/refutes/insufficient；sufficient 类带 `evidence_ids`，insufficient 为空）。

## 离线自校验（任何机器，无需 torch）
```bash
python -m yuejian_tools.local_checkpoint_backend --selftest
python -m yuejian_tools.local_checkpoint_backend --demo --rows examples/local_checkpoint/rows.jsonl --out preds.jsonl
# 再用工作台统一评测：
python -m yuejian_eval <samples.jsonl> --predictions preds.jsonl --report report.json
```

## 真权重（需 GPU / torch / transformers）
```bash
python -m yuejian_tools.local_checkpoint_backend \
  --ckpt /path/to/ckpt --rows rows.jsonl --out preds.jsonl
```
真权重的端到端实证见科研产物 `R_REAL_CKPT_20261227`（g25s4500_s17 单 seed、20 行切片 → macro_f1 .8611）。

## 诚实
`--demo` 是**关键词启发式**，只证明 I/O 契约、**不是**研究指标；真权重结果随 checkpoint/口径变化，单 seed demo 非官方集成指标。
