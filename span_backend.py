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

__version__ = "0.6.0rc1"

QUESTION_DEFAULT = "以下主张是否被给定段落支持？"
PROMPT_PATH_DEFAULT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                   "examples", "span_w02", "prompt_qa_prompt_cn.txt")


def context_texts(sample):
    """Extract passage texts from a sample. Accepts `evidence` OR `context` (RAGTruth-style
    datasets use `context`); a sample with neither yields [""] (answer-only prediction). This
    prevents a sample that carries `context` only from silently being scored on EMPTY context."""
    ev = sample.get("evidence")
    if not ev:
        ev = sample.get("context")
    if isinstance(ev, str):
        ev = [ev]
    if not ev:
        return [""]
    return [e.get("text", "") if isinstance(e, dict) else str(e) for e in ev]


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


def answer_token_range(sequence_ids, offsets, answer_len):
    """Locate the answer (sequence 1) token range from a fast-tokenizer pair encoding.

    `sequence_ids[i]` is 0 (prompt), 1 (answer) or None (special). `offsets[i]` are code-point
    offsets of token i relative to its own sequence (for sequence-1 tokens that is the answer text).
    Returns dict{i0,i1,answer_offset,coverage_end,truncated} or None if there are no answer tokens.

    This replaces the fragile "tokenize the prompt alone and assume its length equals the
    in-pair prompt token count" heuristic, which broke on long prompts (truncation shifts the
    boundary -> offset drift) and on leading whitespace. Using sequence_ids is exact.
    """
    idx = [i for i, s in enumerate(sequence_ids) if s == 1]
    if not idx:
        return None
    i0, i1 = idx[0], idx[-1] + 1
    nonempty = [(int(offsets[i][0]), int(offsets[i][1])) for i in idx
                if int(offsets[i][1]) > int(offsets[i][0])]
    if not nonempty:
        return None
    starts = [s for s, _ in nonempty]
    ends = [e for _, e in nonempty]
    if max(ends) > answer_len:
        # tokenizer returned offsets in the combined prompt+answer coordinate space (rare):
        # normalise so character 0 == first scored answer char.
        answer_offset = min(starts)
        coverage_end = max(ends) - answer_offset
    else:
        # normal fast-tokenizer pair behaviour: sequence-1 offsets are already relative to `answer`
        # (0-based). Do NOT subtract the first token start -- that was the leading-whitespace offset bug.
        answer_offset = 0
        coverage_end = max(ends)
    coverage_end = max(0, min(answer_len, coverage_end))
    return {"i0": i0, "i1": i1, "answer_offset": answer_offset,
            "coverage_end": coverage_end, "truncated": coverage_end < answer_len}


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
                 question=QUESTION_DEFAULT, prompt_path=PROMPT_PATH_DEFAULT, min_prob=0.0,
                 positive_label=None):
        self.model_path = model_path
        self.revision = revision
        self.device = device
        self.max_length = max_length
        self.question = question
        self.prompt_path = prompt_path
        self.min_prob = min_prob
        self.positive_label = positive_label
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
        # W02: actually pass the requested revision to from_pretrained (was silently dropped).
        kw = {"revision": self.revision} if self.revision is not None else {}
        self._tok = AutoTokenizer.from_pretrained(self.model_path, **kw)
        self._model = (AutoModelForTokenClassification.from_pretrained(self.model_path, **kw)
                       .to(self.device).eval())
        with open(self.prompt_path, encoding="utf-8") as fh:
            self._prompt = fh.read()
        return self._model, self._tok

    POSITIVE_NAMES = {"hallucinated", "refuted", "refutes", "refute", "unsupported",
                      "not_supported", "not-supported", "contradict", "contradiction"}

    def _resolve_positive_label(self):
        """Explicit positive-label resolution (W02): never silently guess on a multi-label model."""
        if self.positive_label is not None:
            return int(self.positive_label)
        id2 = getattr(self._model.config, "id2label", {}) or {}
        hits = [int(k) for k, v in id2.items() if str(v).strip().lower() in self.POSITIVE_NAMES]
        if len(hits) == 1:
            return hits[0]
        raise RuntimeError("ambiguous positive label; id2label=%r; pass positive_label=" % (id2,))

    def label_map(self):
        id2 = getattr(getattr(self._model, "config", None), "id2label", {}) or {}
        return {"id2label": {int(k): v for k, v in id2.items()},
                "positive": self._resolve_positive_label()}

    def predict(self, sample):
        answer = sample.get("answer") or sample.get("text") or ""
        context = context_texts(sample)
        try:  # W02: model/tokenizer load is inside try so a load failure returns status=failed, not a crash
            if self._model is None:
                self._load()
            torch = self._torch
            pos = self._resolve_positive_label()
            question = sample.get("question") or self.question  # W02: honor per-sample question, don't override
            prompt = format_context(context, question, self._prompt)
            enc = self._tok(prompt, answer, truncation="only_first", max_length=self.max_length,
                            return_offsets_mapping=True, return_tensors="pt")
            offsets = enc["offset_mapping"][0].tolist()
            try:
                seqids = enc.sequence_ids(0)          # fast tokenizers: exact per-token sequence id
            except Exception:
                seqids = None
            feed = {"input_ids": enc["input_ids"].to(self.device),
                    "attention_mask": enc["attention_mask"].to(self.device)}
            with torch.no_grad():
                logits = self._model(**feed).logits[0]
                probs = torch.softmax(logits, dim=-1).cpu().tolist()
                preds = torch.argmax(logits, dim=-1).cpu().tolist()
        except Exception as exc:  # never fake a result
            return {"status": "failed", "reason": "%s: %s" % (type(exc).__name__, exc), "spans": []}

        if seqids is not None:
            boundary_method = "sequence_ids"
            rng = answer_token_range(seqids, offsets, len(answer))
            if rng is None:
                return {"status": "failed", "reason": "no answer tokens located via sequence_ids", "spans": []}
            i0, i1 = rng["i0"], rng["i1"]
            answer_offset, coverage_end, truncated = rng["answer_offset"], rng["coverage_end"], rng["truncated"]
        else:  # slow-tokenizer fallback: boundary heuristic — NOT assumed correct, reported + downgraded
            boundary_method = "heuristic"
            ctx_only = self._tok(prompt, add_special_tokens=True, return_tensors="pt")
            ast = ctx_only["input_ids"].shape[1]
            if ast < len(offsets) and offsets[ast][0] == offsets[ast][1]:
                ast += 1
            if ast >= len(offsets):
                return {"status": "failed", "reason": "cannot locate answer boundary", "spans": []}
            i0, i1 = ast, len(offsets)
            answer_offset = int(offsets[i0][0])
            ends = [int(offsets[i][1]) for i in range(i0, i1) if offsets[i][1] > offsets[i][0]] or [answer_offset]
            coverage_end = max(0, min(len(answer), max(ends) - answer_offset))
            truncated = coverage_end < len(answer)

        spans = merge_token_predictions(offsets[i0:i1], preds[i0:i1], probs[i0:i1],
                                        len(answer), answer_offset, pos)
        if self.min_prob > 0:
            spans = [s for s in spans if s["prob"] >= self.min_prob]
        for s in spans:
            s["text"] = answer[s["start"]:s["end"]]
        ok, problems = validate_spans(answer, spans)
        if not ok:
            return {"status": "failed", "reason": "invalid spans: " + "; ".join(problems[:3]), "spans": []}
        resolved = getattr(self._model.config, "_commit_hash", None)
        degraded = bool(truncated or boundary_method != "sequence_ids")  # heuristic boundary never "completed"
        return {"status": "partial" if degraded else "completed",
                "spans": spans, "model": os.path.basename(self.model_path.rstrip("/")),
                "revision": resolved or "unknown", "revision_requested": self.revision,
                "positive_label": pos, "boundary": boundary_method,
                "coverage": round(coverage_end / len(answer), 4) if answer else None,
                "truncated": truncated}


