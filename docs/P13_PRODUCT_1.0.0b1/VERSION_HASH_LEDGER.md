# P13 版本与哈希台账

- 基线：P11 `0.8.0rc1` / 私有提交 `530f170`；回滚 wheel `dist_p11/yuejian_eval-0.8.0rc1-py3-none-any.whl`，1,196,088 B，SHA256 `b250cf18…12f212`。
- 最终候选：`dist_p13/yuejian_eval-1.0.0b1-py3-none-any.whl`，1,234,242 B，SHA256 `84f5652cc6632f2921e8e92e63d6d12c7a9eb853d9084edf75fbc173329b9372`。
- 冻结引擎：`0.6.0rc1`；`yuejian_eval.py` `175c88a9…80f09`，`backends.py` `9608ff67…88b6c`，`span_backend.py` `70ddf787…5b28c`（财务/评测引擎未改）。
- 测试：`1391` 个 unittest，`OK (skipped=1)`。
- 验收：`docs/P13_PRODUCT_1.0.0b1/acceptance.json`，`status=COMPLETED`；模型配对 n=50，Δ=-24.0pp；复核队列 10 条；声明级 acc 0.92；char F1 0.64265。
- 人工试用：`BLOCKED_NO_REAL_PARTICIPANT`，不冒充完成。
- 发布：只同步私有归档，未公开推送。
