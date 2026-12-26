#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""calib_service.py — turn a probability dump into a *calibrated, gated* service recipe.

The three service knobs our experiments actually support (r566-r575) are separate and must be
fitted together, not assumed:

  1. calibration  cross-validated temperature scaling (fit T out-of-fold, report honest ECE before/after).
                  Temperature keeps every row's argmax (accuracy unchanged) but softens OOD over-confidence.
  2. gate         on the *temperature-scaled* confidences, fit (conf, margin) that maximises auto-archive
                  coverage subject to archived accuracy >= target (tools/gate_fit).
  3. (ensemble)   if several same-config dumps are given, soft-average them first (r570: better ECE + coverage).

Because temperature scaling shifts the confidence distribution, the gate MUST be fitted on the scaled
confidences (this tool does that, in that order) — fitting the gate on raw probs and then serving with a
temperature is a silent mismatch. `mode=binary` projects the 3-class dump to supports/refutes before gating.

Outputs a service_config-compatible scenario JSON (see tools/service_config.py), a markdown card, and a
JSON summary. Honest by construction: ECE is out-of-fold, accuracy is reported unchanged, and the gate is
reported with the coverage/accuracy it actually achieved, never claimed beyond that.

CLI:
  python -m yuejian_tools.calib_service --probs s17.jsonl --probs s29.jsonl --probs s43.jsonl \
      --mode binary --target-acc 0.90 --min-coverage 0.2 --title "zh relation (3seed ens)" \
      --provenance "g25erl4500 s17/29/43, fitted on CFEVER dev" --out-config svc.json --out-card card.md
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import lang_calib as lc  # noqa: E402
import gate_fit as GF  # noqa: E402

LABELS = ("supports", "refutes", "insufficient")


def load(path):
    rows = []
    with open(path, encoding="utf-8-sig") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def _project_binary(row):
    """Project a 3-class probs row to supports/refutes (insufficient zeroed, renormalised)."""
    order = list(row["order"])
    if "insufficient" in order:
        di = order.index("insufficient")
        p = list(row["probs"])
        p[di] = 0.0
        s = sum(p)
        if s <= 0:
            p = [1.0 if k != "insufficient" else 0.0 for k in order]
        else:
            p = [x / s for x in p]
        return {"id": row.get("id"), "gold": row.get("gold"), "order": order, "probs": p}
    return dict(row)


def ensemble(sets):
    """Soft-average several same-config dumps keyed by id (r570 homogeneous ensemble)."""
    if len(sets) == 1:
        return [dict(r) for r in sets[0]]
    base = sets[0]
    by_id = {}
    for s in sets:
        for r in s:
            by_id.setdefault(r["id"], []).append(r["probs"])
    out = []
    for r in base:
        ps = by_id[r["id"]]
        order = r["order"]
        avg = [sum(p[k] for p in ps) / len(ps) for k in range(len(order))]
        out.append({"id": r["id"], "gold": r.get("gold"), "order": order, "probs": avg})
    return out


def build_recipe(probs_paths, mode="argmax", target_acc=0.90, min_coverage=0.20,
                 folds=5, bins=10, seed=7, title=None, provenance=None, slug="scenario"):
    sets = [load(p) for p in probs_paths]
    rows = ensemble(sets)
    if mode == "binary":
        rows = [_project_binary(r) for r in rows]
        rows = [r for r in rows if r.get("gold") in ("supports", "refutes")]
    # 1) cross-validated temperature
    tcv = lc.temperature_cv(rows, folds=folds, seed=seed, bins=bins) if rows else None
    T = tcv["median_T"] if (tcv and tcv.get("median_T")) else 1.0
    # 2) scale probs, then fit gate on scaled confidences
    scaled = [{"id": r.get("id"), "gold": r.get("gold"), "order": r["order"],
               "probs": lc._softmax_t(r["probs"], T)} for r in rows]
    gf = GF.fit(scaled, target_acc=target_acc, min_coverage=min_coverage)
    acc = lc.accuracy(rows)  # temperature-invariant; computed on raw for clarity
    recipe = {
        "title": title or slug,
        "mode": mode,
        "n": len(rows),
        "temp": T,
        "ece_before": (tcv or {}).get("ece_before"),
        "ece_after": (tcv or {}).get("ece_after"),
        "aurc_before": (tcv or {}).get("aurc_before"),
        "aurc_after": (tcv or {}).get("aurc_after"),
        "accuracy": acc,
        "target_acc": target_acc, "min_coverage": min_coverage,
        "gate": gf,
        "config": None,
    }
    if gf.get("ok"):
        recipe["config"] = {"scenarios": {slug: {
            "probs": slug + ".jsonl",
            "mode": mode,
            "conf": gf["gate"]["conf"],
            "margin": gf["gate"]["margin"],
            "calib": {"policy": "refit_required", "domain": "zh",
                      "fitted_on": provenance or "unstated", "temp": T},
            "title": recipe["title"],
        }}}
    return recipe


