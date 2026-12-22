"""Optional real span-localization backend (native hallucination span detector).

Wraps a HuggingFace **token-classification** model (e.g. `lettucedect-v2-mmbert-base`,
i.e. `ModernBertForTokenClassification`) and turns token predictions into character spans on the
ORIGINAL answer text, in **Unicode code point half-open** coordinates `[start, end)`.

Design rules (W02):
- torch/transformers are an OPTIONAL dependency: importing this module never imports them;
  `_load()` does it lazily so a CPU-only offline install still works.
- Spans always carry `text` and are validated: `answer[start:end] == text` (Python str indices are
  code points, so emoji/astral characters are handled natively, no UTF-16 offsets anywhere).
- No silent guessing: samples the model cannot process come back as `status="failed"` with a reason;
  a sample with no predicted span comes back as `status="completed", spans=[]` (that is a real answer,
  not an error).
- Merge rule: adjacent predicted positive tokens are merged when their character ranges touch
  (`start <= prev.end + 1`), matching the reference localizer used by the research line.

Metric (`char_span_prf`) is character-level micro precision/recall/F1 with a FIXED denominator:
every gold row counts, `unknown`/`failed` rows are reported separately and never silently dropped.
"""
import json
import os
from string import Template

__version__ = "0.5.11"

QUESTION_DEFAULT = "以下主张是否被给定段落支持？"
PROMPT_PATH_DEFAULT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                   "examples", "span_w02", "prompt_qa_prompt_cn.txt")


def format_context(context, question, template_text):
    ctx_block = "\n".join("段落 %d: %s" % (i + 1, p) for i, p in enumerate(context))
    return Template(template_text).substitute(question=question, num_passages=len(context), context=ctx_block)


def merge_token_predictions(offsets, preds, probs, answer_len, answer_offset, positive=1):
    """Token-level -> character spans on the answer text (half-open code point indices)."""
    spans, cur = [], None
    for i in range(len(preds)):
        ts, te = int(offsets[i][0]), int(offsets[i][1])
        if te <= ts:
            continue
        p = int(preds[i])
        prob = float(probs[i][positive]) if probs and len(probs[i]) > positive else 0.0
        rs, re = ts - answer_offset, te - answer_offset
        if p == positive:
            if cur is not None and rs <= cur[1] + 1:
                cur[1] = max(cur[1], re)
                cur[2] = min(cur[2], prob)
            else:
                if cur is not None:
                    spans.append(cur)
                cur = [rs, re, prob]
        elif cur is not None:
            spans.append(cur)
            cur = None
    if cur is not None:
        spans.append(cur)
    out = []
    for s, e, pr in spans:
        s, e = max(0, s), min(answer_len, e)
        if 0 <= s < e:
            out.append({"start": s, "end": e, "prob": round(pr, 4)})
    return out


def validate_spans(answer, spans):
    """Return (ok, problems). Spans must be dicts with int start/end inside [0,len(answer)] and start<end."""
    problems = []
    prev_end = -1
    for i, s in enumerate(spans):
        if not isinstance(s, dict):
            problems.append("span %d is not a dict" % i)
            continue
        a, b = s.get("start"), s.get("end")
        if not isinstance(a, int) or not isinstance(b, int):
            problems.append("span %d has non-int bounds" % i)
            continue
        if not (0 <= a < b <= len(answer)):
            problems.append("span %d out of range [%s,%s) for len %d" % (i, a, b, len(answer)))
            continue
        if "text" in s and answer[a:b] != s["text"]:
            problems.append("span %d text mismatch: answer[%d:%d]=%r != %r" % (i, a, b, answer[a:b], s["text"]))
        if a < prev_end:
            problems.append("span %d overlaps/unsorted (start %d < prev end %d)" % (i, a, prev_end))
        prev_end = b
    return (not problems), problems


