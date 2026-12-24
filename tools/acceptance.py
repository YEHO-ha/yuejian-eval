"""Multi-seed acceptance report: per-scenario auto-archive coverage/accuracy averaged over seeds.

A service claim like "auto-archive at conf>=.90 keeps accuracy >=.90" must be checked over seeds, not one
dump. This tool takes, per scenario, several probability dumps (one per seed) and reports per-seed metrics
plus mean±std, so an acceptance page can be generated from real numbers only.

Usage:
  python tools/acceptance.py \
    --scenario "A_tristate=g25_s17.jsonl,g25_s29.jsonl,g25_s43.jsonl" \
    --scenario "B_binary=test_s17.jsonl" --conf 0.9 --margin 0.5 --mode argmax --out acc.json --html acc.html
"""
import argparse
import json
import math


def _load(path):
    rows = []
    with open(path, encoding="utf-8-sig") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def decode(order, probs, mode="argmax", temp=1.0):
    if temp and temp != 1.0:
        probs = [max(p, 1e-12) ** (1.0 / temp) for p in probs]
        s = sum(probs)
        probs = [p / s for p in probs]
    d = dict(zip(order, probs))
    if mode == "binary":
        s, r = d.get("supports", 0.0), d.get("refutes", 0.0)
        tot = s + r
        if tot <= 0:
            return None, 0.0
        return ("supports" if s >= r else "refutes"), max(s, r) / tot
    best = max(d.items(), key=lambda kv: kv[1])
    return best[0], best[1]


def margin_of(order, probs, mode="argmax"):
    d = dict(zip(order, probs))
    if mode == "binary":
        s, r = d.get("supports", 0.0), d.get("refutes", 0.0)
        tot = s + r
        return abs(s - r) / tot if tot > 0 else 0.0
    vals = sorted(d.values(), reverse=True)
    return vals[0] - vals[1]


def metrics(rows, conf=0.9, margin=0.5, mode="argmax", temp=1.0):
    n = auto = auto_ok = ok = gold_n = 0
    for r in rows:
        pred, c = decode(r["order"], r["probs"], mode, temp)
        if pred is None:
            continue
        n += 1
        g = r.get("gold")
        good = (g is None) or (pred == g)
        if g is not None:
            gold_n += 1
            ok += int(pred == g)
        if c >= conf and margin_of(r["order"], r["probs"], mode) >= margin:
            auto += 1
            auto_ok += int(good)
    return {"n": n, "accuracy": round(ok / gold_n, 4) if gold_n else None,
            "auto_n": auto, "coverage": round(auto / n, 4) if n else None,
            "auto_accuracy": round(auto_ok / auto, 4) if auto else None}


def _mean_std(vals):
    vals = [v for v in vals if v is not None]
    if not vals:
        return None, None
    m = sum(vals) / len(vals)
    if len(vals) < 2:
        return round(m, 4), 0.0
    var = sum((v - m) ** 2 for v in vals) / len(vals)
    return round(m, 4), round(math.sqrt(var), 4)


def acceptance(scenarios, conf=0.9, margin=0.5, mode="argmax", temp=1.0):
    out = {"conf": conf, "margin": margin, "mode": mode, "temp": temp, "scenarios": {}}
    for name, paths in scenarios.items():
        per = []
        for p in paths:
            per.append({"file": p, **metrics(_load(p), conf, margin, mode, temp)})
        agg = {}
        for k in ("accuracy", "coverage", "auto_accuracy"):
            agg[k] = _mean_std([x[k] for x in per])
        out["scenarios"][name] = {"n_seeds": len(per), "per_seed": per,
                                  "mean": {k: v[0] for k, v in agg.items()},
                                  "std": {k: v[1] for k, v in agg.items()}}
    return out


