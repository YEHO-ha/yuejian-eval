"""Grade task-stress items by difficulty signals we can measure without gold, then check the grade is honest.

Two jobs:

  grade     - score each item on observable difficulty (evidence length, sentence count, claim length, low
              claim/evidence overlap, a number in the claim that the evidence does not contain) and cut the
              set into tiers. If predictions are supplied it reports accuracy per tier - so "hard" is either
              demonstrated by a lower accuracy or the grading is wrong and you should not trust it.
  suspects  - list rows whose signals contradict their label (e.g. gold=supports but the claim shares no
              content trigram with the evidence). This is label-noise triage for the audit queue, not a verdict.

No gold is needed to grade; gold is only used by `suspects` and by the accuracy readout.

Usage:
  python tools/difficulty.py grade examples/stress_tasks/task_pairs_600.jsonl \\
      --probs examples/stress_tasks/probs600.jsonl --tiers 3
  python tools/difficulty.py suspects examples/stress_tasks/task_pairs_600.jsonl --out suspects.jsonl
"""
import argparse
import json

LABELS = ("supports", "refutes", "insufficient")


def _load(path):
    with open(path, encoding="utf-8-sig") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def _evtext(row):
    ev = row.get("evidence")
    if isinstance(ev, list):
        return "\n".join(e.get("text", "") if isinstance(e, dict) else str(e) for e in ev)
    return ev or ""


def _grams(s, n=3):
    s = "".join(ch for ch in s if not ch.isspace())
    return {s[i:i + n] for i in range(max(0, len(s) - n + 1))}


def _numbers(s):
    out, cur = set(), ""
    for ch in s:
        if ch.isdigit():
            cur += ch
        elif cur:
            out.add(cur)
            cur = ""
    if cur:
        out.add(cur)
    return out


def signals(row):
    """Observable difficulty signals. Higher `score` parts mean harder."""
    ev = _evtext(row)
    claim = row.get("claim") or ""
    nsent = row.get("n_sentences")
    if nsent is None:
        nsent = max(1, len([s for s in ev.replace("。", ".").replace("！", ".").split(".") if s.strip()]))
    ce = _grams(claim)
    ee = _grams(ev)
    overlap = len(ce & ee) / len(ce) if ce else 0.0
    ev_nums, cl_nums = _numbers(ev), _numbers(claim)
    missing_nums = sorted(cl_nums - ev_nums)
    return {"n_sentences": int(nsent), "evidence_chars": len(ev), "claim_chars": len(claim),
            "overlap": round(overlap, 4), "claim_numbers": sorted(cl_nums),
            "numbers_missing_from_evidence": missing_nums, "shape": row.get("shape")}


def _score(sig):
    """Composite: long evidence, many sentences, low overlap, missing numbers all push difficulty up."""
    s = 0.0
    s += min(sig["n_sentences"], 16) / 16.0                 # 0..1  length pressure
    s += 0.5 * min(sig["evidence_chars"], 600) / 600.0      # 0..0.5
    s += 1.0 if sig["numbers_missing_from_evidence"] else 0.0   # numeric mismatch risk
    s -= 1.0 * sig["overlap"]                               # high overlap = easier
    return round(s, 4)


