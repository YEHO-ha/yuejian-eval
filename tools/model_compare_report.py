"""Two-model comparison -> one self-contained offline HTML (side-by-side metrics + paired significance).

Composes existing primitives so a reviewer can compare TWO prediction dumps on the SAME items and get a
paper-ready offline page (no network, inline SVG):
  - paired_test.compare / compare_equal_coverage  -> accuracy A vs B, paired diff, exact McNemar, paired
                                                     bootstrap CI, prediction-label shifts, coverage-aware view
  - stratified_eval / a plain domain join         -> per-domain accuracy A vs B and delta
  - report_html.render_report                      -> the offline HTML

Inputs: two probability dumps keyed by `id`, each row {id, order, probs, gold}; optional --data to stratify
by a categorical field (e.g. domain). Comparisons are on the shared ids only.

Usage:
  python -m yuejian_tools.model_compare_report --a g18.jsonl --b g25.jsonl --name-a g18 --name-b g25 \
      --data cfever_nat_test.jsonl --by domain --out compare.html
"""
import argparse
import json

try:  # installed package
    from .paired_test import _load as load_preds, compare, compare_equal_coverage, align
    from .report_html import write_report
    from .power import mde as power_mde
except ImportError:  # source checkout / unittest
    try:
        from tools.paired_test import _load as load_preds, compare, compare_equal_coverage, align
        from tools.report_html import write_report
        from tools.power import mde as power_mde
    except ImportError:  # direct script
        from paired_test import _load as load_preds, compare, compare_equal_coverage, align
        from report_html import write_report
        from power import mde as power_mde


def _load_jsonl(p):
    with open(p, encoding="utf-8-sig") as fh:
        return [json.loads(l) for l in fh if l.strip()]


def per_domain(a, b, domain_map, name_a, name_b):
    ids = align(a, b)
    groups = {}
    for i in ids:
        groups.setdefault(domain_map.get(str(i), "?"), []).append(i)
    out = {}
    for g, gids in groups.items():
        sa = {i: a[i] for i in gids}
        sb = {i: b[i] for i in gids}
        r = compare(sa, sb, boot=800, name_a=name_a, name_b=name_b)
        out[g] = {"n": r.get("n"), "acc_a": r.get("acc", {}).get(name_a),
                  "acc_b": r.get("acc", {}).get(name_b), "diff": r.get("diff")}
    return out


