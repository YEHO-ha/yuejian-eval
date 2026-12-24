"""Evidence-count stress + evidence-select for the YueJian workbench (the I05/I09 capability, productised).

The measured failure mode (I05) and its training-free fix (I09): as the number of evidence passages
grows, relation accuracy collapses because attention is diluted (NOT truncation - maxlen 2048 is no
better); selecting the single evidence most lexically overlapping the claim (bigram-Jaccard top-1)
before verification recovers it to within ~0.5pp of the single-evidence ceiling.

This module is pure-python and ML-free: the scorer is injected, so it runs with a deterministic stub
in CI, or with any real backend. It provides:
  build_multi(rows, K, seed)   -> rows with K evidence passages (originals + real distractors from the pool)
  select(claim, evidences, k)  -> top-k evidences by claim-evidence bigram Jaccard
  run(rows, scorer, K_list, use_select) -> {K: accuracy} degradation curve

CLI: python tools/evidence_stress.py --samples examples/v6_canto/samples.jsonl --K 1,2,4,6 [--select] [--stub]
"""
import argparse
import json
import random
import re
import sys


def _norm(s):
    return re.sub(r"\s+", "", s or "")


def _bigrams(s):
    s = _norm(s)
    return {s[i:i + 2] for i in range(len(s) - 1)} if len(s) > 1 else set()


def jaccard(a, b):
    A, B = _bigrams(a), _bigrams(b)
    return len(A & B) / max(1, len(A | B))


def _claim_of(row):
    return row.get("answer") or row.get("claim") or ""


def _gold_of(row):
    ref = row.get("reference")
    if isinstance(ref, dict):
        return ref.get("relation")
    return row.get("label") or row.get("expected") or row.get("gold")


def select(claim, evidences, topk=1):
    """Return top-k evidence dicts by claim-evidence bigram Jaccard (deterministic tie-break by id)."""
    ranked = sorted(evidences, key=lambda e: (-jaccard(claim, e.get("text", "")), str(e.get("id"))))
    return ranked[:max(0, topk)]


def build_multi(rows, K, seed=17, cap=120):
    """Give each row K evidence passages: its own + real distractors drawn from the global pool."""
    rng = random.Random(seed)
    pool = [e for r in rows for e in r.get("evidence", [])]
    out = []
    for r in rows:
        base = [dict(e) for e in r.get("evidence", [])]
        evs = list(base)
        guard = 0
        while len(evs) < K and pool and guard < 10000:
            guard += 1
            c = dict(rng.choice(pool))
            if c.get("text") not in {e.get("text") for e in evs}:
                c["text"] = c.get("text", "")[:cap]
                evs.append(c)
        rng.shuffle(evs)
        # reassign ids uniquely within the row so the output is a schema-valid samples file
        # (the pool reuses ids like e0; duplicate evidence ids are rejected by the loader)
        evs = [dict(e, id="e%d" % i) for i, e in enumerate(evs)]
        row = dict(r)
        row["evidence"] = evs
        out.append(row)
    return out


def run(rows, scorer, K_list, use_select=False, topk=1, seed=17):
    """scorer(claim, evidences) -> predicted relation label. Returns {K: accuracy}."""
    curve = {}
    for K in K_list:
        multi = build_multi(rows, K, seed)
        correct = 0
        for r in multi:
            claim = _claim_of(r)
            evs = select(claim, r["evidence"], topk) if use_select else r["evidence"]
            if scorer(claim, evs) == _gold_of(r):
                correct += 1
        curve[K] = round(correct / len(multi), 4) if multi else None
    return curve


def stub_scorer(threshold=0.15):
    """ML-free scorer: supports if the claim's bigrams overlap any evidence above threshold, else refutes."""
    def _score(claim, evidences):
        best = max((jaccard(claim, e.get("text", "")) for e in evidences), default=0.0)
        return "supports" if best >= threshold else "refutes"
    return _score


def main(argv=None):
    ap = argparse.ArgumentParser(description="Evidence-count stress + evidence-select")
    ap.add_argument("--samples", required=True)
    ap.add_argument("--K", default="1,2,4,6")
    ap.add_argument("--select", action="store_true")
    ap.add_argument("--topk", type=int, default=1)
    ap.add_argument("--seed", type=int, default=17)
    ap.add_argument("--stub", action="store_true", help="use the ML-free lexical stub scorer")
    ap.add_argument("--out", default=None)
    args = ap.parse_args(argv)
    rows = [json.loads(l) for l in open(args.samples, encoding="utf-8-sig") if l.strip()]
    if not args.stub:
        print("only --stub scorer is bundled; wire a real backend by importing run()", file=sys.stderr)
        return 2
    K_list = [int(x) for x in args.K.split(",") if x.strip()]
    curve = run(rows, stub_scorer(), K_list, use_select=args.select, topk=args.topk, seed=args.seed)
    report = {"n": len(rows), "select": args.select, "topk": args.topk, "curve": curve}
    print(json.dumps(report, ensure_ascii=False))
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=1)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
