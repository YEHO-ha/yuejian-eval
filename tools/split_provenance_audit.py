"""split_provenance_audit: is an eval set FAIR for claiming capability, or does it come from the SAME
source corpus / generator / label source as the training data (in-domain) even when NO text overlaps?

`contamination_audit` answers "did the exact text leak?" (verbatim / near-duplicate tiers). This tool
answers the adjacent question text overlap CANNOT: "does the eval set share provenance with training?"
A held-out split with 0 verbatim overlap can still be in-domain -- same `source_family`, translated from
the training corpus, or carrying constructed (`natural_gold: false`) labels -- and will over-state real
capability. This exact trap produced a wrong "fine-tune beats base" reading on a same-corpus Cantonese
split (see the r513/r514 audit), which is why the check is shipped here.

It reports, per eval set:
  - n, unique-claim count
  - distributions of declared metadata: source_family, natural_gold, construction, license, language
  - if --train is given: which eval source_family values ALSO appear in training  => in-domain risk
Verdict heuristic (priority order):
  1. source-family overlap with training  -> "in-domain risk" (0 text overlap is NOT enough)
  2. natural_gold present and mostly False -> "constructed/translated labels, not natural gold"
  3. no recognised metadata              -> "provenance unknown, cannot judge from metadata"
  4. otherwise                           -> "no declared source-family overlap (still check text via contamination_audit)"

Honest limits: the verdict only reads DATASET-DECLARED metadata; if a file carries no source_family /
natural_gold it cannot be judged here, and self-declared provenance can itself be wrong.

Usage:
  python tools/split_provenance_audit.py --eval dev2.jsonl --eval n05.jsonl
  python tools/split_provenance_audit.py --train g25_train.jsonl --eval n05.jsonl --out p.json
  python tools/split_provenance_audit.py --train train.jsonl --eval eval.jsonl --fail-on-source-match

Exit codes: 0 = ok, 1 = --fail-on-source-match fired, 2 = unusable input (missing/empty rows).
"""
import argparse
import collections
import json
import os
import sys

CLAIM_FIELDS = ("claim", "claim_yue", "claim_zh", "question", "answer")
META_FIELDS = ("source_family", "source", "dataset", "origin",
               "natural_gold", "construction", "license", "license_scope", "language", "lang", "split")
UNKNOWN = {"", "?", "none", "unknown", "n/a", "na"}


def _norm(text):
    return "".join(str(text or "").split())


def _claim_of(row):
    for k in CLAIM_FIELDS:
        v = row.get(k)
        if isinstance(v, str) and v.strip():
            return v
    for k in ("evidence", "context"):
        v = row.get(k)
        if isinstance(v, str) and v.strip():
            return v
    return ""


def load(path):
    if not os.path.exists(path):
        raise ValueError("file not found: %s" % path)
    rows = []
    with open(path, encoding="utf-8-sig") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except ValueError as exc:
                raise ValueError("bad JSON in %s: %s" % (path, exc))
            if isinstance(obj, dict):
                rows.append(obj)
    if not rows:
        raise ValueError("no rows in %s" % path)
    return rows


def _clean(value):
    """Normalise a metadata value to a label, mapping unknown markers to None."""
    if value is None:
        return None
    if isinstance(value, bool):
        return str(value)
    text = str(value).strip()
    if text.lower() in UNKNOWN:
        return None
    return text


def _dist(rows, key):
    counter = collections.Counter()
    for row in rows:
        if key in row:
            counter[_clean(row.get(key)) if key != "natural_gold" else str(bool(row.get(key)))] += 1
    return dict(counter)


def _source_sets(rows):
    out = set()
    for row in rows:
        val = _clean(row.get("source_family")) or _clean(row.get("origin")) or _clean(row.get("dataset"))
        if val:
            out.add(val)
    return out


def _natural_gold_true_frac(rows):
    vals = [row.get("natural_gold") for row in rows if "natural_gold" in row]
    if not vals:
        return None
    return sum(1 for v in vals if v is True) / float(len(vals))


def _has_real_meta(rows):
    """True only if some recognised metadata field carries a real (non-unknown) value."""
    for row in rows:
        for k in META_FIELDS:
            if k in row:
                if k == "natural_gold":
                    return True
                if _clean(row.get(k)) is not None:
                    return True
    return False


def summarize(rows):
    uniq = {_norm(_claim_of(row)) for row in rows if _norm(_claim_of(row))}
    meta_present = [k for k in META_FIELDS if any(k in row for row in rows)]
    report = {
        "n": len(rows),
        "unique_claim": len(uniq),
        "meta_present": meta_present,
        "has_metadata": _has_real_meta(rows),
    }
    for k in ("source_family", "construction", "license", "language"):
        if k in meta_present:
            report[k] = _dist(rows, k)
    ng = _natural_gold_true_frac(rows)
    if ng is not None:
        report["natural_gold_true_frac"] = round(ng, 4)
    return report


def _verdict(report, train_sources):
    eval_srcs = set(report.get("source_family", {}).keys())
    overlap = sorted(s for s in (eval_srcs & train_sources) if s)
    report["source_in_train"] = overlap
    if overlap:
        return ("in-domain risk: eval source_family %s also present in training; "
                "0 text overlap does NOT make this a fair out-of-domain benchmark" % overlap)
    ng = report.get("natural_gold_true_frac")
    if ng is not None and ng < 0.5:
        return ("constructed/translated labels: natural_gold True fraction %.0f%% "
                "- not natural gold; capability claims need natural labels" % (100 * ng))
    if not report.get("has_metadata"):
        return ("provenance unknown: no source_family / natural_gold fields "
                "- cannot judge domain fairness from metadata")
    return ("no declared source-family overlap with training; still run contamination_audit "
            "for text-level leakage")


def audit(sets, train_rows=None):
    if not sets:
        raise ValueError("no eval sets given")
    train_sources = _source_sets(train_rows) if train_rows else set()
    out = {"train_sources": sorted(train_sources) if train_rows else None, "sets": {}}
    in_domain = []
    for name, rows in sets:
        if not rows:
            raise ValueError("empty eval set: %s" % name)
        report = summarize(rows)
        report["verdict"] = _verdict(report, train_sources)
        if report.get("source_in_train"):
            in_domain.append(name)
        out["sets"][name] = report
    if in_domain:
        out["summary"] = ("in-domain risk flagged for: %s - do not report these as out-of-domain "
                          "capability" % ", ".join(in_domain))
    else:
        out["summary"] = "no declared source-family overlap with training; confirm text-level via contamination_audit"
    out["in_domain_sets"] = in_domain
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--eval", action="append", required=True, help="evaluation rows (repeatable)")
    ap.add_argument("--train", help="training rows; enables source-family overlap check")
    ap.add_argument("--fail-on-source-match", action="store_true",
                    help="exit 1 when any eval set shares a source_family with --train")
    ap.add_argument("--out")
    args = ap.parse_args(argv)

    try:
        train_rows = load(args.train) if args.train else None
        sets = [(os.path.basename(p), load(p)) for p in args.eval]
        res = audit(sets, train_rows)
    except (ValueError, OSError) as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2

    text = json.dumps(res, ensure_ascii=False, indent=2, sort_keys=True)
    if args.out:
        with open(args.out, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
    print(text)

    if args.fail_on_source_match and res.get("in_domain_sets"):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
