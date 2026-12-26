"""Multi-model probability-ensemble evaluation.

Motivation (r523): the same tristate model fine-tuned with different seeds / regularisers (e.g. R-Drop)
is usually evaluated seed-by-seed, then someone eyeballs "the best seed". That both cherry-picks on the
eval set and hides whether ensembling actually helps. This tool takes N probability dumps over the SAME
items -- each row ``{id, order, probs, gold?}`` as produced by ``eval_probs`` -- and reports, per member,
accuracy / macro-F1 / per-class recall; then the **equal-weight probability-average ensemble**'s same
metrics; then the ensemble-vs-member-mean delta. Same-config seeds ensembling UP (and heterogeneous
configs ensembling DOWN, r512) becomes a measured fact instead of an assumption.

Every member must carry the same ``order`` label vector (all dumps from the same eval tool); otherwise
aligning probabilities by position would be unsound and the tool refuses rather than guess.

Usage:
  python tools/ensemble_eval.py --member s17=a.jsonl --member s29=b.jsonl --member s43=c.jsonl \
      [--mode argmax|binary] [--binary-positive supports,refutes] [--out ens.json]

``--mode binary`` additionally reports a 2-class view by grouping the labels named in
``--binary-positive`` (default ``supports,refutes``) against the rest; gold is grouped the same way.
"""
import argparse
import json
import sys


def load(path):
    """Load ``{id, order, probs, gold}`` rows into ``id -> {"gold", "probs": {label: p}, "order"}``."""
    out = {}
    order = None
    with open(path, encoding="utf-8-sig") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            r = json.loads(line)
            o = list(r["order"])
            if order is None:
                order = o
            elif o != order:
                raise ValueError(
                    "member %s has order %r but expected %r -- refusing to align by position"
                    % (path, o, order))
            probs = r["probs"]
            if len(probs) != len(o):
                raise ValueError("member %s: probs length %d != order length %d"
                                 % (path, len(probs), len(o)))
            out[str(r["id"])] = {"gold": r.get("gold"),
                                 "probs": {o[i]: float(probs[i]) for i in range(len(o))}}
    return out, order


def _metrics(items, labels):
    """items: list of (gold, pred). Returns acc, macro_f1, per_class{f1,recall,precision,support}."""
    n = len(items)
    acc = (sum(1 for g, p in items if g == p) / n) if n else 0.0
    per = {}
    f1s = []
    for c in labels:
        tp = sum(1 for g, p in items if g == c and p == c)
        fp = sum(1 for g, p in items if g != c and p == c)
        fn = sum(1 for g, p in items if g == c and p != c)
        prec = tp / (tp + fp) if (tp + fp) else 0.0
        rec = tp / (tp + fn) if (tp + fn) else 0.0
        f1 = 2 * prec * rec / (prec + rec) if (prec + rec) else 0.0
        per[c] = {"f1": f1, "recall": rec, "precision": prec, "support": tp + fn}
        f1s.append(f1)
    return acc, (sum(f1s) / len(f1s) if f1s else 0.0), per


def _argmax(d, labels):
    best = labels[0]
    for c in labels[1:]:
        if d[c] > d[best]:
            best = c
    return best


def _binary(gold, pred, positive):
    """Group multi-class (gold,pred) into 'positive' vs 'other' using positive-label set."""
    g = "positive" if gold in positive else "other"
    p = "positive" if pred in positive else "other"
    return g, p


def evaluate(members, mode="argmax", binary_positive=None):
    """members: list of (name, path). Returns a result dict.

    Aligns all members on the intersection of ids that have gold, computes per-member metrics, the
    equal-weight probability-average ensemble, and the ensemble-vs-member-mean delta.
    """
    dumped = {}
    order = None
    for name, path in members:
        data, o = load(path)
        if order is None:
            order = o
        elif o != order:
            raise ValueError("members disagree on order: %r vs %r" % (order, o))
        dumped[name] = data
    names = [n for n, _ in members]
    common = set(dumped[names[0]])
    for n in names[1:]:
        common &= set(dumped[n])
    # keep ids whose gold is known on every member
    ids = []
    for i in common:
        gs = {dumped[n][i]["gold"] for n in names}
        if len(gs) == 1 and None not in gs:
            ids.append(i)
    ids.sort()
    if not ids:
        raise ValueError("no common ids with consistent gold across members")
    labels = list(order)

    result = {"n": len(ids), "mode": mode, "labels": labels, "members": {}}
    member_score = {n: 0.0 for n in names}
    for n in names:
        items = []
        for i in ids:
            g = dumped[n][i]["gold"]
            p = _argmax(dumped[n][i]["probs"], labels)
            items.append((g, p))
        acc, mf1, per = _metrics(items, labels)
        result["members"][n] = {"acc": acc, "macro_f1": mf1, "per_class": per}
        member_score[n] = acc

    # equal-weight probability-average ensemble
    ens_items = []
    for i in ids:
        avg = {}
        for c in labels:
            avg[c] = sum(dumped[n][i]["probs"].get(c, 0.0) for n in names) / len(names)
        g = dumped[names[0]][i]["gold"]
        ens_items.append((g, _argmax(avg, labels)))
    eacc, emf1, eper = _metrics(ens_items, labels)
    result["ensemble"] = {"acc": eacc, "macro_f1": emf1, "per_class": eper}

    mean_acc = sum(member_score.values()) / len(names)
    mean_mf1 = sum(result["members"][n]["macro_f1"] for n in names) / len(names)
    result["member_mean"] = {"acc": mean_acc, "macro_f1": mean_mf1}
    result["ensemble_minus_member_mean"] = {
        "acc": eacc - mean_acc, "macro_f1": emf1 - mean_mf1}

    if mode == "binary":
        pos = set(binary_positive or ["supports", "refutes"])
        bitems = []
        for i in ids:
            avg = {c: sum(dumped[n][i]["probs"].get(c, 0.0) for n in names) / len(names)
                   for c in labels}
            g = dumped[names[0]][i]["gold"]
            bg, bp = _binary(g, _argmax(avg, labels), pos)
            bitems.append((bg, bp))
        bacc, bmf1, bper = _metrics(bitems, ["positive", "other"])
        result["binary"] = {"positive_labels": sorted(pos), "acc": bacc,
                            "macro_f1": bmf1, "per_class": bper}
    return result


def main(argv=None):
    ap = argparse.ArgumentParser(description="Multi-model probability ensemble evaluation")
    ap.add_argument("--member", action="append", required=True,
                    metavar="NAME=PATH", help="repeatable; NAME=path/to/probs.jsonl")
    ap.add_argument("--mode", choices=["argmax", "binary"], default="argmax")
    ap.add_argument("--binary-positive", default="supports,refutes",
                    help="comma labels grouped as positive for --mode binary")
    ap.add_argument("--out", default=None)
    args = ap.parse_args(argv)
    members = []
    for spec in args.member:
        if "=" not in spec:
            ap.error("--member must be NAME=PATH, got %r" % spec)
        name, path = spec.split("=", 1)
        members.append((name, path))
    pos = [s for s in args.binary_positive.split(",") if s]
    res = evaluate(members, mode=args.mode, binary_positive=pos)
    print(json.dumps({k: res[k] for k in ("n", "members", "ensemble",
                                          "member_mean", "ensemble_minus_member_mean")},
                     ensure_ascii=False, indent=2))
    if args.mode == "binary":
        print(json.dumps({"binary": res["binary"]}, ensure_ascii=False))
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            json.dump(res, fh, ensure_ascii=False, indent=2)
    return 0


if __name__ == "__main__":
    sys.exit(main())
