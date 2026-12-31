# P13 核心场景教程

启动 Studio：

```powershell
yuejian-studio --port 8877
```

打开 `http://127.0.0.1:8877`，首页有三个入口。以下操作均已在真实 Chrome 点击验收中跑过。

## 场景一：模型诊断（逐样本 + 多模型净收益）

1. 点首页「模型诊断」。
2. 在模型诊断面板填入两个真实 run 目录（逗号分隔）：
   `docs/P2_EVIDENCE_20261229/ragtruth_cls_model,docs/P13_PRODUCT_1.0.0b1/runs/mdeberta_ragtruth50`
3. 点「运行模型诊断」。
4. 看结果：两个模型逐样本预测、配对净收益（n=50，Δ=-24.0pp，McNemar p=.007538）、高置信错误、薄弱切片。
5. 运行 `python scripts/p13_acceptance.py ...` 可复现同样的报告和 `03_model_diagnostics.png`。

真实结果：`lettuce-large` 0.92，`mDeBERTa-v3-base-mnli-xnli` 0.68。不是编造分数；第二个模型是服务器真实推理。

## 场景二：数据诊断（重复/污染/标签冲突/复核）

1. 点首页「数据诊断」。
2. 选择或填入数据集 `ragtruth_dev`（`examples/ragtruth_generic/ragtruth_generic_dev.jsonl`）。
3. 点「运行数据诊断」。
4. 看结果：50 行、2 个近似重复组、10 条复核信号；标签分布 25/25。
5. 点导出复核队列；`_review/*.jsonl` 会列出需要人工看的条目。源文件只读，字节不改。

若数据没有发现问题，会明确输出 `NO_FINDING`，不会把空结果伪装成通过。

## 场景三：可靠性评测（声明级 + 字符级 + 错误归类）

1. 点首页「可靠性评测」。
2. 声明级 run 填 `docs/P2_EVIDENCE_20261229/ragtruth_cls_model`。
3. 字符级 run 填 `docs/P2_EVIDENCE_20261229/ragtruth_span_model`。
4. 点「运行可靠性评测」。
5. 看结果：claim accuracy `.92`、char precision `.585805`、char recall `.711712`、char F1 `.64265`；error taxonomy 4 条错误（2 条 hallucinated→faithful、2 条 faithful→hallucinated）。
6. 没有提供的层显示 `NOT_PROVIDED`；缺置信度显示 `confidence_unavailable`。

## 已知边界

- 真人试用没有参与者，状态是 `BLOCKED_NO_REAL_PARTICIPANT`，不要写成完成。
- 未训练新模型、未下载新模型、未使用未授权 GPU。
- 公开推送需要用户明确确认；本版本只做私有归档。
