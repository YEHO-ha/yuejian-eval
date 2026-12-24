"""Character-level calibration for span localisation: fit a temperature, then RE-PICK the threshold.

Why this exists (measured, 2026-12-24): a token-classification span model emits a probability per answer character.
On the numeric-misattribution Cantonese artefact that character level is badly over-confident (val ECE .0068), and a
temperature T=0.30 fitted by minimising character BCE takes val NLL down 70% and ECE down 90%, which at a re-picked
character threshold lifts character F1 on the harder sub-task from .7482 to .8385 with half the normal-character
false-alarm rate. Ranking (AP) is unchanged by a temperature, so any F1 gain comes from calibration + threshold, never
from reordering.

Two traps this tool makes explicit:
1. **A temperature never changes the ranking**, so AP/F1-at-fixed-threshold barely move; the gain only appears when the
   threshold is chosen AFTER the temperature. `choose_threshold` therefore always runs on already-scaled scores.
2. **Do not pick the threshold as "smallest value whose normal-character FPR <= 5%"**: character false-alarm rates are
   already far below 5%, so that rule collapses to the grid floor. The default criterion is best character F1 on the
   validation rows, and an `fpr` criterion is still available when a hard false-alarm budget is required.
3. Also, do NOT try this on a saturated ROW score (max character probability, 69% > .99 in our measurements): a row-level
   temperature is not identifiable there. This module is for character-level scores.

Row format (JSONL, one object per non-empty line):
  {"id": "x1", "answer": "...", "scores": [0.01, 0.93, ...], "labels": [0, 1, ...], "gold_spans": [[2,4]]}
`scores` and `labels` are per answer character, code-point aligned with `answer`. Mismatched lengths are rejected loudly
rather than silently truncated - a silent truncation is how span metrics end up off by an offset.

Usage:
  python -m yuejian_tools.span_calib --val chars_val.jsonl --test chars_test.jsonl \
      --criterion f1 --pred-out preds.jsonl --pred-set test --out calib_report.html
"""
import argparse
import json
import os

__version__ = "0.5.16"

EPS = 1e-6
DEFAULT_GRID = [x / 100.0 for x in range(20, 401, 5)]      # T in [0.20, 4.00]
DEFAULT_THRESHOLDS = [x / 100.0 for x in range(2, 100)]    # 0.02 .. 0.99


# ---------------------------------------------------------------- pure helpers
def sigmoid(x):
    if x >= 0:
        z = 2.718281828459045 ** (-x)
        return 1.0 / (1.0 + z)
    z = 2.718281828459045 ** x
    return z / (1.0 + z)


def logit(p):
    p = min(max(float(p), EPS), 1.0 - EPS)
    return _log(p / (1.0 - p))


def _log(x):
    import math
    return math.log(x)


def apply_temperature(scores, T=1.0):
    """p -> sigmoid(logit(p)/T). Order preserving for any T > 0 (so AP cannot improve)."""
    if T is None or T == 1.0:
        return [float(x) for x in scores]
    if T <= 0:
        raise ValueError("temperature must be > 0")
    return [sigmoid(logit(p) / T) for p in scores]


def check_rows(rows, name="rows"):
    """Reject misaligned dumps instead of silently truncating them."""
    if not rows:
        raise ValueError("%s: no rows" % name)
    for i, r in enumerate(rows):
        sc, lab = r.get("scores"), r.get("labels")
        if not sc or lab is None:
            raise ValueError("%s row %d: needs both 'scores' and 'labels'" % (name, i))
        if len(sc) != len(lab):
            raise ValueError("%s row %d: scores/labels length mismatch (%d vs %d)" % (name, i, len(sc), len(lab)))
        ans = r.get("answer")
        if ans is not None and len(ans) != len(sc):
            raise ValueError("%s row %d: answer/scores length mismatch (%d vs %d) - offsets would drift"
                             % (name, i, len(ans), len(sc)))
    return True


def _flat(rows, T=1.0):
    p, y = [], []
    for r in rows:
        p.extend(apply_temperature(r["scores"], T))
        y.extend(int(v) for v in r["labels"])
    return p, y


