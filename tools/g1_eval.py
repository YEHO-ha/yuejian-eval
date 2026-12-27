"""g1_eval: G1-style 3-class evidence-relation evaluation from a probability dump, with bootstrap CI,
optional confidence gate, and a claim-contamination overlap gate.

Input `--data` is a per-example PROBS dump (rows: id, gold, order, probs). `order` gives the class
order of `probs` (e.g. ["supports","refutes","insufficient"]). Gold must be one of `order`.
Optional `--samples` (rows: id, claim) supplies claims; `--overlap-ref` (rows: claim) is a reference
claim set (e.g. CFEVER train/dev/test) for a contaminfation gate (exact-dup and near-dup >=0.9 by
char-3gram Jaccard).

Output (JSON): task, n, classes, accuracy, macro_f1, per_class{c:{precision,recall,f1,support}},
confusion{gold:{pred:count}}, ci{accuracy,macro_f1,B,seed}, gate{threshold,coverage,
precision_on_covered,macro_f1_on_covered} (optional), overlap{...} (optional).

Pure standard library, offline, deterministic (bootstrap rng seeded).

Usage:
  python -m yuejian_tools.g1_eval --data probs.jsonl --gate 0.6 --out report.json
  python -m yuejian_tools.g1_eval --selftest
"""
import argparse
import json
import random
import sys

POS = ["supports", "refutes", "insufficient"]


def _load(path):
    rows = []
    with open(path, encoding="utf-8-sig") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def _prf(gold, pred, classes):
    per = {}
    f1s = []
    for c in classes:
        tp = sum(1 for g, p in zip(gold, pred) if g == c and p == c)
        fp = sum(1 for g, p in zip(gold, pred) if g != c and p == c)
        fn = sum(1 for g, p in zip(gold, pred) if g == c and p != c)
        P = tp / (tp + fp) if (tp + fp) else 0.0
        R = tp / (tp + fn) if (tp + fn) else 0.0
        F1 = 2 * P * R / (P + R) if (P + R) else 0.0
        per[c] = {"precision": round(P, 6), "recall": round(R, 6), "f1": round(F1, 6),
                  "support": sum(1 for g in gold if g == c)}
        f1s.append(F1)
    return per, (sum(f1s) / len(f1s) if f1s else 0.0)


def _acc(gold, pred):
    return sum(1 for g, p in zip(gold, pred) if g == p) / len(gold) if gold else 0.0


def _conf(gold, pred, classes):
    return {g: {p: 0 for p in classes} for g in classes}


def _bootstrap(gold, pred, classes, B=2000, seed=20261227):
    rng = random.Random(seed)
    n = len(gold)
    accs, f1s = [], []
    for _ in range(B):
        idx = [rng.randrange(n) for _ in range(n)]
        g = [gold[i] for i in idx]
        p = [pred[i] for i in idx]
        accs.append(_acc(g, p))
        f1s.append(_prf(g, p, classes)[1])
    def ci(v):
        s = sorted(v)
        return {"point": round(sum(v) / len(v), 6),
                "lo": round(s[int(0.025 * len(s))], 6),
                "hi": round(s[int(0.975 * len(s)) - 1], 6)}
    return {"accuracy": ci(accs), "macro_f1": ci(f1s), "B": B, "seed": seed}


def _cgrams(t, k=3):
    t = "".join(ch for ch in str(t) if not ch.isspace())
    return set(t[i:i + k] for i in range(max(0, len(t) - k + 1)))


def overlap_gate(g1_claims, ref_claims):
    ref_set = set(ref_claims)
    ref_grams = [_cgrams(c) for c in ref_claims]
    exact = sum(1 for c in g1_claims if c in ref_set)
    near = 0
    for c in g1_claims:
        gc = _cgrams(c)
        hit = False
        for rg in ref_grams:
            if not gc or not rg:
                continue
            if len(gc & rg) / len(gc | rg) >= 0.9:
                hit = True
                break
        if hit:
            near += 1
    n = len(g1_claims) or 1
    return {"n": len(g1_claims), "exact_dup": exact, "exact_frac": round(exact / n, 6),
            "near_dup_ge0.9": near, "near_frac": round(near / n, 6), "ref_n": len(ref_claims)}


