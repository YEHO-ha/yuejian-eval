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
JSON summary. Honest by construction: ECE is out-of-fold, and the gate coverage/accuracy are reported
**out-of-sample** — the tool splits the dump (default `--holdout-frac 0.5`), fits T + gate on the calib half
and evaluates them on the held-out half, so an in-sample-optimistic gate can't masquerade as a real one.
(Set `--holdout-frac 0` to disable the split and report in-sample numbers only.)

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


def _gate_apply(scaled_rows, conf, margin):
    """Apply a (conf, margin) gate to scaled rows; report coverage / archived accuracy."""
    n = len(scaled_rows)
    auto = 0
    good = 0
    for r in scaled_rows:
        order = r["order"]
        p = r["probs"]
        top = max(range(len(p)), key=lambda k: p[k])
        ps = sorted(p, reverse=True)
        if ps[0] >= conf and (ps[0] - ps[1]) >= margin:
            auto += 1
            if order[top] == r.get("gold"):
                good += 1
    return {"coverage": (auto / n if n else 0.0), "auto_acc": (good / auto if auto else 0.0),
            "auto_n": auto, "n": n}


def build_recipe(probs_paths, mode="argmax", target_acc=0.90, min_coverage=0.20,
                 folds=5, bins=10, seed=7, title=None, provenance=None, slug="scenario",
                 holdout_frac=0.5):
    sets = [load(p) for p in probs_paths]
    rows = ensemble(sets)
    if mode == "binary":
        rows = [_project_binary(r) for r in rows]
        rows = [r for r in rows if r.get("gold") in ("supports", "refutes")]
    # 0) deterministic split: fit on calib, evaluate OUT-OF-SAMPLE on holdout (honest by default)
    n_total = len(rows)
    if holdout_frac and 0.0 < holdout_frac < 1.0 and n_total >= 20:
        import random
        idx = list(range(n_total))
        random.Random(seed).shuffle(idx)
        n_hold = max(1, min(n_total - 1, int(round(n_total * holdout_frac))))
        hold_ids = set(idx[:n_hold])
        calib = [rows[i] for i in range(n_total) if i not in hold_ids]
        holdout = [rows[i] for i in range(n_total) if i in hold_ids]
    else:
        calib, holdout = rows, []
    # 1) cross-validated temperature ON THE CALIB SPLIT
    tcv = lc.temperature_cv(calib, folds=folds, seed=seed, bins=bins) if calib else None
    T = tcv["median_T"] if (tcv and tcv.get("median_T")) else 1.0
    # 2) scale probs, then fit gate on scaled confidences (calib only)
    scaled_calib = [{"id": r.get("id"), "gold": r.get("gold"), "order": r["order"],
                     "probs": lc._softmax_t(r["probs"], T)} for r in calib]
    gf = GF.fit(scaled_calib, target_acc=target_acc, min_coverage=min_coverage)
    in_sample = _gate_apply(scaled_calib, gf["gate"]["conf"], gf["gate"]["margin"]) if gf.get("ok") else None
    out_sample = None
    if holdout and gf.get("ok"):
        scaled_hold = [{"id": r.get("id"), "gold": r.get("gold"), "order": r["order"],
                        "probs": lc._softmax_t(r["probs"], T)} for r in holdout]
        out_sample = _gate_apply(scaled_hold, gf["gate"]["conf"], gf["gate"]["margin"])
        out_sample["ece_before"] = lc.ece(holdout, bins=bins, temp=1.0)
        out_sample["ece_after"] = lc.ece(holdout, bins=bins, temp=T)
        out_sample["accuracy"] = lc.accuracy(holdout)
    recipe = {
        "title": title or slug,
        "mode": mode,
        "n": n_total,
        "n_calib": len(calib),
        "n_holdout": len(holdout),
        "temp": T,
        "ece_before": (tcv or {}).get("ece_before"),
        "ece_after": (tcv or {}).get("ece_after"),
        "aurc_before": (tcv or {}).get("aurc_before"),
        "aurc_after": (tcv or {}).get("aurc_after"),
        "accuracy": lc.accuracy(rows),
        "target_acc": target_acc, "min_coverage": min_coverage,
        "in_sample": in_sample,
        "out_of_sample": out_sample,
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
        L.append("- **闸门（拟合于校准后置信度，calib 半）** conf≥%.2f & margin≥%.2f" %
                 (g["gate"]["conf"], g["gate"]["margin"]))
        ins = r.get("in_sample") or {}
        L.append("  - calib 内（拟合集）：coverage=%.3f，auto_acc=%.4f（n_auto=%d）" %
                 (ins.get("coverage", 0), ins.get("auto_acc", 0), ins.get("auto_n", 0)))
        oos = r.get("out_of_sample")
        if oos:
            L.append("  - **holdout 样本外（诚实主指标）**：coverage=%.3f，auto_acc=%.4f，acc_all=%.4f，"
                     "ECE %.4f→%.4f（n=%d）" % (oos["coverage"], oos["auto_acc"], oos.get("accuracy", 0),
                                                oos.get("ece_before", 0), oos.get("ece_after", 0), oos["n"]))
        L.append("- 部署契约：`calib.policy=refit_required`，同域校准集必须重拟合 T（不可借用他域 T）；"
                 "闸门须在校准后置信度上应用。")
    else:
        L.append("- **闸门不可达**：%s" % g.get("reason"))
    L.append("\n> 说明：温度修 ECE 不改排序；服务覆盖/排序增益靠集成（多 dump 平均）。两个正交旋钮分别报告。")
    L.append(">\n> 诚实界线：ECE 为**折外(CV)**估计；闸门覆盖/精度默认给出 **holdout 样本外**数值（拟合在 calib 半），"
             "避免 in-sample 乐观。仍仅**同域**验证，跨域须各自域校准集重拟合。")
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
    ap.add_argument("--holdout-frac", type=float, default=0.5,
                    help="fraction held out for honest OOS gate evaluation (default 0.5; 0 disables split)")
    ap.add_argument("--title", default=None)
    ap.add_argument("--provenance", default=None)
    ap.add_argument("--slug", default="scenario")
    ap.add_argument("--out-config", default=None)
    ap.add_argument("--out-card", default=None)
    ap.add_argument("--out", default=None)
    a = ap.parse_args(argv)
    recipe = build_recipe(a.probs, mode=a.mode, target_acc=a.target_acc, min_coverage=a.min_coverage,
                          folds=a.folds, bins=a.bins, seed=a.seed, title=a.title,
                          provenance=a.provenance, slug=a.slug, holdout_frac=a.holdout_frac)
    if a.out_config and recipe.get("config"):
        with open(a.out_config, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps(recipe["config"], ensure_ascii=False, indent=2) + "\n")
    if a.out_card:
        with open(a.out_card, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(render_card(recipe))
    if a.out:
        with open(a.out, "w", encoding="utf-8") as fh:
            fh.write(json.dumps(recipe, ensure_ascii=False, indent=2) + "\n")
    oos = recipe.get("out_of_sample") or {}
    print(json.dumps({"temp": recipe["temp"], "ece_before": recipe["ece_before"],
                      "ece_after": recipe["ece_after"], "gate_ok": recipe["gate"].get("ok"),
                      "coverage": recipe["gate"].get("coverage"),
                      "oos_coverage": oos.get("coverage"), "oos_auto_acc": oos.get("auto_acc")},
                     ensure_ascii=False))
    return 0 if recipe.get("config") else 1


if __name__ == "__main__":
    sys.exit(main())
