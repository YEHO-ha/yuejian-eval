# Evaluation Agent

独立于冻结评测引擎的受控 Agent。它只调用现有 CLI/JSON 契约，不修改 `yuejian_eval.py`、`backends.py`、`span_backend.py`。

## 快速使用

```bash
# 列出允许的真实模型
python -m agent.cli models

# 自然语言 -> TaskSpec（只生成计划，不执行）
python -m agent.cli plan "用 g330 在 dev2_strat240 上做三态评测，并诊断 supports 错误" --out spec.json

# 先 dry-run（不执行）
python -m agent.cli run --spec spec.json --run-dir /tmp/agent_runs/g330_240

# 确认后执行
python -m agent.cli run --spec spec.json --run-dir /tmp/agent_runs/g330_240 --confirm

# 诊断关系报告
python -m agent.cli diagnose --report /tmp/agent_runs/g330_240/report.json \
  --samples /tmp/yj_soft/evalgen/nat_tristate_dev2_strat240.jsonl \
  --out /tmp/agent_runs/g330_240/diagnosis.json

# 生成 Markdown
python -m agent.cli report --run-dir /tmp/agent_runs/g330_240

# 工作台汇总多个真实 run
python -m agent.cli workbench /tmp/agent_runs/g25_240 /tmp/agent_runs/g330_240 \
  --out /tmp/agent_runs/WORKBENCH.md

# 自包含 HTML 工作台（不联网、不引用 CDN）
python -m agent.cli dashboard /tmp/agent_runs/g25_240 /tmp/agent_runs/g330_240 \
  --out /tmp/agent_runs/WORKBENCH.html

# 验收 run 产物与来源（只检查产物，不判断模型质量）
python -m agent.cli acceptance /tmp/agent_runs/g25_240 /tmp/agent_runs/g330_240 \
  --out /tmp/agent_runs/ACCEPTANCE.json

# 真人试用包：校验 / 计分（计分只能使用真人填写的 responses）
python -m agent.cli trial validate --packet HUMAN_TRIAL_PACKET.json
python -m agent.cli trial score --packet HUMAN_TRIAL_PACKET.json \
  --responses HUMAN_TRIAL_RESPONSES.json --out TRIAL_SCORE.json
```

## 安全边界

- `run` 默认只 dry-run；必须显式 `--confirm` 才执行。
- 只允许 `v84work` / `TTS-TraceBench/pretrained` 下的模型路径。
- 执行前后校验冻结引擎文件 SHA256；有变化即判失败。
- 不训练、不删除数据、不访问外部网络、不自动发布。
- 失败保留 exit code、stdout/stderr；报告没有指标时留空，不补造。
