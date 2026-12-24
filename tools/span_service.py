"""Sub-task span service: one config file, one policy per sub-task, measurably separated.

The same numbers that make a detector good on one sub-task make it bad on another, so the *policy* has to be per
sub-task, declared in a config, and audited. Measured on real data (2026-12-24):

    numeric misattribution (870 rows): numeric-slot rule = F1 .9952, clean-row false alarms 0.0%
                                       model alone @thr .5 = F1 .7091, clean-row false alarms 61.8%
    version check (800 rows):          numeric-slot rule fires on 82.1% of CLEAN rows  -> rule must be OFF
                                       (the answer legitimately carries numbers the evidence lacks)

Policies:
    rule_only        - deterministic check only
    model_only       - threshold the character scores only
    rule_then_model  - rule first; the model only when the rule is silent and its row confidence >= gate; else abstain

Config:
    {"tasks": {"num_misattr": {"policy": "rule_then_model", "scores": "examples/num_slot/chars_yue_mis_870.jsonl",
                               "gate": 0.95, "thr": 0.5},
               "version_check": {"policy": "model_only", "scores": "examples/num_slot/chars_yue_test_800.jsonl",
                                 "gate": 0.0, "thr": 0.95}}}

Usage:
  python -m yuejian_tools.span_service --config cfg.json --rows num_misattr=chars_yue_mis_870.jsonl \
      [--rows version_check=chars_yue_test_800.jsonl] [--json-out r.json] [--out r.html] [--pred-out-dir DIR]
"""
import argparse
import json
import os

try:
    from .slot_num import mismatch_spans
    from .span_route import spans_from_char_scores
    from .record_select import evidence_of as _evidence_of
except ImportError:  # source checkout
    try:
        from tools.slot_num import mismatch_spans
        from tools.span_route import spans_from_char_scores
        from tools.record_select import evidence_of as _evidence_of
    except ImportError:
        from slot_num import mismatch_spans
        from span_route import spans_from_char_scores
        from record_select import evidence_of as _evidence_of

__version__ = "0.5.20"

POLICIES = ("rule_only", "model_only", "rule_then_model")


def validate_config(cfg):
    tasks = cfg.get("tasks") or {}
    if not isinstance(tasks, dict) or not tasks:
        raise ValueError("config must have a non-empty 'tasks' object")
    for name, t in tasks.items():
        pol = t.get("policy")
        if pol not in POLICIES:
            raise ValueError("task %r: policy must be one of %s, got %r" % (name, POLICIES, pol))
        if pol in ("model_only", "rule_then_model") and not t.get("scores"):
            raise ValueError("task %r: policy %r needs 'scores'" % (name, pol))
        g = t.get("gate", 0.95)
        if not (0.0 <= float(g) <= 1.0):
            raise ValueError("task %r: gate must be in [0,1]" % name)
        th = t.get("thr", 0.5)
        if not (0.0 < float(th) < 1.0):
            raise ValueError("task %r: thr must be in (0,1)" % name)
    return tasks


def prepare_row(row, task_cfg):
    """Optionally turn a raw row (question + multi-version context, no evidence) into a servable row by selecting the
    applicable record. This is the prerequisite for the rule on a version-check task: handed the whole context the rule
    sees no mismatch at all (measured recall 0), so the record must be chosen first."""
    if not task_cfg.get("preselect"):
        return row
    if not row.get("context"):
        return row
    text = _evidence_of(row.get("question"), row.get("context"))
    if not text:                      # instruction not understood: never silently widen or empty the evidence
        return row
    out = dict(row)
    out["evidence"] = text
    return out


def serve_row(row, task_cfg):
    """Return (spans, source) under this task's policy."""
    row = prepare_row(row, task_cfg)
    pol = task_cfg["policy"]
    gate = float(task_cfg.get("gate", 0.95))
    thr = float(task_cfg.get("thr", 0.5))
    scores = row.get("scores") or []
    rule = mismatch_spans(row.get("answer") or "", row.get("evidence") or "", "surface") if pol != "model_only" else []
    if pol == "rule_only":
        return rule, ("rule" if rule else "none")
    if pol == "model_only":
        model = spans_from_char_scores(scores, thr)
        return model, ("model" if model else "none")
    # rule_then_model
    if rule:
        return rule, "rule"
    if scores and max(scores) >= gate:
        model = spans_from_char_scores(scores, thr)
        if model:
            return model, "model"
    return [], "none"


