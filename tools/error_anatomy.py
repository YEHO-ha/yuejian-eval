"""error_anatomy: when a class is misread, is the fix a threshold or the model?

A decision tool born from a real V9 finding (L50): g25s4500 never misses `insufficient` (recall 1.00) but
precisions it at .865, and 148/800 gold-`supports` rows are called `insufficient` with a *median* margin of
.632 over the runner-up. That is not a close call - re-tuning a threshold, a prior or a temperature only
moves rows that sit near the boundary, so it cannot fix those errors. Two very different repair budgets:

  close calls      p(gold) is within `--close-margin` of the runner-up -> a threshold / prior / temperature
                   change has somewhere to bite. Measure the headroom, then try calibration first.
  confident errors p(gold) is far from the runner-up -> the representation is wrong on these rows. Calibration
                   cannot reach them; they need training signal (data or loss).

So: for every gold class, report the confusion, the share of errors that are close calls, and a per-class
verdict. Optionally join samples (claim/evidence text) to report one cheap covariate per class - length and
claim-evidence character-n-gram Jaccard - because "errors are short and lexically disjoint" is itself a
mechanism hint (lexical shortcut vs genuine reasoning), and it is measurable without a GPU.

Usage:
  python tools/error_anatomy.py --probs preds.jsonl
  python tools/error_anatomy.py --probs preds.jsonl --samples dev2.jsonl --out anatomy.json
  python tools/error_anatomy.py --probs preds.jsonl --fail-on-confident-share 50   # exit 1 if >50% of errors are confident

Exit codes: 0 ok, 1 the requested gate fired, 2 unusable input.
"""
import argparse
import json
import statistics
import sys

LABELS = ("supports", "refutes", "insufficient")


def load(path):
    rows = []
    with open(path, encoding="utf-8-sig") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def pred_of(row):
    order, probs = row.get("order"), row.get("probs")
    if not order or not probs or len(order) != len(probs):
        return None
    return order[max(range(len(probs)), key=lambda i: probs[i])]


def margin_of(row):
    """p(best) - p(runner-up) over the full distribution; 0.0 when fewer than two classes."""
    probs = sorted(row.get("probs") or [], reverse=True)
    if len(probs) < 2:
        return 0.0
    return float(probs[0] - probs[1])


def _norm(s):
    return "".join(ch for ch in (s or "") if not ch.isspace())


def _grams(s, n=2):
    s = _norm(s)
    return {s[i:i + n] for i in range(len(s) - n + 1)}


def _jaccard(a, b):
    A, B = _grams(a), _grams(b)
    if not A or not B:
        return 0.0
    return len(A & B) / float(len(A | B))


def _sample_features(sample):
    """claim/evidence from either the evalgen schema or the tool's samples schema."""
    claim = sample.get("question") or sample.get("claim") or ""
    ev = sample.get("evidence")
    if isinstance(ev, list):
        if ev and isinstance(ev[0], dict):
            text = " ".join(x.get("text") or "" for x in ev)
        else:
            text = " ".join(str(x) for x in ev)
    else:
        text = str(ev or "")
    return {"claim_len": len(_norm(claim)), "ev_len": len(_norm(text)), "overlap": round(_jaccard(claim, text), 4)}


