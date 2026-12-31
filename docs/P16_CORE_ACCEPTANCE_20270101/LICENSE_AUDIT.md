# P16 包内容与许可审计

状态：`PASS_FOR_PRIVATE_BETA_CANDIDATE`
公开发布：`PUBLIC_RELEASE_PENDING_USER_CONFIRMATION`

## 1. 候选包

- wheel：`dist_p16/yuejian_eval-1.0.0b4-py3-none-any.whl`
- 大小：`1,291,776` B
- SHA256：`9df66771c4fac52167a72ef9e220c4900b5f4b57f737a289a9247f4a257ad87a`
- package/Agent：`1.0.0b4`；冻结引擎：`0.6.0rc1`
- wheel 内文件：`293` 个
- 扫描：`C:\Users\YEHO`、`/data/audio/yehaochuan`、`120.77.235.23`、私有 key 模式命中 `0`；无账号/凭证。
- 源码全量测试：`1437 tests OK (skipped=1)`。

## 2. 依赖与第三方

| 对象 | 许可/状态 | 随包 |
|---|---|---|
| DTSNet 图像异常公式参考 | MIT | 否 |
| MCINet 3DMatch 协议参考 | MIT | 否 |
| RAGTruth / RAGTruth_Eval | MIT（P15 审计记录） | 否，仅 P16 外部 200 行验收样本，不进 wheel |
| Open3D DemoICPPointClouds | 示例数据条款待核实 | 否 |
| 7-Scenes / SUN3D / MVTec AD | 各自研究/商业条款待核实 | 否 |
| 粤鉴内部权重/数据/服务器路径 | 项目授权内部资产 | 否 |
| g25 检查点、span_model_bio | 项目授权内部权重 | 否，仅服务器推理 |

## 3. 历史候选保留

- P13 b1：`1,233,739` B，SHA256 `8f56e40c32191405f2ebe09ac92e8ca47920b4c9355459b911f9a33ae75ea930`
- P14 b2：`1,265,680` B，SHA256 `b8cc75e7f0742a0f9bbd5ffce850115050244358922e35249e5a061e35d510b4`
- P15 b3：`1,291,301` B，SHA256 `fdcdb174c36ac097b5a8db7e45e7471d7db47c53c4eda3cfba8184317afce887`
- P16 b4：`1,291,776` B，SHA256 `9df66771c4fac52167a72ef9e220c4900b5f4b57f737a289a9247f4a257ad87a`

P13/P14/P15 目录和轮子保持原样，不覆盖历史。

## 4. 检查

- b4 为实际缺陷修复版本，不是版本号重建。
- wheel 离线安装成功；真实 Chrome / HTTP API 使用安装后的 b4。
- 包内不含个人绝对路径、内部服务器地址、凭证。
- 公开发布仍需用户明确确认。
