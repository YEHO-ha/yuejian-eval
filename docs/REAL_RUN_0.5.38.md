# 真实装机端到端回执 · 0.5.38（2026-12-25）

出货铁律："每个版本必须离线装 wheel + 真实权重跑一条端到端"。本文件记录 **0.5.38** 的真实权重端到端（此前 0.5.38 只做了单测/wheel-sdist 安装，缺此步，本轮补齐）。

## 版本与构建
- 源码版本：`yuejian_eval.__version__ == 0.5.38`（本地 commit `ae42438` 线）。
- wheel：本地重建 `dist/yuejian_eval-0.5.38-py3-none-any.whl`，**780,997 B**（与历史同尺寸；wheel 含时间戳，两次 SHA 不同，本轮 SHA256 `0c83554c…` 仅作记录，尺寸为准）。
- 服务器离线装：`python3 -m pip install --no-index --no-deps --target soft038 <wheel>` → `Successfully installed yuejian-eval-0.5.38`；`import yuejian_eval` 打印 `0.5.38`。

## 运行环境（服务器）
- GPU：`CUDA_VISIBLE_DEVICES=4`（NVIDIA A10）。
- **必设** `PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION=python`（deberta_v2 的 protobuf 兼容；缺则 `from_pretrained` 报 "Descriptors cannot be created directly" —— 是环境要求，非软件缺陷）。
- `PYTHONPATH=soft038:/data/audio/yehaochuan/v84libs51:/data/audio/yehaochuan/v84libs`；torch `2.4.0a0+…nv24.05`、transformers `4.51.3`。
- 真实权重：`/data/audio/yehaochuan/v84work/g25s4500_s17`（DebertaV2 三态，278,811,651 参数）。

## 命令
```
python3 -m yuejian_tools.real_backend_check \
  --samples /tmp/yj_soft/dev2_samples.jsonl \
  --model-dir /data/audio/yehaochuan/v84work/g25s4500_s17 \
  --out-dir /tmp/yj_soft/e2e038 --device cuda --max-length 256
```

## 结果（退出码 0，verdict.match = true）
| 字段 | 值 |
|---|---|
| samples / n | dev2_samples.jsonl / 2800 |
| completed / coverage | 2800 / 1.0 |
| software_macro_f1 | **0.8167160113779866** |
| independent_macro_f1（软件独立重算） | 0.816716 |
| independent_accuracy | 0.8439 |
| per_class_match / match | **true / true** |

**关键交叉校验**：与训练侧同 seed 评测 `g25s4500_s17_dev2_metrics.json`（concat）**逐类完全一致**：
acc .8439 / macroF1 .8168；supports P .8783 R .6675 F1 .7585、refutes P .7582 R .805 F1 .7809、insufficient P .8656 R .9614 F1 .911。
⇒ **软件端到端指标 = 独立重算 = 科研评测流水线**（bit-consistent）。

## 产物（服务器 `/tmp/yj_soft/e2e038/`）
- `preds.jsonl` 2800 行，sha256 `549a8762e3b239e42d44ffcb4bce7141173515e486b0900b3f4d9e0402f873d8`
- `report.json` sha256 `746e11969a7b1aae11b7c5e9326d6376de6d88dea0f718f0140c23d5204d437c`
- `report.html` 657,152 B（离线 Studio 报告）

说明：该模型无定位能力（输出 spans=[]），故 `char_f1=0.0`（guessed=0 → char_precision=null）、`span_scored=2800`、`span_unknown=0`（参考 spans=[] 为"已知空"），属预期，非缺陷。
