# compose_demo — 按语种组合推理（per-language composition）

把 g10–g13 的研究结论（单混合模型不能同时最优）落成**可跑的组合推理**：按样本 `lang` 路由到对应单语种模型，再统一评测。

- 中文样本 → `q15`（CFEVER 中文，中文 insuff 强）预测
- 粤语样本 → `g11`（粤 D40K 混合，粤 insuff/聚合强）预测

数据来源（研究仓 `EVID_SENS_20261220/service_integration/`）：中文 `n03_v2`（out_n03_q15）、粤语 hard set（out_g11_hard）。

## 复现

```bash
python tools/gen_compose_demo.py            # 由真实预测拼出 samples/pred_zh/pred_yue
python tools/compose.py \
  --samples examples/compose_demo/samples.jsonl \
  --pred zh=examples/compose_demo/pred_zh.jsonl \
  --pred yue=examples/compose_demo/pred_yue.jsonl \
  --lang-map zh=zh,yue=yue --out examples/compose_demo/composed.jsonl
```

示例输出（n=488：中文 230 + 粤 hard 258；粤 hard 全 insufficient，故宏平均受类别构成影响，仅示路由与统一评测）：

```json
{"n":488,"accuracy":0.9201,"macro_F1":0.8301,"per_label":{"insufficient":{"precision":0.9834,"recall":0.9647,"f1":0.9739}},"routed":488,"missing":0}
```

> 仅为受控合成演示路由机制；不称超越原生大模型/粤语达标。
