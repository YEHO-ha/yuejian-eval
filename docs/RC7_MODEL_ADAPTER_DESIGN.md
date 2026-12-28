# RC7 详细设计：Model Adapter 与批量推理

> 状态：设计基线（供实现、评审和验收使用），不是“功能已完成”声明。  
> 适用分支：`work/rc7-product-ux`；本文档存放于独立设计分支，合并前必须由实现者核对现有源码。  
> 原则：复用 RC7 已有 Job、Dataset、Prediction、Evaluation 和 History 能力；先读代码确认真实接口，再做最小增量实现。

## 1. 产品目标与用户路径

将现有“外部生成预测 → 导入预测 → 评测”扩展为可选的模型内推理闭环：

1. 用户打开数据集，确认数据版本和任务类型。
2. 进入“模型”选择一个已配置适配器。
3. 配置模型、推理参数和输出格式。
4. 执行预检；预检不通过时禁止启动。
5. 用户确认本地/远端数据处理方式后创建推理 Job。
6. Job 逐批推理，显示真实成功、失败、跳过数量，可取消。
7. 保存预测产物、失败清单和溯源 manifest。
8. 用户选择“直接评测”或稍后从历史记录继续评测。
9. 评测 run 关联 dataset_version、prediction_artifact、adapter/model metadata。
10. 用户在历史页可复现配置、查看日志、下载结果。

**不改变原有评测引擎**：Adapter 只负责把输入样本转成符合既有 schema 的预测记录；指标计算仍调用当前稳定评测引擎。

## 2. 分层架构

```text
Studio / CLI / SDK
       |
Inference Job API + Job Manager
       |
Adapter Registry (allowlist)
       |
Adapter Contract
  |             |
Local HF     OpenAI-compatible HTTP
  |             |
Output Normalizer + Schema Validator
       |
Prediction Artifact Store + Manifest
       |
Existing Evaluation Engine
       |
Run History / Diagnostics / Report
```

### 分层职责

| 层 | 职责 | 不应承担 |
|---|---|---|
| UI | 选择数据、配置、确认、显示进度与结果 | 直接加载模型或保存密钥 |
| Job Manager | 生命周期、取消、进度、日志、部分失败 | 伪造进度、吞掉异常 |
| Adapter Registry | 注册已审核的内置适配器、能力发现 | 任意动态导入用户代码 |
| Adapter | 模型连接、批量预测、逐样本状态 | 修改 gold、数据集或评测指标 |
| Normalizer | 将模型输出规范化到任务 schema | 猜测/静默修复不合法输出 |
| Artifact Store | 保存预测、失败记录、manifest、SHA | 覆盖原始上传数据 |
| Evaluation Engine | 使用既有规则计算指标 | 因适配器类型改变分母或坐标口径 |

## 3. Adapter 契约

先审计当前 `adapters.py`、`runner.py`、`backends.py`、`local_backend.py` 和 Studio Job API。若已有等价协议，优先兼容扩展，不另起平行架构。

建议统一为以下概念：

### 3.1 Adapter Manifest

| 字段 | 类型 | 说明 |
|---|---|---|
| adapter_id | string | 稳定 ID，如 `hf_local`、`openai_compatible` |
| display_name | string | UI 展示名称 |
| adapter_version | string | 适配器实现版本 |
| adapter_type | enum | local / remote |
| supported_tasks | string[] | 真实支持的 task_type |
| input_schema_version | string | 输入协议版本 |
| output_schema_version | string | 输出协议版本 |
| optional_dependencies | string[] | 可选依赖 |
| network_access | boolean | 是否需要联网 |
| requires_secret | boolean | 是否需要凭据 |
| capability_status | enum | available / missing_dependency / not_configured / blocked |

### 3.2 统一输入

每条输入至少包含：

```json
{
  "sample_id": "stable-id",
  "text": "原始文本",
  "task_type": "classification",
  "context": {}
}
```

- `sample_id` 必须稳定、唯一；禁止依靠数组位置匹配。
- 原文必须原样传入；不得自动清洗、截断后仍声称原文一致。
- `context` 仅允许显式声明的字段；不得把 gold label 或 gold spans 暴露给模型，除非任务协议明确要求。
- 传入数据集版本和 schema 版本，保证任务可追溯。

### 3.3 统一逐样本输出

```json
{
  "sample_id": "stable-id",
  "status": "completed",
  "task_type": "classification",
  "prediction": {"label": "supported"},
  "error": null,
  "latency_ms": 128
}
```

状态限定为：
- `completed`：有合法预测且通过 schema 校验；
- `failed`：执行或解析失败，必须有 error；
- `skipped`：因用户取消、预检策略或明确规则未执行，必须有原因。

