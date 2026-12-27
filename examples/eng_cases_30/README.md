# S4 最小完整工程工作流 · 30 例（合规合成）｜Minimal End-to-End Engineering Workflow (30 synthetic cases)

> ⚠️ **口径**：本示例全部文本为**自撰合成工程案例（license `self-authored-demo`，非金标）**；关系/span 由**确定性 FakeAdapter 演示**产生，**不是真实模型推理**。`demo_accuracy=1.0` 只因输出是构造的，**不代表任何模型能力**。粤语部分为受控合成，**非自然粤语**，粤语三态正式合格=0。数字只证明**流程跑通**，不计模型准确率。

## 目的
用 shipped 工作台组件（`labels.decode` 校验标签、`audit_data` 数据审计、`report_html` 离线报告）串起一条**最小完整工程流程**，并**显式覆盖成功与关键失败路径**，产出无断链、无错误 offset、无静默失败的逐例记录 + 离线报告。对应 Issue#3 **S4**（S4.1 流程 / S4.2 案例类别 / S4.3 报告字段与可回溯 / 验收"无断链引用/无错误offset/无静默失败"）。

## 运行 / Run
```bash
python examples/eng_cases_30/_run.py        # 生成 cases.jsonl/audit.json/report.json/report.html
python examples/eng_cases_30/_check_s4.py   # 独立完整性校验，PASS 退出码 0
```
仅标准库 + 仓库工具源码（无模型权重、无外网）。

## 30 例类别覆盖（S4.2 全部命中）
| 类别 | 例数 | 类别 | 例数 |
|---|---|---|---|
| clean_supports（正常/无改动） | 4 | time（时间限定） | 2 |
| refutes_span（真实疑点+风险span） | 4 | quantity（数量限定） | 2 |
| insufficient（证据不足） | 3 | attribution（归属限定） | 2 |
| no_retrieval（无检索结果） | 2 | long_truncation（长文截断） | 1 |
| multi_claim（多个claim） | 2 | unknown_span（未知span） | 2 |
| negation（否定） | 2 | illegal_output（非法输出） | 1 |
| conditional（条件） | 2 | backend_failure（后端失败） | 1 |
| 语种 zh/yue/en | 15/6/9 | **合计** | **30** |

## 本次实跑结果（`_check_s4.py` PASS）
| 状态 | 计数 | 含义 |
|---|---|---|
| ok | 24 | 正常判定（含 17 个 refutes 的 span 均回原文校验通过） |
| abstain | 2 | 低置信弃判→人工复核（no_retrieval） |
| rejected_span | 2 | span 偏移不匹配→**被守卫拦截并记录**（unknown_span） |
| rejected_illegal | 1 | 非法概率向量（长度/负值）→**拒绝并记录** |
| failed_backend | 1 | 适配器抛错（HTTP 502）→**记录失败** |
| **succeeded=26 / failed=4** | 30 | 分母闭合；**无静默失败**（失败必带 reason） |

`audit.json` 正确标出 2 条 `missing_evidence`（no_retrieval 例），verdict=`2 missing_evidence`。

## 报告字段（S4.3，`report.html` / `report.json`）
逐例含：`id`（脱敏）、`lang`、`category`、`status`、`relation`、`conf`、`span`（证据字符偏移，可回原文）、失败 `reason`、`model_version`、`workbench_version`。`_check_s4.py` 复核：**每个 ok span 均 `evidence[a:b]==span_text`**；**每个 rejected_span 确实不命中**（证明确实抓住坏 offset）；报告含全部 30 个 id、**无 `<script>`、无外链 http 资源**。

## 覆盖 / 未覆盖（诚实边界）
- **已覆盖**：关系判定→风险 span 定位→置信/弃判→失败分类记录→数据审计→离线报告→逐例可回溯；**关键失败路径**（非法输出/后端失败/unknown span/无检索/截断）真实执行或真实校验拦截。
- **未覆盖**：①**从长原文自动抽取 claim**（本示例 claim 为输入字段，未做抽取/位置定位）；②**真实检索**（证据为合成给定，未连真实检索/后端权重）；③**自然粤语**（受控合成）。以上需真实数据/权重/授权，属 G1 与研究主线。
- 因此本示例证明**软件流程与失败处理**，**不构成模型能力或自然粤语结论**；合成案例不计准确率。

## 文件
`_run.py`（造 30 例 + 跑流程 + 出报告）、`_check_s4.py`（独立校验）、`cases.jsonl`、`audit.json`、`report.json`、`report.html`。
