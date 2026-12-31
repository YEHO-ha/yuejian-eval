# P16 核心功能使用教程

适用版本：`1.0.0b4`（安装包 `dist_p16/yuejian_eval-1.0.0b4-py3-none-any.whl`）

## 1. 安装与启动

```powershell
python -m pip install dist_p16\yuejian_eval-1.0.0b4-py3-none-any.whl
python -m agent.studio_server --port 8877 --no-open
```

浏览器打开 `http://127.0.0.1:8877`。只绑定本机，不对外网提供服务。

## 2. 导入自己的数据

最小数据集 JSONL（一行一个对象）：

```json
{"id":"sample-1","claim":"某市2023年增长6.8%。","evidence":"某市2023年增长6.8%。","gold":"supports"}
```

预测 JSONL：

```json
{"id":"sample-1","prediction":"supports","confidence":0.91}
```

- 打开「数据治理」页导入 dataset；打开「模型诊断」页导入 prediction。
- id 必须稳定；预测可以乱序，软件按 id 对齐并报告缺失/重复/非法标签。
- 支持 `.jsonl/.json/.csv`；源文件只读复制，不改原文件。

## 3. 三个核心工作台

### 3.1 模型诊断

1. 选一个 dataset + 一个 prediction，运行工作台。
2. 查看 accuracy、macro F1、coverage、per-class、混淆、缺失/重复/非法标签。
3. 两个 run 比较时，只有可比且配对通过才给出 paired 结论；否则显示不可比/不可信。
4. 检查 `actual_method`：真实模型、规则回退、启发式不会混写。

### 3.2 数据治理

1. 导入 dataset，选择 quick/deep 扫描。
2. 查看缺字段、重复 id、近重复组、标签冲突、复核队列。
3. quick 扫描会明确显示覆盖率和 `uncovered_reason=max_rows`；它不是全量 deep。
4. 复核队列可导出行级 JSONL，保留 row id/row index。

### 3.3 AI 可靠性核验

1. 「claim check」输入 claim + evidence，得到三态 verdict 与 actual_method。
2. 缺数字证据时返回 insufficient 并标 `NUMBER_NOT_IN_EVIDENCE`，不会因缺数字直接 refute。
3. 规则层显示 `RULE_HEURISTIC` / `confidence:null`；真实模型显示 `REAL_NLI_MODEL*` 和原始分数未校准标记。
4. 字符 span 结果单独按字符 P/R/F1 报告，不与 claim 准确率混写。

## 4. 导出报告

- 模型诊断结果可导出 JSON/Markdown；数据治理导出复核队列 JSONL；可靠性报告返回 answer/claim/character/error_taxonomy/limitations。
- 报告必须带数据路径、模型路径/别名、label order、actual_method、coverage 和边界说明。

## 5. 最小自检

```powershell
python -m unittest discover -q
```

期望：`1437 tests OK (skipped=1)`（b4）。真实模型验收需另配授权环境，不在公开包内放权重或服务器路径。

## 6. 禁止误用

- 不把 quick 扫描当全量扫描。
- 不把 heuristic 分数当校准概率。
- 不把规则回退当真实模型推理。
- 不把内部锁定集结果外推为自然粤语三态达标。
