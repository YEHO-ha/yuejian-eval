"""End-to-end service pipeline: auto-archive -> human review -> sampling QA -> rework estimate.

Executes the SOP in one shot from a probabilities file, and reports what each strategy would
achieve (accept / audit-only / detect-then-rework / full rework). Requires only stdlib.

Row: {"id", "order": [...], "probs": [...], "gold"?: "..."}

Usage:
  python tools/service_pipeline.py --probs probs.jsonl [--conf 0.9 --margin 0.5] [--out report.json]
"""
import argparse
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from annotate_kit import auto_archive  # noqa: E402
from audit_plan import plan as audit_plan  # noqa: E402
import calib_auto  # noqa: E402


def binarize(rows):
    """Project 3-class rows onto the binary supports/refutes task.

    For binary tasks the canonical rule (see MODEL_CARD §13) is to drop `insufficient` and
    renormalise the two remaining probabilities; otherwise a tristate model's large insufficient
    mass needlessly drags confidence down and depresses both accuracy and auto-archive coverage.
    """
    out = []
    for r in rows:
        order, probs = r.get("order"), r.get("probs")
        d = dict(zip(order or [], probs or []))
        if "supports" in d and "refutes" in d:
            s, f = d["supports"], d["refutes"]
            t = s + f
            if t > 0:
                r = dict(r)
                r["order"] = ["supports", "refutes"]
                r["probs"] = [s / t, f / t]
                # a 3-class gold label cannot be scored on a 2-class projection: drop it explicitly
                # (counted in run() as gold_dropped) instead of silently counting it as an error.
                if r.get("gold") not in (None, "supports", "refutes"):
                    r = dict(r)
                    r.pop("gold", None)
                    r["_gold_dropped"] = True
        out.append(r)
    return out


def apply_prior(rows, priors, tau=1.0):
    """Prior-correct probabilities and renormalise, so downstream conf/margin stay comparable.

    p'_y = (p_y / prior_y**tau) / sum_j (p_j / prior_j**tau)
    """
    if not priors or tau == 0:
        return rows
    out = []
    for r in rows:
        order, probs = r.get("order"), r.get("probs")
        if not order or not probs:
            out.append(r); continue
        adj = []
        for lab, p in zip(order, probs):
            pri = priors.get(lab)
            adj.append(p / (pri ** tau) if pri and pri > 0 else p)
        tot = sum(adj) or 1.0
        nr = dict(r); nr["probs"] = [a / tot for a in adj]
        out.append(nr)
    return out


def temperature(rows, temp=1.0):
    """Temperature-scale probabilities (p^(1/T), renormalised) before archiving.

    T<1 sharpens (use when a model is systematically under-confident, e.g. the Cantonese legal
    checker whose max confidence never exceeded .9265); T>1 softens. Argmax is unchanged.
    """
    if not temp or temp == 1.0:
        return rows
    out = []
    for r in rows:
        order, probs = r.get("order"), r.get("probs")
        if not order or not probs:
            out.append(r); continue
        z = [max(0.0, p) ** (1.0 / temp) for p in probs]
        tot = sum(z) or 1.0
        nr = dict(r); nr["probs"] = [x / tot for x in z]
        out.append(nr)
    return out


def platt(rows, a=1.0, b=0.0):
    """Platt-scale a BINARY row score: q = sigmoid(a*logit(p_span) + b), probs -> [1-q, q].

    Why: a row score that is max(character probability) can be saturated (69% > .99), where a pure temperature is not
    identifiable (val NLL just decreases as T->0). Platt's bias term can move saturated scores off 0/1, and on
    NON-saturated scores it is a legitimate calibrator (measured: row ECE .135 -> .006 in domain, .235 -> .083 across
    Cantonese sub-tasks). Fit (a, b) on a held-out set and record the provenance in the scenario config.
    """
    if not a or a == 1.0 and not b:
        return rows
    out = []
    for r in rows:
        order, probs = r.get("order"), r.get("probs")
        if not order or not probs or len(probs) != 2:
            out.append(r); continue
        p = min(max(float(probs[1]), 1e-6), 1 - 1e-6)
        q = 1.0 / (1.0 + math.exp(-(a * math.log(p / (1 - p)) + b)))
        nr = dict(r); nr["probs"] = [1.0 - q, q]
        out.append(nr)
    return out


