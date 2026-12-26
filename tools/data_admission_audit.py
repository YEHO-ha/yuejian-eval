"""Data admission audit: screen a JSONL dataset for training-admission blockers before any
training run. Turns the A3/A6 research gate (DS09 normal-ratio retraction + A6 loader gate)
into a reusable, installable workbench step under the "data audit" category.

Checks (each emits a named issue; a row may trip several):
  - invalid_label         : char_reference entries not in {None, 0, 1}
  - duplicate             : same row `id` seen more than once
  - cross_group           : same `input_sha256` mapped to different `group`s (leak risk)
  - no_answer             : empty/blank `answer` AND no context/evidence (not a "normal")
  - unknown_as_negative   : char_reference contains 0 while reference_quality != verified_negative
  - unmapped_source       : `source` not in the provided --known-source set (optional)
  - historical_exclusion  : row id or group hits an --exclusions id/group (penetration)
A row-level "unknown"/empty annotation is NOT a normal and is never counted as verified negative;
this tool only reports blockers and a per-class tally; it makes no truth claim.

Usage:
  python tools/data_admission_audit.py --data rows.jsonl [--exclusions ex.json]
      [--known-source MARCO,CNN/DM] [--require-answer] [--out report.json]
Exit code: 0 if no blocker rows, 2 if the data file is missing, 1 if blockers found.
"""
import argparse
import json
import sys


def load_rows(path):
    out = []
    with open(path, encoding="utf-8-sig") as f:
        for line in f:
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out


def load_exclusions(paths):
    """Merge excluded ids/groups from several files. Each may be:
      - .json  with {"excluded_ids":[...], "excluded_groups":[...]}
      - .jsonl with one {"id": ...} per line (also accepts "group")
    `paths` may be a single path string or a list of paths."""
    if not paths:
        return set(), set()
    if isinstance(paths, str):
        paths = [paths]
    ids, groups = set(), set()
    for path in paths:
        if not path:
            continue
        if str(path).lower().endswith(".jsonl"):
            with open(path, encoding="utf-8-sig") as f:
                for line in f:
                    line = line.strip()
                    if line:
                        d = json.loads(line)
                        if d.get("id") is not None:
                            ids.add(d["id"])
                        if d.get("group") is not None:
                            groups.add(d["group"])
        else:
            with open(path, encoding="utf-8-sig") as f:
                d = json.load(f)
            ids |= set(d.get("excluded_ids", []))
            groups |= set(d.get("excluded_groups", []))
    return ids, groups


def _cr(row):
    return row.get("char_reference", row.get("character_reference")) or []


def audit(rows, ex_ids=None, ex_groups=None, known_sources=None, require_answer=False,
          require_answer_in_context=False):
    ex_ids = ex_ids or set()
    ex_groups = ex_groups or set()
    counts = {}
    flagged = []
    verified_negative = 0          # fully-observed normal: char_reference all 0 AND quality==verified_negative
    verified_normal_span = 0       # span datasets: spans==[] AND answer non-empty AND answer in context
    seen_ids = set()
    seen_fp = {}
    for i, r in enumerate(rows):
        issues = []
        rid = r.get("id")
        grp = r.get("group")
        cr = _cr(r)
        if cr and all(v == 0 for v in cr) and r.get("reference_quality") == "verified_negative":
            verified_negative += 1
        if any(v is not None and (type(v) is not int or v not in (0, 1)) for v in cr):
            issues.append("invalid_label")
        if rid is not None and rid in seen_ids:
            issues.append("duplicate")
        seen_ids.add(rid)
        fp = r.get("input_sha256")
        if fp is not None:
            if fp in seen_fp and seen_fp[fp] != grp:
                issues.append("cross_group")
            seen_fp.setdefault(fp, grp)
        ans = r.get("answer", "__absent__")
        ctx = r.get("context") or r.get("evidence") or []
        if (require_answer or True) and ans not in ("__absent__", None) and str(ans).strip() == "" and not ctx:
            issues.append("no_answer")
        if any(v == 0 for v in cr) and r.get("reference_quality") != "verified_negative":
            issues.append("unknown_as_negative")
        # span-dataset verified-normal: spans==[] must have answer present & in context, else it is unknown (unknown != [])
        if require_answer_in_context:
            spans = r.get("spans")
            if isinstance(spans, list) and len(spans) == 0:
                a2 = r.get("answer")
                if a2 and isinstance(ctx, str) and a2 in ctx:
                    verified_normal_span += 1
                else:
                    issues.append("unknown_as_normal")
        if known_sources and (r.get("source") or "unknown") not in known_sources:
            issues.append("unmapped_source")
        if (rid in ex_ids) or (grp in ex_groups):
            issues.append("historical_exclusion")
        if issues:
            for k in set(issues):
                counts[k] = counts.get(k, 0) + 1
            flagged.append({"row_index": i, "id": rid, "issues": sorted(set(issues))})
    return dict(n=len(rows), blocker_rows=len(flagged), counts=counts, flagged=flagged,
                verified_negative=verified_negative, verified_normal_span=verified_normal_span)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Screen a JSONL dataset for training-admission blockers.")
    ap.add_argument("--data", required=True, help="JSONL data file to audit")
    ap.add_argument("--exclusions", help="one or more comma-separated .json/.jsonl exclusion files (ids/groups merged)")
    ap.add_argument("--known-source", help="comma-separated allowed source families (enables unmapped_source)")
    ap.add_argument("--require-answer", action="store_true", help="flag empty-answer rows without context as no_answer")
    ap.add_argument("--require-answer-in-context", action="store_true",
                    help="span datasets: rows with empty spans must have answer present & in context, else flag unknown_as_normal (unknown != [])")
    ap.add_argument("--require-verified-normal", type=int, default=None,
                    help="dataset-level: reject if fully-observed verified-normal (all-0 char_reference & quality==verified_negative) < N")
    ap.add_argument("--min-total", type=int, default=None,
                    help="dataset-level: reject if row count < N (e.g. 40000 for formal start)")
    ap.add_argument("--out", help="write the JSON report here")
    a = ap.parse_args(argv)
    try:
        rows = load_rows(a.data)
    except FileNotFoundError:
        print("ERROR: data file not found: %s" % a.data, file=sys.stderr)
        return 2
    ex_ids, ex_groups = load_exclusions([s for s in (a.exclusions or "").split(",") if s.strip()])
    known = set(s.strip() for s in a.known_source.split(",") if s.strip()) if a.known_source else None
    report = audit(rows, ex_ids, ex_groups, known, a.require_answer, a.require_answer_in_context)
    dataset_issues = []
    if a.require_verified_normal is not None and report["verified_negative"] < a.require_verified_normal:
        dataset_issues.append("insufficient_verified_normal")
    if a.min_total is not None and report["n"] < a.min_total:
        dataset_issues.append("below_min_total")
    report["data"] = a.data
    report["dataset_issues"] = dataset_issues
    report["blocked"] = (report["blocker_rows"] > 0) or bool(dataset_issues)
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            f.write(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({k: report[k] for k in ("n", "blocker_rows", "counts", "verified_negative",
                                             "verified_normal_span", "dataset_issues", "blocked")},
                     ensure_ascii=False, indent=2))
    return 1 if report["blocked"] else 0


if __name__ == "__main__":
    sys.exit(main())
