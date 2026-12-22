"""Dataset audit: duplicate ids, label balance, empty/missing fields, length stats, near-duplicates.

Supports the workbench's "data audit" pillar. Torch-free.

Sample line: {"id","claim","evidence","label"(optional),"reference":{"relation"(optional)}}

    python tools/audit_data.py --data samples.jsonl [--text-field evidence]
"""
import argparse
import hashlib
import json
import re
import statistics


def _load(path):
    rows = []
    with open(path, encoding="utf-8") as fh:
        for i, line in enumerate(fh, 1):
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                rows.append({"__parse_error__": i})
    return rows


def _norm(s):
    if isinstance(s, list):
        s = " ".join(_norm(x) for x in s)
    elif isinstance(s, dict):
        s = s.get("text") or ""
    return re.sub(r"\s+", "", str(s or ""))


def _tri(s):
    s = _norm(s)
    return set(s[i:i + 3] for i in range(max(0, len(s) - 2)))


def _label_of(r):
    if r.get("label"):
        return r["label"]
    ref = r.get("reference") or {}
    if isinstance(ref, dict) and ref.get("relation"):
        return ref["relation"]
    return None


def audit(rows, text_field="evidence", neardup_threshold=0.9):
    n = len(rows)
    ids = [r.get("id") for r in rows if r.get("id") is not None]
    dup_ids = sorted({i for i in ids if ids.count(i) > 1})
    parse_errors = sum(1 for r in rows if "__parse_error__" in r)
    missing = {f: sum(1 for r in rows if not r.get(f)) for f in ("id", "claim", text_field)}
    labels = {}
    for r in rows:
        lab = _label_of(r)
        labels[lab or "<none>"] = labels.get(lab or "<none>", 0) + 1
    lens = [len(_norm(r.get(text_field) or "")) for r in rows]
    stats = {}
    if lens:
        stats = {"min": min(lens), "max": max(lens),
                 "mean": round(statistics.mean(lens), 1),
                 "median": statistics.median(lens)}
    # near-duplicate evidence detection on a bucket hash of first 3-gram signature
    sigs = {}
    neardup_pairs = 0
    for idx, r in enumerate(rows):
        t = _tri(r.get(text_field) or "")
        if not t:
            continue
        key = hashlib.md5("|".join(sorted(t)).encode("utf-8")).hexdigest()
        if key in sigs:
            neardup_pairs += 1
        else:
            sigs[key] = idx
    imbalanced = False
    real_labels = {k: v for k, v in labels.items() if k != "<none>"}
    if len(real_labels) >= 2:
        vals = list(real_labels.values())
        imbalanced = (max(vals) / sum(vals)) > 0.7
    return {
        "n": n,
        "parse_errors": parse_errors,
        "duplicate_ids": dup_ids[:20],
        "duplicate_id_count": len(dup_ids),
        "missing": missing,
        "label_counts": labels,
        "imbalanced": imbalanced,
        "text_len": stats,
        "near_duplicate_groups": neardup_pairs,
        "verdict": _verdict(n, parse_errors, dup_ids, missing, imbalanced, neardup_pairs),
    }


def _verdict(n, parse_errors, dup_ids, missing, imbalanced, neardup):
    problems = []
    if n == 0:
        problems.append("empty")
    if parse_errors:
        problems.append(f"{parse_errors} parse_errors")
    if dup_ids:
        problems.append(f"{len(dup_ids)} duplicate_ids")
    for k, v in missing.items():
        if v:
            problems.append(f"{v} missing_{k}")
    if imbalanced:
        problems.append("label_imbalanced")
    return "OK" if not problems else "; ".join(problems)


NEG = ("不", "沒", "没", "無", "无", "未", "非", "否", "缺乏", "無法", "无法", "並非", "并非", "不再")
_NUM = re.compile(r"[0-9]+|[一二三四五六七八九十百千万亿零〇兩两]+")


def conflict_signals(claim, evidence):
    """Cheap 'this label may conflict with the text pair' signals. Does NOT judge truth."""
    c = _norm(claim)
    e = _norm(evidence)
    nc = sum(1 for w in NEG if w in c)
    ne = sum(1 for w in NEG if w in e)
    nums_c = set(_NUM.findall(c))
    nums_e = set(_NUM.findall(e))
    cg = _tri(claim)
    eg = _tri(evidence)
    return {
        "neg_mismatch": int((nc > 0) != (ne > 0)),
        "num_missing": len(nums_c - nums_e),
        "overlap": round(len(cg & eg) / max(1, len(cg)), 3),
    }


def conflict_report(rows, text_field="evidence", label_of=None):
    """Rows whose text pair carries conflict signals — an audit shortlist, never a relabelling."""
    lab_fn = label_of or _label_of
    out = []
    for r in rows:
        if "__parse_error__" in r:
            continue
        s = conflict_signals(r.get("claim"), r.get(text_field))
        reasons = []
        if s["neg_mismatch"]:
            reasons.append("negation_polarity_opposite")
        if s["num_missing"]:
            reasons.append("number_missing_from_evidence")
        if s["overlap"] < 0.15:
            reasons.append("low_lexical_overlap")
        if not reasons:
            continue
        out.append({"id": r.get("id"), "label": lab_fn(r), "reasons": reasons, **s})
    by_reason = {}
    for x in out:
        for rs in x["reasons"]:
            by_reason[rs] = by_reason.get(rs, 0) + 1
    return {"n": len(rows), "flagged": len(out), "flagged_rate": round(len(out) / len(rows), 4) if rows else 0.0,
            "by_reason": by_reason, "items": out[:200]}


def main(argv=None):
    ap = argparse.ArgumentParser(description="Audit a JSONL dataset (dups/balance/missing/length/near-dup).")
    ap.add_argument("--data", required=True)
    ap.add_argument("--text-field", default="evidence")
    ap.add_argument("--out")
    ap.add_argument("--conflict-report", action="store_true",
                    help="shortlist rows whose claim/evidence pair carries conflict signals (audit only, no relabel)")
    ap.add_argument("--conflict-out")
    args = ap.parse_args(argv)
    rows = _load(args.data)
    if args.conflict_report:
        rep = conflict_report(rows, args.text_field)
        print(json.dumps({k: v for k, v in rep.items() if k != "items"}, ensure_ascii=False, indent=2))
        print(json.dumps(rep["items"][:5], ensure_ascii=False, indent=2))
        if args.conflict_out:
            with open(args.conflict_out, "w", encoding="utf-8") as fh:
                json.dump(rep, fh, ensure_ascii=False, indent=2)
        return 0
    rep = audit(rows, args.text_field)
    print(json.dumps(rep, ensure_ascii=False, indent=2))
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            json.dump(rep, fh, ensure_ascii=False, indent=2)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