def render_md(rep):
    lines = ["# 验收表（%d 场景）" % len(rep["scenarios"]),
             "", "门：conf≥%.2f, margin≥%.2f, mode=%s, temp=%s" % (rep["conf"], rep["margin"], rep["mode"], rep["temp"]),
             "", "| 场景 | seeds | 准确率 | 归档覆盖 | 归档准确率 |", "|---|---:|---|---:|---:|"]
    for name, s in rep["scenarios"].items():
        m, sd = s["mean"], s["std"]

        def fmt(k):
            if m[k] is None:
                return "—"
            return "%.4f±%.4f" % (m[k], sd[k])

        lines.append("| %s | %d | %s | %s | %s |" % (name, s["n_seeds"], fmt("accuracy"), fmt("coverage"), fmt("auto_accuracy")))
    return "\n".join(lines) + "\n"


def render_spec(rep, title="YUEJIAN Eval acceptance report", notes=None):
    """Build an offline report spec (consumed by tools/report_html.py)."""
    cols = ["scenario", "seeds", "accuracy", "auto coverage", "auto accuracy"]
    rows = []
    for name, s in rep["scenarios"].items():
        m, sd = s["mean"], s["std"]

        def fmt(k):
            return "—" if m[k] is None else "%.4f±%.4f" % (m[k], sd[k])

        rows.append([name, s["n_seeds"], fmt("accuracy"), fmt("coverage"), fmt("auto_accuracy")])
    bars = {}
    for name, s in rep["scenarios"].items():
        v = s["mean"]["auto_accuracy"]
        if v is not None:
            bars[name] = v
    blocks = [
        {"type": "text", "title": "gate",
         "text": "conf>=%.2f  margin>=%.2f  mode=%s  temp=%s" % (rep["conf"], rep["margin"], rep["mode"], rep["temp"])},
        {"type": "table", "title": "acceptance (mean±std over seeds)", "columns": cols, "rows": rows},
        {"type": "bars", "title": "archived accuracy by scenario", "data": bars, "max": 1.0},
    ]
    if notes:
        blocks.append({"type": "text", "title": "notes / caveats", "text": notes})
    return {"title": title, "subtitle": "generated by tools/acceptance.py", "blocks": blocks}


def parse_spec(spec, conf=None, margin=None, mode=None, temp=None):
    """Parse 'NAME=file1,file2' or 'NAME|file1,file2[|conf|margin|mode|temp]'.

    The pipe form overrides the scenario-level gate; scenarios genuinely need different gates
    (binary needs margin 0, the Cantonese legal scenario needs temp .7 / conf .95).
    """
    if "|" in spec:
        parts = spec.split("|")
        name, files = parts[0], parts[1]
        g = {"conf": conf, "margin": margin, "mode": mode, "temp": temp}
        for key, val in zip(("conf", "margin", "mode", "temp"), parts[2:6]):
            if val == "":
                continue
            g[key] = val if key == "mode" else float(val)
        return name, [f for f in files.split(",") if f], g
    name, _, files = spec.partition("=")
    return name, [f for f in files.split(",") if f], {"conf": conf, "margin": margin, "mode": mode, "temp": temp}


def acceptance_mixed(scenario_specs, conf=0.9, margin=0.5, mode="argmax", temp=1.0):
    """Per-scenario gate support (each scenario carries its own conf/margin/mode/temp)."""
    out = {"scenarios": {}}
    for spec in scenario_specs:
        name, paths, g = parse_spec(spec, conf, margin, mode, temp)
        rep = acceptance({name: paths}, g["conf"], g["margin"], g["mode"], g["temp"])
        out["scenarios"][name] = rep["scenarios"][name]
        out["scenarios"][name]["gate"] = g
    return out


