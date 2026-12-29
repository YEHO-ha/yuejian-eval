# Generic evaluation: ragtruth_cls

Adapter: `lexical_overlap_classifier` (deterministic reference baseline, not a trained model claim)

Dataset SHA256: `365618f93cdabbc409213d4d240f538ae9dff5070182c078ac36c3f616dba636`

```json
{
  "kind": "classification",
  "total": 50,
  "scored": 50,
  "coverage": 1.0,
  "accuracy": 0.66,
  "macro_f1": 0.648615,
  "per_class": {
    "faithful": {
      "precision": 0.617647,
      "recall": 0.84,
      "f1": 0.711864,
      "support": 25
    },
    "hallucinated": {
      "precision": 0.75,
      "recall": 0.48,
      "f1": 0.585366,
      "support": 25
    }
  },
  "confusion": {
    "faithful": {
      "faithful": 21,
      "hallucinated": 4
    },
    "hallucinated": {
      "faithful": 13,
      "hallucinated": 12
    }
  }
}
```
