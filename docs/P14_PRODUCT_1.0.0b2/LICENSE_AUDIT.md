# P14 开源许可与独立候选审计

状态：`PASS_FOR_PRIVATE_BETA_CANDIDATE`；公开发布仍需用户明确确认。

## 包内容

- wheel：`dist_p14/yuejian_eval-1.0.0b2-py3-none-any.whl`
- 大小：`1,265,680` B
- SHA256：`b8cc75e7f0742a0f9bbd5ffce850115050244358922e35249e5a061e35d510b4`
- 版本：package/Agent `1.0.0b2`；冻结引擎 `0.6.0rc1`
- 包内文件：`288` 个；含 `agent/studio_p14_ui.py`、`agent/claim_verify.py`、`agent/claim_extract.py`、`agent/qualifier.py` 等 P14 模块。
- 包内扫描：无个人绝对路径、无内部服务器地址、无账号/凭证。扫描命中仅 `yuejian_tools/redact.py` 的通用脱敏自测样例（`C:\Users\bob\...`），不是本机路径或用户目录依赖。

## 第三方与数据

| 对象 | 许可/状态 | 是否随包 |
|---|---|---|
| DTSNet 图像异常公式参考 | MIT，Copyright (c) 2025 Shuyuan Lin | 否，未随包权重 |
| MCINet 3DMatch 评估协议参考 | MIT | 否 |
| RAGTruth / RAGTruth_Eval | MIT，Copyright (c) 2023 Particle Media | 仅 P13 公开 50 行派生样例，无完整数据 |
| Open3D DemoICPPointClouds | 示例数据条款待核实 | 否 |
| 7-Scenes redkitchen | 非商业研究用途 | 否 |
| SUN3D | 许可未核实 | 否 |
| MVTec AD | 独立数据集条款 | 否 |
| 粤鉴AI 内部权重/数据/路径 | 不进入 clean candidate | 否 |
| P14 demo 数据 | 项目自造 12 行合成演示 | 仅 docs/demo_workspace，不进入 wheel |

## 独立使用证据

- Windows clean venv：安装 P14 wheel 成功；`agent.__version__ == 1.0.0b2`；真实 12 行数据诊断通过。
- Linux `pip install --target`：安装 P14 wheel 成功；`http_check_linux.json` 8 步真实 HTTP/API 全部 `COMPLETED`。
- 真实 Chrome UI 验收：7 张截图与 `acceptance.json`，全部步骤 `COMPLETED`；页面由真实 Studio handler 提供，不是 HTML 模拟。
- 包内无 `C:\Users\…`（除通用脱敏自测样例）、`/data/audio/…`、内部服务器地址或凭证。

## 公开发布门

- `PUBLIC_RELEASE_PENDING_USER_CONFIRMATION`。
- 没有真实外部参与者，独立试用状态 `BLOCKED_NO_REAL_PARTICIPANT`。
- 不把 Beta 候选描述为已公开发布或已完成外部用户验证。