def _rank(row, mode="argmax"):
    """Ranked (label, prob) pairs under the requested decision rule.

    mode="argmax"  -> all labels compete (3-class decode)
    mode="binary"  -> only supports/refutes compete, probabilities renormalised;
                      required whenever the reference labels are binary (never mix decodes).
    """
    order, probs = row.get("order"), row.get("probs")
    if not order or not probs or len(order) != len(probs):
        return None
    pairs = list(zip(order, probs))
    if mode == "binary":
        b = [(k, v) for k, v in pairs if k in ("supports", "refutes")]
        tot = sum(v for _, v in b)
        if not b or tot <= 0:
            return None
        pairs = [(k, v / tot) for k, v in b]
    return sorted(pairs, key=lambda kv: kv[1], reverse=True)


def run(rows, conf_min=0.9, margin_min=0.5, assumed_err=None):
    rep = auto_archive(rows, conf_min, margin_min)
    auto_ids, human_ids = set(rep["auto"]), set(rep["human"])
    auto = [r for r in rows if r.get("id") in auto_ids]
    labeled = [r for r in rows if r.get("gold")]

    def ok(r):
        rk = _rank(r)
        gold = r.get("gold")
        return bool(rk) and bool(gold) and rk[0][0] == gold

    out = {"n": len(rows), "auto": rep["stats"], "human_n": len(human_ids)}
    dropped = sum(1 for r in rows if r.get("_gold_dropped"))
    if dropped:
        out["gold_dropped"] = dropped
    if not labeled:
        out["note"] = "no gold labels: only split + audit plan"
        out["audit"] = audit_plan(len(auto), assumed_err or 0.0)
        return out

    total_ok = sum(1 for r in labeled if ok(r))
    out["model_acc"] = round(total_ok / len(labeled), 4)
    auto_err = sum(1 for r in auto if not ok(r))
    err_rate = auto_err / len(auto) if auto else 0.0
    out["auto"].update({"err_n": auto_err, "err_rate": round(err_rate, 4)})

    ap = audit_plan(len(auto), err_rate if assumed_err is None else assumed_err)
    out["audit"] = ap

    k = ap.get("audit_n_for_detection") or 0
    p_detect = 1 - (1 - err_rate) ** k if 0 < err_rate < 1 and k else 0.0
    full_rework = (total_ok + auto_err) / len(labeled)
    out["strategies"] = {
        "accept_as_is": round(total_ok / len(labeled), 4),
        "audit_only": round((total_ok + err_rate * k) / len(labeled), 4),
        "detect_then_rework": round(p_detect * full_rework + (1 - p_detect) * (total_ok / len(labeled)), 4),
        "full_rework": round(full_rework, 4),
        "p_detect": round(p_detect, 4),
    }
    return out


