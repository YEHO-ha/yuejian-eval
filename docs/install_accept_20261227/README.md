# 0.5.88 独立安装运行验收（verify_install 全绿）｜2026-12-27（r627）

> 直接在当前源码树跑官方验收 `verify_install.py`（**建 wheel → 装全新临时 --target（no-deps）→ 只从已装副本运行**，源码树不在 sys.path）。这是"可独立安装运行"这条软件硬验收的**实证**（真执行，非报告）。环境：Windows，bundled Python 3.12.14，离线。

## 结果（`ok=true`, exit 0，12 步全过）
| 步骤 | 结果 |
|---|---|
| build wheel | rc0 · `yuejian_eval-0.5.88-py3-none-any.whl` 882953B · sha256 `e116b63e…` |
| install --target (no-deps) | rc0 |
| **import_from_site** | rc0 · `yuejian_eval.py` 落在**临时 site**（`…\yj_install_…\site\`，**非仓库**）→ 隔离成立 |
| demo | rc0 · 生成 `review.html` · **self_contained=true, bad_refs=[]** |
| check_examples | rc0 · ok |
| external_cli（外部文件评分） | rc0 · total=36 |
| backend_cli（registry 后端 offline mock） | rc0 · total=36 · coverage=1.0 |
| preflight_cli | rc0 · all_pass=true |
| repro_audit_cli | rc0 · all_match=true |
| shortcut_auto_cli | rc0 · risk=num_mismatch；cues 命中 |
| error_decomp_cli | rc0 · n=3 / total_errors=2 |
| ab_seeds_cli | rc0 · n=40 · verdict=significant |

## 诚实说明
- 本次 wheel sha `e116b63e…` 与 dist_e2e 归档的 `8f89cfad…` **不同**——已知特性：wheel 含构建时间戳，**同源码两次构建 sha 不同**（内容同源，非改动）。
- 本轮无代码改动（仅文档增补），此为**回归性**独立安装验收：证明当前树仍可干净安装并离线运行。
- 非能力宣称；`shortcut_auto` 的 `delta_pp=-30.0` 等为**夹具/负例**演示值，不代表真实模型增益。

## 复现
```
cd yuejian-eval
python verify_install.py    # exit 0 且末行 JSON ok=true
```
产物：`verify_install_run.log`（全量步骤）· `verify_install_summary.json`（末行 JSON 摘要）。