def render_card(recipe):
    r = recipe
    L = []
    L.append("# 校准服务配方卡 · %s\n" % r["title"])
    L.append("- mode `%s` · n=%d · 拟合温度 **T=%.3f**（%d 折 CV，逐行 argmax 不变→精度不变）" %
             (r["mode"], r["n"], r["temp"], (r["gate"] or {}).get("n", r["n"]) if False else 5))
    L.append("- ECE10 **%.4f → %.4f**（CV，诚实）；AURC %.4f → %.4f" %
             (r["ece_before"] or 0, r["ece_after"] or 0, r["aurc_before"] or 0, r["aurc_after"] or 0))
    L.append("- 精度 acc=%.4f（温度不改 argmax）；目标 acc≥%.3f @ coverage≥%.2f" %
             (r["accuracy"], r["target_acc"], r["min_coverage"]))
    g = r["gate"]
    if g.get("ok"):
        L.append("- **闸门（拟合于校准后置信度）** conf≥%.2f & margin≥%.2f → 自动归档 **coverage=%.3f**，"
                 "auto_acc=%.4f（n_auto=%d）" % (g["gate"]["conf"], g["gate"]["margin"], g["coverage"],
                                                 g["auto_acc"], g["auto_n"]))
        L.append("- 部署契约：`calib.policy=refit_required`，同域校准集必须重拟合 T（不可借用他域 T）；"
                 "闸门须在校准后置信度上应用。")
    else:
        L.append("- **闸门不可达**：%s" % g.get("reason"))
    L.append("\n> 说明：温度修 ECE 不改排序；服务覆盖/排序增益靠集成（多 dump 平均）。两个正交旋钮分别报告。")
    L.append(">\n> 诚实界线：ECE 为**折外(CV)**估计；而闸门的 coverage/auto_acc 是在**本 dev 上就地拟合**的"
             "集内数值（gate_fit 在同一批行上寻优），跨新数据前必须用独立同域校准集复核，勿当作已泛化。")
    return "\n".join(L) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description="probs dump -> calibrated + gated service recipe")
    ap.add_argument("--probs", action="append", required=True, help="prob dump(s) ({id,gold,order,probs}); repeat to ensemble")
    ap.add_argument("--mode", choices=("argmax", "binary"), default="argmax")
    ap.add_argument("--target-acc", type=float, default=0.90)
    ap.add_argument("--min-coverage", type=float, default=0.20)
    ap.add_argument("--folds", type=int, default=5)
    ap.add_argument("--bins", type=int, default=10)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--title", default=None)
    ap.add_argument("--provenance", default=None)
    ap.add_argument("--slug", default="scenario")
    ap.add_argument("--out-config", default=None)
    ap.add_argument("--out-card", default=None)
    ap.add_argument("--out", default=None)
    a = ap.parse_args(argv)
    recipe = build_recipe(a.probs, mode=a.mode, target_acc=a.target_acc, min_coverage=a.min_coverage,
                          folds=a.folds, bins=a.bins, seed=a.seed, title=a.title,
                          provenance=a.provenance, slug=a.slug)
    if a.out_config and recipe.get("config"):
        with open(a.out_config, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps(recipe["config"], ensure_ascii=False, indent=2) + "\n")
    if a.out_card:
        with open(a.out_card, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(render_card(recipe))
    if a.out:
        with open(a.out, "w", encoding="utf-8") as fh:
            fh.write(json.dumps(recipe, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"temp": recipe["temp"], "ece_before": recipe["ece_before"],
                      "ece_after": recipe["ece_after"], "gate_ok": recipe["gate"].get("ok"),
                      "coverage": recipe["gate"].get("coverage")}, ensure_ascii=False))
    return 0 if recipe.get("config") else 1


if __name__ == "__main__":
    sys.exit(main())
