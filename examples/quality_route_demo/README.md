# quality_route_demo — evidence-length quality routing

Demo for `tools/quality_route.py`: route each sample to a **short-evidence model** or a
**long-evidence model** by evidence character length (threshold 100), then report unified metrics.

Rationale (V8 r91, controlled synthetic): a partial/long-augmented model is much stronger on
truncated evidence (partial insuff .998 vs .806), while a mixed-complete-evidence model is stronger
on full Chinese evidence (insuff .912 vs .464). So pick the model by expected evidence quality.

```bash
python tools/quality_route.py \
  --samples examples/quality_route_demo/samples.jsonl \
  --pred short=examples/quality_route_demo/pred_short.jsonl \
  --pred long=examples/quality_route_demo/pred_long.jsonl \
  --threshold 100
```

> Toy demo only; not a capability claim. Controlled synthetic evidence.
