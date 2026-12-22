"""Label-order resolution to prevent the r59 mismatch bug.

Two legal orderings exist in this project:
- g05 v4/v5 (deberta-v2 tristate): config.id2label is STALE; the true order is POSITIONAL
  [supports, refutes, insufficient].
- mDeBERTa-derived (q15/mixed, mnli-xnli): true order is by id2label NAMES
  {entailment->supports, neutral->insufficient, contradiction->refutes}.

`resolve_order(spec, model_dir)`:
- spec == "auto": read config.json id2label and map by recognized names when all three are
  recognised, else fall back to POSITIONAL.  WARNING: only use "auto" when the model's config
  id2label is TRUTHFUL. g05 v4/v5 have a STALE config (entail/neutral/contradiction) but a true
  POSITIONAL order, so auto would mis-resolve them -> pass the explicit positional order instead
  (the CLI default 'supports,refutes,insufficient' is correct for v4/v5).
- spec == "supports,refutes,insufficient" (or any 3 labels): explicit positional override.
"""
import json
from pathlib import Path

POSITIONAL = ("supports", "refutes", "insufficient")
_NAME_KEYS = (("entail", "supports"), ("neutral", "insufficient"), ("contradict", "refutes"))


def resolve(id2label):
    if not id2label:
        return POSITIONAL
    by_idx = {}
    for k, v in id2label.items():
        try:
            by_idx[int(k)] = str(v)
        except (TypeError, ValueError):
            return POSITIONAL
    if sorted(by_idx) != [0, 1, 2]:
        return POSITIONAL
    out = []
    for i in (0, 1, 2):
        s = by_idx[i].lower()
        hit = None
        for key, label in _NAME_KEYS:
            if key in s:
                hit = label
                break
        if hit is None:
            return POSITIONAL
        out.append(hit)
    return tuple(out) if sorted(out) == sorted(POSITIONAL) else POSITIONAL


def from_model_dir(model_dir):
    cfg = json.loads((Path(model_dir) / "config.json").read_text(encoding="utf-8-sig"))
    return resolve(cfg.get("id2label"))


def resolve_order(spec, model_dir=None):
    spec = (spec or "").strip()
    if spec.lower() == "auto":
        if model_dir is None:
            raise ValueError("--label-order auto requires a model dir")
        return from_model_dir(model_dir)
    parts = tuple(x.strip() for x in spec.split(",") if x.strip())
    if len(parts) != 3:
        raise ValueError("--label-order needs 3 comma-separated labels or 'auto'")
    return parts


def decode(order, probs, mode="argmax"):
    """Decode a probability vector to a label.

    mode="argmax"  -> three-class argmax over `order` (correct for tristate tasks).
    mode="binary"  -> restrict to supports vs refutes and take the larger; use for tasks where
                      `insufficient` is not an admissible answer.  Three-class argmax otherwise
                      under-scores models that occasionally emit insufficient (r148: g17 .8547
                      -> .8831 on official test; q15 .5474 -> .6991).
    """
    pairs = list(zip(order, probs))
    if mode == "binary":
        keep = [p for p in pairs if p[0] in ("supports", "refutes")]
        if len(keep) != 2:
            raise ValueError("binary decode needs both 'supports' and 'refutes' in order")
        return max(keep, key=lambda p: p[1])[0]
    if mode != "argmax":
        raise ValueError("mode must be 'argmax' or 'binary'")
    return max(pairs, key=lambda p: p[1])[0]
