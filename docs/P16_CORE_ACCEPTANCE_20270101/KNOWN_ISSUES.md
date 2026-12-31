# P16 已知问题与边界

状态：`KNOWN_BOUNDARIES_RECORDED`
原则：问题登记不阻塞候选上传，但不能把未完成项写成已通过。

## 1. 数据与语言

- 自然粤语三态没有独立人工 gold：`UNVERIFIED_NO_HUMAN_GOLD`；不宣称粤语三态达标。
- 真实 claim-level gold 来自锁定项目集，不是自然粤语开放域。
- 40k quick 扫描覆盖 `33.335%`，不是全量扫描；P15 deep 1.0 覆盖是有条件的历史证据，不能把 quick 当 deep。
- 关系池 has `uid`，b3 曾全量报 missing_id；b4 已修复。若使用 b3 旧包，该行为仍在。

## 2. 模型与分数

- 真实模型分数为 `RAW_MODEL_SCORE_UNCALIBRATED`；claim 层不能当已校准概率。
- supports recall `0.66875` 偏低；大量 supports 被降级 insufficient/refutes，需人工复核。
- span P `0.679` / R `1.0`：召回高但精确率有限，不能把 1.0 recall 当整体正确。
- s17/s29 同配方不同 seed；不能从单 seed 得出结论。

## 3. 产品与界面

- P16-05 的真实 Chrome 截图与 DOM/对比度/像素审计完成，但当前模型无视觉输入，逐张开图人工复核为 `VISUAL_REVIEW_BLOCKED_NO_VISION` / `HUMAN_REVIEW_REQUIRED`。
- 核心工作台以表格/文本为主；当前页面没有图表可视化，不能把图表数量 0 说成图表功能完成。
- 复核样本导出为当前页 100 条抽样；不是 9,036 条全量一键导出。
- Beta 候选不是公开发布版；安装/体验仍需人工确认。

## 4. 外部案例

- RAGTruth 是公开英文测试集，不是粤语/中文通用证据。
- 外部 200 行是从既有 artifacts 确定性选取，不是新训练/新模型。
- RAGTruth 上游许可按 P15 审计记录 MIT；公开再分发前仍需再次核对并获用户授权。

## 5. 发布与人工试用

- `PUBLIC_RELEASE_PENDING_USER_CONFIRMATION`：未获明确授权，不公开推送。
- `BLOCKED_NO_REAL_PARTICIPANT`：没有真实外部试用参与者，不冒充人工试用完成。
- 不新增普通功能、不扩大研究、不做未授权训练。
