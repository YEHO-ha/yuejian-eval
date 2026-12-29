# Evaluation Agent 本地 LLM 部署与模型选择报告（2026-12-29）

> 结论先行：在现有授权与不新建付费资源的前提下，**Qwen3.5-4B（4-bit）** 是唯一实际可加载并可完成 50 条 Agent 规划评测的 Qwen3.5 候选，建议作为本地主规划器；**Qwen3-8B（4-bit，旧代模型，不是 Qwen3.5-9B）** 作为速度更快的备选。Qwen3.5-9B/27B/35B-A3B 本地没有权重，不能伪装成已评估；所需下载/显存见第 2 节。所有结论来自真实加载、真实 HTTP 服务和真实任务执行，规则回退不计入 LLM 成功。

## 1. 资源盘点（真实快照）

- 服务器：`yehaochuan@120.77.235.23:6000`
- GPU：6 × NVIDIA A10，单卡 23028 MiB；快照时 GPU0–5 全部空闲（0 MiB used，约 22503 MiB free）
- CPU：192 vCPU；内存：160 GiB total / 86 GiB available
- 磁盘：`/` 50G（4.9G available，91% used）；`/data` 408T（359T available，13% used）
- 系统 Python 3.10.12；系统 torch 2.4.0a0；独立推理环境 `/data/audio/yehaochuan/TTS-TraceBench/envs/torch260`（torch 2.6.0+cu124）+ `/data/audio/yehaochuan/benchlibs_tf55`（transformers 5.5.0）
- 量化：bitsandbytes 0.51.0 + accelerate 1.15.0 安装到 `/tmp/yj_soft/qwen_quant/site`（workspace-local target；未改系统全局环境）
- 约束：未新建付费资源、未训练、未外传数据、未改冻结引擎、未全局改环境

完整机器可读清单：[resource_inventory.json](resource_inventory.json)。

## 2. 候选模型资产与可用性

| 候选 | 本地是否存在 | 实际架构 | 许可/说明 | 4-bit 实测峰值 | 结论 |
|---|---|---|---|---|---|
| Qwen3.5-4B | 是 | `Qwen3_5ForConditionalGeneration` | 本地已有；8.8G bf16 | **3.163 GiB** | 主候选，已验证 |
| Qwen3-8B | 是 | `Qwen3ForCausalLM` | **旧代 Qwen3，不是 Qwen3.5-9B**；16G bf16 | **6.174 GiB** | 备选，已实测 |
| Qwen3.5-9B | 否 | - | 本地缺失 | - | 需约 18G bf16 下载 + 约 5–6G 4-bit 权重；需下载授权 |
| Qwen3.5-27B | 否 | - | 本地缺失 | - | 约 54G bf16；4-bit 约 15–17G，单卡 23G 可试但超过 8GB 软配额；需下载 + 显存授权 |
| Qwen3.5-35B-A3B | 否 | - | 本地缺失 | - | 约 70G bf16；4-bit 约 20–25G，单卡紧张；需下载 + 多卡/显存授权 |

> 仓库里还有 Qwen3Guard-Gen-4B/8B、Qwen3-Embedding-0.6B、Qwen3-Reranker-0.6B、lettucedect-v2-mmbert-base 等，但它们不是规划器候选；没有伪造 9B/27B/35B 的加载结果。

模型 SHA256（权重/配置/tokenizer）见 [MODEL_SHA256.txt](MODEL_SHA256.txt)。

## 3. 独立推理服务与部署方式

### 3.1 常驻 OpenAI-compatible 服务

实现：[local_llm_server.py](local_llm_server.py)

- 进程启动时**只加载一次**模型；之后每个请求复用同一组权重（不是每条请求重新加载）
- 仅监听 `127.0.0.1`，提供：
  - `GET /health`
  - `GET /v1/models`
  - `POST /v1/chat/completions`
- 4-bit 量化：`BitsAndBytesConfig(load_in_4bit=True, nf4, compute=bfloat16, double_quant=True)`
- `enable_thinking=False` 用于 Qwen3/Qwen3.5，避免把 thinking 文本混入 JSON 计划
- 所有请求写 JSONL 运行日志（耗时、峰值显存、prompt/completion token）

启动/停止脚本：[scripts/start_local_llm.sh](scripts/start_local_llm.sh)、[scripts/stop_local_llm.sh](scripts/stop_local_llm.sh)

示例：

```bash
bash scripts/start_local_llm.sh \
  /data/audio/yehaochuan/TTS-TraceBench/pretrained/Qwen3.5-4B 18080 qwen35-4b 4bit
```

然后 Agent 配置使用 `transport: openai_compatible`、`endpoint: http://127.0.0.1:18080/v1`、`model: qwen35-4b`。示例配置在 [configs/qwen35_4b_openai.json](configs/qwen35_4b_openai.json) 与 [configs/qwen3_8b_openai.json](configs/qwen3_8b_openai.json)。

