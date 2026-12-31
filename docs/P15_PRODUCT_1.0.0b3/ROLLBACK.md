# P15 回滚

## 保留基线

- P13：`dist_p13/yuejian_eval-1.0.0b1-py3-none-any.whl`，`1,233,739` B，SHA256 `8f56e40c32191405f2ebe09ac92e8ca47920b4c9355459b911f9a33ae75ea930`。
- P14：`dist_p14/yuejian_eval-1.0.0b2-py3-none-any.whl`，`1,265,680` B，SHA256 `b8cc75e7f0742a0f9bbd5ffce850115050244358922e35249e5a061e35d510b4`。
- P15：`dist_p15/yuejian_eval-1.0.0b3-py3-none-any.whl`，`1,291,301` B，SHA256 `fdcdb174c36ac097b5a8db7e45e7471d7db47c53c4eda3cfba8184317afce887`。

## 回滚步骤

1. 停止当前 Studio 服务。
2. 使用目标版本 wheel 重新安装到隔离 target 或 venv：`python -m pip install --no-deps --target <target> dist_p14/...whl`。
3. 用 `python -m agent.studio_server --port <port> --no-open` 启动并访问 `/api/agent/bootstrap` 核对 `version`。
4. P15 产生的 `docs/P15_PRODUCT_1.0.0b3/` 证据只读保留，不覆盖 P14 历史目录。
5. 冻结引擎 `0.6.0rc1` 字节未改；回滚 HTTP/API 检查可复用 `scripts/p15_http_check.py`（任何版本均指向当前安装的 agent）。

## 注意事项

- 不要覆盖或删除 `docs/P14_PRODUCT_1.0.0b2/`。
- 回滚后重新检查 `agent.__version__` 与 `/api/agent/bootstrap` 的 `version` 一致。
