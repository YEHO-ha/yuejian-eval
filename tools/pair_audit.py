"""Audit paired training data (same claim, true evidence vs contrast evidence).

Why: cross-input contrast pairs are the one mechanism shown to help claim-evidence interaction, but
badly built pairs silently teach the wrong thing (e.g. negative evidence identical to the positive one,
labels inconsistent, or contrast drawn from the same label). This checks the invariants before training.

Row: {"evidence": "...", "claim": "...", "label": "supports|refutes|insufficient",
      "neg_evidence": "...", "neg_label": "..."}
"""
import argparse
import collections
import json
import sys

VALID = ("supports", "refutes", "insufficient")


def audit(rows, allow_same_label=False, require_diff=True):
    problems = []
    stats = collections.Counter()
    combos = collections.Counter()
    for i, r in enumerate(rows):
        for k in ("claim", "evidence", "label", "neg_evidence"):
            if not r.get(k):
                problems.append({"row": i, "error": "missing_field", "field": k})
        if problems and problems[-1].get("row") == i:
            continue
        if r.get("label") not in VALID:
            problems.append({"row": i, "error": "bad_label", "label": r.get("label")})
        if "neg_label" in r and r["neg_label"] not in VALID:
            problems.append({"row": i, "error": "bad_neg_label", "neg_label": r["neg_label"]})
        if require_diff and r["evidence"] == r["neg_evidence"]:
            problems.append({"row": i, "error": "neg_equals_pos"})
        if not allow_same_label and r.get("neg_label") == r["label"]:
            problems.append({"row": i, "error": "neg_label_equals_label", "label": r["label"]})
        stats["rows"] += 1
        stats["label_" + r["label"]] += 1
        combos[r["label"] + "|" + str(r.get("neg_label"))] += 1
    return {"rows": len(rows), "problems": problems, "problem_count": len(problems),
            "label_counts": {k[6:]: v for k, v in stats.items() if k.startswith("label_")},
            "pair_combos": dict(combos),
            "ok": not problems}


def _load(path):
    out = []
    with open(path, encoding="utf-8-sig") as fh:
        for line in fh:
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="Audit same-claim positive/contrast evidence pairs.")
    ap.add_argument("--data", required=True)
    ap.add_argument("--allow-same-label", action="store_true",
                    help="permit contrast evidence with the same label (usually a mistake)")
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    rep = audit(_load(a.data), allow_same_label=a.allow_same_label)
    print(json.dumps(rep, ensure_ascii=False, indent=2)[:4000])
    if a.out:
        with open(a.out, "w", encoding="utf-8") as fh:
            json.dump(rep, fh, ensure_ascii=False, indent=2)
    return 0 if rep["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
