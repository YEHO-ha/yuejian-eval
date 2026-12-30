# Generic evaluation: ragtruth_cls_model

Adapter: `lettuce-large-ragtruth` (deterministic reference baseline, not a trained model claim)

Dataset SHA256: `365618f93cdabbc409213d4d240f538ae9dff5070182c078ac36c3f616dba636`

```json
{
  "kind": "classification",
  "total": 50,
  "scored": 50,
  "coverage": 1.0,
  "accuracy": 0.92,
  "macro_f1": 0.92,
  "per_class": {
    "faithful": {
      "precision": 0.92,
      "recall": 0.92,
      "f1": 0.92,
      "support": 25
    },
    "hallucinated": {
      "precision": 0.92,
      "recall": 0.92,
      "f1": 0.92,
      "support": 25
    }
  },
  "confusion": {
    "faithful": {
      "faithful": 23,
      "hallucinated": 2
    },
    "hallucinated": {
      "faithful": 2,
      "hallucinated": 23
    }
  }
}
```
