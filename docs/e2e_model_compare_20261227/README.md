# 多模型对比 E2E｜2026-12-27

> 软件 P0 收尾（r618）：补齐「**模型对比**」阶段。两真实关系模型（`g25_joint_s17` vs `g22_joint_s17`，同为 DebertaV2 三态、按位置 [supports,refutes,insufficient]）在同一 20 条中粤混合案例上真实前向对比。复用既有 `local_backend`（不新增 CLI，工具冻结）。

## 结果（真实前向，device=cuda）
- **acc g25=0.70 · acc g22=0.65**；**一致率 0.80**（16 一致 / 4 分歧）。
- **一致时 acc=0.75；分歧时 acc(g25)=0.50、acc(g22)=0.25** → **分歧指向高错误**（队列价值，与科研 r224「跨模型分歧排序」方向一致）。
- 32.54s，约 0.814s/次前向；双模型分数向量各异（sha `71009ff1…`，实时非缓存）。
- 4 分歧案例明细见 `model_compare_receipt.json`（含 gold/双预测/置信）。
- 产物：`model_compare.html`（自包含表格，分歧行高亮 `.dis`）、`model_compare_receipt.json`。

## 解读 & 边界（诚实）
- g22 为**研究候选**（历史 dev2 .8276，**有数据风险、未晋级正式默认**），此处仅作**对比臂**，**非服务替换、非能力背书**。
- n=20、分歧仅 4 例，方向性结论**样本小**，不外推为普适规律；g330_45（id2label ENTAIL/CONTRAD 不同序）**未纳入**以免标签错位。
- 数据：zh CFEVER 真自然 + yue D40K 构造（natural_gold=False）；**非粤语能力声明**。

## 至此软件 P0 闭环覆盖
claim（输入）→ 真实前向(r614) → 三态 → unknown 路由 → 字符高亮(r615) → 导出(r614) → 证据检索(r616) → **模型对比(r618)**。唯一未实现=**从原始长文本自动抽取 claim**（当前 claim 直入；需 LLM/抽取器，另计）。

## 复现
```
PYTHONPATH=INST:<libs> python3 _sw_model_compare.py
```
