#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""error_attrib.py — attribute a target class's errors by surface evidence sufficiency.

Given a labelled set ({id,claim,evidence,gold}) and one model's probabilities
({order,probs} rows, same row order), report:
  - confusion matrix + per-class P/R/F1 (gold order = first row's `order`)
  - for a chosen --label (e.g. refutes): split its rows into
      * correct
      * error/low_evidence_artifact  (evidence is sparse: low 2-gram overlap AND low
        claim-digit coverage -> predicting another label, often "insufficient", is
        arguably defensible => probable construction/label noise)
      * error/fine_conflict_missed   (evidence overlaps / shares claim numbers but the
        model still misses the fine-grained conflict => genuine model weakness)
Each bucket reports n, mean confidence, mean 2-gram overlap, mean digit coverage.

Pure stdlib; value-of-metrics only (no weights). This is a HEURISTIC attribution using
surface features (2-gram overlap / digit coverage), NOT gold annotation.

CLI:
  python -m yuejian_tools.error_attrib diagnose --data set.jsonl --probs p.jsonl \
      --label refutes [--overlap-min 0.20] [--digitcov-min 0.5] [--out r.json]
  python -m yuejian_tools.error_attrib triage --data set.jsonl \
      --probs s1.jsonl --probs s2.jsonl [--probs s3.jsonl] --label supports [--out r.json]
"""
import argparse
import json
import re
import sys

_DIGIT = re.compile(r"[0-9]+")


def _load(path):
    rows = []
    with open(path, "r", encoding="utf-8-sig") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def _shingles(text):
    t = "".join(ch for ch in str(text) if not ch.isspace())
    return set(t[i:i + 2] for i in range(len(t) - 1))


def bigram_overlap(claim, evidence):
    a = _shingles(claim)
    if not a:
        return 0.0
    b = _shingles(evidence)
    return len(a & b) / float(len(a))


def digit_coverage(claim, evidence):
    ds = _DIGIT.findall(str(claim))
    if not ds:
        return None
    ev = str(evidence)
    hit = sum(1 for d in ds if d in ev)
    return hit / float(len(ds))


def _argmax(order, probs):
    if not probs:
        return None
    k = max(range(len(probs)), key=lambda i: probs[i])
    return order[k]


def _conf_margin(probs):
    if not probs:
        return 0.0, 0.0
    s = sorted(probs, reverse=True)
    return s[0], (s[0] - s[1] if len(s) > 1 else s[0])


def diagnose(data, probs_rows, label, overlap_min=0.20, digitcov_min=0.5,
             evidence_key="evidence", claim_key="claim", gold_key="gold"):
    if len(data) != len(probs_rows):
        raise ValueError("data (%d) and probs (%d) length mismatch" % (len(data), len(probs_rows)))
    order = None
    for p in probs_rows:
        if "order" in p:
            order = p["order"]
            break
    if not order:
        raise ValueError("probs rows need an 'order' field")
    n = len(data)
    conf = {g: {p: 0 for p in order} for g in order}
    rows = []
    for d, p in zip(data, probs_rows):
        pred = _argmax(p["order"], p["probs"])
        gold = d.get(gold_key)
        cf, mg = _conf_margin(p["probs"])
        conf.setdefault(gold, {q: 0 for q in order})
        conf[gold][pred] += 1
        rows.append((d, gold, pred, cf, mg))

    per_class = {}
    for c in order:
        tp = conf[c][c]
        fn = sum(conf[c].values()) - tp
        fp = sum(conf[g][c] for g in order) - tp
        P = tp / (tp + fp) if tp + fp else 0.0
        R = tp / (tp + fn) if tp + fn else 0.0
        F = 2 * P * R / (P + R) if P + R else 0.0
        per_class[c] = {"P": round(P, 4), "R": round(R, 4), "F1": round(F, 4)}
    acc = sum(conf[c][c] for c in order) / n if n else 0.0
    macro = sum(per_class[c]["F1"] for c in order) / len(order)

    buckets = {"correct": [], "error/low_evidence_artifact": [], "error/fine_conflict_missed": []}
    for d, gold, pred, cf, mg in rows:
        if gold != label:
            continue
        if pred == label:
            buckets["correct"].append((d, pred, cf, mg))
            continue
        ov = bigram_overlap(d.get(claim_key, ""), d.get(evidence_key, ""))
        dc = digit_coverage(d.get(claim_key, ""), d.get(evidence_key, ""))
        sparse = (ov < overlap_min) and (dc is None or dc < digitcov_min)
        key = "error/low_evidence_artifact" if sparse else "error/fine_conflict_missed"
        buckets[key].append((d, pred, cf, mg))

    def summarize(items):
        if not items:
            return {"n": 0}
        ovs = [bigram_overlap(d.get(claim_key, ""), d.get(evidence_key, "")) for d, *_ in items]
        dcs = [digit_coverage(d.get(claim_key, ""), d.get(evidence_key, "")) for d, *_ in items]
        dcs = [x for x in dcs if x is not None]
        cfs = [cf for _, _, cf, _ in items]
        preds = {}
        for _, pred, _, _ in items:
            preds[pred] = preds.get(pred, 0) + 1
        return {"n": len(items),
                "mean_conf": round(sum(cfs) / len(cfs), 4),
                "mean_bigram_overlap": round(sum(ovs) / len(ovs), 4),
                "mean_digit_coverage": (round(sum(dcs) / len(dcs), 4) if dcs else None),
                "pred_dist": preds}

    return {
        "n": n, "gold_order": order, "label": label,
        "overlap_min": overlap_min, "digitcov_min": digitcov_min,
        "confusion": conf,
        "per_class": per_class,
        "accuracy": round(acc, 4), "macro_f1": round(macro, 4),
        "label_buckets": {k: summarize(v) for k, v in buckets.items()},
        "note": "surface-feature (2-gram overlap / digit coverage) heuristic attribution, NOT gold annotation",
    }


def triage(data, probs_lists, label, overlap_min=0.20, evidence_key="evidence",
           claim_key="claim", gold_key="gold"):
    """Multi-view label-noise triage for one gold class (e.g. supports).

    probs_lists: >=2 probability dumps over the SAME rows (different seeds / models).
    For rows whose gold == label, classify by cross-view agreement + surface overlap:
      - recoverable_multiview : at least one view predicts the label (a view "sees" it)
      - unstable              : views disagree and none... (some predict label handled above);
                                i.e. all views agree it is NOT the label but disagree on WHICH other
      - hard_representation   : all views agree non-label (same alt pred optional) AND overlap >= min
      - suspected_label_noise : all views agree non-label AND overlap < min (evidence sparse/unrelated
                                -> the gold label is questionable; predicting another label defensible)
    Agreement (all views non-label) is a label-noise PROXY, not a gold ruling.
    """
    if not probs_lists or len(probs_lists) < 2:
        raise ValueError("triage needs >=2 probability views")
    n = len(data)
    for j, pl in enumerate(probs_lists):
        if len(pl) != n:
            raise ValueError("probs view %d length %d != data %d" % (j, len(pl), n))
    order = None
    for p in probs_lists[0]:
        if "order" in p:
            order = p["order"]; break
    if not order:
        raise ValueError("probs need an 'order' field")

    buckets = {"correct_multiview": [], "recoverable_multiview": [],
               "unstable": [], "hard_representation": [], "suspected_label_noise": []}
    total_label = 0
    for i, d in enumerate(data):
        if d.get(gold_key) != label:
            continue
        total_label += 1
        preds = [_argmax(pl[i].get("order", order), pl[i]["probs"]) for pl in probs_lists]
        n_label = sum(1 for x in preds if x == label)
        ov = bigram_overlap(d.get(claim_key, ""), d.get(evidence_key, ""))
        rec = (d, preds, ov)
        if n_label == len(preds):
            buckets["correct_multiview"].append(rec)
        elif n_label > 0:
            buckets["recoverable_multiview"].append(rec)
        else:
            # all views say "not label"
            same_alt = len(set(preds)) == 1
            if not same_alt:
                buckets["unstable"].append(rec)
            elif ov < overlap_min:
                buckets["suspected_label_noise"].append(rec)
            else:
                buckets["hard_representation"].append(rec)

    def summ(items):
        if not items:
            return {"n": 0}
        ovs = [x[2] for x in items]
        from collections import Counter
        alt = Counter(tuple(x[1]) for x in items)
        return {"n": len(items),
                "frac_of_label": round(len(items) / float(total_label), 4),
                "mean_bigram_overlap": round(sum(ovs) / len(ovs), 4),
                "top_alt_pred_tuples": [list(k) for k, _ in alt.most_common(3)]}

    out_b = {k: summ(v) for k, v in buckets.items()}
    rec_if_excl = None
    if total_label:
        excluded = len(buckets["suspected_label_noise"])
        correct = len(buckets["correct_multiview"])
        rec_if_excl = round(correct / float(total_label - excluded), 4) if (total_label - excluded) else None
    return {
        "n": n, "label": label, "views": len(probs_lists),
        "overlap_min": overlap_min, "label_total": total_label,
        "buckets": out_b,
        "recall_multiview": round(len(buckets["correct_multiview"]) / float(total_label), 4) if total_label else None,
        "recall_if_exclude_suspected": rec_if_excl,
        "note": "cross-view agreement = label-noise PROXY (not gold); buckets by agreement + 2-gram overlap",
    }


def main(argv=None):
    ap = argparse.ArgumentParser(prog="error_attrib", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("diagnose", help="confusion + per-class + target-label error attribution")
    s.add_argument("--data", required=True)
    s.add_argument("--probs", required=True)
    s.add_argument("--label", required=True, help="target gold class to attribute, e.g. refutes")
    s.add_argument("--overlap-min", type=float, default=0.20)
    s.add_argument("--digitcov-min", type=float, default=0.5)
    s.add_argument("--claim-key", default="claim")
    s.add_argument("--evidence-key", default="evidence")
    s.add_argument("--gold-key", default="gold")
    s.add_argument("--out", default=None)
    t = sub.add_parser("triage", help="multi-view (>=2 probs) label-noise triage for a gold class")
    t.add_argument("--data", required=True)
    t.add_argument("--probs", action="append", required=True,
                   help="probability dump; repeat for each view/seed (>=2)")
    t.add_argument("--label", required=True, help="gold class to triage, e.g. supports")
    t.add_argument("--overlap-min", type=float, default=0.20)
    t.add_argument("--claim-key", default="claim")
    t.add_argument("--evidence-key", default="evidence")
    t.add_argument("--gold-key", default="gold")
    t.add_argument("--out", default=None)
    a = ap.parse_args(argv)
    if a.cmd == "diagnose":
        rep = diagnose(_load(a.data), _load(a.probs), a.label,
                       overlap_min=a.overlap_min, digitcov_min=a.digitcov_min,
                       claim_key=a.claim_key, evidence_key=a.evidence_key, gold_key=a.gold_key)
        if a.out:
            json.dump(rep, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        print(json.dumps(rep, ensure_ascii=False))
        return 0
    if a.cmd == "triage":
        rep = triage(_load(a.data), [_load(p) for p in a.probs], a.label,
                     overlap_min=a.overlap_min, claim_key=a.claim_key,
                     evidence_key=a.evidence_key, gold_key=a.gold_key)
        if a.out:
            json.dump(rep, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        print(json.dumps(rep, ensure_ascii=False))
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
