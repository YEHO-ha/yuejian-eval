# 数据审计工作台示例（S2）｜Data-Audit Workbench (demo)

> ⚠️ **口径**：数据集**自撰合成、刻意植入已知缺陷**，用途是**验证软件审计工具能否检出这些缺陷（工具有效性）**，**不是真实数据结论**、不代表任何真实数据分布。粤语为受控合成、非自然；粤语三态正式合格=0。

## 目的（对应 Issue#3 软件"S2 数据审计"支柱）
把软件既有审计部件组合成**一个可运行的数据审计工作台**：`audit_data.audit`（重复 id/近重/缺失/不均衡）、`audit_data.conflict_report`（标签-文本冲突短名单，仅审计不重标）、`audit_data.leakage_audit`（跨集 id/组/内容泄漏），统一输出 **HTML 审计报告 + audit.json**，并用独立校验器证明**每个植入缺陷都被检出**。

## 运行 / Run
```bash
python examples/data_audit_workbench/_run.py          # 造数据→跑审计→audit.json + report.html
python examples/data_audit_workbench/_check_audit.py  # 独立校验：植入缺陷是否被检出，PASS 退出码 0
```
仅标准库 + 仓库源码（无模型、无外网）。

## 本次实跑（`_check_audit.py` PASS）
合成 train=13 / eval=2，**植入 7 类缺陷并全部被检出**：

| 植入缺陷 | 工具 | 检出 |
|---|---|---|
| 重复 id（DUP 出现两次） | `audit.duplicate_id_count` | ✅ 1 |
| 近重证据（两行同证据） | `audit.near_duplicate_groups` | ✅ 1 |
| 缺失 evidence（空串） | `audit.missing[evidence]` | ✅ 1 |
| 标签不均衡（supports 占多数） | `audit.imbalanced` | ✅ true |
| 否定极性冲突（claim「不包含」vs evidence「包含」） | `conflict_report.by_reason[negation_polarity_opposite]` | ✅ 1 |
| 跨集同组泄漏（G7 在 train+eval） | `leakage.group_across_splits` | ✅ 1 |
| 跨集同内容泄漏（同 claim+evidence） | `leakage.content_across_splits` | ✅ 1 |

`audit.verdict = "1 duplicate_ids; 1 missing_evidence; label_imbalanced"`；报告含各段、无 `<script>`、无外链。

## 覆盖 / 未覆盖（诚实）
- **已覆盖**：组合 `audit_data` 三个审计原语为统一工作台 + HTML 报告；**对已知缺陷的检出有效性**（7/7 独立校验）；跨语言（zh/yue）合成样本。
- **未覆盖**：真实数据审计结论（本示例数据是合成的）；近重/冲突为启发式（trigram/否定词/数字），非语义判定；不含 `contamination_audit` 的大语料近重（另见 r672 研究侧泄漏审计）。

## 文件
`_run.py`（造缺陷数据+组合审计+报告）、`_check_audit.py`（独立校验检出）、`train.jsonl`、`eval.jsonl`、`audit.json`、`report.html`。