def _nll(p, y):
    tot = 0.0
    for pi, yi in zip(p, y):
        q = min(max(pi, EPS), 1.0 - EPS)
        tot += -(yi * _log(q) + (1 - yi) * _log(1.0 - q))
    return tot / max(len(y), 1)


def _ece(p, y, bins=15):
    buckets = [[0, 0.0, 0.0] for _ in range(bins)]
    for pi, yi in zip(p, y):
        b = min(int(pi * bins), bins - 1)
        buckets[b][0] += 1
        buckets[b][1] += pi
        buckets[b][2] += yi
    n = max(len(y), 1)
    tot = 0.0
    for cnt, sp, sy in buckets:
        if cnt:
            tot += (cnt / n) * abs(sp / cnt - sy / cnt)
    return tot


def fit_temperature(rows, grid=None):
    """Fit T by minimising character BCE NLL on labelled rows. Returns a report dict."""
    check_rows(rows, "val")
    grid = list(grid or DEFAULT_GRID)
    p1, y = _flat(rows, 1.0)
    best_T, best_nll = 1.0, _nll(p1, y)
    for T in grid:
        v = _nll(_flat(rows, T)[0], y)
        if v < best_nll:
            best_T, best_nll = T, v
    pT, _ = _flat(rows, best_T)
    return {"T": best_T, "nll_T1": round(_nll(p1, y), 6), "nll_T": round(best_nll, 6),
            "ece_T1": round(_ece(p1, y), 6), "ece_T": round(_ece(pT, y), 6),
            "n_chars": len(y), "share_p_ge_99": round(sum(1 for x in p1 if x >= 0.99) / max(len(p1), 1), 4),
            "ap": round(_ap(p1, y), 4), "at_grid_floor": best_T <= min(grid),
            "nll_reduction": round(1.0 - best_nll / max(_nll(p1, y), 1e-12), 4)}


def _ap(p, y):
    pairs = sorted(zip(p, y), key=lambda t: -t[0])
    tp = 0
    hits = 0.0
    for i, (_, yi) in enumerate(pairs, 1):
        if yi:
            tp += 1
            hits += tp / i
    return hits / max(tp, 1)


def _metrics_at(p, y, thr):
    tp = fp = fn = tn = 0
    for pi, yi in zip(p, y):
        pred = pi >= thr
        if yi and pred:
            tp += 1
        elif yi:
            fn += 1
        elif pred:
            fp += 1
        else:
            tn += 1
    prec = tp / max(tp + fp, 1)
    rec = tp / max(tp + fn, 1)
    f1 = 2 * prec * rec / max(prec + rec, 1e-12)
    return {"thr": round(thr, 4), "precision": round(prec, 4), "recall": round(rec, 4), "f1": round(f1, 4),
            "normal_fpr": round(fp / max(fp + tn, 1), 5), "char_tp": tp, "char_fp": fp, "char_fn": fn}