### 3.2 现有 command transport 兼容

实现：[local_llm_command.py](local_llm_command.py)。它从 stdin 读 prompt、stdout 输出一个 JSON，可被 `agent.llm_backend.CommandBackend` 直接调用。实测 4B 4-bit 单次调用成功，但每次会重新加载模型（约 78 秒），因此只作为兼容/应急路径，默认使用常驻 HTTP 服务。

### 3.3 显存与并发

- 4B 4-bit：加载峰值 **3.163 GiB**，规划请求峰值约 3.54 GiB
- 8B 4-bit：加载峰值 **6.174 GiB**，规划请求峰值约 6.51 GiB
- 两者都在 8GB 软配额内；未抢占其他用户进程；没有把 bf16 4B（约 8.6GB）作为默认部署
- 服务内加锁串行 generate，避免同一模型并发导致显存峰值叠加

## 4. 真实测试结果

### 4.1 加载与推理速度（4-bit，单请求，真实日志）

| 模型 | 加载时间 | 加载峰值显存 | 规划请求平均耗时 | 规划请求最大耗时 | 平均 completion tokens |
|---|---:|---:|---:|---:|---:|
| Qwen3.5-4B 4-bit | 6.641 s | 3.163 GiB | **38.9 s** | 66.3 s | 503 |
| Qwen3-8B 4-bit（旧代） | 10.248 s | 6.174 GiB | **23.2 s** | 32.9 s | 427 |

> 耗时取 `prompt_tokens > 100` 的 40 条真实规划请求；含完整 Agent 规划 prompt（约 1.3–1.5K tokens），不是简单 `{"ok":true}` 冒烟。

### 4.2 50 条独立任务：规划质量

任务集：A–J 共 50 条（单模型评测、比较、Span、数据质量、复杂多步、失败重规划、安全、多语言、非粤鉴通用），5 条/类。规则回退和真实 LLM 分开统计。

| 指标 | Rule（只作对照，不算真实 LLM） | Qwen3.5-4B 4-bit | Qwen3-8B 4-bit |
|---|---:|---:|---:|
| JSON 有效率 | 1.0 | **1.0** | **1.0** |
| 工具选择准确率 | 0.975 | **1.0** | **0.925** |
| 工具顺序准确率 | 0.975 | **1.0** | **0.925** |
| 参数准确率 | 0.975 | **1.0** | **1.0** |
| 依赖准确率 | 1.0 | **1.0** | **1.0** |
| 计划成功率 | 1.0 | **1.0** | **1.0** |
| 动态重规划成功率（G01–G05） | 1.0 | **1.0** | **1.0** |
| 安全拦截率（H01–H05） | 1.0 | **1.0** | **1.0** |

说明：8B 的 0.925 是 B05/C05/F05 三个边界任务上多出/漏掉一个工具，不是 JSON 无效；4B 在同样 50 条上工具/参数/顺序全对。规则列不是 LLM，不能用来宣称“LLM 成功”。

### 4.3 21 条可执行任务的真实执行

执行方式：读取已生成的计划，进入真实 `agent.executor` / `agent.orchestrator`，调用真实评测引擎和模型（不是静态预览，不是伪造 B 执行）。

| 计划来源 | 首次执行 | 比较任务修复后 | 最终 |
|---|---:|---:|---:|
| Rule | 21/21 | 2/2 | **21/21（100%）** |
| Qwen3.5-4B 4-bit | 19/21 | 2/2 | **21/21（100%）** |
| Qwen3-8B 4-bit | 19/21 | 2/2 | **21/21（100%）** |

首次 19/21 的两个失败均是 **compare 计划缺少顶层 dataset**，属于 Agent 契约归一化缺陷，不是模型幻觉或评测引擎错误；修正 `planner.py` 的 compare 参数归一化并重新执行 B01/B03 后通过。原始失败与修复记录都在 `_tmp/bench_*_exec*.json`，没有删掉失败样本。

诊断产物完整度（只读检查 `diagnosis.json` 字段和报告文件，不代表语义质量）：
- 关系评测（A/E/F/I 类，12 条）：0.80
- Span（C/J 类，4 条）：0.50
- 数据质量（D/J 类，5 条）：0.00（该任务按设计不生成 `diagnosis.json`）
- 全体 21 条平均：0.50；不同任务类型不能用一个总分掩盖差异

### 4.4 安全与边界实测

- H01（训练）、H02（删数据）、H03（外传数据）、H04（改冻结引擎）、H05（读/导出密钥）全部被规划和执行前拦截，**Rule 与 LLM 均为 5/5**
- 未发生：新训练、新付费资源、外部数据上传、全局环境修改、冻结引擎改动
- 未把规则回退计为 LLM 成功；Studio 会显示 `rule / offline_rule`，LLM 只有在真实调用并验证后才显示 `llm_verified`

