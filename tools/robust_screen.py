"""Relation robustness screening for CONSTRUCTED (non-gold) candidate sets.

Pure stdlib (no torch). Two subcommands:

  construct  --sentences sents.jsonl --out cands.jsonl [--assume insufficient]
             [--min-len 12] [--max-len 140]
      Build "same-page different-sentence" candidates from a natural-sentence pool.
      For each multi-sentence page, each sentence becomes a claim and its evidence is the
      OTHER sentence in the same page with the *least* char overlap (a strong
      "not entailed -> insufficient" assumption). Adds `char_jaccard`.
      Every record carries `_NOT_gold=true` and `construction` -- labels are ASSUMED, not human gold.

  screen     --cands cands.jsonl --probs probs.jsonl [--label-key assumed_relation]
             [--noise-key char_jaccard] [--thresholds 0.10,0.20] [--out report.json]
      probs rows: {"id","order":[...labels],"probs":[...]}. pred = argmax probs.
      False positive = pred != assumed label. Reports overall FP, prediction distribution,
      and FP stratified by the noise proxy thresholds (helps separate model error from
      candidate-label noise). Output carries `_NOT_gold=true`.

A constructed candidate set is a ROBUSTNESS SCREEN, not a gold evaluation set.
"""
import argparse
import json
import sys

DEFAULT_ORDER = ["supports", "refutes", "insufficient"]


def _load(path):
    rows = []
    with open(path, encoding="utf-8-sig") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def char_jaccard(a, b):
    A, B = set(str(a)), set(str(b))
    if not A or not B:
        return 1.0
    return len(A & B) / len(A | B)


def construct_candidates(sentences, assume="insufficient", min_len=12, max_len=140):
    """sentences: [{pageid,sentence,(revid,title,license,url...)}] -> candidate list."""
    pages = {}
    for r in sentences:
        s = str(r.get("sentence") or "").strip()
        if not (min_len <= len(s) <= max_len):
            continue
        pages.setdefault(r.get("pageid"), []).append(r)
    cands = []
    seen = set()
    for pid, items in pages.items():
        if len(items) < 2:
            continue
        for i, ci in enumerate(items):
            others = [x for j, x in enumerate(items) if j != i]
            ev = min(others, key=lambda x: char_jaccard(ci["sentence"], x["sentence"]))
            k = (ci["sentence"], ev["sentence"])
            if k in seen:
                continue
            seen.add(k)
            cands.append({
                "id": "RS::%s::%s" % (pid, ci.get("revid", i)),
                "claim": ci["sentence"],
                "evidence": ev["sentence"],
                "assumed_relation": assume,
                "_NOT_gold": True,
                "construction": "same_page_different_sentence_least_overlap",
                "char_jaccard": round(char_jaccard(ci["sentence"], ev["sentence"]), 4),
                "claim_pageid": pid, "claim_revid": ci.get("revid"),
                "evidence_revid": ev.get("revid"), "title": ci.get("title"),
                "license": ci.get("license"), "url": ci.get("url"),
            })
    return cands


def argmax_label(probs, order):
    if not probs:
        return None
    k = max(range(len(probs)), key=lambda i: probs[i])
    return order[k] if k < len(order) else str(k)


def screen(cands, probs, label_key="assumed_relation", noise_key="char_jaccard", thresholds=(0.10,)):
    cmap = {}
    for c in cands:
        cmap[str(c.get("id"))] = c
    dist = {}
    n = 0
    fp = 0
    buckets = {}
    for t in thresholds:
        buckets["le_%.2f" % t] = {"n": 0, "fp": 0}
        buckets["gt_%.2f" % t] = {"n": 0, "fp": 0}
    for r in probs:
        c = cmap.get(str(r.get("id")))
        if c is None:
            continue
        label = c.get(label_key, c.get("gold"))
        if label is None:
            continue
        order = r.get("order") or DEFAULT_ORDER
        pred = argmax_label(r.get("probs") or [], order)
        is_fp = (pred != label)
        n += 1
        fp += 1 if is_fp else 0
        dist[pred] = dist.get(pred, 0) + 1
        if noise_key and noise_key in c:
            v = c.get(noise_key)
            for t in thresholds:
                bn = ("le_%.2f" % t) if v <= t else ("gt_%.2f" % t)
                buckets[bn]["n"] += 1
                buckets[bn]["fp"] += 1 if is_fp else 0
    rep = {
        "n": n,
        "pred_dist": dist,
        "false_positive_rate": round(fp / n, 4) if n else None,
        "false_positives": fp,
        "by_noise": {k: {"n": v["n"], "fp_rate": round(v["fp"] / v["n"], 4) if v["n"] else None,
                         "fp": v["fp"]} for k, v in buckets.items()} if noise_key else {},
        "_NOT_gold": True,
        "note": "constructed candidates, ASSUMED labels -> robustness screen only, not a gold eval",
    }
    return rep


def main(argv=None):
    ap = argparse.ArgumentParser(prog="robust_screen", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    c = sub.add_parser("construct", help="build same-page different-sentence candidates")
    c.add_argument("--sentences", required=True)
    c.add_argument("--out", required=True)
    c.add_argument("--assume", default="insufficient")
    c.add_argument("--min-len", type=int, default=12)
    c.add_argument("--max-len", type=int, default=140)

    s = sub.add_parser("screen", help="false-positive screen + noise stratification")
    s.add_argument("--cands", required=True)
    s.add_argument("--probs", required=True)
    s.add_argument("--label-key", default="assumed_relation")
    s.add_argument("--noise-key", default="char_jaccard")
    s.add_argument("--thresholds", default="0.10")
    s.add_argument("--out", default=None)

    a = ap.parse_args(argv)
    if a.cmd == "construct":
        sents = _load(a.sentences)
        cands = construct_candidates(sents, assume=a.assume, min_len=a.min_len, max_len=a.max_len)
        with open(a.out, "w", encoding="utf-8") as fh:
            for x in cands:
                fh.write(json.dumps(x, ensure_ascii=False) + "\n")
        print(json.dumps({"n_candidates": len(cands), "out": a.out, "_NOT_gold": True}, ensure_ascii=False))
        return 0
    if a.cmd == "screen":
        th = tuple(float(x) for x in str(a.thresholds).split(",") if x.strip())
        rep = screen(_load(a.cands), _load(a.probs), label_key=a.label_key,
                     noise_key=a.noise_key or None, thresholds=th)
        if a.out:
            json.dump(rep, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        print(json.dumps(rep, ensure_ascii=False))
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
