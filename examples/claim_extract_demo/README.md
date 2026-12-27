# S4.1 claim 抽取 + 字符偏移 演示｜Claim Extraction with Character Offsets (demo)

> ⚠️ **口径**：抽取用**确定性启发式（非 ML）**，仅演示「原文 → claim + 字符偏移」这一步的**流程与偏移完整性**；**抽取质量不代表任何真实能力**。文本全部**自撰合成**（非金标），粤语为受控合成、非自然；粤语三态正式合格=0。

## 目的（补 eng_cases_30 未覆盖的 S4.1 首步）
`eng_cases_30` 覆盖了"claim+证据已给"之后的关系/span/报告，但 S4.1 流程的**首步「输入原文→抽取/确认 claim 并定位」**此前未覆盖。本示例用确定性句分割+启发式打分抽取候选 claim，并**严格校验 claim 为其原文的精确子串及偏移**，补上该环节。

## 运行 / Run
```bash
python examples/claim_extract_demo/_run.py         # 生成 claims.jsonl / passages.jsonl / report.html
python examples/claim_extract_demo/_check_claim.py # 独立校验偏移完整性，PASS 退出码 0
```
仅标准库 + `report_html`（无模型权重、无外网）。

## 方法（启发式，非 ML）
1. 句分割：按 `。！？!?` 与 ASCII `. `（后接空白且前非数字，避免切小数如 `6.8`）切句并保留偏移。
2. 打分：句内**布尔特征**——含百分比/百分点(+3)、含断言/引用线索词(公布/显示/通报/report/filing…)(+2)、含数量单位(亿元/人/公里/km/percent…)(+2)、含数字(+1)；取最高分（并列取较长）。
3. 去除首尾空白并**同步校正 start/end**，保证 `passage[start:end] == claim`。

## 本次实跑（`_check_claim.py` PASS）
6 篇合成原文（zh/en/yue 各 2），逐篇抽出 1 条 claim，**6/6 偏移精确命中**（`passage[start:end]==claim`），报告 `report.html` 含全部 id、无 `<script>`、无外链。

| id | lang | 抽出的 claim（截断） | [start,end) |
|---|---|---|---|
| p1 | zh | 据当地统计部门通报，该市2023年地区生产总值同比增长6.8%。 | 17,49 |
| p2 | en | According to the filing, the company's revenue grew 12 percent last year. | 40,113 |
| p3 | yue | 主辦方公布，活動參加人數大約二千人。 | 12,30 |
| p4 | zh | 公告显示，该项目总投资约50亿元，预计明年完工。 | 10,34 |
| p5 | en | The report states the bridge is 6.8 km long, not 10 km as claimed. | 39,105 |
| p6 | zh | 检测报告显示，该批次产品合格率为98.5%，符合相关标准。 | 8,37 |

## 覆盖 / 未覆盖（诚实）
- **已覆盖**：原文→候选 claim 抽取 + **字符偏移精确可回溯**（机器可证）+ 下游可接 `eng_cases_30`（关系/span/报告）。
- **未覆盖**：**真实抽取质量**（这是启发式，不是训练/大模型抽取，不计准确率）；多 claim 拆分质量、跨句指代、真实检索、自然粤语——需真实模型/数据（G1/研究主线）。

## 文件
`_run.py`（抽句+打分+写产物）、`_check_claim.py`（偏移独立校验）、`claims.jsonl`、`passages.jsonl`、`report.html`。
