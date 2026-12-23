# 数据风险三件套：泄漏 / 冲突 / 捷径（DATA_AUDIT）

> 面向"上传前体检"的一页决策指南。全部 Torch-free，可离线跑：`python tools/audit_data.py ...`。
> 三类风险回答三个不同问题；**通过一类不代表通过另一类**。

## 0. 一分钟版

| 你担心什么 | 用它 | 关键输出 |
|---|---|---|
| 测试集被训练污染 | `--leakage train=.. dev=..`（或 `--split-field`） | `group_across_splits` / `id_across_splits` / `content_across_splits` = 0 才干净 |
| 标注互相打架 | `--conflict-report` | `flagged`、`by_reason`（否定极性相反/数字缺失/字面覆盖低） |
| 某条廉价线索"替模型答题" | `--shortcut-cue F` / `--shortcut-cues F1,F2` | `precision/recall/lift`、`shortcut_risk` |
| 重复/缺失/失衡/长度 | `--data x --out a.json`（默认模式） | `duplicate_id_count`、`missing`、`imbalanced`、`verdict` |

## 1. 泄漏审计（`--leakage`）
判据按三把独立钥匙：`id`、`group_field`（共享来源/事件组）、`claim+evidence` 归一化内容签名。
任一跨 split 出现即为真实泄漏信号。**口径**：训练/内部验证切分必须组不跨切（见 r293 `cfever_split_manifest.py`）。
常见坑：把"内部 dev"当官方 dev/test；只按 `split` 字段切而未查 `group_id`。

## 2. 冲突审计（`--conflict-report`）
只出候选清单、不改标签。`by_reason` 告诉你冲突来自哪类信号；人工复核后决定改写/丢弃。
注意：表面冲突 ≠ 错标（如证据确有否定但结论一致），必须人看。

## 3. 捷径审计（`--shortcut-cue(s)`）
问：**单个廉价线索是否几乎决定标签？** 指标：
- `precision/recall`：线索为正时标签对的比例 / 正标签被线索抓到的比例；
- `base_rate`、`lift`：线索相对基线的提升倍数；
- `shortcut_risk=True` 当 **recall≥.95 且 precision≥.80**（阈值可调参）→ **不要用该线索训练**。

**为什么重要（真实教训）**：用规则模板造的"数值矛盾"硬负例，100% 满足 `miss_num>0`，被 `miss_num>0⇒refutes` 规则 100% 分离（该规则在真实池 precision 63.3% / recall 28.9%）——合成集"通过检查"却只会教模型学 hack。故任何**规则/模板生成**的数据入训前，都必须跑一次捷径审计。

多线索模式直接给排序短名单：
```
python tools/audit_data.py --data pool.jsonl --shortcut-cues num_mismatch,neg_flip,compare --shortcut-out sc.json
```
输出 `risk_fields`（需要警惕的线索）与按 `shortcut_risk,f1,recall` 排序的 `cues`。

**不想手工造字段？** 用 `--shortcut-auto`：直接从 `claim` + 证据算五条表层线索（数值不匹配/否定翻转/方向/比较/高重叠≥.60），再一起审计：
```
python tools/audit_data.py --data pool.jsonl --shortcut-auto --shortcut-out sc.json
```
输出多一个 `auto_cues` 列表，其余同上（`risk_fields` / `cues`）。


## 4. 组合建议（上传前顺序）
1) 默认审计（重复/缺失/失衡/长度）→ 2) 泄漏（跨 split）→ 3) 冲突候选 → 4) 合成/规则数据加捷径审计。
每步都有 `--out`，可串进 CI；任一 `verdict` 非 OK 或 `shortcut_risk=True` 都应先处理再上传。

## 5. 边界
- 这些都是**审计**：不自动改标签、不保证数据质量、不替代人工复核；
- `shortcut_risk` 是**风险提示**，不是"必须删"；小样本时 lift 波动大，n<100 谨慎解读。
