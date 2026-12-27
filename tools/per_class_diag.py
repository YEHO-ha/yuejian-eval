"""per_class_diag: per-class P/R/F1 + confusion matrix + dominant error flows for a PROBS dump.

Complements error_decomp (which takes hard gold/pred labels and does error-mass buckets).
This reads a per-example probability dump (rows: id, gold, order, probs) and turns
"which class is under-recalled, where do its errors go?" into a one-command table.

Modes:
  binary  -> gold restricted to supports/refutes; predict = supports if P(supports)>=P(refutes)
  3class  -> predict = argmax over `order` (e.g. supports/refutes/insufficient)
  auto    -> 3class if 'insufficient' present in order AND appears in gold, else binary

Output (JSON): mode, n, classes, acc, macroF1, per_class{c:{P,R,F1,support}},
confusion{ gold:{pred:count} }, error_flows [[gold,pred,count,rate], ...] (rate = /gold support),
gold_dist{ c:count }. Model-agnostic; offline.

Usage:
  python -m yuejian_tools.per_class_diag --data probs.jsonl --mode auto --out diag.json
"""
import argparse
import json
import sys

BINARY_CLASSES = ["supports", "refutes"]


def _load(path):
    rows = []
    with open(path, encoding="utf-8-sig") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def _predict(vec, order, mode):
    if mode == "3class":
        return order[max(range(len(order)), key=lambda k: vec[k])]
    ks = order.index("supports")
    kr = order.index("refutes")
    return "supports" if vec[ks] >= vec[kr] else "refutes"


def _detect_mode(rows, mode):
    if mode != "auto":
        return mode
    order = rows[0].get("order", []) if rows else []
    golds = {r.get("gold") for r in rows}
    if "insufficient" in order and "insufficient" in golds:
        return "3class"
    return "binary"


def diagnose(rows, mode="auto"):
    mode = _detect_mode(rows, mode)
    if mode == "3class":
        classes = list(rows[0]["order"]) if rows else []
    else:
        classes = list(BINARY_CLASSES)
    # filter gold to allowed classes
    kept = [r for r in rows if r.get("gold") in classes]
    n = len(kept)
    conf = {g: {p: 0 for p in classes} for g in classes}
    for r in kept:
        g = r["gold"]
        p = _predict(r["probs"], r["order"], mode)
        if p in conf[g]:
            conf[g][p] += 1
    per = {}
    correct = 0
    for c in classes:
        tp = conf[c][c]
        correct += tp
        fp = sum(conf[g][c] for g in classes if g != c)
        fn = sum(conf[c][p] for p in classes if p != c)
        P = tp / (tp + fp) if (tp + fp) else 0.0
        R = tp / (tp + fn) if (tp + fn) else 0.0
        F1 = 2 * P * R / (P + R) if (P + R) else 0.0
        per[c] = {"P": round(P, 4), "R": round(R, 4), "F1": round(F1, 4), "support": tp + fn}
    macroF1 = sum(per[c]["F1"] for c in classes) / len(classes) if classes else 0.0
    flows = []
    for g in classes:
        sup = sum(conf[g].values())
        for p in classes:
            if g != p and conf[g][p] > 0:
                flows.append([g, p, conf[g][p], round(conf[g][p] / sup, 4) if sup else 0.0])
    flows.sort(key=lambda x: -x[2])
    return {"mode": mode, "n": n, "classes": classes, "acc": round(correct / n, 4) if n else 0.0,
            "macroF1": round(macroF1, 4), "per_class": per, "confusion": conf,
            "error_flows": flows, "gold_dist": {c: sum(conf[c].values()) for c in classes}}


def main(argv=None):
    ap = argparse.ArgumentParser(description="per-class P/R/F1 + confusion + error flows from a probs dump")
    ap.add_argument("--data", required=True)
    ap.add_argument("--mode", choices=["auto", "binary", "3class"], default="auto")
    ap.add_argument("--out", default=None)
    a = ap.parse_args(argv)
    res = diagnose(_load(a.data), a.mode)
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            json.dump(res, f, ensure_ascii=False, indent=2)
    print(json.dumps({"mode": res["mode"], "n": res["n"], "acc": res["acc"],
                      "macroF1": res["macroF1"],
                      "weakest_recall": min(((c, res["per_class"][c]["R"]) for c in res["classes"]),
                                            key=lambda x: x[1]) if res["classes"] else None,
                      "top_error_flow": res["error_flows"][0] if res["error_flows"] else None},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
