"""Side-by-side model comparison on the same probability dumps.

For each `name=probs.jsonl` pair it reports accuracy, macro-F1, per-class recall and the
auto-archive operating point, so a scenario can pick between e.g. g22 (supports-recall priority)
and g25 (refutes-recall priority) without hand-written scripts.

Row: {"id", "order": [...], "probs": [...], "gold"?: "..."}

Usage:
  python tools/compare_models.py --model g22=a.jsonl --model g25=b.jsonl \
      [--mode argmax|binary] [--priors s,r,i --tau 1.5] [--conf 0.9 --margin 0.5] [--out cmp.json]
"""
import argparse
import json

LABELS = ("supports", "refutes", "insufficient")


def _rank(order, probs):
    return sorted(zip(order, probs), key=lambda kv: kv[1], reverse=True)


def _binarize(order, probs):
    d = dict(zip(order, probs))
    if "supports" not in d or "refutes" not in d:
        return None, None
    t = d["supports"] + d["refutes"]
    if t <= 0:
        return None, None
    return ["supports", "refutes"], [d["supports"] / t, d["refutes"] / t]


def _prior(order, probs, priors, tau):
    if not priors or not tau:
        return order, probs
    adj = [(p / (priors.get(l, 1.0) ** tau)) for l, p in zip(order, probs)]
    tot = sum(adj) or 1.0
    return order, [a / tot for a in adj]


def _temperature(order, probs, temp):
    if not temp or temp == 1.0:
        return order, probs
    z = [max(0.0, p) ** (1.0 / temp) for p in probs]
    tot = sum(z) or 1.0
    return order, [x / tot for x in z]


def score(rows, mode="argmax", priors=None, tau=0.0, conf=0.9, margin=0.5, temp=1.0):
    out = []
    for r in rows:
        order, probs = r.get("order"), r.get("probs")
        if not order or not probs:
            continue
        if mode == "binary":
            order, probs = _binarize(order, probs)
            if order is None:
                continue
        order, probs = _prior(order, probs, priors, tau)
        order, probs = _temperature(order, probs, temp)
        rk = _rank(order, probs)
        out.append({"gold": r.get("gold"), "pred": rk[0][0], "conf": rk[0][1],
                    "margin": rk[0][1] - rk[1][1] if len(rk) > 1 else rk[0][1]})
    labeled = [o for o in out if o["gold"] is not None]
    res = {"n": len(out)}
    if not labeled:
        res["note"] = "no gold"
        return res
    res["acc"] = round(sum(1 for o in labeled if o["pred"] == o["gold"]) / len(labeled), 4)
    f1s = []
    for l in LABELS:
        tp = sum(1 for o in labeled if o["gold"] == l and o["pred"] == l)
        fp = sum(1 for o in labeled if o["gold"] != l and o["pred"] == l)
        fn = sum(1 for o in labeled if o["gold"] == l and o["pred"] != l)
        f1s.append(2 * tp / (2 * tp + fp + fn) if tp else 0.0)
        res["recall_" + l] = round(tp / max(1, tp + fn), 4)
    res["macro_f1"] = round(sum(f1s) / len(f1s), 4)
    auto = [o for o in labeled if o["conf"] >= conf and o["margin"] >= margin]
    res["auto_n"], res["coverage"] = len(auto), round(len(auto) / len(labeled), 4)
    res["auto_acc"] = round(sum(1 for o in auto if o["pred"] == o["gold"]) / len(auto), 4) if auto else None
    return res


def _load(path):
    with open(path, encoding="utf-8-sig") as fh:
        return [json.loads(l) for l in fh if l.strip()]


def main(argv=None):
    ap = argparse.ArgumentParser(description="Compare several models' probability dumps side by side.")
    ap.add_argument("--model", action="append", required=True, help="name=path.jsonl (repeatable)")
    ap.add_argument("--mode", default="argmax", choices=["argmax", "binary"])
    ap.add_argument("--priors", help="s,r,i prior correction (positive floats)")
    ap.add_argument("--tau", type=float, default=1.0)
    ap.add_argument("--conf", type=float, default=0.9)
    ap.add_argument("--margin", type=float, default=0.5)
    ap.add_argument("--temp", type=float, default=1.0, help="temperature scaling (<1 sharpens under-confident models)")
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    priors = None
    if a.priors:
        vals = [float(x) for x in a.priors.split(",")]
        if len(vals) != 3 or any(v <= 0 for v in vals):
            ap.error("--priors needs three positive values")
        priors = dict(zip(LABELS, vals))
    res = {}
    for spec in a.model:
        if "=" not in spec:
            ap.error("--model must be name=path")
        name, path = spec.split("=", 1)
        res[name] = score(_load(path), a.mode, priors, a.tau, a.conf, a.margin, a.temp)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    if a.out:
        with open(a.out, "w", encoding="utf-8") as fh:
            json.dump(res, fh, ensure_ascii=False, indent=2)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
