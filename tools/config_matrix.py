"""Config matrix: run every service configuration side by side, and stop people comparing rows that cannot be compared.

A submission folder usually ends up with three configurations (Chinese tristate, Chinese binary projection, Cantonese
legal) living on three different item sets. Printing their coverage/accuracy in one table invites the reader to treat
the rows as ranked, which is wrong: different items, different models, different denominators. So this tool builds
the table *and* a comparability verdict per row, listing which rows share an item set and which may never be read as
"better than" the row above.

Usage:
  python tools/config_matrix.py --config examples/service_configs_v9.json --out matrix/
"""
import argparse
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))


def _load(path):
    with open(path, encoding="utf-8-sig") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def _scen_rows(sc, base):
    import service_pipeline as sp
    rows = _load(os.path.join(base, sc["probs"]))
    if sc.get("mode") == "binary":
        rows = sp.binarize(rows)
    if sc.get("priors"):
        rows = sp.apply_prior(rows, sc["priors"], sc.get("tau", 1.0))
    if sc.get("temp", 1.0) != 1.0:
        rows = sp.temperature(rows, sc["temp"])
    return rows


def build(config_path, conf_default=0.90, margin_default=0.50):
    """Run each scenario in the config and return rows plus a comparability statement."""
    import service_pipeline as sp
    import service_config as scfg

    base = os.path.dirname(os.path.abspath(config_path))
    with open(config_path, encoding="utf-8-sig") as fh:
        raw = json.load(fh).get("scenarios", {})
    scenarios = scfg.load(config_path)
    out = []
    for name, sc in scenarios.items():
        meta = raw.get(name) or {}
        rows = _scen_rows(sc, base)
        conf = float(sc.get("conf", conf_default))
        margin = float(sc.get("margin", margin_default))
        rep = sp.run(rows, conf_min=conf, margin_min=margin)
        out.append({"scenario": name, "dataset": meta.get("dataset") or os.path.basename(sc["probs"]),
                    "n": rep["n"], "mode": sc.get("mode", "argmax"), "conf": conf, "margin": margin,
                    "temp": float(sc.get("temp", 1.0)),
                    "model_acc": rep.get("model_acc"), "auto_n": rep["auto"]["auto_n"],
                    "coverage": round(rep["auto"]["coverage"], 4), "auto_acc": rep["auto"].get("auto_acc"),
                    "human_n": rep["human_n"], "note": meta.get("note", "")})
    # comparability: rows are only comparable when they share the same item set (same dataset label AND same n)
    groups = {}
    for r in out:
        groups.setdefault((r["dataset"], r["n"]), []).append(r["scenario"])
    for r in out:
        peers = [s for s in groups[(r["dataset"], r["n"])] if s != r["scenario"]]
        r["comparable_with"] = peers
        r["comparison_rule"] = ("可与 %s 同行比较（同题集同 n）" % "、".join(peers)) if peers else "独立题集：不得与其它行比较准确率"
    summary = {"config": config_path, "n_scenarios": len(out),
               "datasets": {("%s|%d" % k): v for k, v in groups.items()},
               "rule": "跨行只允许比较“同 dataset 且同 n”的行；其余只能各自陈述，不得排名或相减"}
    # concrete guards so a report cannot silently subtract two different item sets
    warnings = []
    for i, a in enumerate(out):
        for b in out[i + 1:]:
            if a["auto_acc"] is not None and b["auto_acc"] is not None:
                if (a["dataset"], a["n"]) != (b["dataset"], b["n"]):
                    warnings.append("%s 与 %s 题集不同（%s/%d vs %s/%d），其 %.2fpp 差值无意义"
                                    % (a["scenario"], b["scenario"], a["dataset"], a["n"], b["dataset"], b["n"],
                                       100 * (a["auto_acc"] - b["auto_acc"])))
    summary["warnings"] = warnings
    return {"rows": out, "summary": summary}


def to_html(res, title="服务配置对照"):
    rows = res["rows"]
    body = []
    for r in rows:
        body.append("<tr><td>%s</td><td>%s</td><td>%d</td><td>%s</td><td>%.2f / %.2f</td>"
                    "<td>%.4f</td><td>%d</td><td>%.2f%%</td><td>%s</td><td>%d</td><td>%s</td></tr>"
                    % (r["scenario"], r["dataset"], r["n"], r["mode"], r["conf"], r["margin"],
                       r["model_acc"] or 0, r["auto_n"], (r["coverage"] or 0) * 100,
                       "%.4f" % (r["auto_acc"] or 0), r["human_n"], r["comparison_rule"]))
    warn = "".join("<li>%s</li>" % w for w in res["summary"]["warnings"])
    return ("<!doctype html><html lang=\"zh\"><head><meta charset=\"utf-8\"><title>%s</title>"
            "<style>body{font-family:system-ui,sans-serif;margin:24px}table{border-collapse:collapse}"
            "td,th{border:1px solid #bbb;padding:5px 8px;font-size:12.5px}th{background:#f2f4f7}"
            ".warn{background:#fff4e5;border-left:4px solid #e68a00;padding:8px 12px;margin:10px 0}"
            "</style></head><body><h1>%s</h1>"
            '<div class="warn">比较规则：%s</div>'
            "<table><tr><th>配置</th><th>题集</th><th>n</th><th>模式</th><th>阈值 conf/margin</th>"
            "<th>模型准确率</th><th>归档条数</th><th>归档覆盖</th><th>归档准确率</th><th>人工</th>"
            "<th>可比性</th></tr>%s</table>"
            "<h2>不可比较警告</h2><ul>%s</ul>"
            "<p>本页离线生成，无外链无脚本。每行数字来自各自题集，请勿跨行相减。</p></body></html>"
            % (title, title, res["summary"]["rule"], "".join(body),
               warn or "<li>无（所有行同题集）</li>"))


def run(config_path, out_dir="matrix", conf_default=0.90, margin_default=0.50, title="服务配置对照"):
    res = build(config_path, conf_default, margin_default)
    os.makedirs(out_dir, exist_ok=True)
    jp = os.path.join(out_dir, "config_matrix.json")
    hp = os.path.join(out_dir, "config_matrix.html")
    with open(jp, "w", encoding="utf-8") as fh:
        json.dump(res, fh, ensure_ascii=False, indent=2)
    with open(hp, "w", encoding="utf-8") as fh:
        fh.write(to_html(res, title))
    return {"json": jp, "html": hp, "n_scenarios": res["summary"]["n_scenarios"],
            "warnings": len(res["summary"]["warnings"]),
            "rows": [{k: r[k] for k in ("scenario", "dataset", "n", "coverage", "auto_acc")} for r in res["rows"]]}


def main(argv=None):
    ap = argparse.ArgumentParser(description="Run every service configuration and state what may be compared.")
    ap.add_argument("--config", required=True, help="service_config JSON (scenarios -> probs/mode/conf/margin/temp)")
    ap.add_argument("--out", default="matrix")
    ap.add_argument("--conf", type=float, default=0.90)
    ap.add_argument("--margin", type=float, default=0.50)
    ap.add_argument("--title", default="服务配置对照")
    ns = ap.parse_args(argv)
    print(json.dumps(run(ns.config, ns.out, ns.conf, ns.margin, ns.title), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