def anatomy(rows, samples=None, close_margin=0.10):
    scored = [r for r in rows if pred_of(r) is not None]
    skipped = len(rows) - len(scored)
    by_id = {}
    if samples:
        for s in samples:
            if s.get("id") is not None:
                by_id[s["id"]] = s
    report = {"n": len(scored), "skipped_no_probs": skipped, "close_margin": close_margin,
              "classes": {}, "confusion": {}}
    for gold in LABELS:
        sub = [r for r in scored if r.get("gold") == gold]
        entry = {"n": len(sub)}
        if not sub:
            entry.update({"errors": 0, "accuracy": None, "verdict": "no_rows"})
            report["classes"][gold] = entry
            continue
        errors = [r for r in sub if pred_of(r) != gold]
        called = {}
        for r in errors:
            called[pred_of(r)] = called.get(pred_of(r), 0) + 1
        entry["errors"] = len(errors)
        entry["accuracy"] = round(1.0 - len(errors) / float(len(sub)), 4)
        entry["called_as"] = called
        if errors:
            margins = [margin_of(r) for r in errors]
            close = sum(1 for m in margins if m < close_margin)
            entry["close_calls"] = close
            entry["close_share"] = round(close / float(len(errors)), 4)
            entry["margin_median"] = round(statistics.median(margins), 4)
            entry["verdict"] = "threshold_may_help" if entry["close_share"] > 0.5 else "representation"
        else:
            entry["close_calls"] = 0
            entry["close_share"] = 0.0
            entry["margin_median"] = None
            entry["verdict"] = "no_errors"
        # covariates, only if a matching sample exists
        feats = [_sample_features(by_id[r["id"]]) for r in sub if r.get("id") in by_id]
        if feats:
            ok = [_sample_features(by_id[r["id"]]) for r in sub if pred_of(r) == gold and r.get("id") in by_id]
            bad = [_sample_features(by_id[r["id"]]) for r in errors if r.get("id") in by_id]
            def mean(seq, key):
                return round(statistics.mean([x[key] for x in seq]), 4) if seq else None
            entry["features"] = {"correct": {k: mean(ok, k) for k in ("claim_len", "ev_len", "overlap")},
                                 "errors": {k: mean(bad, k) for k in ("claim_len", "ev_len", "overlap")}}
        report["classes"][gold] = entry
    for gold in LABELS:
        for got in LABELS:
            k = "%s->%s" % (gold, got)
            v = sum(1 for r in scored if r.get("gold") == gold and pred_of(r) == got)
            if v:
                report["confusion"][k] = v
    confident = sum(v["errors"] - v["close_calls"] for v in report["classes"].values() if v.get("errors"))
    total_err = sum(v["errors"] for v in report["classes"].values() if v.get("errors"))
    report["errors_total"] = total_err
    report["confident_errors"] = confident
    report["confident_share"] = round(confident / float(total_err), 4) if total_err else None
    report["verdict"] = ("no_errors" if not total_err else
                         ("representation" if report["confident_share"] > 0.5 else "threshold_may_help"))
    return report


def main(argv=None):
    ap = argparse.ArgumentParser(description="Is a class error fixable by a threshold, or does it need the model?")
    ap.add_argument("--probs", required=True, help="jsonl with id/gold/order/probs")
    ap.add_argument("--samples", help="optional jsonl with id + claim/question + evidence for covariates")
    ap.add_argument("--close-margin", type=float, default=0.10,
                    help="errors with p(best)-p(runner-up) below this count as close calls (default 0.10)")
    ap.add_argument("--fail-on-confident-share", type=float, default=None,
                    help="exit 1 when the share of confident errors (percent, 0-100) exceeds this")
    ap.add_argument("--out", help="write the full JSON report here")
    args = ap.parse_args(argv)
    try:
        rows = load(args.probs)
    except OSError as exc:
        print("ERROR: cannot read --probs: %s" % exc, file=sys.stderr)
        return 2
    if not rows:
        print("ERROR: --probs is empty", file=sys.stderr)
        return 2
    samples = None
    if args.samples:
        try:
            samples = load(args.samples)
        except OSError as exc:
            print("ERROR: cannot read --samples: %s" % exc, file=sys.stderr)
            return 2
    rep = anatomy(rows, samples, close_margin=args.close_margin)
    if not rep["n"]:
        print("ERROR: no rows carried order+probs", file=sys.stderr)
        return 2
    print("rows=%d skipped_no_probs=%d total_errors=%d confident=%d (%.1f%%)"
          % (rep["n"], rep["skipped_no_probs"], rep["errors_total"], rep["confident_errors"],
             100.0 * (rep["confident_share"] or 0)))
    for gold, v in rep["classes"].items():
        if v.get("accuracy") is None:
            print("  %-13s n=%-4d (no rows)" % (gold, v["n"]))
            continue
        line = ("  %-13s n=%-4d acc=%.4f err=%-4d close=%-4d (%.0f%%) margin_med=%s verdict=%s"
                % (gold, v["n"], v["accuracy"], v["errors"], v["close_calls"], 100.0 * v["close_share"],
                   "-" if v["margin_median"] is None else "%.3f" % v["margin_median"], v["verdict"]))
        print(line)
        if "features" in v:
            print("      ev_len correct=%s errors=%s | overlap correct=%s errors=%s"
                  % (v["features"]["correct"]["ev_len"], v["features"]["errors"]["ev_len"],
                     v["features"]["correct"]["overlap"], v["features"]["errors"]["overlap"]))
    print("VERDICT: %s" % rep["verdict"])
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            json.dump(rep, fh, ensure_ascii=False, indent=2)
        print("wrote %s" % args.out)
    if args.fail_on_confident_share is not None and rep["confident_share"] is not None:
        if 100.0 * rep["confident_share"] > args.fail_on_confident_share:
            print("GATE FIRED: confident error share %.1f%% > %.1f%% (a threshold will not fix this)"
                  % (100.0 * rep["confident_share"], args.fail_on_confident_share), file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