def conflict_queue(rows, data_rows, conf_min=0.9, mode="argmax"):
    """Human-review priority queue: rows that trip a cheap rule AND the model is under-confident.

    The rules come from audit_data.conflict_signals (negation polarity / missing number / low overlap).
    This is a *queue*, never a relabelling: it only says "look here first".

    Accounting invariants (each is covered by a test):
      * every rate uses ONE denominator: total_err_n counts errors over ALL known-gold rows,
        never only over the rows that happened to trip a rule (that mistake inflates recall);
      * unknown (no gold / no data row) is reported separately and never counted as an error;
      * the rule queue is a subset of the low-confidence queue, so its recall over all errors
        can never exceed the recall of low confidence alone.
    """
    from audit_data import conflict_signals

    dmap = {r.get("id"): r for r in data_rows}
    n = known = unknown = 0
    wrong_total = 0
    flagged_n = flagged_err = 0
    lowconf_n = lowconf_err = 0
    queue, queue_known, queue_wrong = [], 0, 0
    for r in rows:
        rk = _rank(r, mode)
        if not rk:
            continue
        n += 1
        d = dmap.get(r.get("id"))
        gold = r.get("gold") or (d or {}).get("gold")
        pred, conf = rk[0]
        if not gold or not d:
            unknown += 1  # no reference label, or no source text to run rules on
            continue
        known += 1
        wrong = pred != gold
        wrong_total += int(wrong)
        if conf < conf_min:
            lowconf_n += 1
            lowconf_err += int(wrong)
        s = conflict_signals(d.get("claim"), d.get("evidence"))
        flagged = (s["neg_mismatch"] == 1 and s["overlap"] < 0.3) or s["num_missing"] >= 2
        if not flagged:
            continue
        flagged_n += 1
        flagged_err += int(wrong)
        if conf >= conf_min:
            continue
        queue_known += 1
        queue_wrong += int(wrong)
        queue.append({"id": r.get("id"), "pred": pred, "conf": round(conf, 4),
                      "gold": gold, "signals": {k: v for k, v in s.items() if k != "overlap"},
                      "wrong": wrong})

    def _r(a, b):
        return round(a / b, 4) if b else None

    stats = {
        "n": n, "known": known, "unknown": unknown,
        "total_err_n": wrong_total, "total_err_rate": _r(wrong_total, known),
        "queue_n": len(queue), "queue_rate": _r(len(queue), n),
        "queue_known_n": queue_known, "queue_err_n": queue_wrong,
        "queue_err_rate": _r(queue_wrong, queue_known),
        "err_recall_in_queue": _r(queue_wrong, wrong_total),
        "flagged_n": flagged_n, "flagged_err_n": flagged_err,
        "flagged_recall": _r(flagged_err, wrong_total),
        "lowconf_n": lowconf_n, "lowconf_err_n": lowconf_err,
        "lowconf_err_recall": _r(lowconf_err, wrong_total),
    }
    return {"stats": stats, "items": queue[:200]}


def to_spec(rep, title="服务流水线报告"):
    """Build an offline HTML report spec (see report_html) from a pipeline result."""
    a = rep["auto"]
    blocks = [
        {"type": "text", "text": "样本 %d 条；模型直接准确率 %s；自动归档 %d 条（覆盖 %.1f%%，准确率 %s）；人工复核 %d 条。" % (
            rep["n"], rep.get("model_acc"), a["auto_n"], a["coverage"] * 100,
            a.get("auto_acc"), rep["human_n"])},
        {"type": "table", "title": "自动归档与抽检", "columns": ["指标", "数值"], "rows": [
            ["自动归档条数", str(a["auto_n"])],
            ["覆盖", "%.1f%%" % (a["coverage"] * 100)],
            ["自动归档准确率", str(a.get("auto_acc"))],
            ["自动归档错误率", str(a.get("err_rate"))],
            ["95% 检出所需抽检", str(rep.get("audit", {}).get("audit_n_for_detection"))],
        ]},
    ]
    s = rep.get("strategies")
    if s:
        blocks.append({"type": "bars", "title": "各策略期望准确率",
                       "data": {"直接采信": s["accept_as_is"], "只修抽检": s["audit_only"],
                                "抽检→整批重审": s["detect_then_rework"], "整批重审": s["full_rework"]}})
    return {"title": title, "subtitle": "自动归档 / 人工复核 / 抽检 / 重审 一条流水线（离线渲染）", "blocks": blocks}


