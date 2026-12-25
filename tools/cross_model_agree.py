# -*- coding: utf-8 -*-
"""cross_model_agree — multi-model agreement + FP screen on constructed candidate sets.

Given ONE constructed candidate set (per-item metadata incl. an assumed label and a
noise proxy such as char_jaccard) and SEVERAL models' argmax probabilities on the
SAME items, report per model the false-positive rate (overall and by noise bucket),
and inter-model agreement per bucket (how many models flag an item as non-assumed).

The point: separate *model error* from *candidate label noise*. If several independent
models agree an item is "non-<label>", the candidate is likely genuinely related
(label noise), not a model weakness.

Pure stdlib; importing this module does NOT pull torch. Records are robustness screens,
NOT gold evaluation (`_NOT_gold=true`).

Usage:
  python -m yuejian_tools.cross_model_agree screen \
    --cands cands.jsonl --probs g25=p25.jsonl --probs g22=p22.jsonl \
    [--label-key assumed_relation] [--noise-key char_jaccard] [--thresholds 0.10] [--out r.json]
"""
import argparse
import json
import sys

DEFAULT_ORDER = ["supports", "refutes", "insufficient"]


def _load(path):
    rows = []
    with open(path, "r", encoding="utf-8-sig") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def argmax_label(probs, order=None):
    order = order or DEFAULT_ORDER
    if not probs:
        return None
    k = max(range(len(probs)), key=lambda i: probs[i])
    return order[k] if k < len(order) else str(k)


def _predictions(cands, probs_rows, order_default=DEFAULT_ORDER):
    """Return list of (pred, conf, margin) aligned to cands order."""
    # build id map if possible
    idmap = {}
    have_ids = all("id" in r for r in probs_rows)
    if have_ids:
        for r in probs_rows:
            idmap[str(r["id"])] = r
    use_id = have_ids and all(str(c.get("id")) in idmap for c in cands)
    out = []
    for i, c in enumerate(cands):
        if use_id:
            r = idmap[str(c.get("id"))]
        else:
            if i >= len(probs_rows):
                raise ValueError("probs rows (%d) shorter than cands (%d) and no id join" % (len(probs_rows), len(cands)))
            r = probs_rows[i]
        pr = r.get("probs") or []
        order = r.get("order") or order_default
        pred = argmax_label(pr, order)
        srt = sorted(pr, reverse=True)
        conf = srt[0] if srt else 0.0
        margin = (srt[0] - srt[1]) if len(srt) >= 2 else conf
        out.append((pred, conf, margin))
    return out


def _bucket_of(value, thresholds):
    """Return the single bucket name for a noise value (first threshold)."""
    t = thresholds[0]
    return ("le_%.2f" % t) if value <= t else ("gt_%.2f" % t)


def per_model(cands, model_preds, label_key="assumed_relation", noise_key="char_jaccard", thresholds=(0.10,)):
    n = len(cands)
    res = {"n": n, "fp": 0, "overall_fp_rate": None, "mean_conf": None,
           "by_noise": {}}
    for t in thresholds:
        res["by_noise"]["le_%.2f" % t] = {"n": 0, "fp": 0, "fp_rate": None}
        res["by_noise"]["gt_%.2f" % t] = {"n": 0, "fp": 0, "fp_rate": None}
    fp = 0
    conf_sum = 0.0
    for c, (pred, conf, margin) in zip(cands, model_preds):
        label = c.get(label_key, c.get("gold"))
        isfp = (label is not None and pred != label)
        fp += 1 if isfp else 0
        conf_sum += conf
        if noise_key and noise_key in c:
            b = _bucket_of(c[noise_key], thresholds)
            res["by_noise"][b]["n"] += 1
            res["by_noise"][b]["fp"] += 1 if isfp else 0
    res["fp"] = fp
    res["overall_fp_rate"] = round(fp / n, 4) if n else None
    res["mean_conf"] = round(conf_sum / n, 4) if n else None
    for b, v in res["by_noise"].items():
        v["fp_rate"] = round(v["fp"] / v["n"], 4) if v["n"] else None
    return res


def agreement(cands, per_model_preds, label_key="assumed_relation", noise_key="char_jaccard", thresholds=(0.10,)):
    """per_model_preds: dict name -> list of (pred, conf, margin) aligned to cands."""
    n = len(cands)
    names = list(per_model_preds.keys())
    # flag[i] = number of models whose pred != label
    flags = []
    for i, c in enumerate(cands):
        label = c.get(label_key, c.get("gold"))
        cnt = 0
        for nm in names:
            pred = per_model_preds[nm][i][0]
            if label is not None and pred != label:
                cnt += 1
        flags.append(cnt)

    def summarize(idx):
        m = len(idx)
        any_ = sum(1 for i in idx if flags[i] >= 1)
        ge2 = sum(1 for i in idx if flags[i] >= 2)
        all_ = sum(1 for i in idx if flags[i] == len(names))
        return {"n": m, "any_model_fp": any_, "ge2_model_fp": ge2, "all_model_fp": all_,
                "any_rate": round(any_ / m, 4) if m else None,
                "ge2_rate": round(ge2 / m, 4) if m else None,
                "all_rate": round(all_ / m, 4) if m else None}

    res = {"models": names, "n_models": len(names)}
    res["overall"] = summarize(list(range(n)))
    if noise_key:
        buckets = {}
        for i, c in enumerate(cands):
            if noise_key in c:
                b = _bucket_of(c[noise_key], thresholds)
                buckets.setdefault(b, []).append(i)
        res["by_noise"] = {b: summarize(idx) for b, idx in buckets.items()}
    else:
        res["by_noise"] = {}
    return res


