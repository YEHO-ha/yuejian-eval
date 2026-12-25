# rel_evid_stress — 关系级证据压力 K 曲线（0.5.43）

`span_evid_stress` 的关系孪生：把关系概率 dump 转成 K-证据压力曲线。研究依据 `SELECTION_PREREQ_20261225`。

## 研究结论（复刻）
devN03v2b 600 行、g25s4500 三态：单证据准确率 .8067。
- `all_mean`：混 1 条干扰 → **.807→.402**（K2），K5 降到 .333；
- `all_maxcf`：.807→.403→.378；
- `selected`（claim 覆盖度 top-1）：恒 ≈oracle **.800–.807**（选对率 .925→.865）。

## 输入 schema（JSONL，一行一条 claim）
```json
{"id": "r1", "claim": "……", "gold": "supports",
 "candidates": [
   {"pid": "c",  "text": "正确证据", "correct": true,  "probs": [0.9, 0.05, 0.05]},
   {"pid": "d0", "text": "干扰证据", "correct": false, "probs": [0.02, 0.96, 0.02]}
 ]}
```
`probs` 顺序固定为 `[supports, refutes, insufficient]`（各约和为 1）。

## 四臂（每个 K = 考虑前 K 条证据：正确 + 前 K-1 干扰）
- `oracle`：**仅正确**候选 argmax（K 无关上界）
- `all_mean`：K 条候选逐类**均值**→argmax（"用全部证据"，均值聚合）
- `all_maxcf`：K 条里**最自信**（top 概率最大）候选→其 argmax
- `selected`：**claim 覆盖度**最高的候选→其 argmax（训练无关选择器）
- `selector_acc`：选中正确候选的比例

## CLI
```
python tools/rel_evid_stress.py --demo
python tools/rel_evid_stress.py --dump my_prob_dump.jsonl --K 1,2,3,4,5 [--out r.json]
```

## 说明
纯 python、无第三方、不发网络。真实 dump 可由 `eval_probs`（关系模型逐 (claim,evidence) 概率）产出；与 `span_evid_stress`（字符定位）构成"关系+定位"对称的证据压力工具对，共同支撑"先选证据再做判断/定位"的服务原则。
