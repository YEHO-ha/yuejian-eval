"""Human-in-the-loop workload curve (torch-free).

Given per-item probabilities, sort items by model uncertainty (top1 - top2 margin) and report:
how accurate a hybrid is when humans review the k most uncertain items (assumed correct) and the
model handles the rest. Also reports the fixed-gate auto-archive subset.

Input JSONL row: {"id", "order": ["supports",...], "probs": [..], optional "gold": "..."}
Usage:
  python tools/human_loop.py --probs probs.jsonl [--steps 0,0.1,0.2,0.3,0.4,0.5,1.0]
         [--conf 0.9 --margin 0.5] [--out report.json]
"""
import argparse
import json
import sys


def _rank(row):
    order, probs = row.get("order"), row.get("probs")
    if not order or not probs or len(order) != len(probs):
        return None
    pairs = sorted(zip(order, probs), key=lambda kv: kv[1], reverse=True)
    return pairs


def _margin(row):
    p = _rank(row)
    if not p:
        return 1.0
    return p[0][1] - (p[1][1] if len(p) > 1 else 0.0)


def curve(rows, steps=None, conf_min=0.9, margin_min=0.5):
    steps = steps or [0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.75, 1.0]
    n = len(rows)
    labeled = [r for r in rows if r.get("gold")]
    model_ok = sum(1 for r in labeled if _rank(r) and _rank(r)[0][0] == r["gold"])
    model_acc = round(model_ok / len(labeled), 4) if labeled else None
    ordered = sorted(rows, key=_margin)
    pts = []
    for frac in steps:
        k = int(round(n * frac))
        human = {id(r) for r in ordered[:k]}
        if labeled:
            ok = 0
            for r in labeled:
                if id(r) in human:
                    ok += 1
                elif _rank(r) and _rank(r)[0][0] == r["gold"]:
                    ok += 1
            acc = round(ok / len(labeled), 4)
        else:
            acc = None
        pts.append({"human_frac": frac, "human_n": k, "auto_n": n - k, "hybrid_acc": acc})
    auto = [r for r in rows if _rank(r) and _rank(r)[0][1] >= conf_min and _margin(r) >= margin_min]
    auto_correct = sum(1 for r in auto if r.get("gold") and _rank(r)[0][0] == r["gold"])
    return {
        "n": n, "model_acc": model_acc, "curve": pts,
        "auto_archive": {"n": len(auto), "coverage": round(len(auto) / n, 4) if n else 0.0,
                         "acc": round(auto_correct / len(auto), 4) if auto and labeled else None,
                         "conf_min": conf_min, "margin_min": margin_min},
    }


def min_human_for_targets(rows, targets=(0.9, 0.93, 0.95)):
    """Smallest human-review count/fraction reaching each accuracy target (uncertainty-first)."""
    labeled = [r for r in rows if r.get("gold")]
    if not labeled:
        return {}
    n = len(labeled)
    ordered = sorted(labeled, key=_margin)
    out = {}
    model_correct_total = sum(1 for r in labeled if _rank(r) and _rank(r)[0][0] == r["gold"])
    for t in targets:
        best = None
        for k in range(0, n + 1):
            hs = {id(r) for r in ordered[:k]}
            fixed = sum(1 for r in ordered[:k] if not (_rank(r) and _rank(r)[0][0] == r["gold"]))
            acc = (model_correct_total + fixed) / n
            if acc >= t:
                best = {"human_n": k, "frac": round(k / n, 4), "acc": round(acc, 4)}
                break
        out[str(t)] = best
    return out


def _load(path):
    rows = []
    with open(path, encoding="utf-8-sig") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser(description="Human-in-the-loop workload curve (uncertainty-first review).")
    ap.add_argument("--probs", required=True)
    ap.add_argument("--steps", help="comma-separated fractions, e.g. 0,0.1,0.2,0.3")
    ap.add_argument("--conf", type=float, default=0.9)
    ap.add_argument("--margin", type=float, default=0.5)
    ap.add_argument("--targets", help="comma-separated accuracy targets to back-solve human budget, e.g. 0.9,0.93,0.95")
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    rows = _load(a.probs)
    steps = [float(x) for x in a.steps.split(",")] if a.steps else None
    rep = curve(rows, steps, a.conf, a.margin)
    if a.targets:
        rep["targets"] = min_human_for_targets(rows, [float(x) for x in a.targets.split(",")])
    print(json.dumps(rep, ensure_ascii=False, indent=2))
    if a.out:
        with open(a.out, "w", encoding="utf-8") as fh:
            json.dump(rep, fh, ensure_ascii=False, indent=2)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
