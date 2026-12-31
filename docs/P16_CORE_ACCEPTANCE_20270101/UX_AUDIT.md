# P16-05 安装包真实 Chrome 体验检查

状态：`PARTIAL` / `VISUAL_REVIEW_BLOCKED_NO_VISION`
证据：`screenshots/acceptance.json`、`screenshots/visual_audit.json`、9 张 PNG

## 1. 实际的浏览器与安装包

- 安装包：`1.0.0b4`，用 `pip install --target _p16_target_b4` 安装后启动真实 `agent.studio_server`。
- 浏览器：真实 Google Chrome，CDP 驱动，`--headless=new`，1600×1100，独立临时 profile。
- 非静态 HTML 截图：通过真实页面点击、真实文件上传、真实 API 请求生成。

## 2. 连续截图与流程

| 截图 | 流程 | 观察点 |
|---|---|---|
| `01_home_dark.png` | 首页 | 14 pages、4 个主导航入口、三核心入口在导航中 |
| `02_dataset_import_dark.png` | 导入真实 dev2 数据集 | 上传状态 `已导入` |
| `03_data_governance_dark.png` | 数据治理 quick | 问题总数、表格/分页、扫描覆盖 |
| `04_prediction_import_dark.png` | 导入 s17/s29 真实预测并评测 | 两个 prediction 完成 |
| `05_model_diagnostics_dark.png` | 两模型诊断 | 比较协议、逐类指标、错误切片 |
| `06_claim_check_dark.png` | claim/evidence 核验 | claim 层结果与 actual_method |
| `06b_yuejian_pipeline_dark.png` | 粤鉴专用流水线 | 规则回退标识、模型状态、阶段状态 |
| `07_review_queue_dark.png` | 复核队列 | 原始行定位、问题统计 |
| `08_home_light.png` | light theme | 主题切换后首页 |

## 3. DOM/视觉量化

- 页面规模：`pages=14`、主导航 `4`、表格 `8`、图表容器 `0`（当前核心工作台用表格/文本呈现；没有把空图表当图表能力）、反馈消息 `7`。
- 字体：body `14px`；字体族 `system-ui, "Segoe UI", "Microsoft YaHei", sans-serif`；未发现固定像素小到不可读的主文本。
- Dark 对比度：body `16.08:1`、box `13.00:1`、input `14.96:1`、primary button `8.81:1`、message `10.72:1`。
- Light 对比度：body `15.36:1`、box `16.50:1`、input `16.50:1`、primary button `5.93:1`、message `7.26:1`。
- 所有采样对比度均高于 WCAG AA 4.5:1；dark/light 均有非空反馈消息。
- 像素审计：9/9 张图尺寸 `1582×1004`；dark 均值亮度 29.9–42.4，light 均值 247.9；无全黑/全白屏。`visual_audit.json` 记录每张的 white/black fraction。

## 4. 逐张人工视觉复核状态

- 当前模型没有图像输入能力：`read_image` 返回 `model "deepseek-v4.1-flash-1017" does not declare image input`。
- 因此：`VISUAL_REVIEW_BLOCKED_NO_VISION`，`HUMAN_REVIEW_REQUIRED`。
- 已做的不是人工视觉验收，而是真实 Chrome 截图 + DOM/对比度/像素审计；**不能替代人工逐张开图**。
- 请人工按上表 9 张逐张确认：文字截断、布局遮挡、表格可读性、按钮反馈、light/dark 一致性、样本详情/反馈是否真实可操作。

## 5. 未新增页面

- P16 不新增普通页面、不扩功能；保留 P15 全部既有页面。
- 三核心工作台仍是：模型诊断、数据治理、AI 可靠性核验；高级旧页面保持可访问但不作为新增成果。
