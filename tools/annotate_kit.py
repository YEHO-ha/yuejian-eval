"""Human-annotation kit for 3-class evidence relation (supports / refutes / insufficient).

Three subcommands:
  sample   --data samples.jsonl --n 200 --seed 17 --out pilot.jsonl [--probs probs.jsonl]
           Stratified sampling by gold label; if --probs given, prefer *uncertain* items
           (small top-2 probability margin) so the pilot targets the real boundary.
  check    --file annotation.jsonl    Validate completeness + list missing labels.
  kappa    --a annotator_a.jsonl --b annotator_b.jsonl   Cohen's kappa + per-class agreement.

Annotation record: {"id","claim","evidence","gold"(optional),"label"(null|supports|refutes|insufficient),
                    "confidence"(1-3 optional),"note"(optional),"annotator"(optional)}
Torch-free. See docs/ANNOTATION_PROTOCOL.md for the labeling rules.
"""
import argparse
import collections
import glob
import json
import os
import random

LABELS = ("supports", "refutes", "insufficient")


def _load(path):
    rows = []
    with open(path, encoding="utf-8-sig") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def _gold(r, field="gold"):
    if field != "gold" and r.get(field):
        return r[field]
    if r.get("gold"):
        return r["gold"]
    if r.get("label"):  # unlabeled gold in some inputs
        return r["label"]
    ref = r.get("reference") or {}
    return ref.get("relation") if isinstance(ref, dict) else None


def blind_strip(rows, keep_gold=False):
    """Remove anything that would leak the answer / model hint from an annotation sheet.

    Strips label/suggested_* always, and gold/expected/reference (the reference label carriers)
    unless keep_gold is set.
    """
    drop = ("label", "suggested_label", "suggested_conf", "suggested_margin")
    answer_keys = ("gold", "expected", "reference")
    out = []
    for r in rows:
        d = {k: v for k, v in r.items() if k not in drop and (keep_gold or k not in answer_keys)}
        out.append(d)
    return out


def sample(rows, n=200, seed=17, probs=None, uncertain_frac=0.5, suggest=False, gold_field="gold"):
    """Return n sampled rows; half (by default) chosen from the most uncertain items if probs given.
    With suggest=True and probs given, each row also gets `suggested_label` / `suggested_conf`
    (a *hint* for the human annotator — the authoritative `label` stays null)."""
    rnd = random.Random(seed)
    by_label = collections.defaultdict(list)
    for r in rows:
        g = _gold(r, gold_field)
        if g and not r.get("gold"):
            r = dict(r)
            r["gold"] = g
        by_label[g or "<none>"].append(r)
    picked = []
    if probs:
        pmap = {p["id"]: p.get("probs") for p in probs}
        def margin(r):
            p = pmap.get(r.get("id"))
            if not p or len(p) < 2:
                return 1.0
            s = sorted(p, reverse=True)
            return s[0] - s[1]
        uncertain = sorted([r for r in rows if r.get("id") in pmap], key=margin)
        k = int(round(n * uncertain_frac))
        picked.extend(uncertain[:k])
    remain = n - len(picked)
    picked_ids = {r.get("id") for r in picked}
    for lab in by_label:
        by_label[lab] = [r for r in by_label[lab] if r.get("id") not in picked_ids]
    labels = [l for l in by_label if by_label[l]]
    rnd.shuffle(labels)
    i = 0
    while len(picked) < n and labels:
        lab = labels[i % len(labels)]
        bucket = by_label[lab]
        if bucket:
            picked.append(bucket.pop(rnd.randrange(len(bucket))))
        else:
            labels = [l for l in labels if by_label[l]]
            if not labels:
                break
        i += 1
    # top-up from any remaining rows so we always return min(n, len(rows))
    if len(picked) < n:
        have = {r.get("id") for r in picked}
        rest = [r for r in rows if r.get("id") not in have]
        rnd.shuffle(rest)
        picked.extend(rest[: n - len(picked)])
    ids = {r.get("id") for r in picked}
    # de-dup preserve order
    out, seen = [], set()
    for r in picked:
        key = r.get("id") or id(r)
        if key in seen:
            continue
        seen.add(key)
        out.append(dict(r))
    out = out[:n]
    if suggest and probs:
        pmap = {p["id"]: p.get("probs") for p in probs}
        for r in out:
            p = pmap.get(r.get("id"))
            if not p:
                continue
            ranked = sorted(zip(LABELS, p), key=lambda kv: kv[1], reverse=True) if len(p) == len(LABELS) else []
            if ranked:
                r["suggested_label"] = ranked[0][0]
                r["suggested_conf"] = round(ranked[0][1], 4)
                r["suggested_margin"] = round(ranked[0][1] - ranked[1][1], 4)
    return out


