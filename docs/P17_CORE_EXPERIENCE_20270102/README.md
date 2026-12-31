# P17 核心体验整改

状态：`P17_CORE_EXPERIENCE_ACCEPTANCE_COMPLETED_WITH_BOUNDARIES`
候选版本：`1.0.0b5`（P16 `1.0.0b4` 基线保持不变）
日期：2027-01-02
主线：只收敛三个核心场景，不扩普通功能、不新增页面、不训练、不改变既有接口。

## 目录

| 文件 | 内容 |
|---|---|
| `ACCEPTANCE.md` | P17 验收总记录、P0 修复清单、真实模型 GUI 循环结果 |
| `VISUAL_FIXES.md` | 从 P16 九张截图发现并修复的 P0 视觉/交互缺陷 |
| `TUTORIAL.md` | 三篇教程：模型诊断 / 数据治理 / AI 可靠性核验 |
| `INSTALL_WINDOWS.md` | Windows 离线安装、一键启动、验收命令 |
| `INSTALL_LINUX.md` | Linux 离线安装、一键启动、验收命令 |
| `REAL_CASES.md` | 真实 dev2、s17/s29 与真实 G25 模型案例 |
| `EVIDENCE_CONSISTENCY.md` | 指标、方向、数据 SHA、wheel 哈希一致性 |
| `VERSION_HASH_LEDGER.json` | P17 wheel 与保留历史版本哈希台账 |
| `SYNC_EVIDENCE.json` | 私有同步、回读和证据路径 |
| `screenshots/` | 真实 Chrome 安装包 10 张截图 + `acceptance.json` + `layout_audit.json` + `visual_audit.json` |
| `windows_walkthrough/` | Windows 隔离 venv 安装包真实 Chrome 走查（9 张截图） |

## 唯一主验收口径

- 真实模型循环：远端 Linux 安装 `1.0.0b5`，注册 `g25s4500_s17`，UI 核验返回 `actual_method=REAL_NLI_MODEL`、`model_status=REAL_MODEL`、`score_type=RAW_MODEL_SCORE_UNCALIBRATED`；原始分数保留在高级详情。
- 真实数据：`docs/P15_PRODUCT_1.0.0b3/evidence/real/nat_tristate_dev2.jsonl`，2,800 行，SHA256 `36bbdd37a7cf7fd4df1e1755e5c784344166e5927648970908d9a2b4a730db9c`。
- 统计：s17→s29 修复 57、退化 63、净变化 -6；s17 独对 63、s29 独对 57；McNemar p `0.6482600518`。
- 自动化：`1442 tests OK (skipped=1)`；布局审计 48 项（6 页面 × 4 宽度，dark/light）全部 `overflow=false`。
- 视觉：本模型无图输入能力，不能声称逐张人工视觉通过；状态为 `VISUAL_DEFECTS_FIXED_PENDING_USER_CONFIRMATION`，需用户开图确认。

## 边界

- 自然粤语三态：`UNVERIFIED_NO_HUMAN_GOLD`，不把内集/白话/锁定集结果外推为自然粤语能力。
- 人工试用：`BLOCKED_NO_REAL_PARTICIPANT`；没有把规则/夹具/自动截图冒充真人使用。
- 公开 release：`PUBLIC_RELEASE_PENDING_USER_CONFIRMATION`；本包只做私有候选，不公开推送。
- 原始模型分：`RAW_MODEL_SCORE_UNCALIBRATED`，不是校准置信。
