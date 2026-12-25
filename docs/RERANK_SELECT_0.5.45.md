# rerank_select 0.5.45 — 可插拔外部证据选择器评估（模型适配插件接口）

## 为什么
研究 BIGPOOL_20261225 / RERANKER2_20261225 证明：**证据选择是核验的必要前置**（用全部证据会崩），训练无关的覆盖度选择器在随机噪声下≈oracle、但真实检索难负下退化；训练型重排器对齐真实负样本后可 +5pp。要把**真实训练的重排器/任意 LLM/API**接进工作台统一评估，需要一个**模型无关的适配层**——这就是本工具的定位（"支持多种模型和 API / 模型适配"）。

## 做什么
把任意"每个候选一个分数"的选择器插入，量化其选择对**验证准确率的恢复**，并并排对照：
- `oracle`：正确候选的 argmax（上界）
- `all_mean`：用全部候选均值（"喂全部证据"对照）
- `coverage_selected / coverage_selector_acc`：训练无关覆盖度基线
- `ext_selected / ext_selector_acc`：**外部选择器**（其分数 argmax 选中的候选）

## 四种后端（模型适配 ABI）
| 后端 | 用法 | 说明 |
|---|---|---|
| `coverage` | `--backend coverage` | 内置、训练无关、离线基线 |
| `scores` | `--backend scores --scores s.jsonl` | 离线注入 `{id, scores[]}`（配 torch 打分脚本或既有预测） |
| `python` | `--backend python --fn module:func` | 进程内 `func(claim, texts)->[float]` |
| `command` | `--backend command --cmd "python3 scorer.py"` | **任意 CLI/API**：stdin JSONL `{id,claim,texts[]}` → stdout JSONL `{id,scores[]}` |

## 铁律
- **失败即 error 计行，绝不当预测**：缺分数/长度不符的行记入 `errors`，不计入 `n`、不静默当正确。
- **默认离线确定**：`--demo` 无模型无网络。

## 用法
```
python tools/rerank_select.py --demo
python tools/rerank_select.py --dump bigpool_dump.jsonl --backend coverage --K 1,2,3,4,5
python tools/rerank_select.py --dump bigpool_dump.jsonl --backend command \
    --cmd "python3 _score_reranker_cli.py /path/rerank2_s17" --out rerank_sel.json
```

## 真实模型端到端（本版验收，已实测）
- **本机离线装 wheel**（802348B，SHA256 E487BA39…）：包内含 `yuejian_tools/rerank_select.py`；`--demo` 与 `--backend coverage` 真实大池 dump 端到端通过（K5 coverage_selector_acc .505 / coverage_selected .632 ≈ 研究 .5017/.6283）。
- **服务器装 wheel + 真实重排器经 command 后端**：
  `python3 -m yuejian_tools.rerank_select --dump rel_bigpool_dump.jsonl --backend command --cmd "python3 _score_reranker_cli.py <rerank2_s17>" --K 1,2,3,4,5`
  实测 K5：oracle .8083、coverage_selector_acc .505、**ext_selector_acc .585 / ext_selected .635**（= 研究 RERANKER2_20261225 v2 s17 的 .5867/.6317，逐位吻合）⇒ **"训练重排器 → 模型适配层 → 统一评估"闭环经安装包复现成功**。

## 测试
`test_rerank_select.py` 5 项：覆盖度自洽、与 rel_evid_stress 基线逐值一致、scores 后端复现覆盖度、command 后端可与覆盖度分歧、错误计行；全量单测 839 通过。