def auto_archive(rows, conf_min=0.9, margin_min=0.5, labels=None):
    """Split probability rows into auto-archivable vs human-review.

    Each row: {"id", "order": [...], "probs": [...], optional "gold"}.
    Returns {"stats": {...}, "auto": [...ids], "human": [...ids]}.
    """
    labels = labels or LABELS
    auto, human, correct = [], [], 0
    for r in rows:
        order, probs = r.get("order"), r.get("probs")
        if not order or not probs or len(order) != len(probs):
            human.append(r.get("id"))
            continue
        ranked = sorted(zip(order, probs), key=lambda kv: kv[1], reverse=True)
        top_c, second_c = ranked[0][1], (ranked[1][1] if len(ranked) > 1 else 0.0)
        if top_c >= conf_min and (top_c - second_c) >= margin_min:
            auto.append(r.get("id"))
            if r.get("gold") and r["gold"] == ranked[0][0]:
                correct += 1
        else:
            human.append(r.get("id"))
    n = len(rows)
    labeled = sum(1 for r in rows if r.get("gold"))
    return {
        "stats": {"n": n, "auto_n": len(auto), "human_n": len(human),
                  "coverage": round(len(auto) / n, 4) if n else 0.0,
                  "auto_acc": round(correct / len(auto), 4) if auto and labeled else None,
                  "conf_min": conf_min, "margin_min": margin_min},
        "auto": auto, "human": human,
    }


def check(rows):
    missing = [r.get("id") for r in rows if r.get("label") not in LABELS]
    bad_conf = [r.get("id") for r in rows if r.get("confidence") is not None and r["confidence"] not in (1, 2, 3)]
    dist = collections.Counter(r.get("label") or "<none>" for r in rows)
    return {"n": len(rows), "missing_or_invalid": len(missing), "bad_confidence": len(bad_conf),
            "label_counts": dict(dist), "complete": not missing and not bad_conf}


def _cohen(a_labels, b_labels):
    n = len(a_labels)
    if n == 0:
        return 0.0
    obs = sum(1 for x, y in zip(a_labels, b_labels) if x == y) / n
    ca, cb = collections.Counter(a_labels), collections.Counter(b_labels)
    exp = sum((ca[k] / n) * (cb[k] / n) for k in set(ca) | set(cb))
    if exp >= 1.0:
        return 1.0
    return (obs - exp) / (1 - exp)


def kappa(a, b):
    amap = {r.get("id"): r.get("label") for r in a}
    bmap = {r.get("id"): r.get("label") for r in b}
    common = [i for i in amap if i in bmap and amap[i] in LABELS and bmap[i] in LABELS]
    la = [amap[i] for i in common]
    lb = [bmap[i] for i in common]
    per = {}
    for c in LABELS:
        denom = sum(1 for x, y in zip(la, lb) if x == c or y == c)
        agree = sum(1 for x, y in zip(la, lb) if x == y == c)
        per[c] = round(agree / denom, 3) if denom else None
    return {"n_common": len(common),
            "observed_agreement": round(sum(1 for x, y in zip(la, lb) if x == y) / len(common), 4) if common else 0.0,
            "cohen_kappa": round(_cohen(la, lb), 4),
            "per_class_agreement": per,
            "interpretation": _interpret(_cohen(la, lb)) if common else "no_overlap"}


def _interpret(k):
    if k >= 0.8:
        return "good"
    if k >= 0.6:
        return "substantial"
    if k >= 0.4:
        return "moderate"
    return "poor"


