"""Evidence-length quality routing between two models (V8 r91 finding, deployable heuristic).

When the deployment input may contain truncated/partial evidence, a model trained with
partial/long augmentation (g13-like) outperforms a model tuned for complete evidence
(g10-like), and vice-versa. Route each sample by the character length of its evidence:
short (<= threshold) -> short_model predictions, long -> long_model predictions.

Standard library only.

CLI:
  python tools/quality_route.py --samples s.jsonl \
      --pred short=g13_preds.jsonl --pred long=g10_preds.jsonl \
      --threshold 100 [--text-field evidence] [--out routed.jsonl]
"""
import argparse
import json

try:  # installed package: yuejian_tools.quality_route -> .compose
    from .compose import _load_jsonl, load_preds, metrics
except ImportError:
    try:  # source checkout / unittest discover (from repo root)
        from tools.compose import _load_jsonl, load_preds, metrics
    except ImportError:  # direct script run: sys.path[0] is the tools/ directory
        from compose import _load_jsonl, load_preds, metrics


def route_by_length(sample_len, preds_short, preds_long, threshold):
    """Return ({id: pred}, missing) choosing short/long model by evidence length."""
    out, missing = {}, []
    for rid, ln in sample_len.items():
        src = preds_short if ln <= threshold else preds_long
        p = src.get(rid)
        if p is None:
            missing.append(rid)
            continue
        out[rid] = p
    return out, missing


def main(argv=None):
    ap = argparse.ArgumentParser(description="Route predictions between short- and long-evidence models by length.")
    ap.add_argument("--samples", required=True)
    ap.add_argument("--pred", action="append", default=[], help="short=path and long=path")
    ap.add_argument("--threshold", type=int, required=True, help="evidence char length cutoff")
    ap.add_argument("--text-field", default="evidence", help="sample field holding the evidence text")
    ap.add_argument("--out")
    args = ap.parse_args(argv)

    preds = {}
    for spec in args.pred:
        if "=" not in spec:
            ap.error("--pred must be key=path")
        k, p = spec.split("=", 1)
        preds[k.strip()] = load_preds(p)
    for need in ("short", "long"):
        if need not in preds:
            ap.error("--pred short=... and --pred long=... are both required")

    sample_len, gold = {}, {}
    for r in _load_jsonl(args.samples):
        text = r.get(args.text_field, "")
        sample_len[r["id"]] = len(text)
        ref = r.get("reference") or {}
        if "relation" in ref:
            gold[r["id"]] = ref["relation"]

    routed, missing = route_by_length(sample_len, preds["short"], preds["long"], args.threshold)
    result = metrics(routed, gold)
    result["routed"] = len(routed)
    result["missing"] = len(missing)
    result["threshold"] = args.threshold
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            for rid in routed:
                fh.write(json.dumps({"id": rid, "pred": routed[rid]}, ensure_ascii=False) + "\n")
    return 0 if result.get("n", 0) > 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
