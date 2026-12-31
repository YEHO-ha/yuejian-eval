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
    with open(path, encoding="utf-8-sig") as fh:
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
    from collections import Counter
    id_counts = Counter(ids)
    dup_ids = sorted([i for i, count in id_counts.items() if count > 1])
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
            "by_reason": by_reason, "items": out, "n_items": len(out), "items_truncated": False}


def _content_sig(r):
    return hashlib.md5((_norm(r.get("claim")) + "||" + _norm(r.get("evidence"))).encode("utf-8")).hexdigest()


def leakage_audit(split_rows, group_field="group_id", id_field="id", content=True, max_examples=20):
    """Cross-split leakage audit (the workbench's #1 data-risk check).

    `split_rows` is {split_name: rows}. Reports items that appear in MORE THAN ONE split by three
    independent keys: `id`, `group_field` (a shared group/source id), and normalized `claim+evidence`
    content signature. Any cross-split group or identical content is a real train/test leakage signal.
    Never relabels; audit only.
    """
    from collections import defaultdict
    id2 = defaultdict(set); grp2 = defaultdict(set); sig2 = defaultdict(set)
    per = {}
    for name, rows in split_rows.items():
        per[name] = {"n": len(rows)}
        for r in rows:
            if "__parse_error__" in r:
                continue
            if r.get(id_field):
                id2[r[id_field]].add(name)
            g = r.get(group_field)
            if g:
                grp2[g].add(name)
            if content:
                sig2[_content_sig(r)].add(name)

    def _leaks(m):
        return {k: sorted(v) for k, v in m.items() if len(v) > 1}

    id_leak = _leaks(id2); grp_leak = _leaks(grp2); sig_leak = _leaks(sig2)
    verdict = []
    if grp_leak:
        verdict.append(f"{len(grp_leak)} groups across splits")
    if id_leak:
        verdict.append(f"{len(id_leak)} ids across splits")
    if sig_leak:
        verdict.append(f"{len(sig_leak)} identical claim+evidence across splits")
    return {
        "splits": {k: v["n"] for k, v in per.items()},
        "group_across_splits": len(grp_leak),
        "group_examples": dict(list(grp_leak.items())[:max_examples]),
        "id_across_splits": len(id_leak),
        "id_examples": dict(list(id_leak.items())[:max_examples]),
        "content_across_splits": len(sig_leak),
        "content_examples": list(sig_leak.keys())[:max_examples],
        "verdict": "OK: no cross-split leakage" if not verdict else "; ".join(verdict),
    }


def _truthy(v):
    if isinstance(v, str):
        return v.strip().lower() not in ("", "0", "false", "no", "none", "null", "nan")
    return bool(v)


def shortcut_audit(rows, cue_field, label_field=None, positive=None,
                   recall_warn=0.95, precision_warn=0.80):
    """Detect a *shortcut*: a single surface cue that nearly determines the label.

    `rows` each carry a boolean-ish `cue_field` (e.g. a numeric-mismatch flag) and a label
    (`label_field`, default id/label("reference.relation")). Computes how well the cue alone
    predicts `positive`, plus prevalence/lift; warns when recall>=recall_warn AND
    precision>=precision_warn (cue almost answers the question -> training on it teaches a hack).
    Never relabels; audit only.
    """
    def lab_of(r):
        if label_field:
            return r.get(label_field)
        return _label_of(r)

    pos = positive
    if pos is None:
        vals = {}
        for r in rows:
            lab = lab_of(r)
            if lab is not None:
                vals[lab] = vals.get(lab, 0) + 1
        if not vals:
            return {"error": "no labels found; pass --shortcut-positive", "n": len(rows)}
        pos = sorted(vals.items(), key=lambda kv: -kv[1])[0][0]
    n = len(rows)
    tp = fp = fn = tn = cue_missing = 0
    for r in rows:
        if "__parse_error__" in r:
            continue
        lab = lab_of(r)
        if lab is None:
            continue
        if cue_field not in r or r.get(cue_field) is None:
            cue_missing += 1
            continue
        cue = _truthy(r.get(cue_field))
        is_pos = str(lab) == str(pos)
        if cue and is_pos:
            tp += 1
        elif cue and not is_pos:
            fp += 1
        elif not cue and is_pos:
            fn += 1
        else:
            tn += 1
    prec = tp / (tp + fp) if tp + fp else 0.0
    rec = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
    base = (tp + fn) / (tp + fp + fn + tn) if (tp + fp + fn + tn) else 0.0
    lift = (prec / base) if base else None
    warn = bool((tp + fn) and rec >= recall_warn and prec >= precision_warn)
    return {
        "n": n, "positive_label": pos, "cue_field": cue_field, "cue_missing": cue_missing,
        "tp": tp, "fp": fp, "fn": fn, "tn": tn,
        "precision": round(prec, 4), "recall": round(rec, 4), "f1": round(f1, 4),
        "base_rate": round(base, 4), "lift": (round(lift, 3) if lift is not None else None),
        "shortcut_risk": warn,
        "verdict": ("SHORTCUT RISK: cue alone nearly answers the label "
                    f"(recall={rec:.2f}, precision={prec:.2f}); do not train on this cue"
                    if warn else "no strong shortcut detected"),
    }


