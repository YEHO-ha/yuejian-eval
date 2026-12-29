# P7-01 私有归档推送回执

- 归档仓：`https://github.com/YEHO-ha/yuejian-v7-archive.git`（private）
- 分支：`codex/agent-0.3.0-p6-sync-20261229`
- 本地提交：`213cb4dc867f1b31ebc65665751f7dbcf5d4ab7c`
- 远端验证：`git ls-remote origin refs/heads/codex/agent-0.3.0-p6-sync-20261229` 返回同一 SHA
- 推送动作：成功；GitHub 返回 “new branch”。
- 归档包：`deepseek_build_v81/AGENT_0.3.0_20261229/`
  - P6 docs/evidence、P7 核验文档、`agent/*.py`、`test_agent_*.py`、`verify_p6_delivery.py`
  - `P6_MANIFEST.json`、`SHA256SUMS.txt`（README 已在生成 SHA 前更新，校验一致）
- 未推送：`yuejian-eval` 代码仓/公开开发历史；归档不含模型权重、`local_config.json`、凭证。

## P7 最终包

- 分支：`codex/agent-0.4.0-p7-20261229`
- 本地提交：`c0cd637dee9ddcc2b1e4ce2f7d8520ded907da91`
- 远端验证：`git ls-remote` 返回同一 SHA；GitHub 返回 “new branch”。
- 包：`deepseek_build_v81/AGENT_0.4.0_20261229/`（84 个文件 + README/MANIFEST/SHA256SUMS）。
- 内容：P7 文档/120 条基准/执行子集结果、Agent 源码、`benchmarks/P7_TASKS_120.json`、测试、脚本、冻结引擎对照快照。
- 边界：无模型权重、无 `local_config.json`、无凭证；仅私有仓。
