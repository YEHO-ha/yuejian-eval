# P15 开源许可、第三方数据与包内扫描

状态：`PASS_FOR_PRIVATE_BETA_CANDIDATE`；公开发布仍需用户明确确认。

## 包内容

- wheel：`dist_p15/yuejian_eval-1.0.0b3-py3-none-any.whl`
- 大小：`1,291,301` B
- SHA256：`fdcdb174c36ac097b5a8db7e45e7471d7db47c53c4eda3cfba8184317afce887`
- 版本：package/Agent `1.0.0b3`；冻结引擎 `0.6.0rc1`
- 包内文件：`293` 个；含 P15 新增 `agent/eval_alignment.py`、`agent/claim_semantics.py`、`agent/yuejian_config.py`、`agent/yuejian_pipeline.py`、`agent/studio_p15_ui.py`。
- 包内扫描：`C:\Users\YEHO`、`/data/audio/yehaochuan`、内部服务器地址命中 `0`；无账号/凭证。

## 第三方与数据

| 对象 | 许可/状态 | 是否随包 |
|---|---|---|
| DTSNet 图像异常公式参考 | MIT | 否，未随包权重 |
| MCINet 3DMatch 协议参考 | MIT | 否 |
| RAGTruth / RAGTruth_Eval | MIT | 仅 P13/P15 证据目录的 50 行派生样例，不进入 wheel |
| Open3D DemoICPPointClouds | 示例数据条款待核实 | 否 |
| 7-Scenes / SUN3D / MVTec AD | 各自研究/商业条款未统一核实 | 否 |
| 粤鉴AI 内部权重/数据/服务器路径 | 不进入 clean candidate | 否 |
| g25 检查点、span_model_bio | 项目授权内部权重 | 否，仅在服务器推理，不随 wheel |
| P15 真实证据（dev2/devN03v2/yue_misattr/40k/关系池） | 项目内部数据，仅供审计证据 | 否，不进入 wheel |

## 独立安装证据

- Windows `pip install --target`：安装成功；bootstrap 版本 `1.0.0b3`；HTTP/API 11 步 `COMPLETED`。
- Linux `pip install --target`：同 wheel 安装成功；HTTP/API 11 步 `COMPLETED`。
- 真实 Chrome：8 张截图与 `screenshots/acceptance.json`，页面由真实 Studio handler 提供。
- 包内不含个人绝对路径、内部服务器地址或凭证。

## 公开发布门

- `PUBLIC_RELEASE_PENDING_USER_CONFIRMATION`。
- 人工试用 `BLOCKED_NO_REAL_PARTICIPANT`。
- 不把 Beta 候选描述为已公开发布或已完成外部用户验证。
