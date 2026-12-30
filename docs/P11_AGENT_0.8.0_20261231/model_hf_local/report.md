# Generic evaluation: p11_hf_local

Adapter: `p11-hf-local-mdeberta` (deterministic reference baseline, not a trained model claim)

Dataset SHA256: `1f32a207ca036b4299b11f832bbc3dec9f0ff5e970352f7e6227edab1997387d`

```json
{
  "kind": "classification",
  "total": 3,
  "scored": 3,
  "coverage": 1.0,
  "accuracy": 0.666667,
  "macro_f1": 0.555556,
  "per_class": {
    "insufficient": {
      "precision": 0.0,
      "recall": 0.0,
      "f1": 0.0,
      "support": 0
    },
    "refutes": {
      "precision": 1.0,
      "recall": 1.0,
      "f1": 1.0,
      "support": 1
    },
    "supports": {
      "precision": 1.0,
      "recall": 0.5,
      "f1": 0.666667,
      "support": 2
    }
  },
  "confusion": {
    "insufficient": {
      "insufficient": 0,
      "refutes": 0,
      "supports": 0
    },
    "refutes": {
      "insufficient": 0,
      "refutes": 1,
      "supports": 0
    },
    "supports": {
      "insufficient": 1,
      "refutes": 0,
      "supports": 1
    }
  }
}
```
