"""W03: curated evidence-stress kit (type-balanced, fixed denominator, unknown-aware).

Pair schema (one JSON object per line):
  id, category, lang, claim, evidence_gold, evidence_probe, expected_probe, note

Categories and what the probe does:
  quantity_unit      probe contradicts a number/unit            -> expected refutes
  entity             probe swaps a named entity                -> expected refutes
  time               probe swaps a date/time                   -> expected refutes
  negation           probe flips polarity                      -> expected refutes
  necessary_evidence probe drops a sentence the claim needs    -> expected insufficient
  redundant_evidence probe drops a redundant restatement       -> expected supports
  synonym_unchange   probe paraphrases the gold sentence       -> expected supports

CLI:
  python tools/stress_kit.py validate examples/stress_w03/stress_w03_pairs.jsonl
  python tools/stress_kit.py score    examples/stress_w03/stress_w03_pairs.jsonl preds.jsonl
       preds.jsonl rows: {"id": <pair id>, "relation": <label>}   (probe predictions)
  python tools/stress_kit.py score ... --hold hold_preds.jsonl   (gold-evidence predictions)

Honesty rules baked in: fixtures are ENGINEERED, not a natural research reference; a row with no
prediction is counted as `unknown` and never silently dropped from the denominator; results are
reported per category so a single easy category cannot mask a hard one.
"""
import json
import sys
from collections import Counter, defaultdict

EXPECTED = {
    "quantity_unit": "refutes",
    "entity": "refutes",
    "time": "refutes",
    "negation": "refutes",
    "necessary_evidence": "insufficient",
    "redundant_evidence": "supports",
    "synonym_unchange": "supports",
}
LABELS = ("supports", "refutes", "insufficient")
FIELDS = ("id", "category", "lang", "claim", "evidence_gold", "evidence_probe", "expected_probe")


def load_pairs(path):
    pairs = []
    with open(path, encoding="utf-8-sig") as fh:
        for i, line in enumerate(fh, 1):
            if not line.strip():
                continue
            row = json.loads(line)
            row["_line"] = i
            pairs.append(row)
    return pairs


def validate(pairs, min_per_category=5):
    """Structural + semantic checks. Returns (ok, report dict)."""
    problems = []
    ids = Counter(p.get("id") for p in pairs)
    for pid, c in ids.items():
        if not pid:
            problems.append("row without id")
        elif c > 1:
            problems.append("duplicate id: %s x%d" % (pid, c))
    by_cat = defaultdict(list)
    for p in pairs:
        for f in FIELDS:
            if not p.get(f):
                problems.append("%s: missing field %s" % (p.get("id"), f))
        cat = p.get("category")
        if cat not in EXPECTED:
            problems.append("%s: unknown category %s" % (p.get("id"), cat))
            continue
        if p.get("expected_probe") != EXPECTED[cat]:
            problems.append("%s: expected_probe %s != category rule %s" % (
                p.get("id"), p.get("expected_probe"), EXPECTED[cat]))
        if p.get("evidence_probe") == p.get("evidence_gold"):
            problems.append("%s: probe identical to gold" % p.get("id"))
        by_cat[cat].append(p)
    for cat in EXPECTED:
        if len(by_cat[cat]) < min_per_category:
            problems.append("category %s has %d < %d pairs" % (cat, len(by_cat[cat]), min_per_category))
    report = {
        "n_pairs": len(pairs),
        "per_category": {c: len(by_cat[c]) for c in EXPECTED},
        "langs": dict(Counter(p.get("lang") for p in pairs)),
        "problems": problems,
        "ok": not problems,
    }
    return (not problems), report


def score(pairs, probe_preds, hold_preds=None):
    """Per-category accuracy with a fixed denominator (all pairs) and unknown reported separately."""
    probe = {r["id"]: r.get("relation") for r in probe_preds}
    hold = {r["id"]: r.get("relation") for r in (hold_preds or [])}
    per = defaultdict(lambda: {"n": 0, "right": 0, "unknown": 0, "missing": 0})
    confusions = Counter()
    for p in pairs:
        c = per[p["category"]]
        c["n"] += 1
        got = probe.get(p["id"])
        if got is None:
            c["unknown"] += 1
            continue
        if got == p["expected_probe"]:
            c["right"] += 1
        else:
            confusions[(p["category"], p["expected_probe"], got)] += 1
    rows = []
    tot_n = tot_right = tot_unknown = 0
    for cat in EXPECTED:
        c = per[cat]
        acc = (c["right"] / c["n"]) if c["n"] else None
        rows.append({"category": cat, "n": c["n"], "right": c["right"], "unknown": c["unknown"],
                     "acc": None if acc is None else round(acc, 4)})
        tot_n += c["n"]
        tot_right += c["right"]
        tot_unknown += c["unknown"]
    hold_acc = None
    if hold:
        h_n = h_right = h_unknown = 0
        for p in pairs:
            h_n += 1
            g = hold.get(p["id"])
            if g is None:
                h_unknown += 1
            elif g == "supports":
                h_right += 1
        hold_acc = {"n": h_n, "right_supports": h_right, "unknown": h_unknown,
                    "acc": round(h_right / h_n, 4) if h_n else None}
    return {
        "n_pairs": tot_n,
        "overall_probe_acc": round(tot_right / tot_n, 4) if tot_n else None,
        "unknown": tot_unknown,
        "per_category": rows,
        "worst_category": min((r for r in rows if r["acc"] is not None), key=lambda r: r["acc"]) if rows else None,
        "confusions": [{"category": k[0], "expected": k[1], "got": k[2], "n": v} for k, v in confusions.most_common()],
        "hold_gold_acc": hold_acc,
    }


def _read_jsonl(path):
    with open(path, encoding="utf-8-sig") as fh:
        return [json.loads(l) for l in fh if l.strip()]


def main(argv):
    if len(argv) < 3:
        print(__doc__)
        return 2
    cmd, pairs_path = argv[1], argv[2]
    pairs = load_pairs(pairs_path)
    if cmd == "validate":
        ok, rep = validate(pairs)
        print(json.dumps(rep, ensure_ascii=False, indent=2))
        return 0 if ok else 1
    if cmd == "score":
        if len(argv) < 4:
            print("score needs a predictions jsonl")
            return 2
        probe = _read_jsonl(argv[3])
        hold = _read_jsonl(argv[5]) if len(argv) > 5 and argv[4] == "--hold" else None
        ok, rep = validate(pairs)
        if not ok:
            print(json.dumps(rep, ensure_ascii=False, indent=2))
            return 1
        out = score(pairs, probe, hold)
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0
    print("unknown command", cmd)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
