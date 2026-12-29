# RAGTruth generic-evaluation fixture

This directory contains a 50-row subset of **RAGTruth** used to validate the generic
classification and character-span evaluation flows on a real external task.

- Upstream: RAGTruth — *RAGTruth: A Hallucination Corpus for Developing Trustworthy
  Retrieval-Augmented Language Models* (Particle Media, 2023).
- License: MIT (see `LICENSE`, copied from the upstream corpus).
- Subset construction: test split, 25 responses with annotated hallucination spans and
  25 without; source context joined from `source_info.jsonl`; no labels were invented.
  The original `response.jsonl`/`source_info.jsonl` remain on the private server; this
  directory keeps only a small auditable fixture.
- The adapter in `generic_tasks.json` is a **deterministic lexical baseline**, not a
  trained model. Reported metrics measure the flow and baseline only; they are not a
  model-quality claim.

Run:

```bash
python -m agent.generic_eval --config examples/ragtruth_generic/generic_tasks.json --task ragtruth_cls --confirm
python -m agent.generic_eval --config examples/ragtruth_generic/generic_tasks.json --task ragtruth_span --confirm
# real model precomputed predictions (lettuce-large, revision bbd778...; no weights here)
python -m agent.generic_eval --config examples/ragtruth_generic/generic_tasks.json --task ragtruth_cls_model --confirm
python -m agent.generic_eval --config examples/ragtruth_generic/generic_tasks.json --task ragtruth_span_model --confirm
```

`lettuce_large_predictions.jsonl` is a 50-row prediction file keyed by id, produced by an
authorized server run of RAGTruth_Eval lettuce-large. The `precomputed` adapter only joins
predictions by id and evaluates them; it does not load or train weights.

Each run writes `predictions.jsonl`, `metrics.json`, `run.json` and `report.md` under
`examples/ragtruth_generic/runs/<task>/`.
