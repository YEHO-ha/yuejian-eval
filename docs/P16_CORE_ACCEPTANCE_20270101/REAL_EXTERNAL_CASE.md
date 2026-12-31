# P16-03 外部独立案例（RAGTruth）

状态：`PASS_WITH_BOUNDARIES`
用途：证明外部用户可以在不依赖粤鉴内部模型、别名、服务器路径与特殊格式的情况下，导入自己的文件、评测、错误诊断、数据检查并导出报告。

## 1. 外部数据与确定性选取

- 来源：RAGTruth 公开英文测试集，FactCG / TTS-TraceBench 既有输出。
- 输入：`inputs.jsonl`（8.5 MB，2,700 行上下文/claim）
- 参考：`references.jsonl`（2,700 行 `{id,supported,task,quality,span_count}`）
- 选择：按数字 id 升序，排除 P13 已用的 50 个 id，要求 factcg 与 lettuce_v2 预测文件都存在，取前 200 条。
- 输入 SHA256：`bb604979f201b52030eec5c3eb2a92da9910e22afebdaa68e9aee851d6689c0a`
- manifest：`evidence/external/manifest.json`（含源文件 SHA、排除 id 数、字段映射、选中 id 列表）。
- 产物：`dataset_200.jsonl`、`references_200.jsonl`、`pred_factcg.jsonl`、`pred_lettuce_v2_mmbert.jsonl`、`pred_lettuce_large.jsonl`。

字段映射：

```text
dataset: {id:id, claim:claim, evidence:premise, gold:supported ? faithful : hallucinated}
factcg:  {prediction:prediction ? faithful : hallucinated, support_probability}
lettuce: {prediction:spans为空 ? faithful : hallucinated}
```

## 2. 真实导入与评测（安装包 1.0.0b4 HTTP API）

| 步骤 | 结果 |
|---|---|
| bootstrap | version `1.0.0b4` |
| dataset import | 200 行；roles id/claim/evidence/label/source 识别正确 |
| factcg prediction import | coverage `1.0`，n_overlap `200`，alignment `OK` |
| lettuce_v2 prediction import | coverage `1.0`，n_overlap `200`，alignment `OK` |
| workbench run | 两次真实 run 均完成 |

模型结果：

| 外部模型 | accuracy | macro F1 | faithful F1 | hallucinated F1 | n_errors |
|---|---:|---:|---:|---:|---:|
| factcg | 0.780000 | 0.662525 | 0.861635 | 0.463415 | 44 |
| lettuce_v2_mmbert | 0.750000 | 0.629684 | 0.840764 | 0.418605 | 50 |

- 200 行中 gold faithful 150 / hallucinated 50；两类不均衡，必须同时看 macro F1 与少数类。
- 所有行 matched、missing 0、coverage 1.0、无重复 id、无非法标签。
- 该结果是公开英文外部模型表现，不是粤鉴模型，也不是粤语能力。

## 3. 错误诊断与数据检查

- 模型诊断：两个 run 的 n_errors 分别为 44/50；外部模型主要问题在 hallucinated 类召回（factcg recall 0.38，lettuce 0.36）。
- 数据诊断：200 行，schema `yuejian.data_diagnostics.v1`，复核问题 `40`；review 导出 `40` 条。
- 复核队列：`/api/agent/review` 返回分页；`/api/agent/review?export=1` 返回真实导出路径。
- 报告：`/api/agent/reliability` 返回 `answer_level / character_level / claim_level / error_taxonomy / robustness / limitations`；导出 `evidence/external/external_reliability.json`。
- 单条外部 claim/evidence：`claim_check` 返回 `insufficient`、`actual_method=RULE_HEURISTIC`、`confidence=null`；没有把规则结果包装成模型概率。

## 4. 证据

- `evidence/external/manifest.json`
- `evidence/external/external_case.json`（13 个 API/流程步骤）
- `evidence/external/external_reliability.json`
- `evidence/external/dataset_200.jsonl`
- `evidence/external/pred_factcg.jsonl`
- `evidence/external/pred_lettuce_v2_mmbert.jsonl`
- `evidence/external/pred_lettuce_large.jsonl`（未进入本轮主表，留作后续外部模型扩展；避免把未评模型混入结论）

## 5. 结论与边界

- 外部独立案例 PASS：外部用户可导入自己的 dataset/prediction，跑模型诊断、数据诊断、可靠性报告与导出，不依赖粤鉴内部模型或内部服务器路径。
- 外部数据是公开英文 RAGTruth；不可外推为粤语、中文通用或粤鉴模型能力。
- RAGTruth 上游许可按 P15 许可审计记录为 MIT；本目录 200 行派生素材不进入 wheel，公开再分发前需再次核对上游条款并取得用户授权。
- 本轮没有用外部 200 行训练、调参或修改模型；外部结果只作独立泛化/流程验收。
