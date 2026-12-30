# Plugin Tutorial (English)

Plugin kinds: `dataset`, `model`, `metric`, `diagnostic`, `report`, `task`.

## Minimal metric plugin

```python
from agent.plugins.base import MetricPlugin

class MyMetricPlugin(MetricPlugin):
    manifest = {
        "schema": "yuejian.plugin.v1",
        "id": "my_metric",
        "kind": "metric",
        "version": "1.0.0",
        "contract": {
            "input": {"pairs": "[gold,pred]"},
            "output": {"my_score": "number"},
        },
        "capabilities": {"metrics": ["my_score"], "modalities": ["text"]},
        "permissions": ["read_dataset"],
        "tests": ["test_my_metric.py::test_contract"],
        "provenance": "deterministic; no training",
    }

    def compute(self, pairs, task=None):
        return {"my_score": 0.0}
```

Rules:

- No network, no training, no writes outside authorized roots.
- Keep SHA256 and provenance for real data.
- Return `BLOCKED` when real data is unavailable; never substitute synthetic data as real evidence.
- Cross-check metrics against an official/reference implementation and record the delta.

## Image and point-cloud plugins

- Image: `image_auroc`, `image_ap`, `pixel_auroc`, `pixel_ap`, `fpr_at_threshold`, `miss_rate_at_threshold`.
- Point cloud: `inlier_ratio`, `feature_matching_recall`, `registration_recall`, `rotation_error_deg`, `translation_error`.

If a real path is outside allowed roots, return `PATH_OUTSIDE_ALLOWED_ROOTS`; do not bypass validation.
