"""Build a single-page real-evaluation scorecard (competition demo) from real report JSONs.

Inputs are the actual CLI/eval report files; nothing is hard-coded. Usage:
  python tools/build_showcase.py --results REAL_G05_RESULTS.json --calib CALIB_RESULTS.json \
      [--regression REAL_VERSION_REGRESSION.json] --out dist/showcase.html
"""
import argparse
import html
import json

try:  # installed package
    from .compare_models import score as _score
    from .eval_report import bootstrap_acc_ci as _boot
    from .stratified_eval import evaluate as _strat
    from .report_html import write_report as _write
except ImportError:
    try:  # source checkout / unittest (tools.*)
        from tools.compare_models import score as _score
        from tools.eval_report import bootstrap_acc_ci as _boot
        from tools.stratified_eval import evaluate as _strat
        from tools.report_html import write_report as _write
    except ImportError:  # direct script
        from compare_models import score as _score
        from eval_report import bootstrap_acc_ci as _boot
        from stratified_eval import evaluate as _strat
        from report_html import write_report as _write


def load_rows(path):
    """Load a probs/data dump: JSON array or JSONL."""
    text = open(path, encoding="utf-8-sig").read().strip()
    if not text:
        return []
    if text.startswith("["):
        return json.loads(text)
    return [json.loads(line) for line in text.splitlines() if line.strip()]


def _f(x, fmt="%.4f"):
    return "—" if x is None else (fmt % x)


def _fci(ci):
    return "—" if not ci else "[%.4f, %.4f]" % (ci[0], ci[1])


def pct(x):
    return "—" if x is None else "%.1f%%" % (x * 100)


def _num(x, fmt="%.3f"):
    return "—" if x is None else (fmt % x)


def build_generic_spec(models, data_rows=None, by=None, mode="argmax",
                       title="YUEJIAN Eval · 真实评测记分卡", subtitle=""):
    """Data-driven scorecard over N models (absolute metrics + bootstrap CI; optional per-domain).

    `models` maps display name -> list of probs rows ({id, gold, order, probs}). Reuses
    compare_models.score / eval_report.bootstrap_acc_ci / stratified_eval, renders via report_html.
    """
    names = list(models.keys())
    per = {}
    for nm in names:
        m = _score(models[nm], mode=mode)
        ci = _boot(models[nm], mode) if "acc" in m else None
        per[nm] = {"m": m, "ci": ci}
    banner = ("真实权重/预测，只读，受控/译写数据。数字为真实测量，非预测。"
              "粤语正式合格=0；自然 R09=BLOCKED；六数不变（40000/40000/14154/5600/3750，EN1·粤0）。")
    blocks = [{"type": "text", "title": "范围与边界", "text": banner}]
    rows = []
    for nm in names:
        m = per[nm]["m"]
        rows.append([nm, str(m.get("n")), pct(m.get("acc")), _fci(per[nm]["ci"]),
                     _f(m.get("macro_f1")), pct(m.get("coverage")), pct(m.get("auto_acc"))])
    blocks.append({"type": "table", "title": "模型 · 绝对指标（准确率带 bootstrap 95% CI）",
                   "columns": ["model", "n", "accuracy", "acc 95% CI", "macro-F1",
                               "auto coverage", "auto accuracy"], "rows": rows})
    bars = {nm: per[nm]["m"].get("acc") for nm in names if per[nm]["m"].get("acc") is not None}
    if bars:
        blocks.append({"type": "bars", "title": "accuracy 对比", "data": bars, "max": 1.0})
    if by and data_rows:
        strat = {nm: _strat(models[nm], data_rows, by=by, mode=mode) for nm in names}
        domains = []
        for nm in names:
            for d in strat[nm]["strata"]:
                if d not in domains:
                    domains.append(d)
        rows2 = []
        for d in domains:
            r = [d]
            for nm in names:
                s = strat[nm]["strata"].get(d)
                r.append(pct(s.get("accuracy")) if s else "—")
            rows2.append(r)
        blocks.append({"type": "table", "title": "按 %s 分层准确率" % by,
                       "columns": [by] + names, "rows": rows2})
    return {"title": title, "subtitle": subtitle, "blocks": blocks}