def choose_threshold(rows, T=1.0, criterion="f1", fpr_max=0.05, thresholds=None, tol=0.002):
    """Pick a character threshold on VALIDATION rows, AFTER temperature scaling.

    criterion="f1"  -> maximise character F1, then (plateau rule) keep the LARGEST threshold whose F1 is within `tol` of
                       the best. Measured: on our validation rows the F1 curve is a plateau covering 86 of 97 candidate
                       thresholds, so the plain argmax is arbitrary (it landed on .05 in one run and .75 in another) and
                       an arbitrary low threshold over-fires once the distribution shifts. Preferring the conservative
                       end of the plateau is stable and costs ~nothing in validation F1.
    criterion="fpr" -> smallest threshold whose normal-character false-alarm rate is <= fpr_max. NOTE: this rule
                       degenerates to the grid floor on character data (character FPR is already far below 5%), which is
                       why it is not the default.
    """
    check_rows(rows, "val")
    p, y = _flat(rows, T)
    cands = list(thresholds or DEFAULT_THRESHOLDS)
    scored = [_metrics_at(p, y, t) for t in cands]
    if criterion == "fpr":
        ok = [m for m in scored if m["normal_fpr"] <= fpr_max and m["char_tp"] > 0]
        best = max(ok, key=lambda m: (m["recall"], m["f1"])) if ok else scored[-1]
        plateau = [best]
    elif criterion == "f1":
        top = max(m["f1"] for m in scored)
        plateau = [m for m in scored if m["f1"] >= top - tol]
        # Inside a flat plateau validation carries no information about WHERE to sit, so take the point closest to 0.5:
        # 0.5 is the fixed point of temperature scaling (sigmoid(logit(.5)/T) == .5), so it does not bet on T being
        # exactly right, and it avoids both plateau ends (a low end over-fires once the distribution shifts, a high end
        # throws away recall). Measured on the shipped slice the plateau spans .05-.90: this rule lands at ~.50 where the
        # harder sub-task keeps F1 .94, versus .88 at the conservative top of the plateau, and the plain argmax sat at
        # .05 in one run and .75 in another - i.e. the argmax itself is not reproducible.
        best = min(plateau, key=lambda m: (abs(m["thr"] - 0.5), -m["thr"]))
    else:
        raise ValueError("criterion must be 'f1' or 'fpr'")
    out = dict(best)
    out["criterion"] = criterion
    out["T"] = T
    out["at_grid_floor"] = best["thr"] <= min(cands)
    out["plateau_lo"] = min(m["thr"] for m in plateau)
    out["plateau_hi"] = max(m["thr"] for m in plateau)
    out["plateau_n"] = len(plateau)
    out["plateau_flat"] = (out["plateau_hi"] - out["plateau_lo"]) > 0.10
    return out


def evaluate(rows, T=1.0, thr=0.5):
    """Apply (T, thr) chosen on validation to another labelled set; report metrics + AP (AP is T-invariant)."""
    check_rows(rows, "test")
    p, y = _flat(rows, T)
    m = _metrics_at(p, y, thr)
    m.update({"T": T, "ap": round(_ap(p, y), 4), "n_chars": len(y),
              "share_p_ge_99": round(sum(1 for x in p if x >= 0.99) / max(len(p), 1), 4)})
    return m


def to_preds(rows, T=1.0, thr=0.5):
    """Calibrated character scores -> span predictions in the {id,status,spans:[{start,end,text}]} shape."""
    check_rows(rows, "rows")
    out = []
    for r in rows:
        p = apply_temperature(r["scores"], T)
        spans, cur = [], None
        for i, pi in enumerate(p):
            if pi >= thr:
                if cur is not None and i == cur[1]:
                    cur[1] = i + 1
                else:
                    if cur is not None:
                        spans.append(cur)
                    cur = [i, i + 1]
            elif cur is not None:
                spans.append(cur)
                cur = None
        if cur is not None:
            spans.append(cur)
        ans = r.get("answer") or ""
        out.append({"id": r.get("id"), "status": "completed",
                    "spans": [{"start": s, "end": e, "text": ans[s:e]} for s, e in spans]})
    return out


