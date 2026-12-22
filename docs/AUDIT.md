# 数据审计：难度分级与标签噪声分诊（`tools/difficulty.py`，v0.5.4）

两个子命令，**都不需要模型权重**；`grade/screen` 只在给了预测文件时才算准确率。

## grade —— 按可观测信号给压力集分层
```bash
python tools/difficulty.py grade examples/stress_tasks/task_pairs_600.jsonl \
    --probs examples/stress_tasks/probs600.jsonl --tiers 3
```
信号：证据句数、证据字符数、声称字符数、声称与证据的字符三元组重合度、**声称数字是否缺失于证据**。
综合分越高=越难；等分三层后报告每层的 n、平均句数、平均重合度、缺失数字比例，以及（有预测时）**每层准确率**。
自带判定：`monotone_decline` 与 `verdict`。

⚠️ **实测（600 对功效集，2026-12-23）**：easy .8850 / mid .7550 / hard .7750，**非单调**，
`verdict = 分级不被准确率支持`。所以这些层名**不能当"难度"对外宣称，也不能当人工队列排序键**。

## screen —— 哪个信号真的在排序准确率
```bash
python tools/difficulty.py screen ... --probs ... --split dev    # 拟合一侧
python tools/difficulty.py screen ... --probs ... --split test   # 留出一侧
```
每个信号在中位数处切两半，报告 `acc_low / acc_high / delta_pp`，并按 |Δ| 排序。

⚠️ **实测**：dev 最强的是证据句数 −11.1pp、重合度 −10.7pp；到 **test 全部翻转或大幅衰减**
（句数 +5.1pp、重合度 −3.2pp）。**只有"文本越长准确率越低"符号稳定**（dev −2.5…−2.9、test −7.9…−11.7）。
⇒ 用 dev 挑信号、必须用 test 复核；不要单看 dev 排名。

## suspects —— 标签噪声候选（只当抽样线索）
```bash
python tools/difficulty.py suspects examples/stress_tasks/task_pairs_600.jsonl --out suspects.jsonl
```
规则：①`supports/refutes` 但声称与证据几乎无内容重合；②`insufficient` 但单句证据与声称近乎相同；
③`supports` 但声称数字不在证据中。

⚠️ **实测精确率 ≈10%**（600 对报出 86 条，人工读前 10 条：9 条是**合法改写/概括**，1 条是真实的知识陈旧矛盾）。
**禁止自动删行**；它只能用来抽样给人工复核，且要预期"改写会被误报"。