def compare(sheet, key):
    """Agreement of an annotation sheet against the withheld reference key.

    Both files carry `id`; sheet holds `label`, key holds `gold`. Returns overall agreement,
    a confusion matrix (key -> sheet) and the ids where they disagree.
    """
    kmap = {r.get("id"): r.get("gold") for r in key}
    pairs, missing = [], []
    for r in sheet:
        i = r.get("id")
        if i not in kmap:
            missing.append(i)
            continue
        if r.get("label") not in LABELS:
            missing.append(i)
            continue
        pairs.append((kmap[i], r["label"], i))
    n = len(pairs)
    agree = sum(1 for g, l, _ in pairs if g == l)
    conf = {}
    for g in LABELS:
        for l in LABELS:
            c = sum(1 for gg, ll, _ in pairs if gg == g and ll == l)
            if c:
                conf.setdefault(g, {})[l] = c
    per_class = {}
    for c in LABELS:
        denom = sum(1 for g, l, _ in pairs if g == c or l == c)
        per_class[c] = round(sum(1 for g, l, _ in pairs if g == l == c) / denom, 3) if denom else None
    return {"n": n, "missing_or_unlabeled": missing, "observed_agreement": round(agree / n, 4) if n else 0.0,
            "confusion_key_to_sheet": conf, "per_class_agreement": per_class,
            "disagreements": [{"id": i, "key": g, "sheet": l} for g, l, i in pairs if g != l]}


def compare_many(sheets, key):
    """Batch reconciliation: several sheets (e.g. annotator A/B + a model) against one key.

    Returns {"per_sheet": {name: compare(...)}, "pairwise_kappa": {"A|B": kappa(...)}} so a whole
    round of annotation can be reviewed in one call.
    """
    per = {name: compare(rows, key) for name, rows in sheets.items()}
    names = list(sheets)
    pairwise = {}
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            a, b = names[i], names[j]
            try:
                kk = kappa(sheets[a], sheets[b])
            except ZeroDivisionError:
                kk = {"n_common": 0, "cohen_kappa": None}
            pairwise["%s|%s" % (a, b)] = kk
    return {"per_sheet": per, "pairwise_kappa": pairwise}


def status(sheets, key=None):
    """Round health check: how much is filled, whether kappa is computable, what is still blocking.

    sheets: {name: rows}. key: optional reference rows (gold). Returns a report an operator can act on.
    """
    per = {}
    for name, rows in sheets.items():
        n = len(rows)
        filled = sum(1 for r in rows if r.get("label") in LABELS)
        per[name] = {"n": n, "filled": filled, "filled_rate": round(filled / n, 4) if n else 0.0,
                     "complete": n > 0 and filled == n,
                     "label_counts": dict(collections.Counter(r.get("label") for r in rows if r.get("label") in LABELS))}
    ready = [k for k, v in per.items() if v["complete"]]
    blockers = []
    if len(ready) < 2:
        blockers.append("need at least two COMPLETE sheets for pairwise kappa (have %d)" % len(ready))
    kappas = {}
    for i in range(len(ready)):
        for j in range(i + 1, len(ready)):
            a, b = ready[i], ready[j]
            kappas["%s|%s" % (a, b)] = kappa(sheets[a], sheets[b])
    key_agreement = {}
    if key:
        for name in ready:
            key_agreement[name] = compare(sheets[name], key)["observed_agreement"]
    return {"sheets": per, "ready_for_kappa": ready, "pairwise_kappa": kappas,
            "agreement_with_key": key_agreement, "blockers": blockers,
            "verdict": "KAPPA_READY" if len(ready) >= 2 else "NEEDS_ANNOTATION"}