def evaluate(rows, gate=None, overlap=None, B=2000, seed=20261227):
    order = rows[0].get("order", POS) if rows else POS
    classes = list(order)
    gold, pred = [], []
    for r in rows:
        if r.get("gold") not in classes:
            continue
        vec = r["probs"]
        gold.append(r["gold"])
        pred.append(classes[max(range(len(classes)), key=lambda k: vec[k])])
    per, mf1 = _prf(gold, pred, classes)
    conf = _conf(gold, pred, classes)
    for g, p in zip(gold, pred):
        conf[g][p] += 1
    rep = {"task": "g1_eval", "n": len(gold), "classes": classes,
           "accuracy": round(_acc(gold, pred), 6), "macro_f1": round(mf1, 6),
           "per_class": per, "confusion": conf, "ci": _bootstrap(gold, pred, classes, B=B, seed=seed)}
    if gate is not None:
        cov_idx = [i for i, r in enumerate([x for x in rows if x.get("gold") in classes])
                   if max(r["probs"]) >= gate]
        g_gold = [gold[i] for i in cov_idx]
        g_pred = [pred[i] for i in cov_idx]
        correct = sum(1 for g, p in zip(g_gold, g_pred) if g == p)
        rep["gate"] = {"threshold": gate,
                       "coverage": round(len(cov_idx) / len(gold), 6) if gold else 0.0,
                       "precision_on_covered": round(correct / len(cov_idx), 6) if cov_idx else 0.0,
                       "macro_f1_on_covered": round(_prf(g_gold, g_pred, classes)[1], 6) if cov_idx else 0.0}
    if overlap is not None:
        rep["overlap"] = overlap
    return rep


def _selftest_rows(seed=20261227, per_class=20):
    rng = random.Random(seed)
    rows = []
    for ci, c in enumerate(POS):
        for j in range(per_class):
            correct = (rng.random() < 0.7)
            pc = rng.uniform(0.55, 0.95) if correct else rng.uniform(0.2, 0.5)
            rem = 1.0 - pc; a = rng.random()
            probs = [0.0, 0.0, 0.0]; probs[ci] = pc
            others = [k for k in range(3) if k != ci]
            probs[others[0]] = rem * a; probs[others[1]] = rem * (1 - a)
            if not correct:
                w = others[rng.randrange(2)]; probs[w] = pc + 0.1
                probs[ci] = max(0.0, 1.0 - probs[w]) * a
            s = sum(probs); probs = [round(x / s, 6) for x in probs]
            rows.append({"id": "syn-%s-%03d" % (c, j), "gold": c, "order": POS, "probs": probs})
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser(description="G1 3-class evaluation (macro-F1 + CI + gate + overlap)")
    ap.add_argument("--data", default=None)
    ap.add_argument("--samples", default=None, help="rows {id,claim} for overlap claims")
    ap.add_argument("--overlap-ref", default=None, help="rows {claim} reference claim set (contamination gate)")
    ap.add_argument("--gate", type=float, default=None)
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--out", default=None)
    a = ap.parse_args(argv)

    if a.selftest:
        rep = evaluate(_selftest_rows(), gate=0.6)
        if a.out:
            with open(a.out, "w", encoding="utf-8", newline="\n") as f:
                json.dump(rep, f, ensure_ascii=False, indent=2)
                f.write("\n")
        print(json.dumps({"selftest": "ok", "n": rep["n"], "macro_f1": rep["macro_f1"]}, ensure_ascii=False))
        return 0

    if not a.data:
        ap.error("--data required (or --selftest)")
    rows = _load(a.data)
    overlap = None
    if a.overlap_ref:
        ref = [r["claim"] for r in _load(a.overlap_ref) if r.get("claim")]
        claims = []
        if a.samples:
            claims = [r["claim"] for r in _load(a.samples) if r.get("claim")]
        else:
            claims = [r.get("claim") for r in rows if r.get("claim")]
        if claims:
            overlap = overlap_gate(claims, ref)
    rep = evaluate(rows, gate=a.gate, overlap=overlap)
    if a.out:
        with open(a.out, "w", encoding="utf-8", newline="\n") as f:
            json.dump(rep, f, ensure_ascii=False, indent=2)
            f.write("\n")
    print(json.dumps({"n": rep["n"], "acc": rep["accuracy"], "macro_f1": rep["macro_f1"],
                      "gate": rep.get("gate"), "overlap": rep.get("overlap")}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
