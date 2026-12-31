# P16 回滚与版本台账

状态：`CANDIDATES_PRESERVED`

## 1. 当前候选

- 版本：`1.0.0b4`
- wheel：`dist_p16/yuejian_eval-1.0.0b4-py3-none-any.whl`
- 大小：`1,291,776` B
- SHA256：`9df66771c4fac52167a72ef9e220c4900b5f4b57f737a289a9247f4a257ad87a`
- 变更：3 个实际缺陷修复（uid 缺 id、非法 gold 计分、实体前缀高重合 support）。

## 2. 历史候选（不覆盖）

| 版本 | wheel | 大小 | SHA256 |
|---|---|---|---|
| b4 | `dist_p16/yuejian_eval-1.0.0b4-py3-none-any.whl` | 1,291,776 | `9df66771c4fac52167a72ef9e220c4900b5f4b57f737a289a9247f4a257ad87a` |
| b3 | `dist_p15/yuejian_eval-1.0.0b3-py3-none-any.whl` | 1,291,301 | `fdcdb174c36ac097b5a8db7e45e7471d7db47c53c4eda3cfba8184317afce887` |
| b2 | `dist_p14/yuejian_eval-1.0.0b2-py3-none-any.whl` | 1,265,680 | `b8cc75e7f0742a0f9bbd5ffce850115050244358922e35249e5a061e35d510b4` |
| b1 | `dist_p13/yuejian_eval-1.0.0b1-py3-none-any.whl` | 1,233,739 | `8f56e40c32191405f2ebe09ac92e8ca47920b4c9355459b911f9a33ae75ea930` |

## 3. 回滚方式

1. 卸载当前 b4：`python -m pip uninstall yuejian-eval`。
2. 安装目标历史 wheel：`python -m pip install dist_p15/yuejian_eval-1.0.0b3-py3-none-any.whl`。
3. 启动 `python -m agent.studio_server --port 8877 --no-open`（127.0.0.1）。
4. 核对 bootstrap 版本与 wheel SHA；再用真实 dev2 小样本 smoke 确认。
5. P13/P14/P15 文档与轮子保留在各自 docs/dist 目录；不得覆盖。

## 4. 触发回滚的条件

- b4 出现数据治理/评测回归（例如 id/alignment 结果与 b3 历史不一致且不能解释）。
- 真实模型调用被误标为真实而实际 fallback。
- 安装包出现路径/凭证泄露。
- 用户在公开发布前要求回退到 b3。

## 5. 说明

- 回滚包是历史候选，不是公开 release；`PUBLIC_RELEASE_PENDING_USER_CONFIRMATION` 不变。
- 不给 b4 补版本号之外的普通功能；b4 仅为实际缺陷修复而存在。