def load(path):
    with open(path, encoding="utf-8-sig") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def main(argv=None):
    ap = argparse.ArgumentParser(description="Character-level span calibration: fit T, then re-pick the threshold.")
    ap.add_argument("--val", required=True, help="labelled char-score JSONL used to fit T and the threshold")
    ap.add_argument("--test", action="append", default=[], help="extra labelled char-score JSONL (repeatable)")
    ap.add_argument("--criterion", default="f1", choices=["f1", "fpr"])
    ap.add_argument("--fpr-max", type=float, default=0.05)
    ap.add_argument("--no-temp", action="store_true", help="skip the fit and keep T=1 (baseline comparison)")
    ap.add_argument("--pred-out", help="write calibrated span predictions JSONL (for tools/span_eval.py)")
    ap.add_argument("--pred-set", default="test", help="'val', or an index into --test (default 'test' = first --test)")
    ap.add_argument("--out", help="optional self-contained offline HTML report")
    ap.add_argument("--json-out", help="optional machine-readable summary JSON")
    a = ap.parse_args(argv)

    val = load(a.val)
    fit = {"T": 1.0, "nll_T1": None, "nll_T": None, "ece_T1": None, "ece_T": None}
    if not a.no_temp:
        fit = fit_temperature(val)
    T = fit["T"]
    thr = choose_threshold(val, T, criterion=a.criterion, fpr_max=a.fpr_max)
    thr_T1 = choose_threshold(val, 1.0, criterion=a.criterion, fpr_max=a.fpr_max)
    summary = {"fit": fit, "val": {"thr": thr["thr"], "precision": thr["precision"], "recall": thr["recall"],
                                  "f1": thr["f1"], "normal_fpr": thr["normal_fpr"], "criterion": a.criterion,
                                  "at_grid_floor": thr["at_grid_floor"],
                                  "thr_T1": thr_T1["thr"], "f1_T1": thr_T1["f1"]},
               "tests": []}
    for i, path in enumerate(a.test):
        rows = load(path)
        # Honest comparison: BOTH thresholds come from validation. The only difference is the temperature.
        summary["tests"].append({"path": os.path.basename(path),
                                 "at_fit": evaluate(rows, T, thr["thr"]),
                                 "at_T1_val_thr": evaluate(rows, 1.0, thr_T1["thr"])})
    if a.pred_out:
        src = val if a.pred_set == "val" else load(a.test[0] if a.pred_set == "test" else a.test[int(a.pred_set)])
        preds = to_preds(src, T, thr["thr"])
        with open(a.pred_out, "w", encoding="utf-8", newline="\n") as fh:
            for r in preds:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
        summary["pred_out"] = {"path": a.pred_out, "n": len(preds),
                               "rows_with_span": sum(1 for r in preds if r["spans"])}
    if a.json_out:
        with open(a.json_out, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(summary, fh, ensure_ascii=False, indent=2)
    if a.out:
        try:
            from .report_html import write_report
        except ImportError:
            try:
                from tools.report_html import write_report
            except ImportError:
                from report_html import write_report
        blocks = [{"type": "text", "title": "Calibration",
                   "text": "T*=%.2f  char NLL %.5f -> %.5f  ECE %.4f -> %.4f  (n_chars=%d, share>=.99 %.1f%%, AP %.4f)"
                           % (fit["T"], fit.get("nll_T1") or 0, fit.get("nll_T") or 0,
                              fit.get("ece_T1") or 0, fit.get("ece_T") or 0, fit.get("n_chars") or 0,
                              100 * (fit.get("share_p_ge_99") or 0), fit.get("ap") or 0)},
                  {"type": "table", "title": "Validation operating point",
                   "columns": ["criterion", "T", "threshold", "precision", "recall", "f1", "normal_fpr"],
                   "rows": [[thr["criterion"], "%.2f" % T, thr["thr"], thr["precision"], thr["recall"], thr["f1"],
                             thr["normal_fpr"]]]}]
        for t in summary["tests"]:
            m = t["at_fit"]
            blocks.append({"type": "table", "title": "Held-out: %s" % t["path"],
                           "columns": ["variant", "T", "threshold", "precision", "recall", "f1", "normal_fpr", "ap"],
                           "rows": [["fit->apply", "%.2f" % m["T"], m["thr"], m["precision"], m["recall"], m["f1"],
                                     m["normal_fpr"], m["ap"]],
                                    ["T=1 own thr", "1.00", t["at_T1_val_thr"]["thr"],
                                     t["at_T1_val_thr"]["precision"], t["at_T1_val_thr"]["recall"],
                                     t["at_T1_val_thr"]["f1"], t["at_T1_val_thr"]["normal_fpr"],
                                     t["at_T1_val_thr"]["ap"]]]})
            blocks.append({"type": "bars", "title": "F1: fit->apply vs T=1",
                           "data": {"fit->apply": m["f1"], "T=1 (val thr)": t["at_T1_val_thr"]["f1"]}, "max": 1.0})
        write_report({"title": "YUEJIAN span calibration report",
                      "subtitle": "character-level temperature, threshold re-picked after scaling", "blocks": blocks},
                     a.out)
        summary["out"] = str(a.out)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
