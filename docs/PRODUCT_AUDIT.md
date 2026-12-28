# RC7 产品审计报告（PRODUCT_AUDIT）

- 审计日期：2026-12-28（Etc/GMT-8）
- 被审版本：`yuejian-eval 0.6.0rc1`，R2.1 审计基线：R2 产品源码提交 `eeb9f9b`（0.6.0rc1）；R2.1 仅补强测试与文档，不改变 wheel `bf54350f...`
- 上一质量审计：`28ef78d` / tag `rc7-quality-audit`。上一候选：`5cb5e07` / tag `rc7-candidate`
- 审计口径：以“真实运行 + 可复现证据”为准，不以代码存在代替功能验收。
- 回归基线：`python -m unittest discover -p "test_*.py"` → **1165 tests OK**。

## 一、总体结论

| 指标 | 结果 |
|---|---|
| 15 类功能完成度 | 14 项 PASS，1 项 PARTIAL，0 项 FAIL，0 项 NOT IMPLEMENTED |
| 自动化测试通过率 | 1165 / 1165 = **100%**（另有安装后独立验证 `verify_install` 全部通过） |
| 可独立安装 | Windows 全新 venv、Linux 全新 venv 均 PASS |
| 内部试用 | **适合**（离线、本机 127.0.0.1、无外部依赖） |
| 公开发布 | **暂不适合**：发布门禁仍为 CONDITIONAL PASS，存在外部阻塞与模型质量限制 |
| 外部阻塞 | 本地三分类模型、OpenAI 端点凭据、真人试用、粤语三态正式合格 |

> 本审计不把 CONDITIONAL PASS 改写为 PASS。PARTIAL 的唯一功能项是 Model Adapter，因为真实 Span 已通，但本地三分类和 OpenAI 端点缺少外部资产/凭据，保持 BLOCKED。

## 二、15 项逐项审计

| # | 功能 | 结论 | 真实验收证据 | 边界 / 未完成 |
|---:|---|---|---|---|
| 1 | 数据导入与字段映射 | **PASS** | JSONL/JSON 数组/CSV 全部可解析；`/api/inspect` 自动字段映射；缺 id、重复 id、缺字段逐行报错；`test_studio_*`、`test_product_audit` 覆盖 | CSV 的嵌套 evidence 需 JSON 字符串列 |
| 2 | 数据集管理与版本比较 | **PASS** | 保存/打开/预览/复制版本/删除；按 id 对齐的字段级 Diff；行序改变不变；原始数据 SHA 不变 | 仅按稳定 id 对齐，不做模糊匹配 |
| 3 | 模型 Adapter | **PARTIAL** | `rc7.adapter.v1`；baseline-heuristic 非模型；local-hf-span 真实 EuroBert 30/30 completed；OpenAI 仅 dry-run/egress guard；13 项适配器单测通过 | 本地三分类无 checkpoint → BLOCKED；OpenAI 无 endpoint/key → BLOCKED |
| 4 | 批量推理 | **PASS** | Studio `infer_start` 子进程批量推理、进度/取消、部分失败、preds/失败行/元数据落盘、自动进入评测；baseline 与真实 Span 均跑通 | 可用模型取决于第 3 项外部条件 |
| 5 | 分类评测 | **PASS** | CLI、SDK、API 同一引擎；36 条外部文件 total=36、coverage=.9444、macro-F1=.971014；Studio 安装副本三分类流程 macro-F1=.555556 | 类别缺失时 macro-F1 可能为 null，应同时看 accuracy/micro-F1（文档已写明） |
| 6 | Span 字符级评测 | **PASS** | Span 半开区间 `[start,end)`、Unicode 码点；gold/pred spans 评测、空/未知 span 统计；真实 Span 30/30 进入评测 | 真实字符级质量弱（F1 .2060），与链路通过分开评价 |
| 7 | 错误样本分析 | **PASS** | 运行结果 `items` 保留逐样本状态/字段差异；错误表可筛选/导出；`error_anatomy`/`error_decomp` 工具实测 rc=0；`verify_install` 的 error_decomp 输出 total_errors=2 | 不做自动因果归因承诺 |
| 8 | 模型对比 | **PASS** | CLI `--baseline` 对比可用；`compare_models` 工具 rc=0；Studio 工作台“与 baseline 对比”；`test_compare_models` 通过 | 比较的是预测/指标，不代替统计显著性结论 |
| 9 | 实验历史 | **PASS** | 历史搜索/任务/数据集/状态/日期筛选、详情、复制配置、重跑、删除、批量删除；真实 18 条历史分页截图 | 历史很多时前端分页，后端索引仍为本地 JSON |
| 10 | 实验 ZIP 导出 | **PASS** | `manifest.json/metrics.json/report.md/per_sample.csv/errors.csv/run.log/SHA256SUMS.txt`；样本数正确；SHA 逐文件校验；密钥样式脱敏；解压可独立读 | 依赖 `include_preds` 时才含预测；不含原始大文件，符合设计 |
| 11 | CLI | **PASS** | `yuejian --version`、`--list-tools`（源码和安装均可）、`examples` 外部文件评测、baseline 对比、报告输出；安装后 CLI total=36 | 复杂中文参数建议用 UTF-8 文件/JSON |
| 12 | Python SDK | **PASS** | `load/evaluate/export_report/render/calibration/selective_policy/compare/stress/infer` 均可调用；安装后 SDK `total=36 macro=.971014 html_chars=10776` | `compare()` 为原地补充 changes/outcome，返回 None；`calibration()` 需要 scores，缺 scores 返回 None（设计行为） |
| 13 | Studio | **PASS** | 首页/工作台/数据集/历史/推理/设置六页；真实 Edge 截图 21 张；所有页面 1366/1920 均无横向溢出 | 仅绑定 127.0.0.1，不提供远程多用户 |
| 14 | 设置与帮助 | **PASS** | 新增 `⚙️ 设置与帮助` 页：版本、schema、数据目录、监听、离线状态、ML Python、模型目录、快捷键、使用帮助、诊断信息复制；`/api/settings` 实测 | “检查更新”未做联网（离线优先，避免误触） |
| 15 | 离线运行和安装 | **PASS** | Windows 全新 venv 安装、Linux 严格隔离全新 venv 安装；无网络安装 wheel；Studio/CLI/SDK 离线运行；wheel 内容 173 文件三次构建逐文件一致 | Linux 服务器无 DNS，R2.1 使用 `--without-pip` 严格隔离 venv，并从宿主本地 pip 离线 bootstrap；这是环境限制，非产品联网需求 |

