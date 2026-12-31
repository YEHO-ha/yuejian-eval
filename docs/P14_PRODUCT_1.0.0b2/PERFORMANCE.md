# P14 性能测试 · 数据治理 40k

## 环境

- 服务器：`yehaochuan@120.77.235.23:6000`，Python `3.10.12`。
- 数据：`/data/audio/yehaochuan/v84work/d40k_v4_train.jsonl`，真实 `40000` 行。
- 代码：P14 wheel 同源的 `agent`/`tools` 上传到 `/tmp/yj_p14perf` 后运行。

## 结果

| 指标 | 值 |
|---|---:|
| 行数 | 40000 |
| 全量数据体检耗时 | `7.989 s` |
| 吞吐 | `5006.64 rows/s` |
| 峰值 RSS | `424.7 MB` |
| schema | `yuejian.data_diagnostics.v1` / `diagnostics_version=2.0` |
| 复核队列 | `200` 项（上限截断，明确记录） |
| 重复 ID | 0 |
| 近似重复抽样 | sampled 13334 / skipped 26666 / compared_pairs 133 / capped false |

原始 JSON：[`performance_40k.json`](performance_40k.json)。

## 说明

- 近似重复是有界抽样，不声称扫描了全部 40000 行两两组合；`near_duplicate_meta` 如实记录抽样与跳过行数。
- 数据体检包含重复/缺失/标签冲突/冲突信号，不包含人工确认；发现是短名单，不是检测准确率。
- 本测试不训练、不使用 GPU。
