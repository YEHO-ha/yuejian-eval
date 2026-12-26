"""consensus: turn multiple annotator sheets (+ optional adjudicator sheet) into a gold file.

The annotation lifecycle in this workbench is mechanical up to `pilot_pack` / `annotate_kit` (blind
packet, kappa, agreement). The last step -- merging >=2 independent annotators into ONE gold record and
routing genuine disagreements to adjudication -- was left to ad-hoc scripts. This tool does it, so the
G1 / any annotation campaign can produce gold the same reproducible way:

  read N --sheet files (each row: {"id","label"|"relation", "unknown"(optional), ...})
  per id: strict-majority label with >= --min-agree votes  -> consensus gold (unanimous | majority)
          otherwise consult --adjudicator sheet (a human tie-breaker) -> adjudicated gold
          otherwise -> left OUT of gold, written to --disputes for a human to resolve
  emit gold.jsonl (id, relation, unknown, adjudicated_by, agreement) + a report (counts)

Labels: supports / refutes / insufficient (+ "unknown" when an annotator marks the item uninterpretable).
Kept torch-free, stdlib only.

Usage:
  python -m yuejian_tools.consensus --sheet A=a.jsonl --sheet B=b.jsonl \
      --out gold.jsonl --disputes disputes.jsonl --report r.json
  python -m yuejian_tools.consensus --sheet A=a --sheet B=b --sheet C=c --adjudicator adj.jsonl \
      --min-agree 2 --out gold.jsonl

Exit codes: 0 ok (even with disputes); 2 unusable input.
"""
import argparse
import collections
import json
import sys

LABELS = ("supports", "refutes", "insufficient", "unknown")


def _load(path):
    rows = []
    with open(path, encoding="utf-8-sig") as fh:
        for line in fh:
            if line.strip():
                rows.append(json.loads(line))
    return rows


def _label(row):
    if row is None:
        return None
    if row.get("unknown") is True:
        return "unknown"
    lab = row.get("label") or row.get("relation")
    if lab in (None, ""):
        return None
    lab = str(lab).strip()
    return lab if lab in LABELS else lab  # keep custom but caller validates


def _index(rows):
    return {r.get("id"): r for r in rows if r.get("id") is not None}


def consensus(sheets, adjudicator=None, min_agree=2, passthrough=("claim", "evidence", "source_id", "group_id", "license")):
    """sheets: list of {id: row}. adjudicator: {id: row} or None. Returns (gold_rows, disputes, report)."""
    ids = set()
    for sh in sheets:
        ids.update(sh.keys())
    gold, disputes = [], []
    counts = collections.Counter()
    for i in sorted(ids, key=str):
        votes = collections.Counter()
        base = None
        for sh in sheets:
            r = sh.get(i)
            lab = _label(r)
            if lab is not None:
                votes[lab] += 1
            if base is None and r is not None:
                base = r
        total = sum(votes.values())
        rec = {"id": i}
        if base:
            for f in passthrough:
                if base.get(f) not in (None, "", []):
                    rec[f] = base[f]
        if total == 0:
            counts["no_votes"] += 1
            disputes.append({"id": i, "reason": "no valid labels"})
            continue
        ranked = votes.most_common()
        top_lab, top_n = ranked[0]
        second_n = ranked[1][1] if len(ranked) > 1 else 0
        strict_majority = top_n > second_n and top_n >= min_agree
        agreement = dict(votes)
        if strict_majority:
            rec.update({"relation": top_lab, "unknown": top_lab == "unknown",
                        "adjudicated_by": "consensus",
                        "agreement": agreement,
                        "flag": "unanimous" if top_n == total else "majority"})
            counts["unanimous" if top_n == total else "majority"] += 1
            gold.append(rec)
            continue
        # consult adjudicator
        adj_lab = _label(adjudicator.get(i)) if adjudicator else None
        if adj_lab is not None:
            rec.update({"relation": adj_lab, "unknown": adj_lab == "unknown",
                        "adjudicated_by": "adjudicator", "agreement": agreement, "flag": "adjudicated"})
            counts["adjudicated"] += 1
            gold.append(rec)
        else:
            counts["disputed"] += 1
            disputes.append({"id": i, "reason": "no strict majority", "agreement": agreement})
    report = {"n_ids": len(ids), "gold": len(gold), "disputes": len(disputes),
              "unanimous": counts["unanimous"], "majority": counts["majority"],
              "adjudicated": counts["adjudicated"], "disputed": counts["disputed"],
              "min_agree": min_agree}
    return gold, disputes, report


def main(argv=None):
    ap = argparse.ArgumentParser(description="Merge annotator sheets into a consensus/adjudicated gold file.")
    ap.add_argument("--sheet", action="append", default=[], help="name=path annotator sheet (repeatable, >=2)")
    ap.add_argument("--adjudicator", default=None, help="tie-breaker sheet (id,label)")
    ap.add_argument("--min-agree", type=int, default=2, help="votes needed for a strict-majority gold")
    ap.add_argument("--out", required=True, help="gold JSONL output")
    ap.add_argument("--disputes", default=None, help="disputed-id JSONL output for human adjudication")
    ap.add_argument("--report", default=None, help="JSON report output")
    args = ap.parse_args(argv)
    if len(args.sheet) < 2:
        print("error: need >=2 --sheet", file=sys.stderr)
        return 2
    sheets = []
    for spec in args.sheet:
        if "=" not in spec:
            print("error: --sheet must be name=path: %r" % spec, file=sys.stderr)
            return 2
        _, path = spec.split("=", 1)
        try:
            sheets.append(_index(_load(path)))
        except Exception as e:  # noqa: BLE001
            print("error: cannot read %s: %s" % (path, e), file=sys.stderr)
            return 2
    adj = _index(_load(args.adjudicator)) if args.adjudicator else None
    gold, disputes, report = consensus(sheets, adj, args.min_agree)
    with open(args.out, "w", encoding="utf-8", newline="\n") as fh:
        for r in gold:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    if args.disputes:
        with open(args.disputes, "w", encoding="utf-8", newline="\n") as fh:
            for r in disputes:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(json.dumps(report, ensure_ascii=False))
    if args.report:
        with open(args.report, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(report, fh, ensure_ascii=False, indent=2)
    return 0


if __name__ == "__main__":
    sys.exit(main())
