# Generic evaluation: anli_nli

Adapter: `mdeberta_nli` (deterministic reference baseline, not a trained model claim)

Dataset SHA256: `eac13c2f09c954b14a0b2d9054c57af5355e611add7fc6b42169925cd10083ed`

```json
{
  "kind": "classification",
  "total": 300,
  "scored": 300,
  "coverage": 1.0,
  "accuracy": 0.686667,
  "macro_f1": 0.682737,
  "per_class": {
    "contradiction": {
      "precision": 0.744444,
      "recall": 0.67,
      "f1": 0.705263,
      "support": 100
    },
    "entailment": {
      "precision": 0.723684,
      "recall": 0.55,
      "f1": 0.625,
      "support": 100
    },
    "neutral": {
      "precision": 0.626866,
      "recall": 0.84,
      "f1": 0.717949,
      "support": 100
    }
  },
  "confusion": {
    "contradiction": {
      "contradiction": 67,
      "entailment": 15,
      "neutral": 18
    },
    "entailment": {
      "contradiction": 13,
      "entailment": 55,
      "neutral": 32
    },
    "neutral": {
      "contradiction": 10,
      "entailment": 6,
      "neutral": 84
    }
  }
}
```
