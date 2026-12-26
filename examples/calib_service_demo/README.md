# calib_service demo · 概率 dump → 校准后、闸门化、可部署服务配方

这个示例是 **`python -m yuejian_tools.calib_service`（0.5.82+）** 的最小可运行演示：两份"过度自信"的合成概率 dump（`probs_s11.jsonl`、`probs_s22.jsonl`，各 400 行，2 个模型/seed 的集成为默认输入）→ 折外 CV 温度 → 按**温度缩放后**置信度拟合闸门 → `service_config` + 诚实配方卡 + `recipe.json`。

## 一键复现

```bash
python -m yuejian_tools.calib_service \
  --probs examples/calib_service_demo/probs_s11.jsonl \
  --probs examples/calib_service_demo/probs_s22.jsonl \
  --mode binary --target-acc 0.80 --min-coverage 0.2 \
  --title "calib_service demo (2-seed ensemble, synthetic)" \
  --provenance "bundled synthetic fixture" --slug demo_calib \
  --out-config examples/calib_service_demo/service_config.json \
  --out-card   examples/calib_service_demo/SERVICE_CARD.md \
  --out        examples/calib_service_demo/recipe.json
```

预期（确定性、可复算）：`T≈2.70`，ECE10（CV）`.1646 → .0561`，闸门 `conf≥.72`，holdout 样本外 `coverage=1.00 / auto_acc=.825`，holdout ECE `.1429 → .0389`。→ 合成数据故意**过度自信**，温度把它压回来；闸门给出可部署阈值。

## 输入格式（JSONL，每行一个"claim×证据"的 3 分类概率）

```json
{"id": "...", "gold": "supports", "order": ["supports","refutes","insufficient"], "probs": [0.91, 0.07, 0.02]}
```

`--mode binary` 会把 `insufficient` 归零并重归一（丢弃非 sup/ref 的 gold）；`--mode argmax` 保留三态。**多给几个 `--probs` 就是多模型/多 seed 集成**（逐行取平均）。`--holdout-frac`（默认 0.5）在 calib 半拟合、holdout 半报**样本外**，避免 in-sample 乐观。

> 这只是**合成示意**，数字无科研含义；真实校准服务配方的做法与结果见 `docs/CASE_STUDIES.md §43`（CFEVER dev 真实 3seed 集成）。
