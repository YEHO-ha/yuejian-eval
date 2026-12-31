# P13 开源许可与独立候选审计

状态：`PASS_FOR_PRIVATE_BETA_CANDIDATE`；公开发布仍需用户明确确认。

## 包内容

- wheel：`dist_p13/yuejian_eval-1.0.0b1-py3-none-any.whl`
- 大小：`1,233,739` B
- SHA256：`8f56e40c32191405f2ebe09ac92e8ca47920b4c9355459b911f9a33ae75ea930`
- 版本：package/Agent `1.0.0b1`；冻结引擎 `0.6.0rc1`
- 包内扫描：无个人绝对路径、无内部服务器地址、无账号/凭证；个人路径扫描命中仅 `tools/redact.py` 的通用脱敏自测样例，不含本机路径或用户目录依赖。

## 第三方与数据

| 对象 | 许可/状态 | 是否随包 |
|---|---|---|
| DTSNet 图像异常公式参考 | MIT，Copyright (c) 2025 Shuyuan Lin | 否，未随包权重 |
| MCINet 3DMatch 评估协议参考 | MIT | 否 |
| RAGTruth / RAGTruth_Eval | MIT，Copyright (c) 2023 Particle Media | 仅公开 50 行派生样例，无完整数据 |
| Open3D DemoICPPointClouds | 示例数据条款待核实 | 否 |
| 7-Scenes redkitchen | 非商业研究用途 | 否 |
| SUN3D | 许可未核实 | 否 |
| MVTec AD | 独立数据集条款 | 否 |
| 粤鉴AI 内部权重/数据/路径 | 不进入 clean candidate | 否 |

## 独立使用证据

- Windows：`pip install --no-index --no-deps --target` 安装 final wheel 成功；`agent 1.0.0b1` / `engine 0.6.0rc1`；真实数据诊断 50 行、10 条复核。
- Linux：`pip install --target` 安装 final wheel 成功；同样真实数据诊断通过。
- 包内无 `C:\Users\…`、`/data/audio/…`、内部服务器地址或凭证。
- 真实 Chrome UI 验收由独立 venv 的已安装 wheel 启动：三入口截图与 `click_trace.json` 在 `screenshots/`。

## 公开发布门

- `PUBLIC_RELEASE_PENDING_USER_CONFIRMATION`。
- 没有真实外部参与者，独立试用状态 `BLOCKED_NO_REAL_PARTICIPANT`。
- 不把 Beta 候选描述为已公开发布或已完成外部用户验证。
