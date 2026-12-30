# Dependencies (Agent 0.6 / package 0.6.0rc3)

- Core evaluator and Agent planner: Python 3.10+ standard library only.
- `yuejian-agent dataset-profile` / external prediction evaluation: no GPU, no torch,
  no transformers.
- Optional `ml`: `torch`, `transformers` (only local HF/PyTorch/generative adapters;
  install separately; not required for external-prediction evaluation).
- Optional `datasets`: `pyarrow` for Parquet, `datasets` for Hugging Face dataset
  loading. Missing packages return `blocked_dependency`, never an invented table.
- Optional network: authorized OpenAI-compatible endpoint only with
  `YJ_ALLOW_NETWORK=1` and explicit config authorization. No default network call.
- Custom Python adapter: blocked by default; opt-in with `YJ_ALLOW_CUSTOM_CODE=1`
  and a matching SHA256. This is not an installer default.

The wheel is offline: it does not download weights or datasets during install.
P9 external missing datasets are recorded as `BLOCKED`, not replaced with synthetic
data.