def main(argv=None):
    ap = argparse.ArgumentParser(description="3-class relation annotation kit (sample/check/kappa).")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("sample")
    s.add_argument("--data", required=True)
    s.add_argument("--n", type=int, default=200)
    s.add_argument("--seed", type=int, default=17)
    s.add_argument("--probs")
    s.add_argument("--suggest", action="store_true",
                   help="attach suggested_label/conf/margin (hints only; label stays null)")
    s.add_argument("--gold-from", default="gold",
                   help="field holding the reference label in --data (e.g. 'expected' for 粤鉴 dumps)")
    s.add_argument("--blind", action="store_true",
                   help="strip gold/label/suggested_* from --out so annotators cannot peek")
    s.add_argument("--key-out", help="with --blind: write the stripped reference labels here (keep away from annotators)")
    s.add_argument("--out", required=True)
    c = sub.add_parser("check")
    c.add_argument("--file", required=True)
    k = sub.add_parser("kappa")
    k.add_argument("--a", required=True)
    k.add_argument("--b", required=True)
    aa = sub.add_parser("auto_archive")
    aa.add_argument("--probs", required=True)
    aa.add_argument("--conf", type=float, default=0.9)
    aa.add_argument("--margin", type=float, default=0.5)
    aa.add_argument("--out", help="write stats + split ids JSON here")
    cp = sub.add_parser("compare", help="agreement of a filled sheet against the withheld key")
    cp.add_argument("--sheet")
    cp.add_argument("--sheet-dir", help="batch mode: compare every *.jsonl in this dir against --key")
    cp.add_argument("--key", required=True)
    cp.add_argument("--out")
    st = sub.add_parser("status", help="round health: fill rates, whether kappa is computable, blockers")
    st.add_argument("--sheet-dir", required=True)
    st.add_argument("--key")
    st.add_argument("--out")
    args = ap.parse_args(argv)

    if args.cmd == "sample":
        rows = _load(args.data)
        probs = _load(args.probs) if args.probs else None
        picked = sample(rows, args.n, args.seed, probs, suggest=args.suggest, gold_field=args.gold_from)
        for r in picked:
            r.setdefault("label", None)
        if args.blind:
            if args.key_out:
                with open(args.key_out, "w", encoding="utf-8") as fh:
                    for r in picked:
                        fh.write(json.dumps({"id": r.get("id"), "gold": r.get("gold")}, ensure_ascii=False) + "\n")
            picked = blind_strip(picked)
            for r in picked:
                r["label"] = None
        with open(args.out, "w", encoding="utf-8") as fh:
            for r in picked:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
        print(json.dumps({"sampled": len(picked), "out": args.out, "blind": bool(args.blind),
                          "key_out": args.key_out if args.blind else None}, ensure_ascii=False))
    elif args.cmd == "check":
        print(json.dumps(check(_load(args.file)), ensure_ascii=False, indent=2))
    elif args.cmd == "auto_archive":
        rep = auto_archive(_load(args.probs), args.conf, args.margin)
        if args.out:
            with open(args.out, "w", encoding="utf-8") as fh:
                json.dump(rep, fh, ensure_ascii=False, indent=2)
        print(json.dumps(rep["stats"], ensure_ascii=False, indent=2))
    elif args.cmd == "compare":
        if args.sheet_dir:
            keyrows = _load(args.key)
            sheets = {}
            for p in sorted(glob.glob(os.path.join(args.sheet_dir, "*.jsonl"))):
                sheets[os.path.splitext(os.path.basename(p))[0]] = _load(p)
            rep = compare_many(sheets, keyrows)
        else:
            if not args.sheet:
                ap.error("compare needs --sheet or --sheet-dir")
            rep = compare(_load(args.sheet), _load(args.key))
        print(json.dumps(rep, ensure_ascii=False, indent=2))
        if args.out:
            with open(args.out, "w", encoding="utf-8") as fh:
                json.dump(rep, fh, ensure_ascii=False, indent=2)
    elif args.cmd == "status":
        sheets = {}
        for p in sorted(glob.glob(os.path.join(args.sheet_dir, "*.jsonl"))):
            sheets[os.path.splitext(os.path.basename(p))[0]] = _load(p)
        keyrows = _load(args.key) if args.key else None
        rep = status(sheets, keyrows)
        print(json.dumps(rep, ensure_ascii=False, indent=2))
        if args.out:
            with open(args.out, "w", encoding="utf-8") as fh:
                json.dump(rep, fh, ensure_ascii=False, indent=2)
    else:
        print(json.dumps(kappa(_load(args.a), _load(args.b)), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