def build_html(results, calib=None, regression=None, ensemble=None, stress_ensemble=None):
    esc = html.escape
    models = [m for m in ("v4", "v5") if m in results]
    if ensemble and (ensemble.get("yue_dev", {}).get("ensemble")):
        models.append("ensemble")

    def cell(model, key):
        if model == "ensemble":
            ens = ensemble or {}
            if key == "dev":
                return pct((ens.get("yue_dev", {}).get("ensemble") or {}).get("macro_f1"))
            if key == "zh":
                return pct((ens.get("zh_dev", {}).get("ensemble") or {}).get("macro_f1"))
            if key == "ece_yue":
                return _num((ens.get("yue_dev", {}).get("ensemble") or {}).get("ece"))
            if key == "ece_zh":
                return _num((ens.get("zh_dev", {}).get("ensemble") or {}).get("ece"))
            if key == "sel50":
                return pct((ens.get("yue_dev", {}).get("ensemble") or {}).get("sel50"))
            if key == "stress":
                return pct((stress_ensemble or {}).get("stress_acc"))
            if key == "hold":
                return pct((stress_ensemble or {}).get("hold_acc"))
            return "—"
        r = results.get(model, {})
        c = (calib or {}).get(model, {})
        if key == "dev":
            return pct(r.get("dev_yue", {}).get("macro_f1"))
        if key == "zh":
            return pct(r.get("zh_transfer", {}).get("macro_f1"))
        if key == "stress":
            return pct(r.get("stress", {}).get("stress_acc"))
        if key == "hold":
            return pct(r.get("stress", {}).get("hold_acc"))
        if key == "ece_yue":
            return _num(c.get("yue_dev", {}).get("ece"))
        if key == "ece_zh":
            return _num(c.get("zh_dev", {}).get("ece"))
        if key == "sel50":
            return pct((c.get("yue_dev", {}).get("selective_by_confidence") or {}).get("0.5"))
        return "—"

    rows = [("粤语受控 dev · 三态 macro-F1", "dev"), ("中文受控 dev · 三态 macro-F1", "zh"),
            ("Stress 准确率 (77 对)", "stress"), ("Hold 准确率 (原样本)", "hold"),
            ("校准 ECE (粤语)", "ece_yue"), ("校准 ECE (中文)", "ece_zh"),
            ("Selective @50% 覆盖 (粤语)", "sel50")]

    parts = ['<!doctype html><html lang="zh"><meta charset="utf-8">'
             '<meta name="viewport" content="width=device-width,initial-scale=1">'
             '<title>YueJian Eval · 真实评测记分卡</title><style>'
             'body{margin:0;background:#f3f6fa;color:#142f42;font:16px/1.65 system-ui}'
             'main{max-width:900px;margin:auto;padding:4vw}h1{color:#096761}'
             'table{background:#fff;border-radius:10px;width:100%;border-collapse:collapse;margin:14px 0}'
             'td,th{padding:11px;border-bottom:1px solid #e2edf0;text-align:right}'
             'th:first-child{text-align:left}thead th{color:#00716d}'
             '.warn{background:#fff7e6;border-left:4px solid #e0a800;padding:10px;border-radius:6px}'
             '.card{background:#fff;border-radius:10px;padding:14px;margin:12px 0}'
             'small{color:#456378}</style><main>'
             '<h1>YueJian Eval · 真实评测记分卡</h1>'
             '<p class="warn">真实权重、只读、受控非自然数据。数字为<b>真实测量</b>，非预测。'
             '粤语正式合格=0；自然 R09=BLOCKED；六数不变（40000/40000/14154/5600/3750，EN1·粤0）。</p>']
    parts.append('<table><thead><tr><th>指标</th>' + "".join(
        "<th>%s</th>" % esc(m) for m in models) + "</tr></thead><tbody>")
    for label, key in rows:
        parts.append("<tr><th>%s</th>" % esc(label) +
                     "".join("<td>%s</td>" % esc(cell(m, key)) for m in models) + "</tr>")
    parts.append("</tbody></table>")

    if regression and regression.get("items"):
        counts = {}
        for item in regression["items"].values():
            counts[item.get("outcome", "?")] = counts.get(item.get("outcome", "?"), 0) + 1
        cur = ((regression.get("baseline") or {}).get("macro_f1"))
        parts.append('<div class="card"><b>版本回归示例（v5 vs v4）</b><br>'
                     + "　".join("%s %d" % (esc(k), v) for k, v in counts.items())
                     + ("<br><small>baseline macro-F1 %.4f</small>" % cur if cur is not None else "")
                     + "</div>")
    parts.append("<small>由 tools/build_showcase.py 从真实报告 JSON 生成。</small></main></html>")
    return "".join(parts)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", help="legacy RESULTS json (v4/v5 fixed schema)")
    parser.add_argument("--calib")
    parser.add_argument("--regression")
    parser.add_argument("--ensemble", help="ENSEMBLE_RESULTS json (adds ensemble column)")
    parser.add_argument("--stress-ensemble", help="stress-eval ensemble json (stress/hold for ensemble)")
    parser.add_argument("--model", action="append", default=[],
                        help="NAME=probs.jsonl (repeatable): enables data-driven generic scorecard mode")
    parser.add_argument("--data", help="data jsonl (for --by stratification in generic mode)")
    parser.add_argument("--by", help="categorical field for per-domain table (generic mode)")
    parser.add_argument("--mode", default="argmax", choices=["argmax", "binary"])
    parser.add_argument("--title", default="YUEJIAN Eval · 真实评测记分卡")
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    if args.model:
        models = {}
        for spec in args.model:
            name, path = spec.split("=", 1)
            models[name] = load_rows(path)
        data = load_rows(args.data) if args.data else None
        spec = build_generic_spec(models, data, args.by, args.mode, args.title)
        _write(spec, args.out)
        print(json.dumps({"out": str(args.out), "models": list(models), "by": args.by,
                          "mode": args.mode}, ensure_ascii=False))
        return 0
    if not args.results:
        parser.error("either --results (legacy) or --model NAME=path (generic) is required")
    load = lambda p: json.load(open(p, encoding="utf-8-sig")) if p else None
    doc = build_html(load(args.results), load(args.calib), load(args.regression),
                     load(args.ensemble), load(args.stress_ensemble))
    with open(args.out, "w", encoding="utf-8") as fh:
        fh.write(doc)
    print("WROTE", args.out)
    return 0


if __name__ == "__main__":
    main()
