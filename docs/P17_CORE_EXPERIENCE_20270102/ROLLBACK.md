# P17 回滚

- P17 候选：`1.0.0b5`，wheel `dist_p17/yuejian_eval-1.0.0b5-py3-none-any.whl`，SHA256 `2c6ecb0a23faafaeb2e3b2b868fe3a5bf95b3165551bf5d0da2c9ec077ac5cf2`。
- 上一稳定候选：P16 `1.0.0b4`，wheel `dist_p16/yuejian_eval-1.0.0b4-py3-none-any.whl`，SHA256 `9df66771c4fac52167a72ef9e220c4900b5f4b57f737a289a9247f4a257ad87a`。
- 回滚只替换 wheel/源码，不改历史证据目录；P13 b1、P14 b2、P15 b3、P16 b4 wheel 均保留。
- 回滚命令：

```bash
python3 -m pip install --no-deps --force-reinstall dist_p16/yuejian_eval-1.0.0b4-py3-none-any.whl
```

- P17 没有训练、没有新增模型权重；回滚不影响现有模型文件。
- 公开发布仍为 `PUBLIC_RELEASE_PENDING_USER_CONFIRMATION`。
