#!/usr/bin/env python3
"""Real-backend end-to-end check for YueJian Eval.

Drives a *real* backend (a local HuggingFace tristate model via `LocalRelationAdapter`, or a
deterministic stub for CI plumbing checks) over a schema-valid samples file, produces predictions,
runs the unified evaluation, renders the offline Studio report, and **independently recomputes**
the relation accuracy/macro-F1 from the predictions to assert the software's own metrics are
correct. This is the reusable form of the r265 manual server run.

Usage (real model, needs torch/transformers):
  python tools/real_backend_check.py --samples examples/v6_canto/samples.jsonl \
      --model-dir /path/to/tristate_model --out-dir out/ --device cuda --max-length 256

Usage (no ML deps, plumbing self-check):
  python tools/real_backend_check.py --samples examples/v6_canto/samples.jsonl --stub --out-dir out/

Exit code 0 iff the software metric matches the independent recompute (and artifacts were written).
"""
import argparse
import hashlib
import json
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_HERE)
sys.path.insert(0, _ROOT)
sys.path.insert(0, _HERE)

LABELS = ("supports", "refutes", "insufficient")


class StubAdapter:
    """Deterministic, ML-free adapter used only to exercise the plumbing end-to-end."""

    def capabilities(self):
        return {"relation": True, "localization": False, "citation": False, "source": "stub"}

    def predict(self, sample):
        key = (sample.get("question", "") + "|" + " ".join(
            e.get("text", "") for e in sample.get("evidence", []))).encode("utf-8")
        idx = int(hashlib.sha256(key).hexdigest(), 16) % len(LABELS)
        scores = [0.0, 0.0, 0.0]
        scores[idx] = 1.0
        return {"status": "completed", "relation": LABELS[idx],
                "evidence_ids": [], "spans": [], "scores": scores}


def relation_recompute(samples, predictions):
    """Independent relation-only accuracy + macro-F1 over completed predictions with known gold."""
    gold = {lab: 0 for lab in LABELS}
    pred = {lab: 0 for lab in LABELS}
    hit = {lab: 0 for lab in LABELS}
    completed = correct = 0
    for sid, sample in samples.items():
        out = predictions.get(sid)
        if not out or out.get("status") != "completed":
            continue
        ref = sample.get("reference")
        if not ref or ref.get("relation") not in LABELS:
            continue
        g = ref["relation"]
        p = out["relation"]
        completed += 1
        gold[g] += 1
        pred[p] += 1
        if g == p:
            hit[g] += 1
            correct += 1
    macro = None
    if all(gold[k] for k in LABELS):
        macro = sum(2 * hit[k] / (gold[k] + pred[k]) for k in LABELS) / 3
    return {"completed": completed, "correct": correct,
            "accuracy": round(correct / completed, 4) if completed else None,
            "macro_f1": round(macro, 6) if macro is not None else None,
            "class_gold": gold, "class_pred": pred, "class_hit": hit}


def _close(a, b):
    if a is None or b is None:
        return a == b
    return abs(float(a) - float(b)) <= 1e-6


def reduce_evidence(sample, topk=1):
    """Return a copy of sample whose evidence list is reduced to the top-k most claim-overlapping
    passages (bigram Jaccard). This is the I09 evidence-select front end, applied at the service entry."""
    ev = sample.get("evidence") or []
    if len(ev) <= topk:
        return sample
    try:
        from evidence_stress import jaccard
    except ImportError:
        try:
            from tools.evidence_stress import jaccard
        except ImportError:
            from .evidence_stress import jaccard
    claim = sample.get("answer", "")
    ranked = sorted(ev, key=lambda e: (-jaccard(claim, e.get("text", "")), str(e.get("id"))))[:topk]
    out = dict(sample)
    out["evidence"] = ranked
    return out


def run(samples_path, adapter, out_dir, include_text=False, limit=None, evidence_select=False):
    import yuejian_eval as yje
    samples = yje.load(samples_path)
    if limit:
        keys = list(samples)[:limit]
        samples = {k: samples[k] for k in keys}
    if evidence_select:
        samples = {k: reduce_evidence(v) for k, v in samples.items()}
    predictions = {out["id"]: {k: v for k, v in out.items() if k != "id"}
                   for out in yje.infer(samples, adapter)}
    result = yje.summary(samples, predictions)
    indep = relation_recompute(samples, predictions)

    match_macro = _close(result.get("macro_f1"), indep["macro_f1"])
    per_class_ok = True
    for lab in LABELS:
        if not _close((result.get("per_class") or {}).get(lab, {}).get("f1"),
                      (2 * indep["class_hit"][lab] / (indep["class_gold"][lab] + indep["class_pred"][lab]))
                      if (indep["class_gold"][lab] + indep["class_pred"][lab]) else 0.0):
            per_class_ok = False

    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "preds.jsonl"), "w", encoding="utf-8", newline="\n") as fh:
        for key, out in predictions.items():
            fh.write(json.dumps({"id": key, **out}, ensure_ascii=False) + "\n")
    with open(os.path.join(out_dir, "report.json"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(yje.export_report(result, "json"))
    with open(os.path.join(out_dir, "report.html"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(yje.render(result, samples, predictions, include_text))

    verdict = {
        "samples": os.path.basename(str(samples_path)),
        "n": len(samples),
        "completed": indep["completed"],
        "coverage": result.get("coverage"),
        "software_macro_f1": result.get("macro_f1"),
        "independent_macro_f1": indep["macro_f1"],
        "independent_accuracy": indep["accuracy"],
        "per_class_match": per_class_ok,
        "match": bool(match_macro and per_class_ok),
        "out_dir": os.path.abspath(out_dir),
    }
    return verdict


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--samples", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--model-dir", help="local HF tristate model dir (needs torch/transformers)")
    ap.add_argument("--stub", action="store_true", help="use deterministic ML-free adapter (plumbing check)")
    ap.add_argument("--label-order", default="supports,refutes,insufficient")
    ap.add_argument("--device", default=None)
    ap.add_argument("--max-length", type=int, default=256)
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--include-text", action="store_true")
    ap.add_argument("--evidence-select", action="store_true",
                    help="reduce each sample's evidence to the top-1 claim-overlapping passage before predict (I09)")
    args = ap.parse_args(argv)

    if bool(args.model_dir) == bool(args.stub):
        ap.error("exactly one of --model-dir or --stub is required")
    if args.stub:
        adapter = StubAdapter()
    else:
        from backend_preflight import assert_backend_available
        assert_backend_available()  # fail loud if torch/transformers can't actually run (no silent coverage 0)
        from local_backend import LocalRelationAdapter
        from labels import resolve_order
        order = resolve_order(args.label_order, args.model_dir)
        adapter = LocalRelationAdapter(args.model_dir, label_order=order,
                                       max_length=args.max_length, device=args.device)
    verdict = run(args.samples, adapter, args.out_dir,
                  include_text=args.include_text, limit=args.limit,
                  evidence_select=args.evidence_select)
    print(json.dumps(verdict, ensure_ascii=False, indent=2))
    return 0 if verdict["match"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
