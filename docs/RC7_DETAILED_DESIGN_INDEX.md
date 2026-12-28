# RC7 详细设计索引

本目录下的文档是 RC7 实现任务的详细设计基线。它们用于指导实现和验收，不代表相应功能已经完成。

## 设计文档

1. [Model Adapter 与批量推理](RC7_MODEL_ADAPTER_DESIGN.md)  
   统一 Adapter 契约、本地 Hugging Face、OpenAI-compatible API、批量推理 Job、取消/部分失败、预测产物与溯源。

2. [全局 UI/UX、数据集 Diff 与实验交付](RC7_UI_UX_DESIGN.md)  
   信息架构、Design System、页面布局、交互状态、Span 高亮、数据集版本比较、历史批量操作、实验 ZIP、可访问性和截图矩阵。

3. [Release Candidate 发布门禁](RC7_RELEASE_DESIGN.md)  
   版本策略、三次独立构建、Windows/Linux 干净安装、全量回归、安全扫描、产物清单和回滚。

## 对应执行 Issue

- [Issue #2 — Model Adapter 与真实批量推理](https://github.com/YEHO-ha/yuejian-eval/issues/2)
- [Issue #3 — UI/UX 收尾与产品完善](https://github.com/YEHO-ha/yuejian-eval/issues/3)
- [Issue #4 — RC7 发布候选验收](https://github.com/YEHO-ha/yuejian-eval/issues/4)
- [产品总仓任务索引 — yuejian-ai Issue #2](https://github.com/YEHO-ha/yuejian-ai/issues/2)

## 执行约定

- 开始编码前先审计当前源码与接口，本文中的接口是目标契约，不得假定仓库已有完全相同的实现。
- 复用 RC7 已有功能，不重复重写已通过测试的导入、评测、Span CSV、历史 API。
- 每个阶段独立 commit，记录测试命令、退出码、真实样本数、日志、截图和 SHA256。
- RC6 稳定基线和发布工件只读。
- Mock 只能用于协议/错误处理测试，不得冒充真实模型验收。
- 未实现模块必须显示规划中/未验证，不得放置假按钮。
- 失败时停止集成并回滚到最近稳定 commit。
