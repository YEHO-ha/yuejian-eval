# 三态证据关系人工标注协议（V1）

用于构建「支持 / 反驳 / 不足」三分类的**人工金标**。目的：解决自动构造（重叠度、模型判定）在 supports↔insufficient 边界上的失败（V9 r114/r115/r119/r120）。

## 1. 任务定义
给定 `claim`（声明）与 `evidence`（证据句/段），判断证据对声明的支持状态：

| 标签 | 定义 | 判据 |
|---|---|---|
| `supports` | 证据足以**推出/印证**声明的主要事实 | 覆盖声明核心谓词与关键实体；无需外部常识补足 |
| `refutes` | 证据足以**否定**声明的主要事实 | 与声明核心事实矛盾（数值、主体、时间、方向等） |
| `insufficient` | 证据**不足以**判定成立与否 | 只涉部分实体/部分信息、主题相关但未覆盖核心事实、或完全不相关 |

## 2. 判定顺序（必须按序，避免歧义）
1. 先找声明**核心事实**（主体 + 谓词 + 关键限定：时间/数值/方向）。
2. 若证据与该核心事实**矛盾** → `refutes`。
3. 若证据**完整覆盖**核心事实并可据此确认 → `supports`。
4. 其余一律 `insufficient`（含「部分支撑」「相关但未覆盖核心」「无从判断」）。

## 3. 边界规则（重点）
- **部分支撑 ≠ 支持**：证据只覆盖声明的部分要素（如只说了主体，没说事件）→ `insufficient`。
- **主题相关 ≠ 支持**：同页、同主题但不涉声明事实 → `insufficient`。
- **推断链 ≤ 1 步**：需要两步以上常识或外部知识才能判定 → `insufficient`（不要脑补）。
- 数值/日期/正反方向只要有一处与声明不符且涉及核心事实 → `refutes`。
- 证据含声明的核心事实但缺少关键限定（如「某年」没说）→ 视缺失限定是否影响成立：影响 → `insufficient`；不影响 → `supports`。

## 4. 置信度
每条给 `confidence`：1=勉强、2=较确定、3=确定。用于后续分歧仲裁与加权。

## 5. 标注格式（JSONL，一行一条）
```json
{"id":"...","claim":"...","evidence":"...","gold":"supports|refutes|insufficient（可选）","label":null,"confidence":null,"note":"","annotator":""}
```
- 只填 `label/confidence/note/annotator`，**不要改 claim/evidence**。
- 完成后 `label` 必填，`confidence` 建议填。

## 6. 质量流程
1. 抽样：`python tools/annotate_kit.py sample --data X.jsonl --n 200 --probs probs.jsonl --out pilot.jsonl`
   （有 `--probs` 时优先抽**模型最不确定**的样本，直击边界）。
2. 双人独立标注 A/B。
3. `python tools/annotate_kit.py kappa --a A.jsonl --b B.jsonl`
   - κ ≥ 0.8 良好；0.6–0.8 可接受；< 0.6 需修订协议后重标。
4. `python tools/annotate_kit.py check --file A.jsonl` 检查完整性。
5. 分歧仲裁：第三人裁决或协议讨论，记录 `note`。

## 7. 验收门槛（试点）
- 试点 n=200：κ ≥ 0.6 才扩量；扩量后再训三态模型，与 g18b（.696±.007）对比。
- 评测集与训练集**必须同一「不足」定义**（这是 r120 的核心教训）。

## 8. 预标注建议（`--suggest`）——使用限制（重要）
`python tools/annotate_kit.py sample --data X.jsonl --n 200 --probs probs.jsonl --suggest --out pilot.jsonl`
会为每条附 `suggested_label / suggested_conf / suggested_margin`，**仅作提示，`label` 仍为 null，最终标注以人判断为准**。

**实测警告（r129/r130）**：在「不确定性优先」抽样的 195 条 pilot 上，g18b 的预标注与金标一致率 **64.1%**（平均置信 0.59；整体 dev 约 82%）。
- 原因：pilot 刻意抽模型最不确定的样本，模型在此明显变弱。
- 后果：**显示建议会产生锚定偏差**，让标注者倾向附和错误建议。
- 规定：
  1. 不确定性 pilot **默认不显示建议**（不加 `--suggest`）；
  2. 只有 `suggested_conf ≥ 0.9` 且 `suggested_margin ≥ 0.5` 的条目才可作为「自动归档候选」，其余必须纯人工；
  3. 若做了带建议的标注，必须同时做一组**盲标对照**（不带建议），比较两者与金标的一致性以量化锚定效应。