class HFCharSpanBackend:
    """Native char-span backend. `predict(sample)` -> {status, spans:[{start,end,text,prob}], model, revision}."""

    def __init__(self, model_path, revision=None, device=None, max_length=4096,
                 question=QUESTION_DEFAULT, prompt_path=PROMPT_PATH_DEFAULT, min_prob=0.0):
        self.model_path = model_path
        self.revision = revision
        self.device = device
        self.max_length = max_length
        self.question = question
        self.prompt_path = prompt_path
        self.min_prob = min_prob
        self._tok = self._model = self._torch = None
        self._prompt = None

    def capabilities(self):
        return {"relation": False, "localization": True, "citation": False,
                "continuous_scores": True, "source": "local-hf-token-span"}

    def _load(self):
        import torch  # noqa: F401  (optional dependency, lazy)
        from transformers import AutoModelForTokenClassification, AutoTokenizer
        self._torch = torch
        self.device = self.device or ("cuda" if torch.cuda.is_available() else "cpu")
        self._tok = AutoTokenizer.from_pretrained(self.model_path)
        self._model = AutoModelForTokenClassification.from_pretrained(self.model_path).to(self.device).eval()
        with open(self.prompt_path, encoding="utf-8") as fh:
            self._prompt = fh.read()
        return self._model, self._tok

    def _label_of_positive(self):
        id2 = getattr(self._model.config, "id2label", {}) or {}
        for k, v in id2.items():
            if str(v).lower().startswith(("hallucinated", "1", "refutes")):
                return int(k)
        return 1

    def predict(self, sample):
        answer = sample.get("answer") or sample.get("text") or ""
        evidences = sample.get("evidence") or []
        if isinstance(evidences, str):
            evidences = [evidences]
        context = [e.get("text", "") if isinstance(e, dict) else str(e) for e in evidences] or [""]
        if self._model is None:
            self._load()
        torch = self._torch
        try:
            prompt = format_context(context, self.question, self._prompt)
            enc = self._tok(prompt, answer, truncation="only_first", max_length=self.max_length,
                            return_offsets_mapping=True, return_tensors="pt")
            offsets = enc.pop("offset_mapping")[0].tolist()
            ctx_only = self._tok(prompt, add_special_tokens=True, return_tensors="pt")
            ast = ctx_only["input_ids"].shape[1]
            if ast < len(offsets) and offsets[ast][0] == offsets[ast][1]:
                ast += 1
            feed = {"input_ids": enc["input_ids"].to(self.device),
                    "attention_mask": enc["attention_mask"].to(self.device)}
            with torch.no_grad():
                logits = self._model(**feed).logits[0]
                probs = torch.softmax(logits, dim=-1).cpu().tolist()
                preds = torch.argmax(logits, dim=-1).cpu().tolist()
        except Exception as exc:  # never fake a result
            return {"status": "failed", "reason": "%s: %s" % (type(exc).__name__, exc), "spans": []}
        answer_offset = int(offsets[ast][0]) if ast < len(offsets) else 0
        pos = self._label_of_positive()
        spans = merge_token_predictions(offsets[ast:], preds[ast:], probs[ast:], len(answer), answer_offset, pos)
        if self.min_prob > 0:
            spans = [s for s in spans if s["prob"] >= self.min_prob]
        for s in spans:
            s["text"] = answer[s["start"]:s["end"]]
        ok, problems = validate_spans(answer, spans)
        if not ok:
            return {"status": "failed", "reason": "invalid spans: " + "; ".join(problems[:3]), "spans": []}
        return {"status": "completed", "spans": spans, "model": os.path.basename(self.model_path.rstrip("/")),
                "revision": self.revision}


