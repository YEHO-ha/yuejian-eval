# P17 真实案例

## 案例 A：真实 dev2 与两个 seed

- 数据：`docs/P15_PRODUCT_1.0.0b3/evidence/real/nat_tristate_dev2.jsonl`，2,800 行。
- SHA256：`36bbdd37a7cf7fd4df1e1755e5c784344166e5927648970908d9a2b4a730db9c`。
- 模型：`g25s4500_s17`、`g25s4500_s29`；同一训练配方不同 seed；锁定 dev2，不训练。
- s17：acc `0.844286`，macro F1 `0.817211`，coverage `100%`。
- s29：acc `0.842143`，macro F1 `0.815505`，coverage `100%`。
- 配对 `s17→s29`：修复 57、退化 63、净变化 -6；s17 独对 63、s29 独对 57；McNemar p `0.6482600518`。
- 解释边界：这是 seed 稳定性基线，不把 0.21pp 差异说成架构优劣，也不把单 seed 提升晋级。

## 案例 B：真实 G25 UI 循环

- 真实模型：`g25s4500_s17`，远端目录 `/data/audio/yehaochuan/v84work/g25s4500_s17`。
- 输入：`claim=某公司2023年营业收入同比增长6.8%。`，`evidence=公司发布年度报告，营业收入同比增长6.8%。`。
- 输出：`verdict=insufficient`、`actual_method=REAL_NLI_MODEL`、`model_status=REAL_MODEL`。
- 原始分数：`supports=0.2997`、`refutes=0.0346`、`insufficient=0.6658`（运行时值，未校准）。
- 说明：三态核验由真实模型给出；其余四个阶段仍是规则/启发式，逐阶段表明确标注。
- 证据：`screenshots/06c_yuejian_real_model_dark.png`、`screenshots/acceptance.json`。

## 案例 C：数据治理真实体

- 总行数 2,800；问题总数 2,322；`NEAR_DUPLICATE 186`、`CONFLICT_SIGNAL 2136`。
- quick 实际扫描覆盖 85.61%；近重复候选 186；未覆盖行 403，原因 `ineligible_short_rows`。
- 复核队列从 open 开始，支持分页/筛选/状态动作；查看原文真实读取 `row_index`。
- 源文件只读：导入后的 source SHA256 与原始 dev2 一致；扫描不改原文件。

## 边界声明

- 以上并非自然粤语三态能力证明；自然粤语仍是 `UNVERIFIED_NO_HUMAN_GOLD`。
- 没有真人参与人工试用：`BLOCKED_NO_REAL_PARTICIPANT`。
- 没有做新训练、没有模型能力改写、没有把启发式分数当概率。
