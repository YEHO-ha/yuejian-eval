# 已知问题（KNOWN_ISSUES）

- 版本：0.6.0rc1（源码构建 `eeb9f9b`；R2.1 审计）
- 更新：2026-12-28

## 一、外部阻塞（不是代码缺陷）

| ID | 问题 | 影响 | 当前处理 |
|---|---|---|---|
| B-01 | 本地三分类无可用 checkpoint | `local-hf` 分类推理 BLOCKED | 不随机初始化、不 mock；等真实权重；研究资产（g25 等）不等于产品权重 |
| B-02 | OpenAI-compatible 无 endpoint/key | 真实远端推理 BLOCKED | 仅 dry-run/出网守卫；等用户配置环境变量 |
| B-03 | 真人试用（G3）未进行 | 无法给真实用户验收结论 | 准备测试包与反馈表；不模拟用户 |
| B-04 | 粤语三态正式合格仍为 0 | 不能宣称粤语达标 | 独立研究任务保留，不在本版本伪造 |

## 二、产品已知限制

| ID | 问题 | 严重度 | 说明 / 规避 |
|---|---|---|---|
| K-01 | 真实 Span 模型质量弱（char F1 0.2060） | 中 | 链路真实通，但精度未达标；不用于宣称模型能力；后续换模型/训练 |
| K-02 | 类别缺失时 macro-F1 可能为 null | 低 | 同时看 accuracy/micro-F1；文档已写明 |
| K-03 | CSV 嵌套 evidence 需 JSON 字符串列 | 低 | 优先用 JSONL；CSV 仅适合扁平字段 |
| K-04 | 前端分页/搜索，非数据库 | 低 | 10 万条以上属于未承诺规模；当前内测数据量足够 |
| K-05 | 历史索引为本地 JSON，不是并发数据库 | 低 | 单机 Studio 使用；不做多用户并发保证 |
| K-06 | Studio 仅绑定 127.0.0.1 | 设计限制 | 远程部署需自行反代并加认证；本版本不支持公网直开 |
| K-07 | 真实模型需另配 `YJ_MODEL_PYTHON` 与 torch/transformers | 中 | 缺配置时明确 BLOCKED；不会假跑 |
| K-08 | Linux 服务器无 DNS，pip 依赖需离线 | 环境限制 | wheel 无第三方依赖，`--no-deps` 本地安装通过 |
| K-09 | 文件级 wheel SHA 每次不同 | 说明项 | ZIP 时间戳；逐成员内容 SHA 一致，不宣称 bit-for-bit |
| K-10 | 未做 MSI/deb/rpm 系统安装器 | 低 | 当前交付 wheel + 文档，内测足够 |
| K-11 | 深色主题未覆盖打印样式 | 低 | 打印用浅色；后续补 print CSS |
| K-12 | Firefox/Safari 未逐像素验收 | 低 | 验收基线 Edge/Chromium |

## 三、本次已修复

| ID | 缺陷 | 修复 |
|---|---|---|
| FIX-01 | `spans: []` 与 `spans: null` 在 Diff 中被混同 | `studio_rc7.dataset_diff` 区分 None/[]，新增回归测试 |
| FIX-02 | ZIP 的 manifest/report/run.log/preds.jsonl 可能带敏感样式文本 | R2.1 使用 ZIP_DEFLATED；解压逐成员扫描；`run.params` 递归脱敏；自由文本/JSON/key=value/常见 Token 格式统一安全网；SHA256SUMS 对全部成员重算 |
| FIX-03 | 无设置/帮助页 | 新增 `⚙️ 设置与帮助` 页与 `/api/settings` |
| FIX-04 | 数据集/历史/推理表无前端分页 | 增加搜索、筛选、每页 15 条分页 |
| FIX-05 | 源码树 `--list-tools` 因包名不同报错 | source fallback `import tools as yuejian_tools` |

## 四、发布判断

- 内部试用：**可以**（离线、本机、功能闭环完整）。
- 公开发布：**不可以**，需 B-01～B-04 至少明确处理策略，且发布门禁仍为 **CONDITIONAL PASS**。
- 不得把本版本描述为“模型达标”“粤语达标”“全面超越”或“正式 PASS”。
