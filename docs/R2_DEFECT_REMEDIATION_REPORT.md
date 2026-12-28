# R2 缺陷整改报告（R2_DEFECT_REMEDIATION_REPORT）

- 版本：0.6.0rc1
- R2 代码提交：`eeb9f9b644c6f803a7a7a7e54852f14cafbe60be`
- 上一质量审计提交：`28ef78d`
- 全量回归：**1165 / 1165 tests OK**（ZIP 安全 3 + 文档一致性 5）
- R2.1：ZIP 安全测试改为 ZIP_DEFLATED + 逐成员解压扫描；文档一致性扩充分组检查，仍保持 1165 总量。
- 结论：修复完成；仍为 **CONDITIONAL PASS**，四项外部阻塞未解除。

## 一、本轮修复清单

| 编号 | 缺陷/风险 | 修复 | 验证 |
|---|---|---|---|
| R2-01 | `run.log` 的结构化 params 只做字符串级过滤，`api_key/token/password/authorization` 的值可能残留 | 打包前对 `run.params` 递归 `_sanitize_obj`；ZIP 全部文本文件再做一次 `_sanitize_files` | 专用 `test_zip_security_r2.py`：6 类敏感键 + 普通字符串 + 常见 Token 格式 + 数据集名；ZIP 字节扫描全部通过 |
| R2-02 | manifest/metrics/report/errors.csv/run.log 脱敏入口不统一 | 统一最终安全网 `_sanitize_files(files, run)`，所有文本 artifact 出 ZIP 前统一处理 | 逐文件字节检查；ZIP 仍可独立解压，SHA256SUMS 全部匹配 |
| R2-03 | FEATURE_ACCEPTANCE_MATRIX 的 40 项状态与汇总不一致 | 修正 F-10 状态单元格；汇总明确 40 项 = 38 PASS / 2 BLOCKED / 0 PARTIAL；解释 40 项检查 vs 15 类产品功能 | `test_release_consistency_r2.py` 解析 F-01..F-40 并断言 |
| R2-04 | 发布溯源分散 | 新增 R2 报告、门禁、交付清单，统一记录代码/文档/门禁/SHA/tag 链 | 最终 `FINAL_DELIVERY_CHECKLIST.md` 与 `RELEASE_SHA256.txt` |
| R2-05 | Linux 安装只有 `--system-site-packages` 方案 | 新增严格隔离 venv（`--without-pip` + 本地 bootstrap pip，不继承系统 site-packages），安装通过 | Linux strict venv：CLI/SDK total=36 / macro=.971014；Studio health ok |
| R2-06 | UI 深色首页/工作台/推理页、空/错状态截图缺失 | 用真实 Edge + Playwright 实际点击 `#themeBtn`，补齐 6 张深色、2 张空状态、1 张错误状态截图 | 主题 `light` → 深色（移除 `body.light`）；空数据/错误文案见 UI 报告 |
| R2-07 | 安装包未验证是否依赖开发机源码 | 在独立目录用干净 venv 导入并打印 `yuejian_eval.__file__` 位于 venv site-packages | Windows/Linux 均通过 |

## 二、修复前后行为

### ZIP 脱敏

- 修复前风险：`run.log` 中 `json.dumps(run.params)` 后仅匹配 `sk-`/Bearer，若参数键为 `api_key/token/password/authorization`，值可能原样写入。
- 修复后：`run.params` 递归命中敏感键即替换；所有文本 artifact 最后统一扫描：
  - 敏感键：`api_key/access_token/auth_token/token/secret/password/passwd/authorization/credential`
  - 值模式：`sk-...`、`ghp_...`、`github_pat_...`、`AKIA...`、`xox...`、`Bearer ...`、JWT `eyJ...`
  - `key=value` / `key: value` 形式也替换 value。
- ZIP 仍保留完整文件结构，`SHA256SUMS.txt` 可复核，`per_sample.csv` 样本数正确。

### 文档一致性

- 40 项：38 PASS / 2 BLOCKED（F-25 本地三分类、F-26 OpenAI 真实端点）/ 0 PARTIAL。
- 15 类产品功能：14 PASS / 1 PARTIAL（Model Adapter 类包含 F-25/F-26 外部阻塞）。
- 明确写入“40 项检查 ≠ 15 类功能”，不再把 F-03 的使用限制误计为 PARTIAL。

## 三、构建与安装

| 项 | 结果 |
|---|---|
| R2 三次构建（同代码提交 `eeb9f9b`） | 均 949,020 B、173 成员、逐成员 SHA 一致（diff=[]） |
| Windows 全新 venv | 安装 rc=0；CLI 0.6.0rc1 / SDK total=36 / Studio 完整流程通过 |
| Linux 严格隔离 venv | 安装 rc=0；CLI/SDK total=36 / Studio health ok |
| 安装后真实本地 Span | 30/30 completed（质量弱 F1 .2060，不宣称精度） |

## 四、边界

- 本轮不修改任何评测指标定义。
- RC6 `de4086e` / `_mvp_rc6/` 未覆盖。
- 本地三分类、OpenAI 真实端点、真人试用、粤语三态正式合格仍 **BLOCKED**。
- 没有创建正式公开 Release；仅私有交付目录。

## 五、最终结论

R2 整改完成，测试全部通过；产品可交付内部试用。公开发布仍未获授权，发布结论不升级。