Job 汇总状态：
- `completed`：所有纳入样本均成功；
- `partial`：至少一条成功且至少一条失败/跳过；
- `failed`：没有可用成功预测，或发生不可恢复的全局错误；
- `cancelled`：用户取消；已完成部分必须保留并标记 partial/cancelled，不能伪装为完整成功。

### 3.4 任务输出 schema

**分类/关系任务**

```json
{"label": "supported"}
```

标签必须来自数据集/任务配置声明的 label space。未知标签应标记失败或进入显式可审计的 unknown 处理策略，不得静默映射为某个合法类别。

**Span 任务**

```json
{
  "spans": [
    {"start": 12, "end": 18, "text": "疑点片段"}
  ],
  "coordinate_system": "unicode_codepoint_half_open"
}
```

- 坐标固定为 Unicode codepoint 半开区间 `[start,end)`。
- 必须验证 `0 <= start < end <= len(text)`。
- 必须验证 `text == original_text[start:end]`。
- 不允许把 UTF-8 byte offset、UTF-16 code unit offset 混作 codepoint offset。
- 输出不合法时记录样本失败原因；禁止静默裁剪边界或替换原文。

## 4. 预检与启动流程

点击运行前必须执行预检：

| 检查 | 本地 HF | 远端 API |
|---|---|---|
| 数据集版本/SHA 可读 | 必须 | 必须 |
| 任务类型被 Adapter 支持 | 必须 | 必须 |
| sample_id 唯一且存在 | 必须 | 必须 |
| 必填输入字段齐全 | 必须 | 必须 |
| 输出 schema 已选定 | 必须 | 必须 |
| 依赖安装 | 检查可选依赖 | 不适用 |
| 模型路径/权重可读 | 必须 | 不适用 |
| 端点格式/连通性 | 不适用 | 用户显式测试 |
| API key 状态 | 不适用 | 只检查是否配置，不回显 |
| 数据外发确认 | 不适用 | 必须显式确认 |
| 磁盘空间与产物目录 | 必须 | 必须 |

预检结果使用 PASS / FAIL / BLOCKED：
- FAIL：可由用户当前修正的配置或数据错误；
- BLOCKED：缺模型资产、缺依赖、缺凭据、无可用 GPU 等外部条件；
- PASS：所有必要检查完成，允许用户确认启动。

预检不得偷偷下载模型、联网、改写输入或启动 GPU 任务。

## 5. 本地 Hugging Face Adapter 细节

### 配置项

- 本地模型目录（必填）；
- model revision / checkpoint 标识；
- task_type；
- device：auto / cpu / cuda；
- batch_size；
- max_length；
- truncation 策略；
- dtype（仅支持当前模型与设备兼容选项）；
- generation 参数（仅生成式模型）；
- 输出解析器 ID 与版本。

### 安全与可复现规则

1. `torch`、`transformers` 为可选依赖；核心离线评测不依赖它们。
2. 默认只读取用户指定的本地目录；默认 `local_files_only=true`。
3. 默认不启用 `trust_remote_code`；如某模型确实要求，必须单独风险确认，不能静默开启。
4. 记录模型目录标识、配置文件摘要、权重 SHA256（大模型可按文件清单逐文件记录）。
5. CPU 必须可用；CUDA 是显式可选能力。CUDA 不可用时不能假称 GPU 执行。
6. 预估/捕获 OOM；允许用户降低 batch_size 后重试，不得丢失已完成批次。
7. 模型输出解析器必须针对具体任务和模型输出约定；不能声称任意 HF 模型都可直接执行分类或 Span。

### 真实验收

必须使用真实模型权重完成至少一条真实样本端到端推理。报告包括模型名、来源、路径（脱敏）、权重 SHA、设备、参数、原始输出样例（脱敏）、解析结果和耗时。若没有可访问权重，状态为 BLOCKED；mock 只可通过协议单测。

## 6. OpenAI-compatible HTTP Adapter 细节

### 配置项

- base_url；
- model；
- API key 环境变量名称（不是 key 本身）；
- timeout；
- max_retries；
- concurrency_limit；
- request batch size（如服务支持）；
- 输出解析器；
- 是否允许外发数据的显式确认。

### 安全规则

- 密钥仅从环境变量或本地安全配置读取；UI 只展示“已配置/未配置”和遮蔽状态。
- 不把 key 放入 URL、查询参数、日志、异常文本、manifest、截图或 Git。
- 远端请求前显示目标 host、样本数量、发送字段和隐私提示；用户确认后才运行。
- 默认不向任何服务发送数据；用户可随时取消。
- 禁止把用户数据发给未配置的第三方服务。

### 错误与重试

| 情况 | 处理 |
|---|---|
| 401/403 | 不重试，提示检查凭据/权限 |
| 429 | 有上限的指数退避，遵守 Retry-After |
| 5xx / 网络暂时失败 | 有上限重试，逐样本记录 |
| 超时 | 可重试但受 max_retries 限制 |
| 非 JSON / schema 错误 | 记录解析失败，不可伪造预测 |
| 单样本失败 | 继续后续样本，最终 Job 标记 partial |
| 用户取消 | 停止新请求，等待/中断当前请求按实现能力处理，保存已完成结果 |

