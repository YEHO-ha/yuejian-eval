# 多 claim 拆分 + 检索示例（S4.2）｜Multi-Claim Split + Retrieval (demo)

> ⚠️ **口径**：文本**自撰合成**；拆分与检索均为**启发式（字符 trigram Jaccard，非 ML/非语义）**，仅演示「一段原文 → 多个 claim（带精确字符偏移）→ 逐 claim 检索证据」的**流程与偏移完整性**及**检索在设计中可命中**，**不代表真实抽取/检索能力，不是真实数据结论**。粤语为受控合成、非自然；粤语三态正式合格=0。

## 目的（对应 Issue#3 软件"S4 多claim/检索"缺口）
在 `claim_extract_demo`（单 claim）之上补齐 **S4.2 多 claim + 检索环节**：一段 passage 拆成**多个** assertion claim（各带 `start/end` 精确偏移），每个 claim 从证据池检索 top-k 证据（字符 trigram Jaccard 排序），统一输出 `runs.json` + `report.html`。

## 运行 / Run
```bash
python examples/multi_claim_retrieval_demo/_run.py       # 拆多claim→逐claim检索→runs.json+report.html
python examples/multi_claim_retrieval_demo/_check_multi.py  # 独立校验，PASS 退出码 0
```
仅标准库 + 仓库源码（无模型、无外网）。

## 本次实跑（`_check_multi.py` PASS）
3 段（zh/en/yue）各拆 **3 个 claim = 共 9 claim**：
- **多claim**：3/3 段均 ≥2 claim ✅
- **偏移精确**：9/9 claim 的 `passage[start:end]` 精确回指原句子串 ✅
- **检索命中**：9/9 claim 的检索 **top-1 = 设计期望证据**（GDP/人口/森林、营收/门店/员工、人数/日期/摊位），分数降序 ✅
- 报告干净（无 `<script>`、无外链）。

## 覆盖 / 未覆盖（诚实）
- **已覆盖**：一段→多claim 拆分（带字符偏移校验）；跨语言 zh/en/yue；逐 claim 检索 top-k + 分数；HTML 报告。
- **未覆盖**：真实抽取/检索质量（启发式非 ML、非语义）；证据充分性判断（另见关系判断三态）；claim 去重/合并。
- **与 r673 的关系**：真实训练数据里 11189 行「多证据/多 claim」现象（研究侧内部审计），本示例演示**流程**而非该数据结论。

## 文件
`_run.py`（拆+检索+报告）、`_check_multi.py`（独立校验）、`passages.jsonl`、`docs.jsonl`、`runs.json`、`report.html`。
