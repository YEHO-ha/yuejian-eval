# P13 1.0 Beta 候选 · 目标达成核对

本文件把总目标逐项映射到可核实的产物；不把未完成的外部条件写成 PASS。

| 目标 | 证据 | 状态 |
|---|---|---|
| 从 0.8.0rc1 收敛为 1.0 Beta 候选 | `dist_p13/yuejian_eval-1.0.0b1-py3-none-any.whl`，1,233,739 B，SHA256 `8f56e40c…a930`；包内版本 1.0.0b1 | PASS |
| 不无必要扩张功能 | 功能台账 190 模块；首页只收敛三入口；14 个既有页面保留 | PASS |
| 正确性 / 评测协议 | P12-01 指标协议与分母审计；P13 `acceptance.json` 真实配对 McNemar；1391 单测 OK (skipped=1) | PASS |
| Agent 评分缺陷 | P10/P11 既有修复与真实 run；P13 model diagnostics 逐样本/配对/高置信错误/薄弱切片 | PASS（有限真实样本） |
| 插件安全 | P12-03 trust/worker/timeout；P13 `examples/yuejian_plugin` 默认关闭、独立安装、无内部路径依赖；相关测试通过 | PASS |
| 文本评测真实方向 | P2/P10 RAGTruth 50 条真实 lettuce-large 0.92、字符 F1 .64265；P13 声明级 .92 | PASS |
| 工业异常检测真实方向 | P10-04 真实 MVTec AD bottle/carpet 图像与像素 AUROC 证据保留；不伪造模型 | PASS（既有真实证据） |
| 点云匹配真实方向 | P11-05 真实 Open3D demo + 3DMatch redkitchen 506 对，bounded max_iter=1000；P12-02 深度模型 BLOCKED_NO_LEGAL_PRETRAINED_WEIGHTS | PASS/有限；深模型未声称 |
| 操作体验 | 真实 Chrome 点击三入口：模型诊断→results、数据诊断→datasets、可靠性→compare；截图与 trace 在 `screenshots/` | PASS |
| 独立安装 / 不依赖内部环境 | 包内个人绝对路径扫描：无 `C:\Users\…`、无 `/data/audio`、无内部服务器地址；Windows venv 与 Linux `--target` 安装并跑通 | PASS |
| 自带文档 | `README.md`、`ACCEPTANCE.md`、`TUTORIAL.md`、`VERSION_HASH_LEDGER`、`FEATURE_CATALOG.json` | PASS |
| 结果可复现 | `scripts/p13_acceptance.py` + 真实 run 路径 + wheel SHA；`acceptance.json` 与截图同版本 | PASS |
| 开源许可审计 | P12-07 `PARTIAL_PRIVATE_CANDIDATE`；第三方清单/许可/受限数据登记；公开发布 `BLOCKED_PENDING_USER_CONFIRMATION` | PARTIAL（明确边界） |
| 独立用户试用准备 | P12-06/P11-03 trial kit、问卷、安装脚本齐；无真实参与者 | 准备 PASS；真人试用 BLOCKED_NO_REAL_PARTICIPANT |

## 结论

- **1.0 Beta 候选已形成**，可以独立安装、运行、阅读文档和复现三核心场景。
- 不能宣称“正式公开发布已完成”：许可审计仍需用户确认，且没有真实外部参与者。
- 不能宣称“所有真实方向都达到模型能力”：点云深度模型因无合法预训练权重而 BLOCKED；图像/点云既有真实证据保留，不补造。
- P11 `0.8.0rc1` / `530f1703` 与 `dist_p11` 保留回滚。
