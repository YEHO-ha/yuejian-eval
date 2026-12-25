# service_select_judge — 两阶段“先选证据→再判断/定位”服务评估 + 可视化报告（0.5.44）

把关系级(`rel_evid_stress`)与字符定位级(`span_evid_stress`)证据压力合并成一次服务评估，输出**自包含 HTML（内联 SVG，无外部依赖）**，把研究结论 `SELECTION_PREREQ_20261225` 变成可演示的交互报告。

## 服务原则
"先选证据，再做关系判断 / 字符定位"——因为喂入**全部**证据时，只要混入 1 条干扰，关系准确率与定位 char-AP 都腰斩；而训练无关的**答案覆盖度 top-1** 选择器近无损恢复到 oracle。

## 用法
```
python tools/service_select_judge.py --rel_dump rel.jsonl --span_dump span.jsonl --out report.html
python tools/service_select_judge.py --demo --out report.html
```
- `--rel_dump`：关系概率 dump（schema 见 `rel_evid_stress`）。
- `--span_dump`：定位 char-prob dump（schema 见 `span_evid_stress`）。
- `--out`：HTML 报告；`--json_out`：曲线 JSON。

## 报告内容
- 每个任务（关系 / 定位）一张 K-曲线图（oracle 虚线 / all 红 / selected 绿）+ K 表（各臂数值 + selector_acc）。
- 服务裁决：在 Kmax 处对比 all 与 selected，给出"推荐先选证据"的结论文本。
- **只含曲线数值，不含任何原文**，可安全分享与参赛演示。

## 说明
纯 python、无第三方、不发网络。真实 dump 由 `rel_evid_stress`/`span_evid_stress` 的输入口径（关系模型 / 定位模型逐候选概率）产出。
