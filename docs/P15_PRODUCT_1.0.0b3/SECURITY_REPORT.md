# P15 安全与导入边界

## 本地服务

- Studio 只绑定 `127.0.0.1`，默认 `--port 8877`；本验收使用 8899。
- 服务是真实 stdlib `ThreadingHTTPServer`，不是静态 HTML；所有核心结果来自真实后端运行。
- 不发起外部网络请求；模型推理只在授权本地/服务器环境执行。

## 数据导入

- 数据集/预测导入写入隔离工作区 `YJ_WORKSPACE`，源文件只读。
- 原始文件 SHA256 前后核对：40k、17,558 关系池、dev2 均 `input_unchanged=true`。
- 导入结果记录 `dataset_sha256`、`n_rows`、field roles；不覆盖原始文件。
- 路径限定在 `allowed_roots` / `data_roots` 内；dataset-row 读取同样经 `p14_workspace.get_dataset`。

## 插件与模型

- 可选粤鉴插件默认关闭；不配置真实模型时各阶段显式 `RULE_FALLBACK` / `HEURISTIC`，不伪装 `REAL_MODEL`。
- 关系模型必须显式 `label_order`，否则 `LABEL_ORDER_REQUIRED`；不自动推断标签顺序。
- 模型状态包含版本/SHA/实际方法；`model_dir` 存在不等于已真实运行。

## 口径与权限

- 公开候选扫描已通过（无个人绝对路径/内部地址/凭证）；公开发布仍需用户明确确认。
- 人工试用无真实参与者，记录 `BLOCKED_NO_REAL_PARTICIPANT`，不写入虚构反馈。
- 不声称完成外部安全审计或第三方渗透测试。