def _decompose(cands, preds, target, label_key="assumed_relation", noise_key="char_jaccard",
               thresholds=(0.10,), consensus_min=2):
    """Split target model's FPs into label-noise (>=consensus_min OTHER models say non-label)
    vs genuine/target-specific (fewer others agree)."""
    names = list(preds.keys())
    others = [n for n in names if n != target]
    if target not in preds:
        return None
    n = len(cands)
    tp = preds[target]

    def is_fp(i):
        label = cands[i].get(label_key, cands[i].get("gold"))
        return label is not None and tp[i][0] != label

    def others_nonlabel(i):
        c = 0
        for nm in others:
            label = cands[i].get(label_key, cands[i].get("gold"))
            if label is not None and preds[nm][i][0] != label:
                c += 1
        return c

    def summarize(idx):
        fp = [i for i in idx if is_fp(i)]
        noise = [i for i in fp if others_nonlabel(i) >= consensus_min]
        genuine = [i for i in fp if others_nonlabel(i) < consensus_min]
        m = len(idx)
        return {"n": m, "target_fp": len(fp),
                "label_noise_fp": len(noise), "genuine_fp": len(genuine),
                "label_noise_share_of_fp": round(len(noise) / len(fp), 4) if fp else None,
                "genuine_rate": round(len(genuine) / m, 4) if m else None}

    res = {"target": target, "consensus_min": consensus_min,
           "assumption": "if >=%d other models judge an item non-<label>, treat target FP as candidate label noise" % consensus_min,
           "overall": summarize(list(range(n))), "by_noise": {}}
    if noise_key:
        buckets = {}
        for i, c in enumerate(cands):
            if noise_key in c:
                buckets.setdefault(_bucket_of(c[noise_key], thresholds), []).append(i)
        res["by_noise"] = {b: summarize(idx) for b, idx in buckets.items()}
    return res


def screen(cands, model_probs, label_key="assumed_relation", noise_key="char_jaccard", thresholds=(0.10,),
           target=None, consensus_min=2):
    """model_probs: dict name -> list-of-probs-rows."""
    preds = {}
    pm = {}
    for name, rows in model_probs.items():
        pr = _predictions(cands, rows)
        preds[name] = pr
        pm[name] = per_model(cands, pr, label_key=label_key, noise_key=noise_key, thresholds=thresholds)
    rep = {
        "n": len(cands),
        "models": list(model_probs.keys()),
        "per_model": pm,
        "agreement": agreement(cands, preds, label_key=label_key, noise_key=noise_key, thresholds=thresholds),
        "_NOT_gold": True,
        "note": "constructed candidates, ASSUMED labels -> multi-model robustness/agreement screen only, not a gold eval",
    }
    if target:
        rep["decomposition"] = _decompose(cands, preds, target, label_key=label_key,
                                          noise_key=noise_key, thresholds=thresholds,
                                          consensus_min=consensus_min)
    return rep


def main(argv=None):
    ap = argparse.ArgumentParser(prog="cross_model_agree", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("screen", help="per-model FP + inter-model agreement")
    s.add_argument("--cands", required=True)
    s.add_argument("--probs", action="append", required=True, help="name=path, repeatable")
    s.add_argument("--label-key", default="assumed_relation")
    s.add_argument("--noise-key", default="char_jaccard")
    s.add_argument("--thresholds", default="0.10")
    s.add_argument("--target", default=None, help="decompose this model's FPs into label-noise vs genuine")
    s.add_argument("--consensus-min", type=int, default=2, help=">=N other models agree => label noise")
    s.add_argument("--out", default=None)
    a = ap.parse_args(argv)
    if a.cmd == "screen":
        model_probs = {}
        for spec in a.probs:
            if "=" not in spec:
                raise SystemExit("--probs must be name=path, got %r" % spec)
            name, path = spec.split("=", 1)
            model_probs[name] = _load(path)
        th = tuple(float(x) for x in str(a.thresholds).split(",") if x.strip())
        rep = screen(_load(a.cands), model_probs, label_key=a.label_key,
                     noise_key=a.noise_key or None, thresholds=th,
                     target=a.target, consensus_min=a.consensus_min)
        if a.out:
            json.dump(rep, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        print(json.dumps(rep, ensure_ascii=False))
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
