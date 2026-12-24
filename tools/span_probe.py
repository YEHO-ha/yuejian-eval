"""W02 span probe CLI: score character-level span predictions with a fixed denominator.

  python tools/span_probe.py score examples/span_w02/spans_w02_samples.jsonl preds.jsonl
  python tools/span_probe.py check examples/span_w02/spans_w02_samples.jsonl      # validate gold set
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from span_backend import char_span_prf, load_preds, validate_spans  # noqa: E402


def _load(path):
    with open(path, encoding="utf-8-sig") as fh:
        return [json.loads(l) for l in fh if l.strip()]


def check(rows):
    problems = []
    seen = set()
    for r in rows:
        rid = r.get("id")
        if not rid:
            problems.append("row without id")
        elif rid in seen:
            problems.append("duplicate id: %s" % rid)
        seen.add(rid)
        ans = r.get("answer") or r.get("text")
        if not ans:
            problems.append("%s: no answer text" % rid)
            continue
        gold = [{"start": s, "end": e} for s, e in (r.get("gold_spans") or [])]
        ok, probs = validate_spans(ans, gold)
        if not ok:
            problems.extend("%s: %s" % (rid, p) for p in probs)
        for s, e in (r.get("gold_spans") or []):
            if not ans[s:e].strip():
                problems.append("%s: gold span [%d,%d) is whitespace" % (rid, s, e))
    srcs = {}
    for r in rows:
        srcs[r.get("source", "na")] = srcs.get(r.get("source", "na"), 0) + 1
    return {"n_rows": len(rows), "sources": srcs, "problems": problems, "ok": not problems}


def main(argv):
    if len(argv) < 3:
        print(__doc__)
        return 2
    cmd = argv[1]
    rows = _load(argv[2])
    if cmd == "check":
        rep = check(rows)
        print(json.dumps(rep, ensure_ascii=False, indent=2))
        return 0 if rep["ok"] else 1
    if cmd == "score":
        if len(argv) < 4:
            print("score needs a predictions jsonl")
            return 2
        rep = check(rows)
        if not rep["ok"]:
            print(json.dumps(rep, ensure_ascii=False, indent=2))
            return 1
        out = char_span_prf(rows, load_preds(argv[3]))
        out["gold_check"] = {"ok": True, "sources": rep["sources"]}
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0
    print("unknown command", cmd)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
