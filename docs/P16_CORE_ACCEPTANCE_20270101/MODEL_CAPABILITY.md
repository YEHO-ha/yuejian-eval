# P16 真实模型能力卡

状态：`REAL_CHECKPOINT_INFERENCE_VERIFIED_WITH_BOUNDARIES`
本轮不训练、不新建模型；只对既有真实检查点做推理、重算和安装包调用。

## 1. 检查点

| 名称 | 路径 | 用途 | 关系 |
|---|---|---|---|
| g25s4500_s17 | `/data/audio/yehaochuan/v84work/g25s4500_s17` | 真实三态关系推理、live smoke | 同配方 seed 17 |
| g25s4500_s29 | `/data/audio/yehaochuan/v84work/g25s4500_s29` | 稳定性对照 | 同配方 seed 29 |
| span_model_bio | `/data/audio/yehaochuan/v84work/span_model_bio` | 字符 span 证据 | 既有真实 span 检查点 |

## 2. 已验证能力（仅限真实数据）

- dev2 2,800 行三态：s17 acc `0.844286` / F1 `0.817211`；s29 acc `0.842143` / F1 `0.815505`。
- claim-level devN03v2 230 行：真实模型 acc `0.878261` / F1 `0.860283`。
- 字符 span 870 行：char P `0.679` / R `1.0` / F1 `0.8088`。
- 安装包内真实 API live smoke：20/20 `REAL_NLI_MODEL`，无 fallback。
- 标签位置序固定为 `["supports","refutes","insufficient"]`；`config.id2label` 在旧检查点可能误导，不能用于推断顺序。

## 3. 不宣称

- 不宣称自然粤语三态达标：`UNVERIFIED_NO_HUMAN_GOLD`。
- 不宣称 raw model score 是校准概率：`RAW_MODEL_SCORE_UNCALIBRATED`。
- 不宣称 s17/s29 有架构优劣：只做 seed 稳定性比较。
- 不宣称 spans 的 recall 1.0 等于整体正确：precision 0.679，误报仍需复核。
- 不把规则/启发式结果当模型能力；不把外部英文 RAGTruth 结果当粤语能力。

## 4. 适合的下一步

- 用复核样本针对 supports/insufficient 边界做数据与标签检查。
- 在独立校准集上校准 claim 层分数后，再讨论服务阈值。
- 对 span 精确率与干净行误报做专项复核，不先扩训。
- 自然粤语需独立人工 gold 后才能进入三态能力验收。