def choose_plan(rep):
    """Turn a pipeline result into ranked, cost-aware operating plans (needs gold-based rep)."""
    s = rep.get("strategies")
    if not s:
        return {"note": "no gold labels: cannot estimate accuracy, split only"}
    n = rep["n"]
    a = rep["auto"]
    plans = [
        {"name": "accept_all", "work_n": 0, "work_frac": 0.0, "acc": s["accept_as_is"]},
        {"name": "audit_then_rework_if_error", "work_n": rep["audit"].get("audit_n_for_detection") or 0,
         "work_frac": round((rep["audit"].get("audit_n_for_detection") or 0) / n, 4), "acc": s["detect_then_rework"]},
        {"name": "full_batch_rework", "work_n": a["auto_n"], "work_frac": round(a["auto_n"] / n, 4), "acc": s["full_rework"]},
        {"name": "review_everything", "work_n": n, "work_frac": 1.0, "acc": 1.0},
    ]
    return {"plans": plans}


def pick_plan(rep, target, budget=None, rows=None):
    """Cheapest plan reaching `target` accuracy within optional work budget."""
    cand = choose_plan(rep).get("plans")
    if not cand:
        return None
    if rows:
        from human_loop import min_human_for_targets
        t = min_human_for_targets(rows, [target]).get(str(target))
        if t:
            cand = cand + [{"name": "human_review_top_uncertain", "work_n": t["human_n"],
                            "work_frac": t["frac"], "acc": t["acc"]}]
    fea = [p for p in cand if p["acc"] >= target and (budget is None or p["work_frac"] <= budget)]
    fea.sort(key=lambda p: (p["work_frac"], -p["acc"]))
    return fea[0] if fea else None