def shortcut_audit_multi(rows, cue_fields, label_field=None, positive=None,
                         recall_warn=0.95, precision_warn=0.80):
    """Run `shortcut_audit` for several cue fields at once; return a risk-ranked shortlist.

    Answers "of all the cheap surface cues I have, which one would teach the model a hack?"
    """
    out = []
    for f in cue_fields:
        r = shortcut_audit(rows, f, label_field, positive, recall_warn, precision_warn)
        if "error" in r:
            return r
        out.append(r)
    pos = out[0]["positive_label"] if out else positive
    out.sort(key=lambda x: (x["shortcut_risk"], x["f1"], x["recall"]), reverse=True)
    return {
        "n": out[0]["n"] if out else len(rows),
        "positive_label": pos,
        "cues": [{k: x[k] for k in ("cue_field", "precision", "recall", "f1", "base_rate",
                                    "lift", "shortcut_risk", "cue_missing")} for x in out],
        "risk_fields": [x["cue_field"] for x in out if x["shortcut_risk"]],
        "verdict": ("SHORTCUT RISK on: " + ", ".join(x["cue_field"] for x in out if x["shortcut_risk"])
                    if any(x["shortcut_risk"] for x in out) else "no strong shortcut detected"),
    }


AUTO_CUES = ("num_mismatch", "neg_flip", "direction", "compare", "high_overlap")