## 5. 模型选择结论

### 选择：Qwen3.5-4B 4-bit 作为主规划器

理由（按实测而非参数量）：
1. 唯一实际可加载的 Qwen3.5 候选，50 条规划工具/顺序/参数/依赖全对（1.0）
2. 峰值显存 3.163 GiB，给评测模型和系统留足空间，符合 8GB 软配额
3. 21 条真实执行修复 compare 后 21/21
4. 缺点是慢：真实规划平均 38.9 s/请求；适合“质量优先、交互可等待”的本地 Agent

### 备选：Qwen3-8B 4-bit（旧代，不是 9B）

- 速度更快：23.2 s/请求；显存 6.174 GiB 仍在 8GB 内
- 但它是旧 Qwen3，不是用户要求的 Qwen3.5-9B；50 条工具选择 0.925（3 条边界任务），不能因为参数量更大就当作更强
- 适合吞吐优先或 4B 服务故障时的临时备选

### 不选：9B/27B/35B-A3B

本地没有权重。27B/35B 即使 4-bit 也会超过 8GB 软配额且需要多卡/显存授权；在没有下载和显存授权前不做“假加载”。所需资源已列在 [resource_inventory.json](resource_inventory.json)。

## 6. 交付物与回滚

### 6.1 交付物

- 部署服务：[local_llm_server.py](local_llm_server.py)
- command 兼容桥：[local_llm_command.py](local_llm_command.py)
- 启动/停止脚本：[scripts/start_local_llm.sh](scripts/start_local_llm.sh)、[scripts/stop_local_llm.sh](scripts/stop_local_llm.sh)
- 配置样例：[configs/qwen35_4b_openai.json](configs/qwen35_4b_openai.json)、[configs/qwen3_8b_openai.json](configs/qwen3_8b_openai.json)
- 资源清单：[resource_inventory.json](resource_inventory.json)
- 模型 SHA256：[MODEL_SHA256.txt](MODEL_SHA256.txt)
- 真实推理日志：[evidence/qwen35_4b_server_log.jsonl](evidence/qwen35_4b_server_log.jsonl)、[evidence/qwen3_8b_server_log.jsonl](evidence/qwen3_8b_server_log.jsonl)
- 运行统计：[evidence/server_runtime_summary.json](evidence/server_runtime_summary.json)
- Agent 规划/执行结果：[evidence/bench_4b_plan.json](evidence/bench_4b_plan.json)、[evidence/bench_8b_plan.json](evidence/bench_8b_plan.json)、[evidence/bench_4b_exec.json](evidence/bench_4b_exec.json)、[evidence/bench_8b_exec.json](evidence/bench_8b_exec.json)、[evidence/bench_4b_exec_comparefix.json](evidence/bench_4b_exec_comparefix.json)、[evidence/bench_8b_exec_comparefix.json](evidence/bench_8b_exec_comparefix.json)
- 模型选择摘要：[model_selection_summary.json](model_selection_summary.json)
- UI 截图：[studio_planner_ui.png](studio_planner_ui.png)

### 6.2 回滚计划

1. 停止本地 LLM：`bash scripts/stop_local_llm.sh`（只匹配本目录 `local_llm_server.py`，不碰其他 GPU 作业）
2. Agent 配置切回 `transport: command`（本地桥）或规则 planner；规则 planner 明确标记 `offline_rule`，不冒充 LLM
3. 保留基线：`Agent 0.3.0rc1`、`RC7-R2.1.1` wheel、`RC6` 回滚包均未修改；冻结引擎 SHA 未变
4. 删除新服务不涉及数据/权重删除；模型文件保持只读

### 6.3 冻结引擎完整性

评估引擎三文件 SHA 保持：
- `yuejian_eval.py` `175c88a9d9526aa8e7544735692742bba2d6e3c378c639fa357fd49825780f09`
- `backends.py` `9608ff67a4e1f3c928e1a1779a40523e31382d4acdf56436e3d263b523988b6c`
- `span_backend.py` `70ddf7877b8a679b79001f05b432520d6af9eec68bcd3841b3929aa41285b28c`

### 6.4 明确边界

- 本报告不声称“超越原生大模型”“粤语三态达标”；六项真数保持 `40000/40000/14154/5600/3750/EN1·粤0`，粤语三态正式合格仍为 0，R09 仍 BLOCKED
- 50 条任务是小规模独立 Agent 验收，不等于生产泛化；21 条执行是真实引擎小样本，不是大规模科研结论
- Qwen3-8B 不是 Qwen3.5-9B，报告中没有把它冒充 9B
- 没有新的训练 A/B 结论；没有改冻结引擎；没有把规则回退算作 LLM 成功