def grade(rows, probs=None, tiers=3):
    pmap = {str(p["id"]): p for p in (probs or [])}
    enriched = []
    for r in rows:
        sig = signals(r)
        entry = {"id": r.get("id"), "shape": r.get("shape"), "gold": r.get("gold") or r.get("expected"),
                 "score": _score(sig), **sig}
        p = pmap.get(str(r.get("id")))
        if p and p.get("probs"):
            order = p.get("order") or list(LABELS)
            top = max(range(len(p["probs"])), key=lambda i: p["probs"][i])
            entry["pred"] = order[top]
            entry["conf"] = round(p["probs"][top], 4)
            entry["margin"] = round(p["probs"][top] - sorted(p["probs"], reverse=True)[1], 4)
        enriched.append(entry)
    enriched.sort(key=lambda e: e["score"])
    n = len(enriched)
    per = max(1, n // tiers)
    names = ["easy", "mid", "hard"] if tiers == 3 else ["t%d" % (i + 1) for i in range(tiers)]
    if tiers > 3:
        names = ["t%d" % (i + 1) for i in range(tiers)]
    buckets = []
    for i in range(tiers):
        lo = i * per
        hi = n if i == tiers - 1 else (i + 1) * per
        chunk = enriched[lo:hi]
        b = {"tier": names[i], "n": len(chunk),
             "score_range": [chunk[0]["score"], chunk[-1]["score"]] if chunk else None,
             "mean_n_sentences": round(sum(c["n_sentences"] for c in chunk) / len(chunk), 2) if chunk else None,
             "mean_overlap": round(sum(c["overlap"] for c in chunk) / len(chunk), 4) if chunk else None,
             "share_missing_number": round(sum(1 for c in chunk if c["numbers_missing_from_evidence"]) / len(chunk), 4) if chunk else None,
             "shapes": {s: sum(1 for c in chunk if c["shape"] == s) for s in {c["shape"] for c in chunk}} if chunk else {}}
        with_pred = [c for c in chunk if "pred" in c]
        if with_pred:
            b["accuracy"] = round(sum(1 for c in with_pred if c["pred"] == c["gold"]) / len(with_pred), 4)
            b["mean_conf"] = round(sum(c["conf"] for c in with_pred) / len(with_pred), 4)
        buckets.append(b)
    out = {"n": n, "tiers": buckets}
    if all("accuracy" in b for b in buckets):
        accs = [b["accuracy"] for b in buckets]
        mono = all(accs[i] >= accs[i + 1] for i in range(len(accs) - 1))
        out["monotone_decline"] = mono
        out["spread_pp"] = round((accs[0] - accs[-1]) * 100, 2)
        out["verdict"] = ("grading is supported: accuracy declines from easy to hard"
                          if mono and out["spread_pp"] > 0 else
                          "grading NOT supported by accuracy: do not use these tiers as a difficulty claim")
    return out


def suspects(rows, min_overlap=0.15):
    """Rows whose signals contradict the label: candidate label noise, for human triage."""
    hits = []
    for r in rows:
        sig = signals(r)
        gold = r.get("gold") or r.get("expected")
        reasons = []
        if gold in ("supports", "refutes") and sig["overlap"] < min_overlap and not sig["numbers_missing_from_evidence"]:
            reasons.append("label=%s but claim shares almost no content with evidence (overlap %.3f)" % (gold, sig["overlap"]))
        if gold == "insufficient" and sig["overlap"] >= 0.9 and sig["n_sentences"] == 1:
            reasons.append("label=insufficient but the single evidence sentence is nearly identical to the claim")
        if gold in ("supports", "refutes") and sig["numbers_missing_from_evidence"] and gold == "supports":
            reasons.append("label=supports but claim numbers %s are absent from the evidence"
                           % ",".join(sig["numbers_missing_from_evidence"]))
        if reasons:
            hits.append({"id": r.get("id"), "shape": r.get("shape"), "gold": gold,
                         "overlap": sig["overlap"], "reasons": reasons})
    return hits


def screen(rows, probs, split_field="source", split=None):
    """Which single signal actually orders accuracy? Splits each signal at its median and reports the gap.

    Why: a composite score can cancel real signal out (here length and lexical overlap point opposite ways).
    Screening each signal on its own - and on a fit split, then re-checking on a held-out split - is the only
    honest way to say "this signal predicts difficulty".
    """
    pmap = {str(p["id"]): p for p in (probs or [])}
    data = []
    for r in rows:
        if split and split not in str(r.get("source") or r.get("split") or ""):
            continue
        p = pmap.get(str(r.get("id")))
        if not p or not p.get("probs"):
            continue
        order = p.get("order") or list(LABELS)
        top = max(range(len(p["probs"])), key=lambda i: p["probs"][i])
        gold = r.get("gold") or r.get("expected")
        if gold not in LABELS:
            continue
        sig = signals(r)
        data.append({"correct": 1 if order[top] == gold else 0, **sig})
    if not data:
        return {"n": 0, "note": "no rows with both predictions and gold"}

    def _median(vals):
        vals = sorted(vals)
        m = len(vals) // 2
        return vals[m] if len(vals) % 2 else (vals[m - 1] + vals[m]) / 2

    out = {"n": len(data), "split": split or "all", "signals": {}}
    for name in ("n_sentences", "evidence_chars", "claim_chars", "overlap"):
        cut = _median([d[name] for d in data])
        lo = [d for d in data if d[name] <= cut]
        hi = [d for d in data if d[name] > cut]
        if not lo or not hi:
            continue
        a_lo = sum(d["correct"] for d in lo) / len(lo)
        a_hi = sum(d["correct"] for d in hi) / len(hi)
        out["signals"][name] = {"cut": cut, "n_low": len(lo), "n_high": len(hi),
                                "acc_low": round(a_lo, 4), "acc_high": round(a_hi, 4),
                                "delta_pp": round((a_lo - a_hi) * 100, 2)}
    has_num = [d for d in data if d["numbers_missing_from_evidence"]]
    no_num = [d for d in data if not d["numbers_missing_from_evidence"]]
    if has_num and no_num:
        out["signals"]["numbers_missing"] = {
            "n_present": len(has_num), "n_absent": len(no_num),
            "acc_present": round(sum(d["correct"] for d in has_num) / len(has_num), 4),
            "acc_absent": round(sum(d["correct"] for d in no_num) / len(no_num), 4),
            "delta_pp": round((sum(d["correct"] for d in no_num) / len(no_num)
                               - sum(d["correct"] for d in has_num) / len(has_num)) * 100, 2)}
    # rank signals by |delta| so the note states the strongest one first
    ranked = sorted(out["signals"].items(), key=lambda kv: -abs(kv[1]["delta_pp"]))
    out["ranked"] = [{"signal": k, "delta_pp": v["delta_pp"]} for k, v in ranked]
    out["baseline_accuracy"] = round(sum(d["correct"] for d in data) / len(data), 4)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="Difficulty grading and label-noise triage for stress sets.")
    ap.add_argument("cmd", choices=["grade", "suspects", "screen"])
    ap.add_argument("pairs")
    ap.add_argument("--probs", default=None)
    ap.add_argument("--tiers", type=int, default=3)
    ap.add_argument("--out", default=None)
    ap.add_argument("--split", default=None, help="fit on this split, e.g. dev (source field)")
    ns = ap.parse_args(argv)
    rows = _load(ns.pairs)
    if ns.cmd == "grade":
        probs = _load(ns.probs) if ns.probs else None
        print(json.dumps(grade(rows, probs, ns.tiers), ensure_ascii=False, indent=2))
        return 0
    if ns.cmd == "screen":
        if not ns.probs:
            ap.error("screen needs --probs")
        print(json.dumps(screen(rows, _load(ns.probs), split=ns.split), ensure_ascii=False, indent=2))
        return 0
    hits = suspects(rows)
    if ns.out:
        with open(ns.out, "w", encoding="utf-8") as fh:
            for h in hits:
                fh.write(json.dumps(h, ensure_ascii=False) + "\n")
    print(json.dumps({"n": len(rows), "suspects": len(hits), "out": ns.out,
                      "top": hits[:10]}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
