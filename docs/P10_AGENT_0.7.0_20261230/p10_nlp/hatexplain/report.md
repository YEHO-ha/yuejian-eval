# Generic evaluation: hatexplain_zeroshot

Adapter: `mdeberta_zero_shot_hatexplain` (deterministic reference baseline, not a trained model claim)

Dataset SHA256: `f4099186aa7989b13fd7dcd48badbb5e7d24c69bffce15a2a8bce40329d338ee`

```json
{
  "kind": "classification",
  "total": 600,
  "scored": 600,
  "coverage": 1.0,
  "accuracy": 0.356667,
  "macro_f1": 0.315244,
  "per_class": {
    "hatespeech": {
      "precision": 0.329545,
      "recall": 0.29,
      "f1": 0.308511,
      "support": 200
    },
    "normal": {
      "precision": 0.552632,
      "recall": 0.105,
      "f1": 0.176471,
      "support": 200
    },
    "offensive": {
      "precision": 0.349741,
      "recall": 0.675,
      "f1": 0.460751,
      "support": 200
    }
  },
  "confusion": {
    "hatespeech": {
      "hatespeech": 58,
      "normal": 6,
      "offensive": 136
    },
    "normal": {
      "hatespeech": 64,
      "normal": 21,
      "offensive": 115
    },
    "offensive": {
      "hatespeech": 54,
      "normal": 11,
      "offensive": 135
    }
  }
}
```
