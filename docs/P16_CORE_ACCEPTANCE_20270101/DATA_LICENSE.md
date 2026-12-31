# P16 数据与外部来源许可

状态：`PRIVATE_BETA_DATA_USE_ONLY`
公开再分发：`PUBLIC_RELEASE_PENDING_USER_CONFIRMATION`

## 1. 随包情况

`yuejian_eval-1.0.0b4` wheel **不包含**粤鉴内部数据、检查点权重、RAGTruth 200 行派生素材或服务器路径。wheel 内只含通用代码/工具/示例，不含内部真实样本。

## 2. 外部 RAGTruth

- 用途：P16-03 外部独立案例（公开英文测试集）。
- 上游：RAGTruth / RAGTruth_Eval；P15 许可审计记录为 MIT。
- 本轮派生：确定性 200 行，排除 P13 已用 50 个 id；只在本目录留作验收，不进入 wheel。
- 输入 SHA256：`bb604979f201b52030eec5c3eb2a92da9910e22afebdaa68e9aee851d6689c0a`。
- 公开再分发前：必须再次核对上游数据条款与引用要求，并由用户明确授权；本轮不对外分发。

## 3. 项目内部真实数据

| 数据 | 用途 | 是否随包 | 说明 |
|---|---|---|---|
| dev2 2,800 行 | P16-02 真实模型重算/验收 | 否 | 锁定项目数据，仅审计证据 |
| devN03v2 230 行 | claim-level 验收 | 否 | 锁定项目数据 |
| CFEVER relation pool 17,558 行 | 数据治理真实扫描 | 否 | 仅关系池审计 |
| d40k_v4_train 40,000 行 | 40k quick 扫描 | 否 | 原文件字节未改 |
| span_model_bio 870 行 | 字符 span 证据 | 否 | 既有真实 span 输出 |
| g25 检查点 | live smoke | 否 | 项目授权内部权重，不随 wheel |

## 4. 结论

- 数据许可状态：私有 Beta 验收可用；对外发布前逐项确认。
- 不声称拥有外部数据的再分发授权。
- 不把内部真实数据打包进候选 wheel。
