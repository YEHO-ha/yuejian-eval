"""error_decomp: error-mass decomposition + fixable ceiling for a prediction dump.

Turns "which slice is hurting us, and how much can fixing it buy?" into a one-command,
reproducible table — for ANY model's prediction dump, not just YueJian's c0 baseline.

Given rows with `gold` / `pred` (label strings), and optionally `claim` + `evidence` (used to
derive a surface-overlap bucket), it reports per bucket:
  n, errors, share_of_errors, share_of_data, acc, oracle_gain_pp (perfect-fix ceiling),
plus a global ceiling and realistic 30%/50%-fix scenarios. All accuracy numbers are
equal-coverage (every row counts; abstains are NOT removed to flatter the numbers).

Buckets default to label x overlap (high if overlap >= --overlap-threshold, else low; missing
evidence -> `unknown`). Use --bucket-by to group by label only, overlap only, or a row field.

Usage:
  python -m yuejian_tools.error_decomp --data preds.jsonl --out decomp.json
  python -m yuejian_tools.error_decomp --data preds.jsonl --pool pool.jsonl --id-field uid
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

DEFAULT_LABEL_FIELD = "gold"
DEFAULT_PRED_FIELD = "pred"


def _wilson(k, n, z=1.96):
    import math
    if n == 0:
        return [0.0, 0.0]
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(max(0.0, c - h), 4), round(min(1.0, c + h), 4)]


def load_rows(path):
    with open(path, encoding="utf-8-sig") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def _evidence_text(ev):
    try:
        import slot_features as _sf
        return _sf._evidence_text({"evidence": ev})
    except Exception:
        pass
    if ev is None:
        return ""
    if isinstance(ev, str):
        return ev
    if isinstance(ev, dict):
        return ev.get("text") or ev.get("evidence") or ""
    if isinstance(ev, list):
        return " ".join(_evidence_text(e) for e in ev)
    return str(ev)


def _overlap(claim, ev):
    """Surface overlap, shared definition with slot_features: |bg(claim) ∩ bg(evidence)| / |bg(claim)|.

    Reusing slot_features (same package) keeps the bucket definition identical to the research
    pipeline (r294/r303); a local fallback is only used if that module is unavailable.
    """
    try:
        import slot_features as _sf
        ev_text = _sf._evidence_text({"evidence": ev})
        if not (claim or "").strip() or not (ev_text or "").strip():
            return None
        return _sf.features(claim or "", ev_text)["overlap"]
    except Exception:
        pass
    import re

    def bg(s):
        s = re.sub(r"\s+", "", (s or "").lower())
        return {s[i:i + 2] for i in range(max(0, len(s) - 1))}

    a, b = bg(claim), bg(_evidence_text(ev))
    if not a or not b:
        return None
    return round(len(a & b) / max(1, len(a)), 4)


def attach(rows, pool=None, id_field="uid", overlap_threshold=0.60):
    """Add `overlap` (surface overlap claim<->evidence) and `label` to each row when derivable."""
    index = {}
    if pool:
        index = {r.get(id_field): r for r in pool if r.get(id_field) is not None}
    out = []
    for r in rows:
        r = dict(r)
        src = index.get(r.get(id_field), r) if index else r
        if "overlap" not in r or r.get("overlap") is None:
            ov = _overlap(src.get("claim"), _evidence_text(src.get("evidence")))
            r["overlap"] = ov
        r["label"] = r.get(DEFAULT_LABEL_FIELD)
        r["_correct"] = (r.get(DEFAULT_LABEL_FIELD) is not None
                         and r.get(DEFAULT_PRED_FIELD) is not None
                         and r.get(DEFAULT_LABEL_FIELD) == r.get(DEFAULT_PRED_FIELD))
        out.append(r)
    return out


def bucket_key(r, bucket_by="label_overlap", overlap_threshold=0.60):
    lab = r.get("label")
    ov = r.get("overlap")
    high = None if ov is None else (ov >= overlap_threshold)
    if bucket_by == "label":
        return str(lab)
    if bucket_by == "overlap":
        return "unknown" if high is None else ("high" if high else "low")
    if bucket_by == "label_overlap":
        ovk = "unknown" if high is None else ("high" if high else "low")
        return "%s|%s" % (lab, ovk)
    return str(r.get(bucket_by))


def summarize(rows, bucket_by="label_overlap", overlap_threshold=0.60, realistic=(0.3, 0.5)):
    n = len(rows)
    if n == 0:
        raise ValueError("no rows")
    errors = [r for r in rows if not r["_correct"]]
    n_err = len(errors)
    groups = {}
    for r in rows:
        groups.setdefault(bucket_key(r, bucket_by, overlap_threshold), []).append(r)
    buckets = []
    for k, rs in groups.items():
        be = [r for r in rs if not r["_correct"]]
        ok = len(rs) - len(be)
        buckets.append({
            "bucket": k, "n": len(rs), "errors": len(be),
            "share_of_data_pct": round(100.0 * len(rs) / n, 2),
            "share_of_errors_pct": (round(100.0 * len(be) / n_err, 2) if n_err else 0.0),
            "acc": round(ok / len(rs), 4), "acc_wilson": _wilson(ok, len(rs)),
            "oracle_gain_pp": round(100.0 * len(be) / n, 2),
        })
    buckets.sort(key=lambda b: (-b["errors"], b["bucket"]))
    base_correct = n - n_err
    res = {
        "n": n, "base_acc": round(base_correct / n, 4), "base_acc_wilson": _wilson(base_correct, n),
        "total_errors": n_err, "bucket_by": bucket_by, "overlap_threshold": overlap_threshold,
        "buckets": buckets,
        "ceiling_if_fix_all_errors": 1.0,
        "realistic": {},
    }
    top = buckets[0] if buckets and n_err else None
    if top:
        res["top_bucket"] = {"bucket": top["bucket"], "errors": top["errors"],
                             "share_of_errors_pct": top["share_of_errors_pct"],
                             "share_of_data_pct": top["share_of_data_pct"],
                             "ceiling_acc_if_fixed": round((base_correct + top["errors"]) / n, 4),
                             "oracle_gain_pp": top["oracle_gain_pp"]}
    for frac in realistic:
        add = 0
        for b in buckets:
            add += b["errors"] * frac
        res["realistic"]["fix_all_buckets_%d_pct" % int(frac * 100)] = round((base_correct + add) / n, 4)
    return res


def main(argv=None):
    global DEFAULT_LABEL_FIELD, DEFAULT_PRED_FIELD
    ap = argparse.ArgumentParser(description="Error-mass decomposition + fixable ceiling (equal coverage).")
    ap.add_argument("--data", required=True, help="prediction dump: rows with gold/pred [+claim/evidence]")
    ap.add_argument("--pool", default=None, help="optional source pool to join on --id-field for claim/evidence")
    ap.add_argument("--id-field", default="uid")
    ap.add_argument("--label-field", default=DEFAULT_LABEL_FIELD)
    ap.add_argument("--pred-field", default=DEFAULT_PRED_FIELD)
    ap.add_argument("--bucket-by", default="label_overlap",
                    choices=["label_overlap", "label", "overlap"])
    ap.add_argument("--overlap-threshold", type=float, default=0.60)
    ap.add_argument("--out", default=None)
    ns = ap.parse_args(argv)

    DEFAULT_LABEL_FIELD, DEFAULT_PRED_FIELD = ns.label_field, ns.pred_field
    rows = load_rows(ns.data)
    pool = load_rows(ns.pool) if ns.pool else None
    rows = attach(rows, pool=pool, id_field=ns.id_field, overlap_threshold=ns.overlap_threshold)
    res = summarize(rows, bucket_by=ns.bucket_by, overlap_threshold=ns.overlap_threshold)
    text = json.dumps(res, ensure_ascii=False, indent=2)
    print(text)
    if ns.out:
        with open(ns.out, "w", encoding="utf-8") as fh:
            fh.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
