# P8-05 科研诊断补齐

`agent/research_diagnose.py` 在原有 category / false-alarm / false-alarm-miss / span-boundary 之外新增：

| 模式 | 函数 | 输入 | 缺数据时 |
|---|---|---|---|
| 跨语言差异 | `cross_language_delta` | `lang,gold,prediction` 行 | 少于两种语言 → `BLOCKED` |
| 证据干扰/充分性 | `evidence_sufficiency_audit` | evidence 字段与 gold/pred | 无 evidence → `BLOCKED` |
| 多模型配对净修复/净退化 | `paired_net_repair` | name→prediction rows | 不能配对 → `BLOCKED` |
| 错误样本聚类 | `error_clusters` | 有 gold/pred/text 的错误行 | 无错误 → 结果为空并说明 |
| 数据污染/训练测试重叠 | `contamination_audit` | train + eval 路径 | 工具或输入不可用 → `BLOCKED` |

每条诊断输出都带 `status`、样本 id/指标或原因；错误聚类明确标记为 `hypothesis`（归因线索，不是已证实结论）。不凭空生成指标；缺失数据用 `BLOCKED`/“不可计算”表示。

历史实验建议由 `agent/research_advice.py` 基于真实记录生成，并与记录 id 关联；不把假设写成既定结论。

CLI：

```bash
python -m agent.cli research-diagnose --mode cross-language --rows rows.jsonl --out cross.json
python -m agent.cli research-diagnose --mode evidence-sufficiency --rows rows.jsonl --out suff.json
python -m agent.cli research-diagnose --mode paired-net --models a=a.jsonl --models b=b.jsonl --out net.json
python -m agent.cli research-diagnose --mode error-clusters --rows rows.jsonl --out clusters.json
python -m agent.cli research-diagnose --mode contamination --train train.jsonl --eval dev.jsonl --out contamination.json
```

测试：`test_agent_p8_diagnostics.py`（5 项通过）。

## 真实样本运行

`P8_05_DIAGNOSTICS_ACTUAL.json` 来自真实 4B 规划执行产生的 `P8A01` 预测（smoke12 12 条，模型 g25）：

- `cross_language`：`BLOCKED`，只有 `zh` 一种语言；不编造跨语言差值。
- `evidence_sufficiency`：`OK`，12/12 有证据；全部 `count_1`，错误率 `0.416667`。
- `error_clusters`：`OK`，5 个错误，按混淆方向分成 5 个 size=1 簇；全部标 `hypothesis`（线索，不是因果结论）。
- `paired_net`：`BLOCKED`，本次只提供了一个模型输出；需要第二个同 id 预测才能配对。
- `contamination`：`BLOCKED`，远程未安装 `yuejian_tools` 且没有训练集路径；明确“不可计算”，不填假数。

这些运行同时验证了缺数据时不会凭空生成指标。
