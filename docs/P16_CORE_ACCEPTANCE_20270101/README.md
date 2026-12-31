# P16 核心产品验收与真实科研应用验证

状态：`P16_CORE_BETA_ACCEPTANCE_COMPLETED_WITH_BOUNDARIES`
候选版本：`1.0.0b4`（2027-01-01）
公开状态：`PUBLIC_RELEASE_PENDING_USER_CONFIRMATION`
人工试用：`BLOCKED_NO_REAL_PARTICIPANT`

本轮不增加普通功能、不扩展研究、不训练新权重。P16 只做三件事：用真实粤鉴AI数据和检查点验收三个核心工作台；用外部 RAGTruth 数据做独立泛化案例；对 P15 修复做持出样本正确性复核并修复发现的实际缺陷。

## 一页结论

| 子任务 | 结论 | 主要证据 |
|---|---|---|
| P16-01 同步 P15 源码/wheel 到私有仓 | PASS | `SYNC_EVIDENCE.json`；远端 readback `96bd112a`/`83f72aec`；P15 wheel `fdcdb...a887` |
| P16-02 真实粤鉴AI深度案例 | PASS | dev2 2,800 行；s17 acc `84.43%` / F1 `81.72%`；s29 acc `84.21%` / F1 `81.55%`；真实 g25 live smoke 20/20 为 REAL_NLI_MODEL；关系池 17,558 行缺 id 0；40k quick 40,000 行缺 id 0 |
| P16-03 外部独立案例 | PASS | RAGTruth 200 行（排除 P13 50 id）；factcg acc `78.0%` / F1 `66.25%`；lettuce v2 acc `75.0%` / F1 `62.97%`；导入/评测/诊断/复核导出全走真实 HTTP API |
| P16-04 持出正确性复核 | PASS | `correctness_holdout.json` 11/11；发现并修复 3 个实际缺陷（uid 缺 id、非法 gold 被计为有效、实体前缀高重合误判 support） |
| P16-05 安装包真实 Chrome 体验 | PARTIAL / VISUAL_REVIEW_BLOCKED | 9 张真实 Chrome 截图、DOM trace、像素审计、dark/light 对比度；本模型无图像输入，逐张人工视觉复核 `HUMAN_REVIEW_REQUIRED` |
| P16-06 冻结/文档/许可/安全/回滚 | PASS（待用户公开发布确认） | 本目录文档 + b4 wheel `982b67...213fb`；P13/P14/P15 轮子保留 |

## 版本与测试

- 实际修复触发唯一新版本：`1.0.0b4`；b3 仍为 P15 历史候选，不覆盖。
- wheel：`dist_p16/yuejian_eval-1.0.0b4-py3-none-any.whl`
- 大小：`1,291,776` B
- SHA256：`9df66771c4fac52167a72ef9e220c4900b5f4b57f737a289a9247f4a257ad87a`
- 源码测试：`1437 tests OK (skipped=1)`；其中新增 `test_p16_regressions.py` 3 条。
- 包内扫描：个人绝对路径、内部服务器地址、凭证命中 `0`。
- 未训练任何模型；s17/s29 是同一配方不同随机种子，只作稳定性比较，不作架构优越性结论。

## 证据索引

- `ACCEPTANCE.md`：逐条验收与边界。
- `REAL_YUEJIAN_CASE.md`：真实粤鉴AI案例。
- `REAL_EXTERNAL_CASE.md`：外部 RAGTruth 案例。
- `CORRECTNESS_HOLDOUT.md`：11 项持出正确性检查与 3 个缺陷修复。
- `UX_AUDIT.md`：真实 Chrome 截图、对比度、字体、表格、反馈与视觉复核状态。
- `MODEL_CAPABILITY.md`：真实模型能力与不宣称项。
- `KNOWN_ISSUES.md`：已知限制。
- `DATA_LICENSE.md` / `LICENSE_AUDIT.md` / `SECURITY_REPORT.md` / `ROLLBACK.md`。
- `TUTORIAL.md` / `PLUGIN_TUTORIAL.md`。
- `VERSION_HASH_LEDGER.json`：各候选轮子台账。
- `evidence/yuejian/`：真实案例原始证据。
- `evidence/external/`：外部案例原始证据与 manifest。
- `evidence/correctness_holdout.json`：持出复核明细。
- `screenshots/`：9 张真实 Chrome 截图、trace、像素审计。

## 边界

1. 自然粤语没有独立人工 gold，三态达标仍为 `UNVERIFIED_NO_HUMAN_GOLD`；不把内部锁定集写成自然粤语能力。
2. 真实模型分数是 `RAW_MODEL_SCORE_UNCALIBRATED`；不能称概率校准完成。
3. 规则层是 `RULE_HEURISTIC`，不冒充训练模型概率。
4. 外部 RAGTruth 是公开英文测试数据，不是粤语，也不是粤鉴模型结果。
5. 本模型无法读取图片；P16-05 的真实视觉逐张开图复核为 `VISUAL_REVIEW_BLOCKED_NO_VISION`，需要人工视觉验收。
6. 未获用户明确授权前不公开发布；人工试用仍 `BLOCKED_NO_REAL_PARTICIPANT`。
