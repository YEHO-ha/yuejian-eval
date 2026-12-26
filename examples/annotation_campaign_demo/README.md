# 标注活动端到端示例（annotation campaign demo）

演示一条**可复现的人工标注流水线**：`source_screen`（筛源→候选池，非金标）→ `pilot_pack`（盲包+封存键，可选）→ `consensus`（多标注员→共识/仲裁→金标）。

> 数据全部为**合成示例**（非真实语料，仅演示形状），不含任何金标泄漏；`relation/unknown/char_span` 由末尾 `consensus` 依标注表产生。

## 文件
| 文件 | 作用 |
|---|---|
| `raw_hk.jsonl` | 合成「口语会话」原始记录（嵌套 `payload.text`、逐记录许可、质量旗标；第 3 条过短/无许可 → 应被剔） |
| `raw_nli.jsonl` | 合成「前提/假设」证据对（id, premise=证据, hypothesis=主张, 来源二分类 label） |
| `sheet_alice.jsonl` / `sheet_bob.jsonl` | 两名标注员的标注表（id, relation） |
| `sheet_adjudicator.jsonl` | 仲裁表（解决两条分歧） |

## 四步流水线
```bash
# 1) 筛源 -> 规范化候选池（无金标）
python -m yuejian_tools.source_screen --src raw_hk.jsonl \
  --map id=record_id,claim=payload.text,group=task,license=license_recorded \
  --source-name demo_hk --min-len 10 --drop-if-flags quality_flags --out cand_hk.jsonl
python -m yuejian_tools.source_screen --src raw_nli.jsonl \
  --map id=id,claim=hypothesis,evidence=premise,label=label \
  --source-name demo_nli --min-len 5 --out cand_nli.jsonl

# 2) 盲包（可选，给标注员，金标/预测已剥离；封存键另存）
python -m yuejian_tools.pilot_pack make --data cand_nli.jsonl --n 4 --out packet

# 3) 多标注员 -> 共识/仲裁 -> 金标
python -m yuejian_tools.consensus --sheet alice=sheet_alice.jsonl --sheet bob=sheet_bob.jsonl \
  --adjudicator sheet_adjudicator.jsonl --out gold.jsonl --disputes disputes.jsonl
```

## 预期结果
- `cand_hk.jsonl`：**2** 条（第 3 条 `hk3` 因 <10 字 + 无许可被剔）
- `cand_nli.jsonl`：**4** 条
- `gold.jsonl`：**4** 条 —— `n1`/`n3` unanimous(supports)，`n2`/`n4` adjudicated(insufficient)
- `disputes.jsonl`：**0** 条

这就是从「原始多源」到「人工金标」的完整、可复现路径；`test_annotation_campaign_demo.py` 会自动跑通并断言上述结果。