def _gold(row):
    g = set()
    for sp in (row.get("gold_spans") or row.get("spans") or []):
        if isinstance(sp, dict):
            g.update(range(int(sp["start"]), int(sp["end"])))
        else:
            g.update(range(int(sp[0]), int(sp[1])))
    return g


def audit_task(rows, task_cfg):
    tp = fp = fn = n_pos = n_neg = det = fa = 0
    counts = {"rule": 0, "model": 0, "none": 0}
    for r in rows:
        gold = _gold(r)
        spans, src = serve_row(r, task_cfg)
        counts[src] += 1
        pred = {i for a, b in spans for i in range(a, b)}
        tp += len(gold & pred); fp += len(pred - gold); fn += len(gold - pred)
        if gold:
            n_pos += 1; det += 1 if pred else 0
        else:
            n_neg += 1; fa += 1 if pred else 0
    pr = tp / max(tp + fp, 1); rc = tp / max(tp + fn, 1)
    return {"policy": task_cfg["policy"], "n": len(rows), "n_pos": n_pos, "n_neg": n_neg, "sources": counts,
            "char_tp": tp, "char_fp": fp, "char_fn": fn,
            "precision": round(pr, 4), "recall": round(rc, 4),
            "f1": round(2 * pr * rc / max(pr + rc, 1e-9), 4),
            "row_detect_pos": round(det / max(n_pos, 1), 4),
            "row_false_alarm_neg": round(fa / max(n_neg, 1), 4)}


def audit_all(cfg, tables, require_all=True):
    """tables: {task_name: rows}. Returns per-task metrics + a macro average over tasks that had labels.

    require_all=False lets a caller audit a single sub-task of a multi-task config (the CLI's --allow-partial)."""
    tasks = validate_config(cfg)
    missing = [t for t in tasks if t not in tables]
    if missing and require_all:
        raise ValueError("no rows supplied for task(s): %s" % missing)
    if not tables:
        raise ValueError("no rows supplied")
    tasks = {k: v for k, v in tasks.items() if k in tables}
    per = {}
    for name in tasks:
        per[name] = audit_task(tables[name], tasks[name])
    rows_with_labels = [v for v in per.values() if v["n_pos"] + v["n_neg"] > 0]
    macro = {}
    if rows_with_labels:
        for k in ("precision", "recall", "f1", "row_detect_pos", "row_false_alarm_neg"):
            macro[k] = round(sum(v[k] for v in rows_with_labels) / len(rows_with_labels), 4)
    return {"tasks": per, "macro": macro, "n_tasks": len(per)}


def route_curve(rows, task_cfg, thresholds=(0.5, 0.7, 0.8, 0.9, 0.95, 0.99)):
    """Operating curve for an operator: at each threshold, how much is auto-flagged, how much is skipped silently, and
    what each decision costs. `auto_clean_miss` is the honest error of treating silence as "no contradiction"."""
    out = []
    for t in thresholds:
        cfg = dict(task_cfg)
        cfg["thr"] = float(t)
        v = audit_task(rows, cfg)
        n = v["n"]
        out.append({"thr": float(t),
                    "flagged": v["n_pos"] + v["n_neg"] - v["sources"]["none"],
                    "flagged_share": round((n - v["sources"]["none"]) / max(n, 1), 4),
                    "auto_clean_share": round(v["sources"]["none"] / max(n, 1), 4),
                    "detect": v["row_detect_pos"],
                    "auto_clean_miss": round(1.0 - v["row_detect_pos"], 4),
                    "false_flag_share_of_clean": v["row_false_alarm_neg"],
                    "char_f1": v["f1"], "char_precision": v["precision"], "char_recall": v["recall"]})
    return out


def decisions(rows, task_cfg, task_name="task"):
    """Per-row operator decisions: flagged (report a finding) vs auto-clean (archive), with the provenance."""
    out = []
    for r in rows:
        spans, src = serve_row(r, task_cfg)
        ans = r.get("answer") or ""
        scores = r.get("scores") or []
        out.append({"id": r.get("id"), "task": task_name,
                    "decision": "flagged" if spans else "auto_clean",
                    "source": src,
                    "row_conf": round(max(scores), 4) if scores else "",
                    "spans_text": " | ".join(ans[s:e] for s, e in spans),
                    "answer": ans})
    return out


