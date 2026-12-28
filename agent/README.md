# Evaluation Agent

独立于冻结评测引擎的受控 Agent。它只调用现有 CLI/JSON 契约，不修改 `yuejian_eval.py`、`backends.py`、`span_backend.py`。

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
