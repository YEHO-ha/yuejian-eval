# User tutorial (Evaluation Agent 0.6)

## Install

```powershell
py -m venv .venv
.\.venv\Scripts\python -m pip install --upgrade pip
.\.venv\Scripts\python -m pip install yuejian_eval-0.6.0rc3-py3-none-any.whl
```

Verify:

```powershell
.\.venv\Scripts\python -c "import agent, yuejian_eval; print(agent.__version__, yuejian_eval.__version__)"
```

## Studio (local only)

```powershell
.\.venv\Scripts\python -m agent.studio_server --port 8877
```

Use **任务向导**:

1. select a real dataset alias;
2. select the task (relation / span / data quality / compare);
3. select a configured model (or none for data quality);
4. inspect field mapping, missing fields, metrics, GPU need and compatibility;
5. generate the plan, review it, then approve execution.

Every run writes real artifacts and metrics. If a required field is missing, the
wizard reports it instead of inventing a value. No training, deletion or public
publishing is triggered by the Studio.

## CLI

```powershell
python yuejian_eval.py --help
python -m agent.benchmarks.run_p9_bench --planner rule --config config.json
```

## Boundaries

- External missing datasets are shown as `BLOCKED`.
- Do not treat a plan preview as an executed evaluation.
- Do not call a rule fallback a verified LLM plan; the UI/JSON reports the planner
  status explicitly.
