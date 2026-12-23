"""End-to-end offline evaluation report: a model's probability dump -> one self-contained HTML file.

Composes existing primitives so a single user command turns a raw prob dump {id, order, probs, gold?}
into a reviewable offline dashboard (no network, no CDN, no JS, no ML deps):
  - compare_models.score      -> overall accuracy / macro-F1 / per-class recall / auto-archive point
  - stratified_eval.evaluate  -> optional per-stratum breakdown (numeric len/count/sent OR categorical
                                 field like domain / lang / source / scenario)
  - report_html.render_report -> the self-contained HTML (inline SVG, zero external references)

Usage:
  python -m yuejian_tools.eval_report --probs g25_test.jsonl --out eval.html
  python -m yuejian_tools.eval_report --probs g25_test.jsonl --data cfever_nat_test.jsonl \
      --by domain --mode binary --conf 0.9 --margin 0.5 --title "g25 official test" --out ev.html
"""
import argparse
import json
import random

try:  # installed package
    from .compare_models import score
    from .stratified_eval import evaluate as strat_evaluate
    from .report_html import write_report
except ImportError:  # source checkout / unittest
    try:
        from tools.compare_models import score
        from tools.stratified_eval import evaluate as strat_evaluate
        from tools.report_html import write_report
    except ImportError:  # direct script
        from compare_models import score
        from stratified_eval import evaluate as strat_evaluate
        from report_html import write_report


def _decode(row, mode):
    order = row.get("order") or []
    probs = row.get("probs") or []
    if not order or len(order) != len(probs):
        return None
    if mode == "binary":
        d = dict(zip(order, probs))
        if "supports" not in d or "refutes" not in d:
            return None
        return "supports" if d["supports"] >= d["refutes"] else "refutes"
    return order[max(range(len(probs)), key=lambda i: probs[i])]


def bootstrap_acc_ci(probs_rows, mode="argmax", boot=1000, seed=7):
    """Item-level bootstrap 95% CI for accuracy (paper-grade error bar). None if no gold labels."""
    data = []
    for r in probs_rows:
        g = r.get("gold")
        if g is None:
            continue
        p = _decode(r, mode)
        if p is None:
            continue
        data.append((p, g))
    n = len(data)
    if not n:
        return None
    rng = random.Random(seed)
    accs = []
    for _ in range(boot):
        c = 0
        for _ in range(n):
            p, g = data[rng.randrange(n)]
            if p == g:
                c += 1
        accs.append(c / n)
    accs.sort()
    return [round(accs[int(0.025 * boot)], 4), round(accs[int(0.975 * boot) - 1], 4)]


def build_spec(probs_rows, data_rows=None, by=None, mode="argmax", conf=0.9, margin=0.5, min_n=0, boot=1000,
               title="YUEJIAN Eval report", subtitle=""):
    m = score(probs_rows, mode=mode, conf=conf, margin=margin)
    acc_ci = bootstrap_acc_ci(probs_rows, mode, boot=boot) if "acc" in m else None
    m["acc_ci"] = acc_ci
    desc = "n=%s, mode=%s, operating point conf>=%.2f & margin>=%.2f" % (m.get("n"), mode, conf, margin)
    if "acc" in m:
        desc += "; accuracy=%.4f, macro-F1=%.4f" % (m["acc"], m["macro_f1"])
        if acc_ci:
            desc += " (acc 95%% CI [%s])" % acc_ci
        if m.get("auto_acc") is not None:
            desc += "; auto coverage=%.3f @ auto accuracy=%.4f" % (m["coverage"], m["auto_acc"])
    else:
        desc += "; (no gold labels present -> metrics unavailable)"
    blocks = [{"type": "text", "title": "Summary", "text": desc}]
    if "acc" in m:
        rows = [["accuracy", m["acc"]], ["accuracy 95% CI (bootstrap)", acc_ci],
                ["macro-F1", m["macro_f1"]],
                ["auto coverage", m.get("coverage")], ["auto accuracy", m.get("auto_acc")]]
        blocks.append({"type": "table", "title": "Overall metrics",
                       "columns": ["metric", "value"], "rows": rows})
        rec = {k.replace("recall_", ""): m[k] for k in m if k.startswith("recall_")}
        blocks.append({"type": "bars", "title": "Per-class recall", "data": rec, "max": 1.0})
    if by and data_rows:
        s = strat_evaluate(probs_rows, data_rows, by=by, mode=mode, conf=conf, margin=margin, min_n=min_n)
        rows = [[k, v["n"], v["accuracy"], v["auto_coverage"], v["auto_accuracy"]]
                for k, v in s["strata"].items()]
        blocks.append({"type": "table", "title": "Stratified by %s" % by,
                       "columns": ["stratum", "n", "accuracy", "auto_coverage", "auto_accuracy"],
                       "rows": rows})
        acc_data = {k: v["accuracy"] for k, v in s["strata"].items() if v["accuracy"] is not None}
        if acc_data:
            blocks.append({"type": "bars", "title": "Accuracy by %s" % by, "data": acc_data, "max": 1.0})
    spec = {"title": title or "YUEJIAN Eval report", "subtitle": subtitle, "blocks": blocks}
    return spec, m


def _load(p):
    with open(p, encoding="utf-8-sig") as fh:
        return [json.loads(l) for l in fh if l.strip()]


def main(argv=None):
    ap = argparse.ArgumentParser(description="Model probability dump -> self-contained offline evaluation HTML.")
    ap.add_argument("--probs", required=True, help="probability dump JSONL {id, order, probs, gold?}")
    ap.add_argument("--data", help="optional data JSONL for stratified breakdown (joined by id)")
    ap.add_argument("--by", help="stratify field: len|count|sent or any categorical field (domain/lang/...)" )
    ap.add_argument("--mode", default="argmax", choices=["argmax", "binary"])
    ap.add_argument("--conf", type=float, default=0.9)
    ap.add_argument("--margin", type=float, default=0.5)
    ap.add_argument("--min_n", type=int, default=0)
    ap.add_argument("--boot", type=int, default=1000, help="bootstrap resamples for the accuracy 95%% CI")
    ap.add_argument("--title", default="YUEJIAN Eval report")
    ap.add_argument("--subtitle", default="")
    ap.add_argument("--out", required=True, help="output .html path")
    ap.add_argument("--spec-out", help="optional path to also write the underlying JSON spec")
    a = ap.parse_args(argv)
    probs = _load(a.probs)
    data = _load(a.data) if a.data else None
    spec, m = build_spec(probs, data, a.by, a.mode, a.conf, a.margin, a.min_n, a.boot, a.title, a.subtitle)
    write_report(spec, a.out)
    if a.spec_out:
        with open(a.spec_out, "w", encoding="utf-8") as fh:
            json.dump(spec, fh, ensure_ascii=False, indent=2)
    print(json.dumps({"out": str(a.out), "n": m.get("n"), "acc": m.get("acc"), "acc_ci": m.get("acc_ci"),
                      "macro_f1": m.get("macro_f1"), "coverage": m.get("coverage"),
                      "auto_acc": m.get("auto_acc"), "by": a.by}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