def char_span_prf(gold_rows, pred_map):
    """Character-level micro P/R/F1 with a fixed denominator (all gold rows).

    gold_rows: [{id, answer, gold_spans:[[s,e],...]}]
    pred_map:  {id: {"status": "completed"|"failed", "spans":[{start,end}]}}
    Rows without a prediction -> unknown (reported), failed -> failed (reported); neither is dropped
    from the reported denominator, but they contribute 0 to TP/FP (gold chars stay as FN).
    """
    tp = fp = fn = 0
    unknown = failed = 0
    clean_rows = clean_false_alarm = 0
    per_source = {}
    for row in gold_rows:
        ans = row.get("answer") or row.get("text") or ""
        gold = set()
        for s, e in (row.get("gold_spans") or []):
            gold.update(range(s, e))
        pid = row["id"]
        src = row.get("source", "na")
        st = per_source.setdefault(src, {"gold": 0, "pred": 0, "tp": 0, "n": 0, "clean_rows": 0, "clean_false_alarm": 0})
        st["n"] += 1
        if not gold:
            clean_rows += 1
            st["clean_rows"] += 1
        rec = pred_map.get(pid)
        if rec is None:
            unknown += 1
            pred = set()
        elif rec.get("status") == "failed":
            failed += 1
            pred = set()
        else:
            pred = set()
            for sp in rec.get("spans") or []:
                a, b = int(sp["start"]), int(sp["end"])
                problems = []
                if not (0 <= a < b <= len(ans)):
                    problems.append("oob")
                elif "text" in sp and ans[a:b] != sp["text"]:
                    problems.append("text_mismatch")
                if problems:
                    failed += 1
                    pred = set()
                    break
                pred.update(range(a, b))
        t = len(gold & pred)
        tp += t
        fp += len(pred - gold)
        fn += len(gold - pred)
        if not gold and pred:
            clean_false_alarm += 1
            st["clean_false_alarm"] += 1
        st["gold"] += len(gold)
        st["pred"] += len(pred)
        st["tp"] += t
    p = tp / (tp + fp) if (tp + fp) else 0.0
    r = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * p * r / (p + r) if (p + r) else 0.0
    out = {"n_rows": len(gold_rows), "unknown": unknown, "failed": failed,
           "char_tp": tp, "char_fp": fp, "char_fn": fn,
           "precision": round(p, 4), "recall": round(r, 4), "f1": round(f1, 4),
           "clean_rows": clean_rows, "clean_false_alarm_rows": clean_false_alarm,
           "clean_false_alarm_rate": round(clean_false_alarm / clean_rows, 4) if clean_rows else None,
           "per_source": {}}
    for src, st in per_source.items():
        sp = st["tp"] / st["pred"] if st["pred"] else 0.0
        sr = st["tp"] / st["gold"] if st["gold"] else 0.0
        sf = 2 * sp * sr / (sp + sr) if (sp + sr) else 0.0
        out["per_source"][src] = {"n": st["n"], "gold_chars": st["gold"], "pred_chars": st["pred"],
                                  "precision": round(sp, 4), "recall": round(sr, 4), "f1": round(sf, 4),
                                  "clean_rows": st["clean_rows"], "clean_false_alarm_rows": st["clean_false_alarm"]}
    return out


def load_preds(path):
    with open(path, encoding="utf-8") as fh:
        return {r["id"]: r for r in (json.loads(l) for l in fh if l.strip())}


def find_examples_root(*hints):
    """Locate the example-data root for both a source checkout and an installed wheel.

    Order: explicit hints -> $YUEJIAN_EXAMPLES -> <pkg>/data (shipped in the wheel) ->
    <pkg parent>/examples (source checkout) -> ./examples -> ./.
    A candidate only counts if it actually holds example data (`span_w02/` or `v7_pairwise/`),
    so an unrelated `data/` directory can never shadow the real one. Returns "" if none is usable.
    """
    cands = [h for h in hints if h]
    env = os.environ.get("YUEJIAN_EXAMPLES")
    if env:
        cands.append(env)
    here = os.path.dirname(os.path.abspath(__file__))
    cands.append(os.path.join(here, "data"))
    cands.append(os.path.join(here, "yuejian_tools", "data"))  # installed wheel layout
    cands.append(os.path.join(os.path.dirname(here), "examples"))
    cands.append(os.path.join(os.getcwd(), "examples"))
    cands.append(os.getcwd())
    for c in cands:
        if c and os.path.isdir(c) and (os.path.isdir(os.path.join(c, "span_w02"))
                                       or os.path.isdir(os.path.join(c, "v7_pairwise"))):
            return c
    return ""