def build_spec(a, b, data_rows=None, by=None, name_a="A", name_b="B", title="YUEJIAN model comparison",
               subtitle=""):
    r = compare(a, b, boot=5000, name_a=name_a, name_b=name_b)
    eq = compare_equal_coverage(a, b, boot=5000, name_a=name_a, name_b=name_b)
    n = r.get("n", 0)
    acc = r.get("acc", {})
    mc = r.get("mcnemar", {})
    bs = r.get("bootstrap", {})
    diff = r.get("diff", 0)
    disc = (mc.get("b", 0) or 0) + (mc.get("c", 0) or 0)
    pi_d = round(disc / n, 4) if n else 0.0
    mde_v = power_mde(n, pi_d) if (n and pi_d > 0) else None
    if mde_v is None:
        claim = "n/a (no discordance)"
    elif abs(diff) < mde_v:
        claim = "diff %.2fpp < MDE %.2fpp -> NOT detectable at this n (do not claim a difference)" % (diff * 100, mde_v * 100)
    else:
        claim = "diff %.2fpp >= MDE %.2fpp -> detectable at 80%% power" % (diff * 100, mde_v * 100)
    desc = ("shared n=%d; %s acc=%.4f vs %s acc=%.4f (diff=%+.4f); McNemar b=%d c=%d p=%.4g; "
            "paired bootstrap 95%% CI=[%s]; both_right=%d both_wrong=%d" % (
                n, name_a, acc.get(name_a, 0), name_b, acc.get(name_b, 0), r.get("diff", 0),
                mc.get("b", 0), mc.get("c", 0), mc.get("p", 1.0), bs.get("ci"),
                r.get("both_right", 0), r.get("both_wrong", 0)))
    blocks = [{"type": "text", "title": "Summary", "text": desc},
              {"type": "table", "title": "Paired comparison (same items)",
               "columns": ["metric", "value"],
               "rows": [["n shared", n],
                        ["%s accuracy" % name_a, acc.get(name_a)],
                        ["%s accuracy" % name_b, acc.get(name_b)],
                        ["diff (%s - %s)" % (name_a, name_b), r.get("diff")],
                        ["McNemar b (%s right, %s wrong)" % (name_a, name_b), mc.get("b")],
                        ["McNemar c (%s right, %s wrong)" % (name_b, name_a), mc.get("c")],
                        ["McNemar p (exact, two-sided)", mc.get("p")],
                        ["bootstrap mean_diff", bs.get("mean_diff")],
                        ["bootstrap 95% CI", bs.get("ci")],
                        ["observed discordance (pi_d)", pi_d],
                        ["MDE @80% power (pp)", round(mde_v * 100, 2) if mde_v else None],
                        ["claim", claim],
                        ["both right", r.get("both_right")],
                        ["both wrong", r.get("both_wrong")],
                        ["equal-coverage n", eq.get("n_equal_coverage")]]},
              {"type": "bars", "title": "Accuracy: %s vs %s" % (name_a, name_b),
               "data": {name_a: acc.get(name_a, 0), name_b: acc.get(name_b, 0)}, "max": 1.0}]
    shifts = r.get("prediction_shifts") or {}
    if shifts:
        blocks.append({"type": "table", "title": "Prediction label shifts",
                       "columns": ["shift", "count"], "rows": [[k, v] for k, v in shifts.items()]})
    if by and data_rows:
        dmap = {str(row.get("id")): row.get(by) for row in data_rows}
        pdm = per_domain(a, b, dmap, name_a, name_b)
        rows = [[g, v["n"], v["acc_a"], v["acc_b"], v["diff"]] for g, v in pdm.items()]
        blocks.append({"type": "table", "title": "By %s" % by,
                       "columns": ["%s" % by, "n", "%s acc" % name_a, "%s acc" % name_b, "diff (a-b)"],
                       "rows": rows})
    spec = {"title": title or "YUEJIAN model comparison", "subtitle": subtitle, "blocks": blocks}
    return spec, {"n": n, "acc": acc, "diff": diff, "pi_d": pi_d,
                  "mde_pp": round(mde_v * 100, 2) if mde_v else None, "claim": claim,
                  "mcnemar": mc, "bootstrap": bs}


def main(argv=None):
    ap = argparse.ArgumentParser(description="Two-model comparison -> self-contained offline HTML.")
    ap.add_argument("--a", required=True)
    ap.add_argument("--b", required=True)
    ap.add_argument("--name-a", default="A")
    ap.add_argument("--name-b", default="B")
    ap.add_argument("--data", help="optional data JSONL for --by stratification (joined by id)")
    ap.add_argument("--by", help="categorical field, e.g. domain")
    ap.add_argument("--title", default="YUEJIAN model comparison")
    ap.add_argument("--subtitle", default="")
    ap.add_argument("--out", required=True)
    ap.add_argument("--spec-out")
    a = ap.parse_args(argv)
    A = load_preds(a.a)
    B = load_preds(a.b)
    data = _load_jsonl(a.data) if a.data else None
    spec, m = build_spec(A, B, data, a.by, a.name_a, a.name_b, a.title, a.subtitle)
    write_report(spec, a.out)
    if a.spec_out:
        with open(a.spec_out, "w", encoding="utf-8") as fh:
            json.dump(spec, fh, ensure_ascii=False, indent=2)
    print(json.dumps({"out": str(a.out), "n": m["n"], "acc": m["acc"], "diff": m["diff"],
                      "pi_d": m["pi_d"], "mde_pp": m["mde_pp"], "claim": m["claim"],
                      "mcnemar": m["mcnemar"], "bootstrap": m["bootstrap"], "by": a.by},
                     ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
