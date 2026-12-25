"""contamination_audit: did the model's training data already contain the evaluation items?

A leaderboard number means nothing if the answer was in the training file, and the failure is almost never
a byte-identical copy: it is a near-duplicate page, one reused evidence sentence, or the same claim with
different spacing. So this tool reports four independent match tiers per evaluation row and never merges
them into a single "clean/dirty" verdict without saying which tier fired:

  1. exact_claim     normalised claim identical to a training claim      <- the dangerous one
  2. exact_pair      normalised (claim, evidence) identical
  3. exact_evidence  normalised evidence text identical to a training evidence
  4. near_dup_*      >= `--near-threshold` of 12-char n-grams shared      (approximate duplicate)

Normalisation strips every whitespace character (Chinese corpora routinely differ only in spacing), and
claim/evidence may be given as a string, a list of strings, or a list of {"text": ...} objects, so eval
dumps and sample files both work.

Honest limits: tier 4 is a heuristic and only a hint; this is *text-level* overlap and does not catch
"same source page, different sentence" semantic leakage, nor same-generator distribution shift.

Usage:
  python tools/contamination_audit.py --train g25_train.jsonl --eval dev2.jsonl --eval real123.jsonl
  python tools/contamination_audit.py --train train.jsonl --eval eval.jsonl --fail-on exact_claim --out a.json

Exit codes: 0 = nothing fired (or nothing at the level you asked to fail on), 1 = the requested failure
level fired, 2 = unusable input (no train rows / no eval rows).
"""
import argparse
import collections
import json
import os
import sys

NGRAM = 12
NEAR = 0.5
# Near-dup coverage on very short text is unreliable: a 32-char template stub like
# "{{Infobox Roman Catholic diocese" shares ~half its 12-grams with any page containing that
# boilerplate, producing false positives. Only run the heuristic tiers when that side is at
# least this many normalised chars; shorter sides are reported as skipped, not flagged.
NEAR_MINLEN = 48
TIERS = ("exact_claim", "exact_pair", "exact_evidence", "near_dup_claim", "near_dup_ev")


def load(path):
    rows = []
    with open(path, encoding="utf-8-sig") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def norm(value):
    """Join evidence carriers and drop every whitespace character."""
    if value is None:
        return ""
    if isinstance(value, (list, tuple)):
        parts = []
        for item in value:
            if isinstance(item, dict):
                parts.append(item.get("text") or "")
            else:
                parts.append(str(item))
        value = " ".join(parts)
    return "".join(ch for ch in str(value) if not ch.isspace())


def grams(text, n=NGRAM):
    if len(text) < n:
        return set()
    return {hash(text[i:i + n]) & 0xFFFFFFFF for i in range(len(text) - n + 1)}


def claim_of(row, kind=None):
    if kind == "samples" or ("claim" not in row and ("question" in row or "answer" in row)):
        return norm(row.get("question") or row.get("answer") or "")
    return norm(row.get("claim"))


def evidence_of(row):
    return norm(row.get("evidence"))


class Index(object):
    def __init__(self, rows):
        self.claims = set()
        self.evidence = set()
        self.pairs = set()
        self.claim_grams = set()
        self.ev_grams = set()
        for r in rows:
            c = claim_of(r)
            e = evidence_of(r)
            self.claims.add(c)
            self.evidence.add(e)
            self.pairs.add(c + "\x00" + e)
            self.claim_grams |= grams(c)
            self.ev_grams |= grams(e)