## 三、真实命令与证据索引

| 证据 | 结果 |
|---|---|
| `python -m unittest discover -p "test_*.py"`（R2.1 最新） | **1165 tests OK，46.250s**；50.80s 为上一质量审计轮历史结果，不冒充本轮实测 |
| `python -X utf8 verify_install.py` | `"ok": true`，16 个安装验证记录步骤全通过 |
| Windows：`_pq_win\Scripts\yuejian.exe --version` | `yuejian-eval 0.6.0rc1` |
| Windows：安装后 SDK | total=36 / macro-F1=.9710144927536232 / html 10,776 chars |
| Windows：安装后 Studio 流程 | 导入→校验→评测→历史→ZIP→Diff→推理：`dataset_ok=true, eval_ok=true, macro_f1=.555556, history=1, zip_files=8, diff_unchanged=3, infer_status=done, coverage=1.0` |
| Linux：严格隔离全新 venv | `yuejian-eval 0.6.0rc1`；`--list-tools` n_tools=120；SDK total=36 / macro=.971014 |
| Linux：安装后 Studio | health ok，version 0.6.0rc1，bind 127.0.0.1；CLI coverage=.9444 / macro=.971014 |
| 真实本地 Span | 安装后 wheel，30/30 completed；弱字符质量 F1 .2060（如实记录） |

## 四、审计限制

1. 本审计是**产品质量审计**，不是模型科学结论审计；模型精度仍按历史研究口径，未重新宣称达标。
2. `local-hf` 三分类依赖的具体 checkpoint 未随包交付，无法在干净机器上做真实分类推理；因此 Adapter 项只能 PARTIAL。
3. OpenAI-compatible 只验证了契约、dry-run 和出网拦截；无 endpoint/key 时不发真实请求，不伪造成功。
4. 真人试用（G3）未进行，不能以自动测试替代用户验收。
5. 不宣称 bit-for-bit reproducible。三次 wheel 文件 SHA 不同，原因是 ZIP 内嵌时间戳；逐成员内容 SHA 完全相同。

## 五、结论

- **功能完成度：14/15 PASS（93.3%），1 项 PARTIAL（Model Adapter，受外部资产限制）。**
- **实际测试通过率：1165/1165（100%），安装后独立验证全部步骤通过。**
- **可独立安装状态：Windows 与 Linux 均通过；可离线运行。**
- **内部试用：适合。**
- **公开发布：不适合，继续保持 CONDITIONAL PASS。**
