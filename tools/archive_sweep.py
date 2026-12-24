"""Auto-archive threshold sweep: coverage vs auto-archived accuracy frontier.

Given rows of `{id, order, probs, gold?}` it computes, for each confidence threshold, how many rows
would be auto-archived and how accurate that archived subset is.  Two decodings:

- mode="binary"  : renormalise supports/refutes (insufficient dropped) — for binary tasks. Note that
                   after renormalisation margin = 2*conf-1, so a margin gate is redundant (r152).
- mode="argmax"  : 3-class argmax — for tristate tasks.

Usage:
  python tools/archive_sweep.py --probs rows.jsonl [--mode binary|argmax]
                                [--targets 0.90,0.95,0.98] [--out sweep.json]
"""
import argparse
import json


def _binary(order, probs):
    d = dict(zip(order, probs))
    if "supports" not in d or "refutes" not in d:
        raise ValueError("binary mode needs supports and refutes")
    s, f = d["supports"], d["refutes"]
    t = s + f
    if t <= 0:
        return None, 0.0
    ps, pf = s / t, f / t
    return ("supports" if ps >= pf else "refutes"), max(ps, pf)


def _argmax(order, probs):
    label, p = max(zip(order, probs), key=lambda kv: kv[1])
    return label, p


def scored(rows, mode="binary"):
    out = []
    dec = _binary if mode == "binary" else _argmax
    for r in rows:
        label, conf = dec(r["order"], r["probs"])
        if label is None:
            continue
        out.append({"id": r.get("id"), "label": label, "conf": conf,
                    "correct": None if r.get("gold") is None else label == r["gold"]})
    return out


def sweep(rows, mode="binary", thresholds=None):
    thresholds = thresholds or [0.80, 0.85, 0.90, 0.92, 0.94, 0.95, 0.96, 0.97, 0.98]
    s = scored(rows, mode)
    n = len(s)
    table = []
    for t in thresholds:
        auto = [x for x in s if x["conf"] >= t]
        graded = [x for x in auto if x["correct"] is not None]
        acc = (sum(1 for x in graded if x["correct"]) / len(graded)) if graded else None
        table.append({"conf": t, "auto_n": len(auto), "coverage": round(len(auto) / n, 4) if n else 0.0,
                      "auto_acc": None if acc is None else round(acc, 4)})
    return {"n": n, "mode": mode, "table": table}


def recommend(sweep_result, target):
    """Largest coverage whose archived-subset accuracy is >= target."""
    rows = [r for r in sweep_result["table"] if r["auto_acc"] is not None and r["auto_acc"] >= target]
    if not rows:
        return None
    rows.sort(key=lambda r: -r["coverage"])
    return rows[0]


def _load(path):
    out = []
    with open(path, encoding="utf-8-sig") as fh:
        for line in fh:
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="Auto-archive threshold sweep (coverage vs accuracy).")
    ap.add_argument("--probs", required=True)
    ap.add_argument("--mode", default="binary", choices=["binary", "argmax"])
    ap.add_argument("--targets", default="0.90,0.95,0.98")
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    res = sweep(_load(a.probs), a.mode)
    res["recommended"] = {}
    for t in [float(x) for x in a.targets.split(",") if x.strip()]:
        res["recommended"][str(t)] = recommend(res, t)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    if a.out:
        with open(a.out, "w", encoding="utf-8") as fh:
            json.dump(res, fh, ensure_ascii=False, indent=2)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