def load(path):
    with open(path, encoding="utf-8-sig") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def load_config(path):
    with open(path, encoding="utf-8-sig") as fh:
        return json.load(fh)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Per-sub-task span service (config-driven policies) + audit.")
    ap.add_argument("--config", required=True)
    ap.add_argument("--rows", action="append", default=[], metavar="TASK=PATH",
                    help="rows for a task declared in the config (repeatable)")
    ap.add_argument("--json-out")
    ap.add_argument("--out", help="optional offline HTML")
    ap.add_argument("--pred-out-dir", help="write <task>.pred.jsonl per task (ingestible by span_eval.py)")
    ap.add_argument("--decisions-out", help="write decisions.csv (flagged vs auto_clean per row) for the tasks given")
    ap.add_argument("--curve", action="store_true", help="also report the operating curve (flag share / detection / false flags)")
    ap.add_argument("--allow-partial", action="store_true",
                    help="audit only the tasks whose rows were supplied (config may declare more)")
    a = ap.parse_args(argv)
    cfg = load_config(a.config)
    tables = {}
    for spec in a.rows:
        if "=" not in spec:
            raise SystemExit("--rows expects TASK=PATH, got %r" % spec)
        name, path = spec.split("=", 1)
        tables[name] = load(path)
    rep = audit_all(cfg, tables, require_all=not a.allow_partial)
    if a.pred_out_dir:
        os.makedirs(a.pred_out_dir, exist_ok=True)
        tasks = cfg["tasks"]
        for name, rows in tables.items():
            outp = os.path.join(a.pred_out_dir, "%s.pred.jsonl" % name)
            with open(outp, "w", encoding="utf-8", newline="\n") as fh:
                for r in rows:
                    spans, src = serve_row(r, tasks[name])
                    ans = r.get("answer") or ""
                    fh.write(json.dumps({"id": r.get("id"),
                                         "status": "completed" if spans else "clean",
                                         "source": src,
                                         "spans": [{"start": s, "end": e, "text": ans[s:e]} for s, e in spans]},
                                        ensure_ascii=False) + "\n")
            rep["tasks"][name]["pred_out"] = outp
    if a.decisions_out:
        import csv
        tasks_c = cfg["tasks"]
        with open(a.decisions_out, "w", encoding="utf-8", newline="") as fh:
            wr = csv.DictWriter(fh, fieldnames=["task", "id", "decision", "source", "row_conf", "spans_text", "answer"])
            wr.writeheader()
            for name, rows in tables.items():
                for d in decisions(rows, tasks_c[name], name):
                    wr.writerow(d)
        rep["decisions_out"] = a.decisions_out
    if a.curve:
        rep["curve"] = {name: route_curve(tables[name], cfg["tasks"][name]) for name in tables}
    if a.json_out:
        with open(a.json_out, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(rep, fh, ensure_ascii=False, indent=2)
    if a.out:
        try:
            from .report_html import write_report
        except ImportError:
            try:
                from tools.report_html import write_report
            except ImportError:
                from report_html import write_report
        header = ["task", "policy", "char F1", "row detect", "clean-row FA"]
        body = [[n, v["policy"], "%.4f" % v["f1"], "%.4f" % v["row_detect_pos"], "%.4f" % v["row_false_alarm_neg"]]
                for n, v in rep["tasks"].items()]
        blocks = [{"type": "text", "title": "Per-sub-task span service",
                   "text": "MACRO over %d tasks: F1 %.4f | clean-row false alarms %.4f" %
                           (rep["n_tasks"], rep["macro"].get("f1", 0), rep["macro"].get("row_false_alarm_neg", 0))},
                  {"type": "table", "title": "task / policy / metrics", "header": header, "rows": body},
                  {"type": "bars", "title": "char F1 by task",
                   "data": {n: v["f1"] for n, v in rep["tasks"].items()}, "max": 1.0}]
        write_report({"title": "YUEJIAN span service audit", "blocks": blocks}, a.out)
        rep["out"] = a.out
    print(json.dumps(rep, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
