# P16 安全报告

状态：`PASS_FOR_PRIVATE_BETA_CANDIDATE`
公开：`PUBLIC_RELEASE_PENDING_USER_CONFIRMATION`

## 1. 运行边界

- Studio 默认绑定 `127.0.0.1`，不监听公网；没有内置远程账号/密码。
- 外部插件默认关闭、独立安装；启用需显式授权（`allow_execution=True` 或 trust-store `approved:true`），在独立 worker 进程运行，带超时/POSIX 资源限制。
- 模型/数据只通过用户工作区导入；导入文件有格式与大小上限；源文件只读，不原地改写。
- 不把 SHA256 当沙箱；哈希只证明文件身份。

## 2. 包内扫描

- wheel：`dist_p16/yuejian_eval-1.0.0b4-py3-none-any.whl`
- 文件数 `293`；扫描 `C:\Users\YEHO`、`/data/audio/yehaochuan`、`120.77.235.23`、`BEGIN ... PRIVATE KEY`：命中 `0`。
- 无账号、token、cookie、数据库密码写入包内。
- 服务器真实权重和真实数据未打包，仅通过授权环境推理。

## 3. 外部案例安全

- RAGTruth 200 行只在本目录作验收，不随 wheel。
- 外部 API 调用在临时隔离 workspace 中完成；导入 dataset/prediction 不改源文件。
- `claim_check` 外部文本返回 `RULE_HEURISTIC`/`confidence=null`，不伪造模型概率。

## 4. 待人类确认

- P16-05 的逐张截图视觉复核 `VISUAL_REVIEW_BLOCKED_NO_VISION`；需人工确认布局、文字截断、反馈可读。
- 公开分发前再次做许可证/依赖审计与发布授权。
- 人工试用 `BLOCKED_NO_REAL_PARTICIPANT`，不冒充真实外部安全试用已完成。
