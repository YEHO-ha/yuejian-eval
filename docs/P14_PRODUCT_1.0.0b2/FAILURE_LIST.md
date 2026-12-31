# P14 失败与限制清单

## 本轮真实发现并修复

| # | 问题 | 发现方式 | 修复 | 状态 |
|---|---|---|---|---|
| 1 | `data_diagnostics` 调用 `review_store.review_root` 不存在 | P13 接口测试 `test_data_diag_and_versions` 失败 | 改为调用 `p14_workspace.review_root` | 已修复并回归 |
| 2 | 上传接口把 query 字符串当列表，别名/文件名只取首字符，导致 `.jsonl` 扩展名丢失 | P14 HTTP/UI 集成测试上传 400 | 增加 `_qone` 统一处理 string/list | 已修复并回归 |
| 3 | P14 前端函数定义在 IIFE 内，`onclick` 与真实 Chrome 点击报 `ReferenceError` | 真实 Chrome 验收 `uploadDataset14 is not defined` | 显式挂到 `window`，真实点击通过 | 已修复并回归 |
| 4 | Chrome profile 放在含中文的产品 docs 路径下，DevTools 启动不稳定 | 真实 Chrome 首次启动超时 | 改用系统临时目录 profile | 已修复并回归 |
| 5 | 演示脚本多次运行导致模型诊断列表出现重复运行记录 | 检查真实验收 trace | 清理演示工作区后只运行一次；产品逻辑不合并/伪造运行 | 演示清理完成 |
| 6 | 演示配置使用相对 `allowed_roots` / `runs_root`，服务端拒绝 | 启动真实 Studio 时返回配置错误 | 脚本统一转绝对路径 | 已修复并回归 |

## 保留限制（不声称已解决）

- **人工试用**：`BLOCKED_NO_REAL_PARTICIPANT`；没有真实外部参与者，不声称真人验收。
- **claim 级准确率**：默认规则/启发式只标 `EXPERIMENTAL_HEURISTIC`；没有真实 NLI 模型时不得报告 claim 准确率。只有配置本地模型且完成真实评测，才可以标 `REAL_MODEL`。
- **数据治理检测准确率**：重复/污染/近重复是短名单，不是已标注准确率；没有人工确认不报 precision/recall。
- **近似重复**：有界抽样，不保证覆盖全部两两组合；`near_duplicate_meta` 必须一起看。
- **模型比较**：只有同一数据集、同一 ID 对齐、标签可比时才给配对结论；`NOT_COMPARABLE` 时抑制配对，不用不同数据集硬比。
- **插件隔离**：外部插件是子进程 + 环境变量白名单 + 超时/内存参数，不是操作系统级完整沙箱；见 [SECURITY_PLUGIN.md](SECURITY_PLUGIN.md)。
- **公开发布**：`PUBLIC_RELEASE_PENDING_USER_CONFIRMATION`。