## 9. 三人及以上专家小组：Fleiss κ、分歧分诊、多数金标与抽样量规划（v0.5.2）

两人 Cohen κ 只解决"两份表合不合"。真请专家小组（≥3 人）时用 `tools/agreement.py`：

```bash
# 1) 多人一致性：Fleiss κ（容许每条被 2..k 人标注）+ 逐类一致性 + 前 20 条分歧
python tools/agreement.py fleiss --sheet A=A.jsonl --sheet B=B.jsonl --sheet C=C.jsonl

# 2) 分歧分诊（按"认同率最低"排序，三人各执一词的并列条目单独标出 unresolved_tie）

# 3) 多数金标：≥2 人一致才入金标，1-1-1 并列与票数不足一律进 unresolved（不静默出局）
python tools/agreement.py gold --sheet A=A.jsonl --sheet B=B.jsonl --sheet C=C.jsonl --out gold.jsonl

# 4) 标注量规划：要达到 κ 的 95% 置信区间半宽 ≤0.10，需要标多少条（模拟，不是承诺）
python tools/agreement.py plan --kappa 0.7 --half-width 0.10

# 5) 模型 vs 专家金标：κ + 逐类 P/R/F1
python tools/agreement.py model --preds preds.jsonl --gold gold.jsonl
```

**规划结论（模拟标定）**：在 κ≈0.70 的水平上，n=30 的区间半宽约 **±0.159**、n=50 ≈**±0.126**、
**n=80 ≈±0.099**、n=120 ≈±0.081。即"标 30 条看看"在统计上没有结论价值，**试点至少 80 条**才能对 κ 下判断；
若专家间一致性只有 0.6，同样宽度还需更多条。这个数字会写进试点方案，避免"小样本 + 高一致 = 协议没问题"的错觉。

**注意**：上述曲线由模拟生成（已知真值、按设定正答率生成两名标注者），用于**说明抽样噪声**，
**不是**任何真实专家标注的结果；真实 κ 只能用真实双盲标注得到。

## 10. 双盲试点包：`tools/pilot_pack.py`（v0.5.3）

把"抽 80 条盲标"从口头约定变成可执行、可检查的动作：

```bash
# 1) 生成盲包（默认从 dev 抽，绝不动 test）：40 条模型最不确定 + 40 条随机
python tools/pilot_pack.py make --data examples/stress_tasks/task_pairs_600.jsonl \
    --probs examples/stress_tasks/probs600.jsonl --n 80 --split dev --out pilot/
#   -> pilot/pilot_items.jsonl  发给标注者（只有 id/claim/evidence + 空标签）
#   -> pilot/pilot_key.json     封印（gold / 模型预测 / margin），标注完成前不许打开
#   -> pilot/pilot_README.md    说明与读法

# 2) 发出前的泄漏闸（盲包里出现 gold/probs/pred 等一律拦下并返回非 0）
python tools/pilot_pack.py check --items pilot/pilot_items.jsonl

# 3) 回收后评分：κ + 分歧分诊 + 多数金标 + 专家 vs 封印真值 + 专家 vs 模型
python tools/pilot_pack.py score --sheet A=a.jsonl --sheet B=b.jsonl --key pilot/pilot_key.json
```

规定：
1. **盲包与答案键必须分文件**，键文件不得随包发出；`check` 是发出前的最后一道闸。
2. 抽样只用 **dev**，test 一律不碰，保证 test 始终是干净的最终检验集。
3. 封印键里的 `gold` 是**公开集金标**，不是专家金标；"专家 vs 封印真值"只表示与公开金标的一致率。
4. 试点读法沿用 §9：80 条下限、并列不投票、报告须给 n/κ 类型/人数/unresolved。
5. **没有任何真实专家标注之前，G5 记为空白**，不得表述为"专家一致性已达标"。
