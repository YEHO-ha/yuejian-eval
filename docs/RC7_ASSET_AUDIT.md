# RC7 源码与交付审计（Sprint 0 / Issue #2 §1.1）

日期：2026-12-28 · 分支：`work/rc7-product-ux` · 基线 commit：`de4086e`

## 1. 唯一真实源码与 canonical commit

- 唯一源码仓库：`C:\Users\YEHO\Documents\ChatGPT\粤鉴AI\yuejian-eval`（`origin = https://github.com/YEHO-ha/yuejian-eval.git`，私有）。
- canonical commit：**`de4086e15d293110aa6e3c2801c0a1f23bb73194`**，与 RC6 `_mvp_rc6/COMMIT.txt` / `CANONICAL.txt` 记录一致。
- 审计时状态：`de4086e` 仅存在于本地分支 `work/r727-studio`，**远端 refs 中原本不可达**；远端 `main = 1752b864…`。已在本轮把该 commit 以分支 + `rc6-canonical-de4086e` 标签推送到 origin（见文末推送结果），修复可追溯性。
- 仓库含 372 个提交历史；`git bundle`（`yuejian-eval-full-de4086e.bundle`）与 source zip（`yuejian-eval-0.5.98-src-de4086e.zip`，sha `c5ea3ba2…`）均来自同一 commit。

## 2. 名称与目录关系（消除 yuejian-ai / yuejian-eval 混淆）

| 名称 | 实际是什么 | 发行物 |
|---|---|---|
| **yuejian-eval** | Python 项目/包名（`pyproject.toml: name="yuejian-eval", version="0.5.98"`） | wheel `yuejian_eval-0.5.98-py3-none-any.whl` |
| `yuejian_eval.py` + `yuejian_tools` | 评测引擎（CLI/SDK）与工具包（Studio=其一） | 打进上面的 wheel |
| **yuejian-ai** | GitHub 仓库命名空间/问题区（`YEHO-ha/yuejian-ai`）与产品名，**不是**一个可安装的 Python 发行物 | 承载 Issue、发布工件目录 |

> 结论：不存在两个相互竞争的 Python 包。`yuejian-ai` 是产品/仓名，`yuejian-eval` 是唯一可安装包；RC6 的 Eval wheel 就是本仓库产物。工作区根目录没有 `pyproject.toml`（Issue 中“根目录 pyproject 名不同”实为把 workspace 根当成了项目根；项目根在 `yuejian-eval/`）。

## 3. 可重建性与 wheel 验证

构建命令（canonical 干净树）：
```
git -c core.autocrlf=false -c core.eol=lf archive --format=zip -o src.zip de4086e
# 解压后
<py312> -m pip wheel . --no-deps --no-build-isolation -w dist
```
- Python 3.12.14（本机 DSH 运行时），生成 `yuejian_eval-0.5.98-py3-none-any.whl`，**914,527 B**，sha `cfcc20d8…2849b`。
- RC6 发布 wheel：`107fae2c3b4b51a57857c1006d8d7ef299fa26b28472664114087e7f9bf61428`，914,632 B。
- **文件级比对**：两 wheel 均 169 个成员，名称集合完全一致（onlyA/onlyB 为空）；**全部 `.py` 逐字节一致**；仅 **22 个文本/数据文件**（demo/span_w02/canto_legal/data README/LICENSE 等）不同，经核对差异**仅为 CRLF↔LF 换行**，归一化后字节完全相同。
- 因此字节 SHA 不同可解释为：换行差异 + zip 内时间戳（wheel 非可复现构建）；**源码可复现**（内容等价），不能声称“字节级同 SHA”。
- 若首次用 crlf=true 导出的构建会把 147 个文件写成 CRLF（已实测并排除）。

## 4. RC6 文档矛盾 → 更正表（本轮不改写 RC6 目录，遵守“RC6 稳定基线不覆盖”）

| 文件 | 旧（矛盾/过期） | 应为（与证据一致） |
|---|---|---|
| `ACCEPTANCE_REPORT_RC6.md` / `evidence_g2/G2_EVIDENCE.md` | G2 PASS（真机 Edge/Win11，截图 `evidence_g2/shot_01_window.png`） | ✅ 保持 PASS（权威） |
| `REAL_DEVICE_ACCEPTANCE.md` | 仍写 “G2 浏览器 NOT VERIFIED” | 改为 “G2 已 PASS（真机 Windows 11 + Microsoft Edge，截图 evidence_g2/shot_01_window.png）” |
| `ACCEPTANCE.md` | 仍写 “真实浏览器 NOT VERIFIED” | 同上，G2=PASS；G3=BLOCKED |
| `PACKAGE_INDEX.md` | 声称 “G2 截图未包含” | 更正：RC6 目录**已含** `evidence_g2/shot_01_window.png`（2062×1118） |

> 状态声明（G0–G4）：G0 ✅ / G1 ✅ / **G2 ✅ PASS（真机证据）** / G3 ⛔ BLOCKED（仍缺两名真人）/ G4 ✅。**G3 绝不因文档合并而改为 PASS。**

## 5. 远端可达性结论

- 推送 `work/rc7-product-ux` 与 tag `rc6-canonical-de4086e` 到 `origin`（私有）；推送前移除 `HTTPS_PROXY/HTTP_PROXY`。结果见 `docs/RC7_TEST_REPORT.md` 与 Issue 回执。
