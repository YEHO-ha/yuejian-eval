# RC7 功能测试报告（第一轮）

日期：2026-12-28 · 分支 `work/rc7-product-ux` · 基线 `de4086e`

## 1. 回归总览
- 全量测试：**1129 tests OK**（`python -m unittest discover -p "test_*.py"`），耗时约 46s，退出码 0。
- 新增专项：`test_studio_rc7.py` **6/6 PASS**：
  - 5+ 类错误逐行定位（缺列 / 重复 id / 非法标签 / 预测 id 不匹配 / Span 越界 / Span 文本不匹配）
  - 质量报告（行数、空值率、重复、标签分布）
  - 映射自动识别（含置信度/理由）
  - **Span CSV 回读**：明细行数=样本数、gold_spans JSON 原样还原、summary F1≈0.8676、坐标口径字符串
  - 任务(job) 进度/结果/取消接口
  - 数据集 版本/SHA/样本数/复制(version+1,parent)/删除保护(force)/原始上传保留；历史 搜索/复制配置/重跑/删除
- 浏览器/DOM：
  - `test_studio_browser_server` 真实 Chromium/Edge `--dump-dom`：`SELFTEST {ok:true,task:span,f1≈0.8676,rows>30,hl>0,detail>0}` ✅
  - `test_studio_dom_server` Node DOM 垫片交互 ✅

## 2. 功能矩阵（A–E 对 Issue #2）
| 区块 | 状态 | 落点 |
|---|---|---|
| A 源码审计 | ✅ | `docs/RC7_ASSET_AUDIT.md`；canonical 可达、wheel 内容复现、名称关系、RC6 文档更正表 |
| B 首页/导入 | ✅ | 3 步引导+内置样例；5 步导入向导（选择/预览/映射/校验/确认）；逐行错误；质量报告 |
| C 工作台 | ✅ | 统一任务卡（分类/Span/baseline 可用；抽取/检索/RAG 明确“规划中”不可点）；真实 job 进度+阶段+样本数+错误数+取消 |
| D 诊断 | ✅ | 混淆矩阵、per-class P/R/F1、micro/weighted、FP/FN/clean 过滤、字符级高亮（codepoint [start,end)）、**Span CSV 明细+汇总**、四态对比 |
| E 实验管理 | ✅ | 历史搜索/任务/数据集/状态/日期筛选、详情、复制配置、重跑、删除、清空确认；数据集 版本/SHA/来源/复制/删除保护/原始上传保留 |
| 指标定义 | 未改变 | 指标仍全部来自 `yuejian_eval` 引擎（`span_backend.char_span_prf` 等），UI 不重算 |
| 假实现 | 无 | 未实现模块为 disabled “规划中”，无 mock 结果 |

## 3. UI 截图（真机 Edge / Windows 11）
- 优化前：`rc7_shots/before_home.png`（RC6 home，2062×1118）
- 优化后首页：`rc7_shots/after_home.png`（972×938，stddev 62.9）
- 优化后结果页：`rc7_shots/after_results.png`（972×938，stddev 102.7；`?selftest=1` 自动跑 Span 并渲染结果）
（路径：`C:\Users\YEHO\Documents\ChatGPT\粤鉴AI\_mvp_outside\rc7_shots\`）

## 4. 兼容性/回滚
- CLI/SDK：全量 1129 测试含既有 CLI/SDK 用例，全绿；未改 `yuejian_eval.py` 指标逻辑（仅新增字段：`micro_f1/weighted_f1/confusion/per_sample`）。
- 回滚点：见 `docs/RC7_KNOWN_ISSUES_ROLLBACK.md`（按 commit 回退，RC6 wheel 未动）。


## 5. 本轮提交与远端（可追溯性）
- 分支：`work/rc7-product-ux` → 远端 `refs/heads/work/rc7-product-ux` = `7c52b84`
- canonical 基线：`de4086e15d293110aa6e3c2801c0a1f23bb73194` → 远端 `refs/tags/rc6-canonical`（已推送，原始不可达问题修复）
- 功能提交：
  - `0664443` feat(data): RC7 validation/quality/mapping + Span CSV 模块
  - `d8f6849` feat(ui): RC7 Studio SPA
  - `4c6d899` feat(studio): RC7 API 接线 + tests
  - `a1fbb63` docs: RC7 audit/test/known-issues/next
  - `7c52b84` docs(assets): RC7 screenshots
