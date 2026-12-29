# Evaluation Agent 0.5.0

独立于冻结评测引擎的受控 Agent。它只调用现有 CLI/JSON 契约，不修改 `yuejian_eval.py`、`backends.py`、`span_backend.py`。

0.5.0 新增：`auto` / `rule` / `local_llm` / `compatible_api` 四种规划模式；数据集能力描述与执行前兼容性闸门；项目隔离实验记忆；统一 Studio 12 页面；P8 独立挑战集和科研诊断。兼容 API 模式必须显式授权，否则保持 BLOCKED；所有指标只来自真实执行，缺少数据时显示 BLOCKED/不可计算。

## 本地配置（不进 Git）

模型别名、模型路径、数据集别名、允许根目录、运行目录和用户授权都写在本地配置中：

```bash
cp agent/local_config.example.json agent/local_config.json
# 编辑 agent/local_config.json；该文件已被 .gitignore 忽略
export YJ_AGENT_CONFIG=/absolute/path/to/local_config.json
```

公开源码不包含任何内部服务器路径或私人模型配置。模型白名单、路径、符号链接、任务类型、权重 SHA 和授权的校验在 `agent/executor.py` 中强制执行；仅在自然语言解析阶段检查不够。

## 快速使用

```bash
# 列出本地配置中的允许模型（不会伪造默认模型）
python -m agent.cli models

# 自然语言 -> TaskSpec（只生成计划，不执行）
python -m agent.cli plan "用 g330 在 dev2 上做三态评测，并诊断 supports 错误" --out spec.json

# 先 dry-run（不执行）
python -m agent.cli run --spec spec.json --run-dir <runs_root>/g330_240

# 确认后执行；run-dir 必须位于配置的 runs_root 下且不能覆盖已有目录
python -m agent.cli run --spec spec.json --run-dir <runs_root>/g330_240 --confirm

# 四规划模式（auto / rule / local_llm / compatible_api）
python -m agent.cli planner --planner auto
python -m agent.cli plan "用 g330 在 dev2 上做三态评测" --planner local_llm

# 数据集能力描述 / 可用模型
python -m agent.cli dataset-profile dev2
python -m agent.cli models-config --task relation_eval

# 项目隔离实验记忆
python -m agent.cli memory v2-search --project my_proj --q g330
python -m agent.cli memory v2-note --project my_proj --record-id <id> --text "复核过"

# 统一 Studio（仅 127.0.0.1；普通用户无需手写 JSON）
python -m agent.studio_server --port 8877

# 完整闭环：preflight -> eval -> diagnose -> report -> acceptance -> next
python -m agent.cli pipeline --spec spec.json --run-dir <runs_root>/pipeline_g330 --confirm
python -m agent.cli pipeline-status --state <runs_root>/pipeline_g330/pipeline_state.json
python -m agent.cli pipeline-control --state <runs_root>/pipeline_g330/pipeline_state.json --action pause
python -m agent.cli pipeline --spec spec.json --run-dir <runs_root>/pipeline_g330 --confirm --resume

# Agent Studio：本地交互界面（自然语言 -> 计划审批 -> 真实执行 -> 指标/高亮/报告）
python -m agent.studio_server --port 8877

# 诊断关系报告
python -m agent.cli diagnose --report <runs_root>/g330_240/report.json \
  --samples <dataset_path> --out <runs_root>/g330_240/diagnosis.json

# 生成 Markdown
python -m agent.cli report --run-dir <runs_root>/g330_240

# 工作台汇总多个真实 run
python -m agent.cli workbench <runs_root>/g25_240 <runs_root>/g330_240 \
  --out <runs_root>/WORKBENCH.md

# 自包含 HTML 工作台（不联网、不引用 CDN）
python -m agent.cli dashboard <runs_root>/g25_240 <runs_root>/g330_240 \
  --out <runs_root>/WORKBENCH.html

# 实验记忆：每次真实 pipeline 结束自动追加到 <runs_root>/_memory/experiments.jsonl
python -m agent.cli memory list --model g25 --limit 20
python -m agent.cli memory summary --group-by model_id
python -m agent.cli memory advice --model g25
python -m agent.cli memory dashboard --out <runs_root>/MEMORY.html

# 验收 run 产物与来源：读取真实预测文件，检查 SHA、样本 ID、覆盖率、失败分母和指标
python -m agent.cli acceptance <runs_root>/g25_240 <runs_root>/g330_240 \
  --out <runs_root>/ACCEPTANCE.json

# 真人试用包：校验 / 计分（计分只能使用真人填写的 responses）
python -m agent.cli trial validate --packet HUMAN_TRIAL_PACKET.json
python -m agent.cli trial score --packet HUMAN_TRIAL_PACKET.json \
  --responses HUMAN_TRIAL_RESPONSES.json --out TRIAL_SCORE.json
```

## 安全边界

- `run` 默认只 dry-run；必须显式 `--confirm` 才执行。
- 模型必须出现在本地配置白名单中；显式路径也必须匹配配置项，不能随意传入任意绝对路径。
- 执行器解析真实路径/符号链接，检查模型任务类型、权重 SHA 和用户授权；模型路径必须在 `allowed_roots` 下。
- 数据集必须是真实文件，且位于配置的 `data_roots` 下。
- 执行前冻结引擎 SHA 必须等于正式基线，而不是只检查运行前后有没有变化。
- 实验运行目录必须位于 `runs_root` 下，且非空目录拒绝覆盖。
- 不训练、不删除数据、不访问外部网络、不自动发布。
- 失败保留 exit code、stdout/stderr；报告没有指标时留空，不补造。

## Planner 与真实 LLM

- 默认使用确定性 `RulePlanner`，状态明确为 `offline_rule`，不是 LLM。
- `LLMPlanner` 支持 `openai_compatible`（本地/远端 HTTP）和 `command`（本地程序）两种 transport；端点、模型、命令和授权都来自本地配置。
- 必须同时满足：`llm.authorized=true`、远端还要 `remote_authorized=true`、环境变量 `YJ_AGENT_ALLOW_LLM=1`。缺任一条件时状态为 `blocked`，不会伪造 LLM 结果。
- 只有真实调用成功并返回合法 JSON 计划，计划才会标 `llm_verified=true`；测试桩只能是 `llm_contract_only`，不能当真实 LLM 验收。
- 计划统一包含 `steps[].tool / params / depends_on / permissions / budget / acceptance`，并在 `agent/planner.py` 的 `validate_plan` 中拒绝未知工具、网络/训练权限、循环依赖和超出预算的计划。
- 数据质量任务可直接执行：
  `python -m agent.cli plan "检查 dev 数据质量" --out spec_dq.json`，随后 `run --spec spec_dq.json --run-dir <runs_root>/dq --confirm`。
