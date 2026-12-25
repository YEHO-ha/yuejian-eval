#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""span_pool_audit — is a span-training pool actually trainable, or mostly empty labels?

Token-classification (BIO) training on rows that carry NO positive span teaches the model to
predict all-zero; a pool can look large yet be dominated by label-empty rows (e.g. a SQuAD-style
"normal" bucket merged into a span pool). This tool reports, per bucket, the span-bearing ratio,
span counts, coordinate sanity, and a DILUTION warning, so you see "how much real span supervision"
a pool has before spending GPU.

Row: JSON object with a spans field = list of [start,end] pairs OR list of {"start","end",...}.
Optional bucket field (default tries 'bucket' then 'training_use'); optional text field ('answer'/'text')
for coordinate bounds checks when present.

CLI:
  python -m yuejian_tools.span_pool_audit --in pool.jsonl [--bucket-key bucket] [--text-key answer]
      [--min-ratio 0.5] [--out report.json]
"""
import argparse
import collections
import json
import sys


def _load(path):
    rows = []
    with open(path, encoding="utf-8-sig") as fh:
        for line in fh:
            if line.strip():
                rows.append(json.loads(line))
    return rows


def _spans(row):
    sp = row.get("spans") or []
    out = []
    for s in sp:
        if isinstance(s, dict):
            a, b = s.get("start"), s.get("end")
        elif isinstance(s, (list, tuple)) and len(s) >= 2:
            a, b = s[0], s[1]
        else:
            a = b = None
        out.append((a, b))
    return out


def _bucket_of(row, bucket_key):
    if bucket_key:
        return row.get(bucket_key)
    return row.get("bucket") or row.get("training_use") or "(none)"


def audit(rows, bucket_key=None, text_key="answer", min_ratio=0.5):
    per = collections.defaultdict(lambda: {"n": 0, "bearing": 0, "spans": 0,
                                            "coord_bad": 0, "checked": 0})
    for r in rows:
        b = _bucket_of(r, bucket_key)
        d = per[b]
        d["n"] += 1
        spans = _spans(r)
        if spans:
            d["bearing"] += 1
            d["spans"] += len(spans)
        text = r.get(text_key) if text_key else None
        for a, bb in spans:
            if a is None or bb is None or not (isinstance(a, int) or isinstance(a, float)) \
               or not (isinstance(bb, int) or isinstance(bb, float)) or a < 0 or bb <= a:
                d["coord_bad"] += 1
            elif isinstance(text, str) and text:
                d["checked"] += 1
                if bb > len(text):
                    d["coord_bad"] += 1
    out = {}
    total_n = total_bearing = 0
    diluted = []
    for b, d in sorted(per.items()):
        ratio = d["bearing"] / float(d["n"]) if d["n"] else 0.0
        mean_spans = (d["spans"] / float(d["bearing"])) if d["bearing"] else 0.0
        rec = {"n": d["n"], "span_bearing": d["bearing"],
               "span_bearing_ratio": round(ratio, 4),
               "total_spans": d["spans"], "mean_spans_per_bearing": round(mean_spans, 2),
               "coord_bad": d["coord_bad"], "bounds_checked": d["checked"],
               "diluted": bool(ratio < min_ratio)}
        out[b] = rec
        total_n += d["n"]; total_bearing += d["bearing"]
        if rec["diluted"]:
            diluted.append(b)
    return {
        "n_rows": total_n, "span_bearing_rows": total_bearing,
        "span_bearing_ratio": round(total_bearing / float(total_n), 4) if total_n else 0.0,
        "min_ratio": min_ratio, "diluted_buckets": diluted,
        "buckets": out,
        "note": "span-bearing ratio < min_ratio => diluted bucket (empty-label rows teach all-zero); train only on span-bearing rows / buckets",
    }


def main(argv=None):
    ap = argparse.ArgumentParser(prog="span_pool_audit", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--in", required=True, dest="inp")
    ap.add_argument("--bucket-key", default=None)
    ap.add_argument("--text-key", default="answer")
    ap.add_argument("--min-ratio", type=float, default=0.5)
    ap.add_argument("--out", default=None)
    a = ap.parse_args(argv)
    rep = audit(_load(a.inp), a.bucket_key, a.text_key, a.min_ratio)
    text = json.dumps(rep, ensure_ascii=False, indent=2)
    if a.out:
        open(a.out, "w", encoding="utf-8", newline="\n").write(text + "\n")
    print(text)
    return 1 if rep["diluted_buckets"] else 0


if __name__ == "__main__":
    sys.exit(main())
