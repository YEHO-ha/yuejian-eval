"""Aggregation audit: for a multi-evidence corpus, does judging each evidence sentence alone and
aggregating beat pushing everything into one input?

This is not academic. With a model trained on concatenated evidence, per-sentence judging is
out of distribution and loses badly (measured: -14.3pp on 1132 CFEVER-dev claims, -18.0pp on 533
test claims), and a single-evidence judge on a 'supports' claim tends to answer 'insufficient'.
So before anyone builds a map-reduce verifier, measure their own model on their own corpus.

Library use:
    from aggregate_audit import audit
    rep = audit(items, judge)          # items: [{'claim':..., 'evidence':[{'text':...}], 'label':...}]
    # judge(premise_text, claim) -> [p_supports, p_refutes, p_insufficient]

CLI (needs a yuejian backend that returns scores):
    python tools/aggregate_audit.py CORPUS.jsonl --model=local:/path/to/model --out=report.json
"""
import argparse
import collections
import json
import sys

LABELS = ("supports", "refutes", "insufficient")


def _argmax(p):
    return LABELS[max(range(len(p)), key=lambda i: p[i])]


def agg_concat(p, per=None):
    """Treat the joined-input probabilities as the answer (the 'no aggregation' arm)."""
    return _argmax(p)


def agg_max(per):
    """A claim is supported if ANY evidence supports it; refuted if any refutes; else insufficient."""
    return _argmax([max(x[0] for x in per), max(x[1] for x in per), min(x[2] for x in per)])


def agg_vote(per):
    votes = collections.Counter(_argmax(x) for x in per)
    if votes["supports"]:
        return "supports"
    if votes["refutes"]:
        return "refutes"
    return "insufficient"


def agg_first(per):
    return _argmax(per[0])


def audit(items, judge, max_evidence=10, progress=None):
    """Run the four arms over `items` (multi-evidence rows) and return per-arm accuracy.

    `judge(premise, claim)` must return a probability list in LABELS order.
    Rows with <2 evidence sentences are skipped: aggregation is the identity there and would only
    flatter the arms.
    """
    rows = []
    for i, it in enumerate(items):
        evs = [e["text"] if isinstance(e, dict) else str(e) for e in it.get("evidence") or []]
        if len(evs) < 2:
            continue
        evs = evs[:max_evidence]
        claim = it.get("claim") or it.get("question") or ""
        p_all = judge("\n".join(evs), claim)
        per = [judge(t, claim) for t in evs]
        rows.append({"id": it.get("uid") or it.get("id") or str(i), "n_ev": len(evs), "gold": it["label"],
                     "concat": agg_concat(p_all), "max": agg_max(per), "vote": agg_vote(per),
                     "first": agg_first(per)})
        if progress and len(rows) % 100 == 0:
            progress(len(rows))
    return report(rows)


def report(rows):
    if not rows:
        return {"n": 0, "arms": {}, "by_n_evidence": {}, "delta_concat_minus_vote_pp": None,
                "note": "no multi-evidence rows (aggregation is the identity for single-evidence rows)"}
    out = {"n": len(rows), "arms": {}}
    for arm in ("concat", "max", "vote", "first"):
        ok = sum(1 for r in rows if r[arm] == r["gold"])
        base = sum(1 for r in rows if r["gold"] == "supports")
        ok_sup = sum(1 for r in rows if r["gold"] == "supports" and r[arm] == "supports")
        out["arms"][arm] = {"accuracy": round(ok / len(rows), 4), "correct": ok,
                            "supports_recall": round(ok_sup / base, 4) if base else None}
    by_n = {}
    for n in sorted({r["n_ev"] for r in rows}):
        sub = [r for r in rows if r["n_ev"] == n]
        by_n[str(n)] = {arm: round(sum(1 for r in sub if r[arm] == r["gold"]) / len(sub), 4)
                        for arm in ("concat", "max", "vote")}
        by_n[str(n)]["n"] = len(sub)
    out["by_n_evidence"] = by_n
    out["delta_concat_minus_vote_pp"] = round((out["arms"]["concat"]["accuracy"]
                                              - out["arms"]["vote"]["accuracy"]) * 100, 2)
    return out


def make_local_judge(model_dir, max_length=384):
    import torch
    from transformers import AutoTokenizer, AutoModelForSequenceClassification
    tok = AutoTokenizer.from_pretrained(model_dir)
    model = AutoModelForSequenceClassification.from_pretrained(model_dir).to("cuda").eval()
    # derived tristate models decode positionally
    with torch.no_grad():
        def judge(premise, claim):
            enc = tok(premise, claim, truncation=True, max_length=max_length, return_tensors="pt")
            enc = {k: v.to("cuda") for k, v in enc.items()}
            return torch.softmax(model(**enc).logits[0], dim=-1).cpu().tolist()
    return judge


def main(argv=None):
    ap = argparse.ArgumentParser(description="does per-evidence aggregation beat concatenation for YOUR model?")
    ap.add_argument("corpus")
    ap.add_argument("--model", required=True, help="local:/path/to/model")
    ap.add_argument("--out", default=None)
    ap.add_argument("--max-evidence", type=int, default=10)
    args = ap.parse_args(argv[1:] if argv else sys.argv[1:])
    if not args.model.startswith("local:"):
        print("only local: models are supported by this CLI")
        return 2
    items = [json.loads(l) for l in open(args.corpus, encoding="utf-8-sig") if l.strip()]
    judge = make_local_judge(args.model.split(":", 1)[1])
    rep = audit(items, judge, max_evidence=args.max_evidence, progress=lambda n: print("judged", n, flush=True))
    text = json.dumps(rep, ensure_ascii=False, indent=2)
    if args.out:
        open(args.out, "w", encoding="utf-8").write(text)
        print("WROTE", args.out)
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