def render_md_mixed(rep, title="验收表"):
    lines = ["# " + title, ""]
    for name, s in rep["scenarios"].items():
        g = s.get("gate", {})
        m, sd = s["mean"], s["std"]

        def fmt(k):
            return "—" if m[k] is None else "%.4f±%.4f" % (m[k], sd[k])

        lines.append("## %s" % name)
        lines.append("- gate: conf≥%s margin≥%s mode=%s temp=%s；seeds=%d" % (g.get("conf"), g.get("margin"), g.get("mode"), g.get("temp"), s["n_seeds"]))
        lines.append("- 准确率 %s / 归档覆盖 %s / **归档准确率 %s**" % (fmt("accuracy"), fmt("coverage"), fmt("auto_accuracy")))
    return "\n".join(lines) + "\n"


def render_spec_mixed(rep, title="YUEJIAN Eval acceptance report", notes=None):
    cols = ["scenario", "gate", "seeds", "accuracy", "auto coverage", "auto accuracy"]
    rows, bars = [], {}
    for name, s in rep["scenarios"].items():
        m, sd = s["mean"], s["std"]
        g = s.get("gate", {})

        def fmt(k):
            return "—" if m[k] is None else "%.4f±%.4f" % (m[k], sd[k])

        gate = "conf≥%s margin≥%s %s T=%s" % (g.get("conf"), g.get("margin"), g.get("mode"), g.get("temp"))
        rows.append([name, gate, s["n_seeds"], fmt("accuracy"), fmt("coverage"), fmt("auto_accuracy")])
        if m["auto_accuracy"] is not None:
            bars[name] = m["auto_accuracy"]
    blocks = [
        {"type": "table", "title": "acceptance (mean±std over seeds)", "columns": cols, "rows": rows},
        {"type": "bars", "title": "archived accuracy by scenario", "data": bars, "max": 1.0},
    ]
    if notes:
        blocks.append({"type": "text", "title": "notes / caveats", "text": notes})
    return {"title": title, "subtitle": "generated by tools/acceptance.py", "blocks": blocks}


def main(argv=None):
    ap = argparse.ArgumentParser(description="Multi-seed acceptance report per scenario.")
    ap.add_argument("--scenario", action="append", required=True,
                    help='NAME=file1,file2,... (repeatable; one file per seed)')
    ap.add_argument("--conf", type=float, default=0.9)
    ap.add_argument("--margin", type=float, default=0.5)
    ap.add_argument("--mode", default="argmax", choices=["argmax", "binary"])
    ap.add_argument("--temp", type=float, default=1.0)
    ap.add_argument("--out")
    ap.add_argument("--md")
    ap.add_argument("--html")
    ap.add_argument("--title", default="YUEJIAN Eval acceptance report")
    ap.add_argument("--notes")
    a = ap.parse_args(argv)
    mixed = any("|" in s for s in a.scenario)
    if mixed:
        rep = acceptance_mixed(a.scenario, a.conf, a.margin, a.mode, a.temp)
        text = json.dumps(rep, ensure_ascii=False, indent=2)
        print(text[:3000])
        if a.out:
            with open(a.out, "w", encoding="utf-8") as fh:
                fh.write(text)
        if a.md:
            with open(a.md, "w", encoding="utf-8") as fh:
                fh.write(render_md_mixed(rep, a.title))
        if a.html:
            import os
            import sys
            sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
            from report_html import render_report
            with open(a.html, "w", encoding="utf-8") as fh:
                fh.write(render_report(render_spec_mixed(rep, a.title, a.notes)))
        return 0
    scenarios = {}
    for spec in a.scenario:
        name, _, files = spec.partition("=")
        scenarios[name] = [f for f in files.split(",") if f]
    rep = acceptance(scenarios, a.conf, a.margin, a.mode, a.temp)
    text = json.dumps(rep, ensure_ascii=False, indent=2)
    print(text[:3000])
    if a.out:
        with open(a.out, "w", encoding="utf-8") as fh:
            fh.write(text)
    if a.md:
        with open(a.md, "w", encoding="utf-8") as fh:
            fh.write(render_md(rep))
    if a.html:
        import os
        import sys
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from report_html import render_report
        with open(a.html, "w", encoding="utf-8") as fh:
            fh.write(render_report(render_spec(rep, a.title, a.notes)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