def frontier(rows, targets=(0.9, 0.95, 0.97, 0.98), mode="argmax", table=None):
    """Coverage–accuracy frontier: max auto-archive coverage whose accuracy still meets each target.

    Rows are ranked by top-1 confidence (ties broken by margin); the best prefix accuracy is what an
    auto-archive threshold buys. `targets` walk the *sorted prefixes* (exact frontier); the optional
    returned `table` is the discrete threshold grid produced by `archive_sweep.sweep`, so both tools
    report the same two views (grid = deployable thresholds, prefixes = upper bound).
    """
    labeled = []
    for r in rows:
        rk = _rank(r)
        if rk and r.get("gold"):
            labeled.append((rk[0][1], rk[0][0] == r["gold"]))
    n = len(labeled)
    if not n:
        return {"note": "no gold labels"}
    labeled.sort(key=lambda t: t[0], reverse=True)
    ok = 0
    res = {}
    grid = []
    for i, (c, good) in enumerate(labeled, 1):
        ok += good
        cov, acc = i / n, ok / i
        grid.append([round(c, 4), round(cov, 4), round(acc, 4)])
        for t in targets:
            if acc >= t:
                if str(t) not in res or cov > res[str(t)]["coverage"]:
                    res[str(t)] = {"coverage": round(cov, 4), "acc": round(acc, 4), "conf": round(c, 4)}
    for t in targets:
        res.setdefault(str(t), {"coverage": 0.0, "acc": None, "conf": None})
    out = {"n": n, "targets": res, "grid": grid[:: max(1, n // 50)]}
    if table is None:
        from archive_sweep import sweep as _sweep
        table = _sweep([r for r in rows if r.get("gold")], mode)["table"]
    out["table"] = table
    return out


def _run_config(a):
    """Run every scenario in a config file and emit one combined report (+ optional per-scenario files)."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from service_config import load as load_cfg
    from report_html import write_report
    scenarios = load_cfg(a.config)
    out_dir = a.out_dir
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    combined = {"config": os.path.abspath(a.config), "scenarios": {}}
    blocks = []
    for name, sc in scenarios.items():
        rows = _load(sc["probs"])
        if sc["mode"] == "binary":
            rows = binarize(rows)
        if sc["priors"]:
            rows = apply_prior(rows, sc["priors"], sc["tau"])
        rows = temperature(rows, sc.get("temp") or 1.0)
        if sc.get("platt"):
            rows = platt(rows, sc["platt"][0], sc["platt"][1])
        ac = sc.get("autocalib")
        ac_info = None
        if ac:
            rows, ac_info = calib_auto.adjust_probs(
                rows, ac["trigger"], ac["weight"], ac["ratio"], ac["down_insufficient"], ac["target"])
        rep = run(rows, sc["conf"], sc["margin"], a.assumed_err)
        rep.update({"mode": sc["mode"], "conf": sc["conf"], "margin": sc["margin"],
                    "platt": sc.get("platt"),
                    "tau": sc["tau"] if sc["priors"] else None,
                    "temp": sc.get("temp") or 1.0, "title": sc["title"]})
        if ac_info is not None:
            rep["auto_calib"] = ac_info
        if a.sweep:
            rep["frontier"] = frontier(rows, mode=sc["mode"])
        if sc.get("conflict_queue"):
            if not sc.get("data"):
                raise SystemExit("scenario %r sets conflict_queue but has no 'data' path" % name)
            cq = conflict_queue(rows, _load(sc["data"]), sc["conf"], sc["mode"])
            rep["conflict_queue"] = cq
        combined["scenarios"][name] = rep
        au = rep["auto"]
        blocks.append({"type": "table", "title": sc["title"], "columns": ["指标", "数值"], "rows": [
            ["样本", str(rep["n"])],
            ["解码/阈值", "%s / conf≥%.2f & margin≥%.2f" % (sc["mode"], sc["conf"], sc["margin"])],
            ["模型准确率", str(rep.get("model_acc"))],
            ["自动归档覆盖", "%.1f%%" % (au["coverage"] * 100)],
            ["自动归档准确率", str(au.get("auto_acc"))],
            ["人工复核条数", str(rep["human_n"])],
        ] + ([["审计队列量/占比", "%d (%.2f%%)" % (cq["stats"]["queue_n"], cq["stats"]["queue_rate"] * 100)],
              ["队列内错误率", str(cq["stats"]["queue_err_rate"])],
              ["队列错误召回", str(cq["stats"]["err_recall_in_queue"])]] if sc.get("conflict_queue") else []), })
        if out_dir:
            with open(os.path.join(out_dir, name + ".json"), "w", encoding="utf-8") as fh:
                json.dump(rep, fh, ensure_ascii=False, indent=2)
    print(json.dumps(combined, ensure_ascii=False, indent=2))
    if a.out:
        with open(a.out, "w", encoding="utf-8") as fh:
            json.dump(combined, fh, ensure_ascii=False, indent=2)
    if a.html:
        write_report({"title": "V9 服务场景报告", "subtitle": os.path.basename(a.config), "blocks": blocks}, a.html)
    return 0


def _load(path):
    rows = []
    with open(path, encoding="utf-8-sig") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def slot_report(rows, data_rows, conf_min=0.9, points=(0.1, 0.25, 0.5)):
    """Are surface fact-slot flags a useful SECOND key for the human queue?

    Question it answers honestly: the flags correlate with errors overall (low char-bigram overlap and
    negation flips do carry signal), but a queue is only improved if re-ordering by flag finds the errors
    FASTER. So this reports both halves: per-flag error rates, and the error-recall curve of
    "confidence only" vs "flag first, then confidence". If the curves tie, the flag is explainability only.
    """
    from slot_features import extract

    fmap = {r.get("id"): extract(r) for r in data_rows}
    joined = []
    for r in rows:
        f = fmap.get(r.get("id"))
        rk = _rank(r)
        if not f or not rk:
            continue
        conf = rk[0][1]
        margin = conf - (rk[1][1] if len(rk) > 1 else 0.0)
        joined.append({"id": r.get("id"), "gold": r.get("gold"), "pred": rk[0][0],
                       "conf": conf, "margin": margin,
                       "miss_num": f["miss_num"], "overlap": f["overlap"], "neg_flip": f["neg_flip"],
                       "flag": int(f["overlap"] < 0.5 or f["neg_flip"] == 1),
                       "overlap_lo": int(f["overlap"] < 0.5)})
    if not joined:
        return {"n": 0, "note": "no rows with both probabilities and claim/evidence to score"}
    q = [r for r in joined if r["conf"] < conf_min]

    def rate(sel):
        n = len(sel)
        e = sum(1 for r in sel if r["pred"] != r["gold"])
        return {"n": n, "err": e, "err_rate": round(e / n, 4) if n else None}

    def curve(keyf):
        s = sorted(q, key=keyf)
        errs = [1 if r["pred"] != r["gold"] else 0 for r in s]
        tot = sum(errs)
        return {"%s" % ("recall@%d%%" % int(p * 100)): (round(sum(errs[:max(1, int(round(len(s) * p)))]) / tot, 4)
                                                       if tot else None) for p in points}

    conf_only = curve(lambda r: (r["conf"], -r["margin"]))
    flag_first = curve(lambda r: (-r["flag"], r["conf"], -r["margin"]))
    return {
        "n": len(joined),
        "overall": rate(joined),
        "flags": {
            "miss_num>=1": rate([r for r in joined if r["miss_num"] >= 1]),
            "miss_num==0": rate([r for r in joined if r["miss_num"] == 0]),
            "neg_flip": rate([r for r in joined if r["neg_flip"] == 1]),
            "neg_flip=0": rate([r for r in joined if r["neg_flip"] == 0]),
            "overlap<0.5": rate([r for r in joined if r["overlap_lo"] == 1]),
            "overlap>=0.5": rate([r for r in joined if r["overlap_lo"] == 0]),
        },
        "queue": {"conf_min": conf_min, **rate(q)},
        "queue_flags": {"flag": rate([r for r in q if r["flag"] == 1]),
                        "no_flag": rate([r for r in q if r["flag"] == 0])},
        "ordering": {"confidence_only": conf_only, "flag_first": flag_first,
                     "delta_pp": {k: (round((flag_first[k] - conf_only[k]) * 100, 1)
                                      if conf_only[k] is not None and flag_first[k] is not None else None)
                                  for k in conf_only}},
        "verdict": ("flag helps re-order the queue" if any((flag_first[k] or 0) > (conf_only[k] or 0) + 0.05
                                                           for k in conf_only)
                    else "no re-ordering gain: keep confidence as the only key"),
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description="End-to-end auto-archive/human-review/audit pipeline.")
    ap.add_argument("--probs", help="probability dump JSONL (or use --config)")
    ap.add_argument("--mode", default="argmax", choices=["argmax", "binary"],
                    help="binary: drop insufficient and renormalise supports/refutes first")
    ap.add_argument("--conf", type=float, default=0.9)
    ap.add_argument("--margin", type=float, default=0.5)
    ap.add_argument("--assumed-err", type=float)
    ap.add_argument("--priors", help="prior correction: supports,refutes,insufficient (positive), e.g. 0.333,0.231,0.435")
    ap.add_argument("--prior-tau", type=float, default=1.0, help="strength of --priors correction (0=off)")
    ap.add_argument("--temp", type=float, default=1.0, help="temperature scaling before archiving (<1 sharpens under-confident models)")
    ap.add_argument("--platt", help="Platt scaling for BINARY row scores as a,b (q=sigmoid(a*logit(p)+b)); fit on held-out data")
    ap.add_argument("--auto-calib", action="store_true",
                    help="label-free auto calibration (r468-477): if mean_p_supports<--ac-trigger, guarded supports boost; optionally suppress insufficient. Scenario switch, not a global gain.")
    ap.add_argument("--ac-trigger", type=float, default=0.28)
    ap.add_argument("--ac-weight", type=float, default=2.5)
    ap.add_argument("--ac-ratio", type=float, default=0.6)
    ap.add_argument("--ac-down-insufficient", type=float, default=1.0)
    ap.add_argument("--ac-target", default="supports")
    ap.add_argument("--out")
    ap.add_argument("--html", help="also render an offline HTML report to this path")
    ap.add_argument("--plan", action="store_true", help="print ranked operating plans")
    ap.add_argument("--target", type=float, help="accuracy target for --plan")
    ap.add_argument("--budget", type=float, help="max human work fraction for --plan")
    ap.add_argument("--sweep", action="store_true", help="print coverage-accuracy frontier at 90/95/97/98%% targets")
    ap.add_argument("--config", help="scenario config JSON (see tools/service_config.py); runs every scenario instead of --probs")
    ap.add_argument("--out-dir", help="with --config: write one JSON (+ HTML when --html) per scenario here")
    ap.add_argument("--data", help="raw rows JSONL (id/claim/evidence) for --conflict-queue")
    ap.add_argument("--conflict-queue", action="store_true",
                    help="emit the human-review priority queue (rule hit + confidence below --conf)")
    ap.add_argument("--slot-report", action="store_true",
                    help="with --data: are surface fact-slot flags a useful second key for the queue?")
    ap.add_argument("--bundle", help="write a full offline review bundle (index+review_pack+scenario_sheet) here")
    ap.add_argument("--meta", help="with --bundle: jsonl carrying id->shape for the scenario sheet")
    ap.add_argument("--pilot", help="with --bundle: pilot packet directory")
    ap.add_argument("--audit", help="with --bundle: difficulty grade JSON report")
    ap.add_argument("--xling", action="append", default=[], help="with --bundle: NAME=probs.jsonl cross-language slice")
    a = ap.parse_args(argv)
    if a.config:
        return _run_config(a)
    if a.bundle:
        if not a.probs:
            ap.error("--bundle needs --probs")
        import bundle as _bundle
        out = _bundle.build_bundle(a.probs, a.bundle, meta_path=a.meta, data_path=a.data, pilot_dir=a.pilot,
                                   audit_json=a.audit, xling=a.xling, conf=a.conf, margin=a.margin, mode=a.mode)
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0
    if not a.probs:
        ap.error("give --probs or --config")
    rows = _load(a.probs)
    auto_calib_info = None
    if a.mode == "binary":
        rows = binarize(rows)
    if a.auto_calib:
        rows, auto_calib_info = calib_auto.adjust_probs(
            rows, a.ac_trigger, a.ac_weight, a.ac_ratio, a.ac_down_insufficient, a.ac_target)
    if a.priors:
        vals = [float(x) for x in a.priors.split(",")]
        if len(vals) != 3 or any(v <= 0 for v in vals):
            ap.error("--priors needs three positive values")
        rows = apply_prior(rows, dict(zip(["supports", "refutes", "insufficient"], vals)), a.prior_tau)
    rows = temperature(rows, a.temp)
    if a.platt:
        vals = [float(x) for x in a.platt.split(",")]
        if len(vals) != 2 or vals[0] <= 0:
            ap.error("--platt needs a,b with a>0")
        rows = platt(rows, vals[0], vals[1])
    rep = run(rows, a.conf, a.margin, a.assumed_err)
    rep["mode"] = a.mode
    if auto_calib_info is not None:
        rep["auto_calib"] = auto_calib_info
    if a.temp and a.temp != 1.0:
        rep["temp"] = a.temp
    if a.priors:
        rep["prior_tau"] = a.prior_tau
    if a.plan:
        rep["plan_options"] = choose_plan(rep)
        if a.target is not None:
            rep["recommended"] = pick_plan(rep, a.target, a.budget, rows)
    if a.sweep:
        rep["frontier"] = frontier(rows, mode=a.mode)
    if a.conflict_queue:
        if not a.data:
            ap.error("--conflict-queue needs --data (raw rows with claim/evidence)")
        rep["conflict_queue"] = conflict_queue(rows, _load(a.data), a.conf, a.mode)
    if a.slot_report:
        if not a.data:
            ap.error("--slot-report needs --data (raw rows with id/claim/evidence)")
        rep["slot_report"] = slot_report(rows, _load(a.data), a.conf)
    print(json.dumps(rep, ensure_ascii=False, indent=2))
    if a.out:
        with open(a.out, "w", encoding="utf-8") as fh:
            json.dump(rep, fh, ensure_ascii=False, indent=2)
    if a.html:
        from report_html import write_report
        write_report(to_spec(rep), a.html)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
