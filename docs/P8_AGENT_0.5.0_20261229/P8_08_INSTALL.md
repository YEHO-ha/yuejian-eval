# P8-08 安装包与独立验收

## 候选包

- 包名：`yuejian-eval`
- 包版本：`0.6.0rc2`（Agent `0.5.0`）
- Wheel：`_p8_dist/yuejian_eval-0.6.0rc2-py3-none-any.whl`
- Size：1,072,443 bytes；SHA256：`7d5f73ad1646cde216d5854b1936c39f8a254fa75f76d6efc7b985746236c25e`
- 冻结引擎：`yuejian_eval.py` / `backends.py` / `span_backend.py` 保持 P7 RC7-R2.1.1 的 SHA256，未因版本号改写；引擎模块自身版本仍为 `0.6.0rc1`。
- 包内含 `agent/`、`yuejian_tools/`、`P8_CHALLENGE_100.json` 及其哈希；不包含 `local_config.json`、服务器地址、密钥或权重。

安装：

```bash
python -m pip install yuejian_eval-0.6.0rc2-py3-none-any.whl
yuejian-agent --version
yuejian-studio --port 8877
```

## 独立安装验证

- Windows：`python verify_agent_install.py --wheel ...` 通过；检查 wheel 含 `agent/__init__.py`、挑战集、无本地配置，并实际跑 import、`agent.cli --version`、`agent.studio_server --help`、`agent.cli --help`。
- Linux：同一 wheel 在服务器 `/usr/bin/python3 -m pip install --target` 无依赖安装，`import agent,yuejian_eval,span_backend` 返回 `0.5.0 0.6.0rc1 0.6.0rc1`，`yuejian-agent 0.5.0` 和 `studio_server` help 均返回 0。

## 五项验收流程

详见 `P8_ACCEPTANCE_MATRIX.json`。真实执行证据保存在 `P8_02_EXECUTIONS_30.json`、`P8_02_EXECUTION_SUMMARY.json`、`P8_08_SPAN_ACCEPTANCE.json`、`P8_08_COMPARE_ACTUAL.json`、`P8_07_MEMORY_SEARCH.json` 和 `agent050_p8/runs`；未完成/无参与者项目显式标 `BLOCKED`，不伪造。

## 回滚

- 代码回滚：`git revert` P8 commit；冻结引擎文件无需回滚（从未修改）。
- 安装回滚：卸载 `yuejian-eval==0.6.0rc2`，恢复上一个候选 wheel。
- P7 原始结果保存在 `docs/P7_AGENT_0.4.0_20261229/ORIGINAL/`，P8 不覆盖。