def char_span_prf(gold_rows, pred_map):
    """Character-level micro P/R/F1 with a fixed denominator over LABELED gold rows.

    gold_rows: [{id, answer, gold_spans:[[s,e],...]}]
    pred_map:  {id: {"status": "completed"|"partial"|"failed", "spans":[{start,end}]}}

    W02 label semantics:
      - gold_spans absent or null  -> gold label UNKNOWN: reported as `gold_unknown`, excluded from
        character P/R/F1 and from the clean-row FPR denominator (never silently treated as a clean row).
      - gold_spans == []           -> explicitly CLEAN (no span): counts toward clean-row FPR.
    Predictions: missing -> `unknown`; status=failed -> `failed`; neither is dropped from scoring (they
    contribute 0 to TP/FP; gold chars stay FN), and neither dilutes the clean-row FPR denominator.
    The clean-row false-alarm rate uses only clean rows that were actually SCORED (completed/partial),
    so failed/unknown clean rows no longer shrink the rate.
    """
    tp = fp = fn = 0
    unknown = failed = partial = gold_unknown = 0
    clean_rows = clean_scored = clean_false_alarm = 0
    per_source = {}

    def _st(src):
        return per_source.setdefault(src, {"gold": 0, "pred": 0, "tp": 0, "n": 0,
                                           "clean_rows": 0, "clean_scored": 0,
                                           "clean_false_alarm": 0, "gold_unknown": 0})
    for row in gold_rows:
        ans = row.get("answer") or row.get("text") or ""
        pid = row["id"]
        src = row.get("source", "na")
        st = _st(src)
        # distinguish missing/null (unknown label) from explicit [] (clean)
        if "gold_spans" not in row or row.get("gold_spans") is None:
            gold_unknown += 1
            st["gold_unknown"] += 1
            continue
        gold = set()
        for s, e in row.get("gold_spans") or []:
            gold.update(range(s, e))
        st["n"] += 1
        clean = not gold
        if clean:
            clean_rows += 1
            st["clean_rows"] += 1
        rec = pred_map.get(pid)
        pred = set()
        scored = False
        if rec is None:
            unknown += 1
        elif rec.get("status") == "failed":
            failed += 1
        else:
            bad = False
            for sp in rec.get("spans") or []:
                a, b = int(sp["start"]), int(sp["end"])
                if not (0 <= a < b <= len(ans)) or ("text" in sp and ans[a:b] != sp["text"]):
                    bad = True
                    break
                pred.update(range(a, b))
            if bad:
                failed += 1
                pred = set()
            else:
                scored = True
                if rec.get("status") == "partial":
                    partial += 1
        if clean and scored:
            clean_scored += 1
            st["clean_scored"] += 1
        t = len(gold & pred)
        tp += t
        fp += len(pred - gold)
        fn += len(gold - pred)
        if clean and pred:  # false alarm only possible on a scored clean row with a non-empty prediction
            clean_false_alarm += 1
            st["clean_false_alarm"] += 1
        st["gold"] += len(gold)
        st["pred"] += len(pred)
        st["tp"] += t
    p = tp / (tp + fp) if (tp + fp) else 0.0
    r = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * p * r / (p + r) if (p + r) else 0.0
    out = {"n_rows": len(gold_rows), "gold_unknown": gold_unknown,
           "unknown": unknown, "failed": failed, "partial": partial,
           "char_tp": tp, "char_fp": fp, "char_fn": fn,
           "precision": round(p, 4), "recall": round(r, 4), "f1": round(f1, 4),
           "clean_rows": clean_rows, "clean_scored": clean_scored,
           "clean_false_alarm_rows": clean_false_alarm,
           "clean_false_alarm_rate": round(clean_false_alarm / clean_scored, 4) if clean_scored else None,
           "per_source": {}}
    for src, st in per_source.items():
        sp = st["tp"] / st["pred"] if st["pred"] else 0.0
        sr = st["tp"] / st["gold"] if st["gold"] else 0.0
        sf = 2 * sp * sr / (sp + sr) if (sp + sr) else 0.0
        out["per_source"][src] = {"n": st["n"], "gold_chars": st["gold"], "pred_chars": st["pred"],
                                  "precision": round(sp, 4), "recall": round(sr, 4), "f1": round(sf, 4),
                                  "clean_rows": st["clean_rows"], "clean_scored": st["clean_scored"],
                                  "clean_false_alarm_rows": st["clean_false_alarm"],
                                  "gold_unknown": st["gold_unknown"]}
    return out


def load_preds(path):
    """Load prediction JSONL by id. W02: refuse duplicate ids instead of silently overwriting."""
    out = {}
    with open(path, encoding="utf-8-sig") as fh:  # tolerate a UTF-8 BOM (Windows/Excel exports)
        for lineno, line in enumerate(fh, 1):
            if not line.strip():
                continue
            r = json.loads(line)
            pid = r.get("id")
            if pid in out:
                raise ValueError("duplicate prediction id %r at line %d" % (pid, lineno))
            out[pid] = r
    return out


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
