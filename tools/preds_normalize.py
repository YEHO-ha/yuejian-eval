"""Model-output adapter: normalize heterogeneous prediction JSONL into {id, predicted, gold}.

Different tools consume different shapes:
  - probability dumps {id, order, probs, gold?}      (compare_models / aggregate / stratified_eval)
  - decoded rows      {id, predicted, gold}          (version_regression)
  - plain labels      {id, relation|label, gold?}    (human / API outputs)

This adapter turns ANY of them into the canonical {id, predicted, gold, [conf, margin]} so a single
model's raw output can feed any downstream tool without hand-written argmax/阈值 conversions.
Decoding mirrors tools/compare_models exactly (reuses _rank/_binarize/_prior/_temperature) so the
口径 cannot drift between the adapter and compare_models.

Modes: argmax (default) | binary (supports vs refutes renormalised) | abstain (argmax, but
'predicted'='abstain' when conf<conf_min or margin<margin_min).

    python -m yuejian_tools.preds_normalize --in probs.jsonl --out preds.jsonl [--mode argmax]
"""
import argparse
import json

LABELS = ("supports", "refutes", "insufficient")

try:  # installed package: yuejian_tools.preds_normalize -> .compare_models
    from .compare_models import _rank, _binarize, _prior, _temperature
except ImportError:  # source checkout / unittest discover
    try:
        from tools.compare_models import _rank, _binarize, _prior, _temperature
    except ImportError:  # direct script run
        from compare_models import _rank, _binarize, _prior, _temperature


def decode_row(row, mode="argmax", conf_min=0.0, margin_min=0.0, priors=None, tau=0.0, temp=1.0):
    """Return {id, predicted, gold[, conf, margin]} from any supported prediction row shape."""
    rid = row.get("id")
    gold = row.get("gold")
    if row.get("predicted") is not None:
        return {"id": rid, "predicted": row["predicted"], "gold": gold}
    if row.get("relation") is not None or row.get("label") is not None:
        return {"id": rid, "predicted": row.get("relation") or row.get("label"), "gold": gold}
    order, probs = row.get("order"), row.get("probs")
    if not order or not probs:
        return {"id": rid, "predicted": None, "gold": gold}
    if mode == "binary":
        order, probs = _binarize(order, probs)
        if order is None:
            return {"id": rid, "predicted": None, "gold": gold, "error": "binary_requires_sup_ref"}
    order, probs = _prior(order, probs, priors, tau)
    order, probs = _temperature(order, probs, temp)
    rk = _rank(order, probs)
    top, c = rk[0][0], rk[0][1]
    m = c - (rk[1][1] if len(rk) > 1 else 0.0)
    pred = top
    if mode == "abstain" and (c < conf_min or m < margin_min):
        pred = "abstain"
    return {"id": rid, "predicted": pred, "gold": gold, "conf": round(c, 6), "margin": round(m, 6)}


def normalize(rows, **kw):
    return [decode_row(r, **kw) for r in rows]


def _load(path):
    with open(path, encoding="utf-8-sig") as fh:
        return [json.loads(l) for l in fh if l.strip()]


def main(argv=None):
    ap = argparse.ArgumentParser(description="Normalize model outputs (probs/label/predicted) -> {id,predicted,gold}.")
    ap.add_argument("--in", dest="inp", required=True)
    ap.add_argument("--out")
    ap.add_argument("--mode", default="argmax", choices=["argmax", "binary", "abstain"])
    ap.add_argument("--conf", type=float, default=0.0, help="abstain: minimum top prob")
    ap.add_argument("--margin", type=float, default=0.0, help="abstain: minimum top-2 margin")
    a = ap.parse_args(argv)
    rows = normalize(_load(a.inp), mode=a.mode, conf_min=a.conf, margin_min=a.margin)
    n_dec = sum(1 for r in rows if r["predicted"] is not None)
    print(json.dumps({"n": len(rows), "decoded": n_dec, "undecoded": len(rows) - n_dec,
                      "mode": a.mode, "sample": rows[:3]}, ensure_ascii=False, indent=2))
    if a.out:
        with open(a.out, "w", encoding="utf-8") as fh:
            for r in rows:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
