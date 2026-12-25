# span_evid_stress — 字符定位级证据压力测试（0.5.42）

研究依据：`EVIDSTRESS_20261225`（long_span lock 130 异常行真金标）。实测：
- **"用全部检索证据"极脆弱**：混入 1 条干扰 passage，char AP .529→.279（−.250）、F1 .571→.352；K 增大继续降（K4 .262）。
- **覆盖度选择器近无损恢复**：selected≈oracle（.524–.526/.567–.570），选对率 .985→.977。

## 用途
把一个**逐字符幻觉概率 dump**（每条 answer 每字符一个"无据/幻觉"概率，多个候选 evidence passage 各一份）转成 K-证据压力曲线，量化"证据选择是定位的必要前置"。

## 输入 schema（JSONL，每行一条定位答案）
```json
{"id": "r1", "answer": "……答案文本……", "gold_spans": [[12,20]],
 "passages": [
   {"pid": "c", "text": "正确证据", "correct": true,  "char_probs": [0.02, ... 长度=len(answer)]},
   {"pid": "d0","text": "干扰证据", "correct": false, "char_probs": [0.9,  ...]}
 ]}
```
`char_probs` 为答案每个字符是"幻觉/无据"的概率（与 answer 等长；短则补 0）。

## 三臂（每个 K = 考虑前 K 条证据：正确 + 前 K-1 条干扰）
- `oracle`：**仅正确** passage 的字符概率（K 无关上界）。
- `all`：K 条 passage 逐字符**取 max**（"用全部证据"策略）。
- `selected`：**答案覆盖度**最高的 passage 的字符概率（训练无关选择器）。
- `selector_acc`：选中正确 passage 的比例。

## CLI
```
python tools/span_evid_stress.py --demo                      # 确定性合成演示（无模型）
python tools/span_evid_stress.py --dump my_dump.jsonl --K 1,2,3,4 [--out r.json]
```

## 说明
纯 python、无第三方依赖、不发网络请求。真实 dump 由 `span_backend`/`span_dump` 产出；本工具只做离线指标聚合，便于 CI 与外部接入。