def derive_cues(rows, text_field="evidence"):
    """Attach surface-cue flags (from slot_features) to each row so shortcut_audit can run on them.

    Avoids hand-building cue fields: computes numeric mismatch / negation flip / direction / compare /
    high lexical overlap (bigram>=0.60) straight from `claim` + `text_field`. Rows with a parse error or
    missing claim/evidence get all-None cues (counted as cue_missing, not silently zero).
    """
    try:
        from slot_features import features  # same tools/ dir on sys.path when run as a script
    except Exception:
        import os as _os
        import sys as _sys
        _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
        from slot_features import features
    out = []
    for r in rows:
        if "__parse_error__" in r or not r.get("claim") or not r.get(text_field):
            out.append({**r, **{c: None for c in AUTO_CUES}})
            continue
        f = features(r.get("claim", ""), r.get(text_field))
        out.append({**r,
                    "num_mismatch": 1 if f["miss_num"] > 0 else 0,
                    "neg_flip": 1 if f["neg_flip"] else 0,
                    "direction": 1 if f["direction"] else 0,
                    "compare": 1 if f["compare"] else 0,
                    "high_overlap": 1 if f["overlap"] >= 0.6 else 0})
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="Audit a JSONL dataset (dups/balance/missing/length/near-dup), cross-split leakage, or shortcut risk.")
    ap.add_argument("--data")
    ap.add_argument("--text-field", default="evidence")
    ap.add_argument("--out")
    ap.add_argument("--conflict-report", action="store_true",
                    help="shortlist rows whose claim/evidence pair carries conflict signals (audit only, no relabel)")
    ap.add_argument("--conflict-out")
    ap.add_argument("--leakage", nargs="+", metavar="NAME=PATH",
                    help="audit cross-split leakage; give NAME=PATH pairs (train=.. dev=..) or one PATH with --split-field")
    ap.add_argument("--split-field", help="with --leakage: partition a single file by this field (e.g. split)")
    ap.add_argument("--group-field", default="group_id")
    ap.add_argument("--id-field", default="id")
    ap.add_argument("--shortcut-cue", metavar="FIELD",
                    help="audit shortcut risk: how well a single boolean-ish FIELD predicts the label")
    ap.add_argument("--shortcut-label-field", help="with --shortcut-cue: label field (default label/reference.relation)")
    ap.add_argument("--shortcut-positive", help="with --shortcut-cue: the positive label value (default: majority label)")
    ap.add_argument("--shortcut-out", help="with --shortcut-cue: write the report JSON here")
    ap.add_argument("--shortcut-cues", help="comma-separated cue FIELDs to audit together (risk-ranked shortlist)")
    ap.add_argument("--shortcut-auto", action="store_true",
                    help="derive surface cues from claim/evidence via slot_features, then audit them together")
    args = ap.parse_args(argv)

    if args.shortcut_auto:
        if not args.data:
            ap.error("--data is required with --shortcut-auto")
        rows = derive_cues(_load(args.data), args.text_field)
        rep = shortcut_audit_multi(rows, list(AUTO_CUES), args.shortcut_label_field, args.shortcut_positive)
        rep["auto_cues"] = list(AUTO_CUES)
        print(json.dumps(rep, ensure_ascii=False, indent=2))
        if args.shortcut_out:
            with open(args.shortcut_out, "w", encoding="utf-8") as fh:
                json.dump(rep, fh, ensure_ascii=False, indent=2)
        return 0

    if args.shortcut_cues:
        if not args.data:
            ap.error("--data is required with --shortcut-cues")
        fields = [f for f in re.split(r"[,\s]+", args.shortcut_cues) if f]
        rep = shortcut_audit_multi(_load(args.data), fields,
                                   args.shortcut_label_field, args.shortcut_positive)
        print(json.dumps(rep, ensure_ascii=False, indent=2))
        if args.shortcut_out:
            with open(args.shortcut_out, "w", encoding="utf-8") as fh:
                json.dump(rep, fh, ensure_ascii=False, indent=2)
        return 0

    if args.shortcut_cue:
        if not args.data:
            ap.error("--data is required with --shortcut-cue")
        rep = shortcut_audit(_load(args.data), args.shortcut_cue,
                             args.shortcut_label_field, args.shortcut_positive)
        print(json.dumps(rep, ensure_ascii=False, indent=2))
        if args.shortcut_out:
            with open(args.shortcut_out, "w", encoding="utf-8") as fh:
                json.dump(rep, fh, ensure_ascii=False, indent=2)
        return 0

    if args.leakage:
        if args.split_field:
            src = args.leakage[0]
            path = src.split("=", 1)[1] if "=" in src else src
            groups = {}
            for r in _load(path):
                if "__parse_error__" in r:
                    continue
                groups.setdefault(str(r.get(args.split_field) or "<none>"), []).append(r)
            splits = groups
        else:
            splits = {}
            for p in args.leakage:
                name, path = p.split("=", 1)
                splits[name] = _load(path)
        rep = leakage_audit(splits, args.group_field, args.id_field)
        print(json.dumps(rep, ensure_ascii=False, indent=2))
        if args.out:
            with open(args.out, "w", encoding="utf-8") as fh:
                json.dump(rep, fh, ensure_ascii=False, indent=2)
        return 0

    if not args.data:
        ap.error("--data is required unless --leakage is used")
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
