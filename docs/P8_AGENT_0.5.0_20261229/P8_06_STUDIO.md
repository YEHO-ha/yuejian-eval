# P8-06 统一 Studio 产品

`agent/studio_server.py` + `agent/studio_ui.py` 现在是只监听 `127.0.0.1` 的统一 Studio：

- 12 个页面：首页、Agent 对话、数据集、模型、计划审批、运行状态、评测结果、模型对比、错误复核、实验记忆、报告导出、设置/帮助。
- 统一字体、颜色、间距、卡片、状态徽章、深浅主题（`toggleTheme`）、focus 可访问性。
- 普通用户可通过表单登记数据集/模型，通过自然语言生成计划并审批执行；不需要手写 JSON 配置。
- Agent 对话显示工具步骤、参数、权限、预算、验收条件、失败原因和执行结果。
- 端点：`/api/agent/bootstrap`、`datasets`、`models`、`plan`、`run`、`job`、`result`、`control`、`resume`、`history`、`memory`、`errors`、`export`、`models/connect`、`datasets/import`、`memory/note`、`memory/resume-plan`。
- 数据集页使用 `dataset_profile` 的能力描述；模型页只显示授权状态；错误页只展示真实诊断，不把规划失败伪装成样本错误。

启动：

```bash
python -m agent.studio_server --port 8877      # 或安装后：yuejian-studio --port 8877
```

验证：`test_agent_studio_p8.py` 检查 12 个页面存在、主题切换、数据/模型/记忆 API 和配置写入的路径约束；`test_agent_studio.py` 检查计划审批和真实 bootstrap。

注：这是离线本地工具，不发布、不联网；模型/数据仍来自本地配置，执行器继续做 SHA、路径、授权和任务兼容检查。
