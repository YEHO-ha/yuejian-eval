# Plugin tutorial (Agent 0.6 / P9-03–P9-04)

## 1. Six categories

| kind | purpose | example |
|---|---|---|
| `task` | map a task contract to a plan | `relation_eval`, `compare` |
| `dataset` | read a format without modifying it | `jsonl_dataset` |
| `model` | load predictions or a constrained model | `precomputed_predictions` |
| `metric` | compute metrics from gold/pred pairs | `classification_metrics` |
| `diagnostic` | produce traceable facts | `text_relation_diagnostics` |
| `report` | render a deterministic report | `markdown_report` |

Every manifest contains `id`, semver `version`, `kind`, input/output `contract`,
`capabilities`, `dependencies`, `permissions` and at least one independent `tests`
reference. The registry rejects duplicate ids, version conflicts, unknown kinds,
unknown permissions and missing manifests.

## 2. Add a safe built-in plugin

```python
from agent.plugins.base import MetricPlugin, PluginManifest

class MyMetric(MetricPlugin):
    manifest = PluginManifest(
        id="my_metric", version="1.0.0", kind="metric",
        contract={"input": {"pairs": "array"}, "output": {"my_score": "number"}},
        capabilities={"metrics": ["my_score"]}, dependencies=[],
        permissions=["read_dataset"],
        tests=["test_my_metric.py::MyMetricTest"],
    )
    def compute(self, pairs, task=None):
        return {"my_score": 1.0}
```

Register it with `PluginRegistry().register(MyMetric())`.

## 3. Dataset formats

Base install supports JSONL, JSON and CSV through `agent.dataset_adapters`.
Parquet needs `pyarrow`; Hugging Face datasets need `datasets`. If the optional
dependency is absent, `read` returns `{"status": "blocked_dependency"}` rather
than silently converting or fabricating rows.

## 4. Model access

The six adapters are:

1. external predictions (no GPU, no network)
2. HF classification (local files only, `trust_remote_code=False`)
3. controlled local PyTorch (`weights_only=True`)
4. controlled local generative LLM (`local_files_only=True`)
5. authorized OpenAI-compatible API (requires `YJ_ALLOW_NETWORK=1` and env credentials; no secrets logged)
6. custom Python adapter (blocked by default; requires `YJ_ALLOW_CUSTOM_CODE=1` and a matching SHA256)

External prediction evaluation never imports torch/transformers and needs no GPU.

## 5. Studio

Open Studio and use **插件管理** to inspect manifests and **任务向导** to pick a
dataset/task/model. The wizard returns field mapping, missing fields, metrics,
GPU requirement and compatibility. It does not write JSON for the user.