def audit_rows(index, rows, near=NEAR, near_minlen=NEAR_MINLEN, keep_ids=200):
    flags = collections.Counter()
    ids = collections.defaultdict(list)
    flagged_rows = 0
    near_skipped_short = 0
    for r in rows:
        rid = r.get("id")
        c = claim_of(r)
        e = evidence_of(r)
        hits = []
        if c and c in index.claims:
            hits.append("exact_claim")
        if (c + "\x00" + e) in index.pairs:
            hits.append("exact_pair")
        if e and e in index.evidence:
            hits.append("exact_evidence")
        # the heuristic tier only speaks when no exact tier fired, so "possible" stays meaningful
        if not hits:
            if c:
                if len(c) < near_minlen:
                    near_skipped_short += 1
                else:
                    g = grams(c)
                    if g:
                        cov = len(g & index.claim_grams) / float(len(g))
                        if cov >= near:
                            hits.append("near_dup_claim")
                            if len(ids["near_dup_claim"]) < keep_ids:
                                ids["near_dup_claim"].append({"id": rid, "coverage": round(cov, 3)})
            if not hits and e:
                if len(e) < near_minlen:
                    near_skipped_short += 1
                else:
                    g = grams(e)
                    if g:
                        cov = len(g & index.ev_grams) / float(len(g))
                        if cov >= near:
                            hits.append("near_dup_ev")
                            if len(ids["near_dup_ev"]) < keep_ids:
                                ids["near_dup_ev"].append({"id": rid, "coverage": round(cov, 3)})
        for tier in hits:
            flags[tier] += 1
            if tier in ("exact_claim", "exact_pair", "exact_evidence") and len(ids[tier]) < keep_ids:
                ids[tier].append({"id": rid})
        if hits:
            flagged_rows += 1
    return {"n": len(rows), "flags": dict(flags), "flagged_rows": flagged_rows,
            "flagged_rate": round(flagged_rows / float(len(rows)), 4) if rows else 0.0,
            "near_skipped_short": near_skipped_short,
            "near_minlen": near_minlen,
            "examples": {k: v for k, v in ids.items()}}


def audit(train_rows, eval_sets, near=NEAR, near_minlen=NEAR_MINLEN):
    if not train_rows:
        raise ValueError("no training rows")
    index = Index(train_rows)
    out = {"train_rows": len(train_rows), "train_unique_claims": len(index.claims),
           "train_unique_evidence": len(index.evidence), "ngram": NGRAM, "near_threshold": near,
           "near_minlen": near_minlen,
           "sets": {}}
    exact_hits = 0
    for name, rows in eval_sets:
        if not rows:
            raise ValueError("no eval rows in %r" % name)
        rep = audit_rows(index, rows, near, near_minlen)
        rep["verdict"] = _verdict(rep)
        out["sets"][name] = rep
        exact_hits += rep["flags"].get("exact_claim", 0)
    out["exact_claim_hits_total"] = exact_hits
    out["summary"] = _summary(out)
    return out


def _verdict(rep):
    if rep["flags"].get("exact_claim"):
        return "contaminated: evaluation claims appear verbatim in training"
    if rep["flags"].get("exact_pair") or rep["flags"].get("exact_evidence"):
        return "suspicious: some evidence text is byte-identical to training"
    if rep["flags"].get("near_dup_claim") or rep["flags"].get("near_dup_ev"):
        return "possible: near-duplicate text (heuristic tier, review the listed ids)"
    return "clean on all four tiers"


def _summary(out):
    hits = out["exact_claim_hits_total"]
    if hits:
        return "%d evaluation claims appear verbatim in training - numbers on those sets are not usable" % hits
    worst = max((v["flagged_rate"] for v in out["sets"].values()), default=0.0)
    return "no verbatim claim overlap anywhere; worst per-set overlap rate %.2f%% (evidence/near-dup tiers)" % (100 * worst)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--train", required=True, help="training rows (claim/evidence, or question/answer)")
    ap.add_argument("--eval", action="append", required=True, help="evaluation rows; repeatable")
    ap.add_argument("--near-threshold", type=float, default=NEAR)
    ap.add_argument("--near-minlen", type=int, default=NEAR_MINLEN,
                    help="skip near-dup heuristic on sides shorter than this many normalised chars (default: %d)" % NEAR_MINLEN)
    ap.add_argument("--fail-on", choices=("none", "exact_evidence", "exact_pair", "exact_claim"), default="none",
                    help="exit 1 when this tier fires (default: report only)")
    ap.add_argument("--out")
    args = ap.parse_args(argv)

    try:
        train_rows = load(args.train)
        sets = [(os.path.basename(p), load(p)) for p in args.eval]
        res = audit(train_rows, sets, near=args.near_threshold, near_minlen=args.near_minlen)
    except (ValueError, OSError) as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2

    text = json.dumps(res, ensure_ascii=False, indent=2, sort_keys=True)
    if args.out:
        with open(args.out, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
    print(text)

    order = {"none": (), "exact_evidence": ("exact_evidence", "exact_pair", "exact_claim"),
             "exact_pair": ("exact_pair", "exact_claim"), "exact_claim": ("exact_claim",)}
    watched = order[args.fail_on]
    if any(v["flags"].get(t) for v in res["sets"].values() for t in watched):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