远端 API 真实端到端测试必须使用用户明确配置的服务和凭据；无凭据则 BLOCKED。Mock server 仅证明协议兼容性和错误处理。

## 7. Job、取消与进度

Job 状态机：

```text
created -> preflight -> queued -> running
                              |       |
                              |       +-> cancelling -> cancelled
                              |
                              +-> completed
                              +-> partial
                              +-> failed
```

- 进度由实际完成样本数计算：`completed + failed + skipped`，不得用时间估算。
- UI 同时显示总数、已完成、成功、失败、跳过和当前批次。
- 对极小样本可瞬间完成，不人为延迟制造“加载动画”。
- 取消后保留已成功预测；未完成样本列入 cancelled/skipped 清单。
- Job 崩溃后重启恢复策略必须明确；不允许重复写入同一 sample_id 的多份结果。

## 8. 产物目录与溯源

建议逻辑结构（以现有 Artifact Store 约定为准）：

```text
artifacts/
  inference/<job_id>/
    manifest.json
    predictions.jsonl
    failures.jsonl
    logs.redacted.jsonl
    SHA256SUMS.txt
```

manifest 至少记录：
- schema_version；
- job_id / dataset_id / dataset_version / dataset_sha256；
- adapter_id / adapter_version / model_id / model_revision；
- weights_sha256（可获取时）；
- task_type、参数、parser_version；
- started_at / finished_at；
- total / completed / failed / skipped；
- artifact 文件名与 SHA256；
- 是否外发、用户确认时间、目标服务 host（不含凭据）；
- 软件版本、源码 commit。

预测产物必须与原始数据集分开存储；重新评测应引用同一个 prediction artifact，而不是偷偷重新推理。

## 9. Studio 页面详细交互

### 模型页

列表列：名称、类型、本地/远端、支持任务、模型版本、连接状态、最后测试时间、操作。

操作：
- 添加适配器；
- 编辑配置；
- 测试连接；
- 查看能力；
- 停用（不删除已有实验引用）。

状态文案：可用、缺少依赖、未配置、连接失败、未验证。未真实验证的 Adapter 不得显示“已验证”。

### 批量推理向导

1. 数据集：选择数据集版本，显示样本数和 SHA。
2. 任务：分类/关系/Span；显示必填字段和输出 schema。
3. 模型：选择 Adapter、模型和配置。
4. 预检：逐项显示检查结果及修复操作。
5. 确认：显示本地/远端、样本数、参数、风险说明。
6. 运行：进度、日志、成功/失败/跳过、取消。
7. 完成：预测产物、SHA、失败清单、直接评测按钮。

### 失败详情

每条失败至少展示 sample_id、阶段、错误码、可读原因、是否可重试、重试操作。不得显示 API key 或内部敏感路径。

## 10. 测试矩阵

| 类别 | 必测场景 |
|---|---|
| 协议 | adapter 注册、能力发现、版本、任务不匹配 |
| 数据 | 空数据、单条、批量、重复 ID、缺 ID、错序 |
| 输出 | 合法分类、非法标签、合法 Span、越界、text 不匹配 |
| 失败 | 单样本失败、全局失败、超时、429、5xx、非法 JSON |
| Job | 进度、取消、部分成功、重启/恢复策略 |
| 溯源 | manifest、SHA256、预测重读、run 关联 |
| 安全 | key 脱敏、默认不联网、外发确认、日志扫描 |
| 集成 | CLI、SDK、Studio 使用同一契约 |
| 真实端到端 | 至少一个本地真实模型；远端 API 若无凭据则 BLOCKED |

所有测试报告给出总数、通过、失败、跳过和退出码。

## 11. 分阶段实施顺序

- A：现有代码审计、协议与 schema 定稿；
- B：Adapter Registry + 协议单测；
- C：本地 HF Adapter + 真实权重测试；
- D：OpenAI-compatible Adapter + 密钥/外发安全；
- E：Job API、取消、产物与 manifest；
- F：Studio 批量推理向导；
- G：自动接入既有 Evaluation Engine；
- H：CLI/SDK/Studio 回归和交付。

每阶段独立 commit。先完成可运行的最小端到端链路，再扩展参数，不先堆大量配置选项。

## 12. 完成定义

用户能够从 Studio 选择真实数据集和真实模型，完成批量推理；系统正确处理失败、取消和部分成功；保存可验证预测产物及 SHA256；一键进入现有评测；实验可追溯、可复现、可回滚。没有真实模型资产/凭据的能力必须如实标记 BLOCKED / NOT VERIFIED。
