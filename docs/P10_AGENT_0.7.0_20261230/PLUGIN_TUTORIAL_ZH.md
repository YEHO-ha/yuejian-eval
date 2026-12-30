# 插件教程（中文）

统一插件类型：`dataset`、`model`、`metric`、`diagnostic`、`report`、`task`。

## 最小指标插件

```python
from agent.plugins.base import MetricPlugin

class MyMetricPlugin(MetricPlugin):
    manifest = {
        "id": "my_metric",
        "kind": "metric",
        "version": "1.0.0",
        "input": {"pairs": "[gold,pred]"},
        "output": {"my_score": "number"},
        "capabilities": {"modalities": ["text"]},
        "tests": ["test_my_metric.py::test_contract"],
        "provenance": "deterministic; no training",
    }

    def compute(self, pairs, task=None):
        return {"my_score": 0.0}
```

要求：

- 不联网、不训练、不写未授权路径；
- 读取真实数据时保留 SHA256 与来源；
- 缺真实数据时返回 `BLOCKED`，不要用合成数据造假；
- 指标实现与官方/参考实现做交叉核对，并记录差值。

## 图像/点云插件

- 图像：`image_auroc`、`image_ap`、`pixel_auroc`、`pixel_ap`、`fpr_at_threshold`、`miss_rate_at_threshold`；
- 点云：`inlier_ratio`、`feature_matching_recall`、`registration_recall`、`rotation_error_deg`、`translation_error`。

真实数据路径不在允许目录内时，返回 `PATH_OUTSIDE_ALLOWED_ROOTS`，不要绕过校验。
