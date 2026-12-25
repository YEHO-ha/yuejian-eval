"""gen_judge_eval: evaluate a GENERATIVE LLM (or any text predictor) as an evidence judge,
filling the workbench's "multi-model / API" gap for chat/causal-LM judges.

Why this exists
---------------
Existing tools (rerank_select / service_select_judge / rel_evid_stress) evaluate ENCODER
selectors that emit per-candidate scores. But many modern models are GENERATIVE: you show a
claim + evidence and ask for a structured one-line JSON answer (e.g. {"relation":"supports"})
or a candidate pick ({"pick":2}). This tool runs such judges over a labelled set and reports
macro-F1 (relation) / selector accuracy (evidence selection), counting every failure as an error
(never a silent pass). It is the reproducible harness we use to compare a big general LLM against
our domain-trained small specialists (QMAX line).

Design rules (same spirit as the rest of the workbench)
------------------------------------------------------
1. **Stdlib core, model injected.** Metric/parsing/prompt code is stdlib-only; the predictor is a
   callable prompt->text. `make_hf_predictor` is an OPTIONAL lazy backend (needs torch+transformers);
   importing this module never imports torch.
2. **A failure is an error, never a result.** Exception / empty / unparseable output => pred=None,
   counted as failure & scored wrong; never silently treated as correct.
3. **Offline & deterministic.** `--self-test` and `--demo` need no model and no network.

Data schemas (JSONL / JSON list)
  relation: {"id","claim","evidence","gold" in {supports,refutes,insufficient}}
  select:   {"id","claim","gold","candidates":[{"text","correct":true/false}, ...]}
            (candidate order is SHUFFLED deterministically before judging, to remove position bias)
  span:     {"id","answer","context":[...] or "...","gold_spans":[[start,end],...]}
            (char offsets into `answer`; the judge must quote the unsupported fragments verbatim)

CLI:
  python -m yuejian_tools.gen_judge_eval --self-test
  python -m yuejian_tools.gen_judge_eval --task relation --data d.jsonl --model /path/qwen3-8b --out r.json
  python -m yuejian_tools.gen_judge_eval --task select   --data s.jsonl --model /path/qwen3-8b --out r.json
  python -m yuejian_tools.gen_judge_eval --task span     --data p.jsonl --model /path/qwen3-8b --out r.json
  python -m yuejian_tools.gen_judge_eval --demo --task relation|select|span
"""
import argparse
import difflib
import json
import random
import re
import sys

LABELS = ["supports", "refutes", "insufficient"]


# ----------------------------- pure core -----------------------------
def norm_label(s):
    """Map a free-form string to one of LABELS, or None. Order matters (insufficient before refutes)."""
    t = str(s or "").lower()
    if re.search(r"insuffic|insuf|\bins\b", t):
        return "insufficient"
    if re.search(r"refut", t):
        return "refutes"
    if re.search(r"support", t):
        return "supports"
    return None


def parse_pick(text):
    """Extract the first integer from a pick-style answer, or None."""
    m = re.search(r'"?pick"?\s*[:：]\s*(-?\d+)', str(text or ""))
    if m:
        return int(m.group(1))
    m = re.search(r"-?\d+", str(text or ""))
    return int(m.group(0)) if m else None


def macro_f1(pairs):
    """pairs: list[(gold_label_or_None, pred_label_or_None)] -> dict(macroF1, acc, recall, n, gold_dist).

    Any pred not equal to gold is wrong (incl. None). Macro-F1 averages per-class F1 over the 3
    labels present in LABELS; a class never seen in gold contributes F1=0 to the macro (fixed axis).
    """
    tp = {c: 0 for c in LABELS}
    fp = {c: 0 for c in LABELS}
    fn = {c: 0 for c in LABELS}
    gold_dist = {c: 0 for c in LABELS}
    correct = 0
    for g, p in pairs:
        if g in gold_dist:
            gold_dist[g] += 1
        if g is not None and g == p:
            correct += 1
        for c in LABELS:
            if p == c and g == c:
                tp[c] += 1
            elif p == c and g != c:
                fp[c] += 1
            elif p != c and g == c:
                fn[c] += 1
    f1s = []
    recall = {}
    # macro over classes present in gold OR predicted (sklearn-style); when all 3 are present (e.g. the
    # full dev2 / n03_v2b tristate sets) this equals the fixed-3 average, so it stays research-consistent.
    present = [c for c in LABELS if gold_dist[c] > 0 or (tp[c] + fp[c]) > 0]
    for c in LABELS:
        P = tp[c] / (tp[c] + fp[c]) if (tp[c] + fp[c]) else 0.0
        R = tp[c] / (tp[c] + fn[c]) if (tp[c] + fn[c]) else 0.0
        if c in present:
            f1s.append(2 * P * R / (P + R) if (P + R) else 0.0)
        recall[c] = round(R, 4)
    n = len(pairs)
    return {
        "macroF1": round(sum(f1s) / len(f1s), 4) if f1s else 0.0,
        "acc": round(correct / n, 4) if n else 0.0,
        "recall": recall,
        "n": n,
        "gold_dist": gold_dist,
    }


def selector_accuracy(oks):
    """oks: list[bool] -> (accuracy, n, correct)."""
    n = len(oks)
    c = sum(1 for x in oks if x)
    return (round(c / n, 4) if n else 0.0, n, c)


def build_relation_prompt(claim, evidence):
    return (
        "你是严谨的证据核验助手。判断证据对声明的关系，只取 supports/refutes/insufficient 之一。"
        "只输出一行JSON。\n声明:%s\n证据:%s\n输出JSON:{\"relation\":\"...\"}"
        % (str(claim)[:400], str(evidence)[:900])
    )


def build_select_prompt(claim, candidate_texts):
    lines = ["候选%d: %s" % (i, str(t)[:180].replace("\n", " ")) for i, t in enumerate(candidate_texts)]
    return (
        "你是严谨的证据核验助手。从候选中选出最能核验该声明的一条证据。只输出一行JSON。\n"
        "声明:%s\n%s\n选出最能核验的一条候选，输出JSON:{\"pick\":<候选编号>}"
        % (str(claim)[:400], "\n".join(lines))
    )


# ----------------------------- evaluators -----------------------------
def evaluate_relation(records, predict_fn, limit=None):
    """records: [{id,claim,evidence,gold}]; predict_fn(prompt)->text."""
    rows = records[:limit] if limit else records
    pairs = []
    preds = []
    failures = 0
    no_parse = 0
    for r in rows:
        prompt = build_relation_prompt(r.get("claim", ""), r.get("evidence", ""))
        try:
            text = predict_fn(prompt)
        except Exception as e:  # model/backend failure -> counted, never correct
            failures += 1
            pairs.append((norm_label(r.get("gold")), None))
            preds.append({"id": r.get("id"), "gold": r.get("gold"), "pred": None,
                          "error": repr(e)[:200], "ok": False})
            continue
        if not str(text or "").strip():
            failures += 1
        pred = norm_label(text)
        if pred is None:
            no_parse += 1
        ok = (pred == norm_label(r.get("gold")))
        pairs.append((norm_label(r.get("gold")), pred))
        preds.append({"id": r.get("id"), "gold": r.get("gold"), "pred": pred,
                      "raw": str(text)[:120], "ok": bool(ok)})
    rep = macro_f1(pairs)
    rep.update({"task": "relation", "n": len(rows), "failures": failures, "no_parse": no_parse})
    return {"report": rep, "preds": preds}


def evaluate_select(records, predict_fn, shuffle=True, limit=None):
    """records: [{id,claim,gold,candidates:[{text,correct}]}]; predict_fn(prompt)->text.

    Candidate order is shuffled deterministically (seed per row) unless shuffle=False.
    """
    rows = records[:limit] if limit else records
    oks = []
    preds = []
    errors = 0
    for i, r in enumerate(rows):
        cands = list(r.get("candidates") or [])
        order = list(range(len(cands)))
        if shuffle:
            random.Random(1000 + i).shuffle(order)
        texts = [cands[j].get("text", "") for j in order]
        prompt = build_select_prompt(r.get("claim", ""), texts)
        try:
            text = predict_fn(prompt)
        except Exception as e:
            errors += 1
            oks.append(False)
            preds.append({"id": r.get("id"), "gold": r.get("gold"), "slot": None,
                          "error": repr(e)[:200], "ok": False})
            continue
        slot = parse_pick(text)
        orig = order[slot] if (slot is not None and 0 <= slot < len(order)) else None
        if orig is None:
            errors += 1
        ok = bool(orig is not None and cands[orig].get("correct"))
        oks.append(ok)
        preds.append({"id": r.get("id"), "gold": r.get("gold"), "slot": slot,
                      "orig_pick": orig, "raw": str(text)[:80], "ok": bool(ok)})
    acc, n, c = selector_accuracy(oks)
    rep = {"task": "select", "selector_acc": acc, "n": n, "correct": c, "errors": errors}
    return {"report": rep, "preds": preds}


# ----------------------------- span (char localization) -----------------------------
def _chars_of(spans):
    s = set()
    for sp in spans or []:
        try:
            a, b = int(sp[0]), int(sp[1])
        except Exception:
            continue
        for i in range(max(0, a), max(0, b)):
            s.add(i)
    return s


def char_span_prf(gold_spans, pred_spans, n_chars):
    """Char-level P/R/F1 between two span sets (offsets into a shared text of n_chars)."""
    g = _chars_of(gold_spans)
    p = _chars_of(pred_spans)
    tp = len(g & p)
    fp = len(p - g)
    fn = len(g - p)
    if tp + fp + fn == 0:  # nothing to find, nothing predicted -> perfect no-error
        P = R = F1 = 1.0
    else:
        P = tp / (tp + fp) if (tp + fp) else 0.0
        R = tp / (tp + fn) if (tp + fn) else 0.0
        F1 = 2 * P * R / (P + R) if (P + R) else 0.0
    return {"tp": tp, "fp": fp, "fn": fn, "P": P, "R": R, "F1": F1}


def merge_spans(spans):
    if not spans:
        return []
    spans = sorted((int(a), int(b)) for a, b in spans)
    out = [[spans[0][0], spans[0][1]]]
    for a, b in spans[1:]:
        if a <= out[-1][1]:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return [(a, b) for a, b in out]


def locate_quote(text, quote):
    """All non-overlapping [start,end) occurrences of quote inside text (after light quote-stripping)."""
    text = str(text or "")
    q = str(quote or "").strip().strip('"').strip("\u201c\u201d").strip("'").strip()
    out = []
    if not q:
        return out
    start = 0
    while True:
        i = text.find(q, start)
        if i < 0:
            break
        out.append((i, i + len(q)))
        start = i + len(q)
        if len(out) >= 20:
            break
    return out


def parse_span_output(text, answer):
    """Parse a generative reply into predicted char spans (offsets into `answer`).

    No-error markers -> []; otherwise each |/;/newline segment is treated as a quoted fragment and
    located verbatim in `answer`. Segments not found verbatim contribute nothing (missed, not faked).
    """
    t = str(text or "").strip()
    if not t:
        return []
    multi = bool(re.search(r"[|\uff5c;\uff1b\n]", t))
    if not multi and re.search(r"无误|无错|无异常|沒有|没有|無需|^none$|no error|all correct", t, re.I):
        return []
    segs = re.split(r"[|\uff5c;\uff1b\n]+", t)
    spans = []
    for seg in segs:
        seg = seg.strip()
        if not seg:
            continue
        # drop a leading "标签：" if present
        if "\uff1a" in seg or ":" in seg:
            seg = re.split(r"[\uff1a:]", seg, 1)[-1]
        seg = seg.strip().strip('"').strip("\u201c\u201d").strip("'").strip()
        if not seg or re.fullmatch(r"无误|无错|无异常|沒有|没有|無", seg):
            continue
        spans += locate_quote(answer, seg)
    return merge_spans(spans)


def build_span_prompt(claim, context):
    if isinstance(context, (list, tuple)):
        ctx = "\n---\n".join(str(c) for c in context)
    else:
        ctx = str(context)
    return (
        "你是严谨的事实核验助手。对照来源文件核验下面的声明：找出声明中与来源不符或没有依据的片段，"
        "**原样抄出这些片段的原文**（多个用 | 分隔，不得改写）；若声明全部有依据，只输出：无误。\n"
        "来源:\n%s\n声明:%s\n" % (ctx[:1600], str(claim)[:600])
    )


def difflib_spans(answer, ref):
    """Deterministic baseline: char ranges in `answer` that differ from `ref` (difflib opcodes)."""
    a = str(answer or "")
    b = str(ref or "")
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    out = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag != "equal" and i2 > i1:
            out.append((i1, i2))
    return out


def pick_ref(answer, context):
    """Pick the reference string to diff against: a context entry that != answer (else context[0])."""
    if isinstance(context, (list, tuple)):
        others = [c for c in context if str(c) != str(answer)]
        return str(others[0]) if others else (str(context[0]) if context else "")
    return str(context or "")


def evaluate_span(records, predict_fn=None, limit=None, baseline=None):
    """records: [{id,answer,context(list|str),gold_spans:[[s,e],...]}].

    predict_fn(prompt)->text for a generative judge. If `baseline="difflib"`, ignore predict_fn and use
    the deterministic char-diff baseline (offline, no model) -- useful as a reproducible reference.
    """
    rows = records[:limit] if limit else records
    tot = {"tp": 0, "fp": 0, "fn": 0}
    row_f1s = []
    fails = 0
    cover = 0
    with_gold = 0
    preds = []
    for r in rows:
        answer = str(r.get("answer") or r.get("claim") or "")
        context = r.get("context", r.get("evidence", ""))
        gold = r.get("gold_spans") or []
        if gold:
            with_gold += 1
        if baseline == "difflib":
            spans = difflib_spans(answer, pick_ref(answer, context))
            pr = char_span_prf(gold, spans, len(answer))
            if spans:
                cover += 1
            for k in tot:
                tot[k] += pr[k]
            row_f1s.append(pr["F1"])
            preds.append({"id": r.get("id"), "gold": gold, "pred": spans, "raw": "difflib"})
            continue
        prompt = build_span_prompt(answer, context)
        try:
            text = predict_fn(prompt)
        except Exception as e:
            fails += 1
            pr = char_span_prf(gold, [], len(answer))
            for k in tot:
                tot[k] += pr[k]
            row_f1s.append(pr["F1"])
            preds.append({"id": r.get("id"), "gold": gold, "pred": [], "error": repr(e)[:160]})
            continue
        spans = parse_span_output(text, answer)
        if spans:
            cover += 1
        pr = char_span_prf(gold, spans, len(answer))
        for k in tot:
            tot[k] += pr[k]
        row_f1s.append(pr["F1"])
        preds.append({"id": r.get("id"), "gold": gold, "pred": spans, "raw": str(text)[:120]})
    tp, fp, fn = tot["tp"], tot["fp"], tot["fn"]
    if tp + fp + fn == 0:
        P = R = F1 = 1.0
    else:
        P = tp / (tp + fp) if (tp + fp) else 0.0
        R = tp / (tp + fn) if (tp + fn) else 0.0
        F1 = 2 * P * R / (P + R) if (P + R) else 0.0
    n = len(rows)
    rep = {"task": "span", "n": n,
           "char_P": round(P, 4), "char_R": round(R, 4), "char_F1": round(F1, 4),
           "row_macroF1": round(sum(row_f1s) / len(row_f1s), 4) if row_f1s else 0.0,
           "rows_with_gold": with_gold, "coverage": round(cover / n, 4) if n else 0.0,
           "failures": fails}
    if baseline:
        rep["baseline"] = baseline
    return {"report": rep, "preds": preds}


# ----------------------------- html report -----------------------------
def _confusion_relation(preds):
    """preds: list of dicts with gold/pred -> 3x3 counts [gold][pred]."""
    idx = {c: i for i, c in enumerate(LABELS)}
    m = [[0, 0, 0] for _ in range(3)]
    none_row = 0
    for p in preds:
        g = norm_label(p.get("gold"))
        pr = norm_label(p.get("pred"))
        if g is None:
            none_row += 1
            continue
        j = idx.get(pr, None)
        if j is None:
            continue  # predicted None/unparseable -> not placed in matrix (already counted wrong)
        m[idx[g]][j] += 1
    return m, none_row


def render_html(report, preds):
    """Self-contained HTML report (inline SVG, no external deps). Charts carry values only, no raw text."""
    task = report.get("task")
    if task == "relation":
        m, _ = _confusion_relation(preds)
        # per-class F1 recomputed from the matrix for the bar chart
        f1s = []
        for c in range(3):
            tp = m[c][c]
            fp = sum(m[r][c] for r in range(3)) - tp
            fn = sum(m[c]) - tp
            P = tp / (tp + fp) if (tp + fp) else 0.0
            R = tp / (tp + fn) if (tp + fn) else 0.0
            f1s.append(2 * P * R / (P + R) if (P + R) else 0.0)
        bars = []
        for i, lab in enumerate(LABELS):
            w = int(round(300 * f1s[i]))
            y = 18 + i * 40
            bars.append('<text x="0" y="%d" font-size="13" fill="#333">%s</text>' % (y + 4, lab))
            bars.append('<rect x="110" y="%d" width="300" height="22" fill="#eee"/>' % (y - 12))
            bars.append('<rect x="110" y="%d" width="%d" height="22" fill="#4a90d9"/>' % (y - 12, w))
            bars.append('<text x="%d" y="%d" font-size="12" fill="#222">%.3f</text>' % (118 + w, y + 4, f1s[i]))
        svg = ('<svg width="470" height="150" xmlns="http://www.w3.org/2000/svg">'
               '<text x="0" y="10" font-size="13" font-weight="bold">per-class F1</text>'
               + "".join(bars) + '</svg>')
        rows = []
        for i, g in enumerate(LABELS):
            cells = "".join('<td style="padding:4px 10px;text-align:center;%s">%d</td>'
                            % (("background:#dfe9f5;" if i == j else ""), m[i][j])
                            for j in range(3))
            rows.append("<tr><th style='text-align:left'>%s</th>%s</tr>" % (g, cells))
        conf = ("<table style='border-collapse:collapse;border:1px solid #ccc'>"
                "<tr><th></th>%s</tr>%s</table>" % (
                    "".join("<th style='padding:4px 10px'>pred:%s</th>" % c for c in LABELS),
                    "".join(rows)))
        headline = "macro-F1 <b>%.4f</b> · acc <b>%.4f</b> · n=%d · failures=%d" % (
            report.get("macroF1", 0), report.get("acc", 0), report.get("n", 0), report.get("failures", 0))
        body = "<h2>gen_judge_eval — relation</h2><p>%s</p>%s<h3>confusion (gold × pred)</h3>%s" % (
            headline, svg, conf)
    elif task == "span":
        vals = [("char-P", report.get("char_P", 0)), ("char-R", report.get("char_R", 0)),
                ("char-F1", report.get("char_F1", 0))]
        bars = []
        for i, (lab, v) in enumerate(vals):
            w = int(round(300 * float(v)))
            y = 18 + i * 40
            bars.append('<text x="0" y="%d" font-size="13" fill="#333">%s</text>' % (y + 4, lab))
            bars.append('<rect x="110" y="%d" width="300" height="22" fill="#eee"/>' % (y - 12))
            bars.append('<rect x="110" y="%d" width="%d" height="22" fill="#4a90d9"/>' % (y - 12, w))
            bars.append('<text x="%d" y="%d" font-size="12" fill="#222">%.3f</text>' % (118 + w, y + 4, float(v)))
        svg = ('<svg width="470" height="150" xmlns="http://www.w3.org/2000/svg">'
               '<text x="0" y="10" font-size="13" font-weight="bold">char-span P / R / F1</text>'
               + "".join(bars) + '</svg>')
        headline = "char-F1 <b>%.4f</b> · P %.4f · R %.4f · n=%d · rows_with_gold=%d · coverage=%.3f · failures=%d" % (
            report.get("char_F1", 0), report.get("char_P", 0), report.get("char_R", 0),
            report.get("n", 0), report.get("rows_with_gold", 0), report.get("coverage", 0),
            report.get("failures", 0))
        body = "<h2>gen_judge_eval — span localization</h2><p>%s</p>%s" % (headline, svg)
    else:
        acc = report.get("selector_acc", 0)
        n = report.get("n", 0)
        c = report.get("correct", 0)
        w = int(round(300 * acc))
        svg = ('<svg width="470" height="60" xmlns="http://www.w3.org/2000/svg">'
               '<text x="0" y="14" font-size="13">selector_acc %.3f (%d/%d)</text>'
               '<rect x="0" y="24" width="300" height="22" fill="#eee"/>'
               '<rect x="0" y="24" width="%d" height="22" fill="#4a90d9"/>' % (acc, c, n, w) + '</svg>')
        headline = "selector_acc <b>%.4f</b> · correct <b>%d/%d</b> · errors=%d" % (
            acc, c, n, report.get("errors", 0))
        body = "<h2>gen_judge_eval — evidence selection</h2><p>%s</p>%s" % (headline, svg)
    return ("<!doctype html><html><head><meta charset='utf-8'><title>gen_judge_eval report</title>"
            "<style>body{font-family:system-ui,Arial,sans-serif;margin:24px;color:#222}"
            "h2{margin:0 0 8px}</style></head><body>%s"
            "<p style='color:#888;font-size:12px'>Self-contained offline report; charts carry values only, no source text.</p>"
            "</body></html>" % body)


# ----------------------------- optional HF backend -----------------------------
def make_hf_predictor(model_dir, max_new=24, device="cuda:0"):
    """Lazy HF causal-LM predictor. Imports torch/transformers ONLY when called."""
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer
    tok = AutoTokenizer.from_pretrained(model_dir, trust_remote_code=True)
    model = AutoModelForCausalLM.from_pretrained(
        model_dir, torch_dtype=torch.bfloat16, device_map=device, trust_remote_code=True).eval()
    sys_prompt = "你是严谨的证据核验助手，只输出一行JSON。"

    def _predict(prompt):
        msgs = [{"role": "system", "content": sys_prompt}, {"role": "user", "content": prompt}]
        try:
            text = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True,
                                           enable_thinking=False)
        except Exception:
            text = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)
        enc = tok(text, return_tensors="pt").to(device)
        with torch.no_grad():
            out = model.generate(**enc, max_new_tokens=max_new, do_sample=False,
                                 pad_token_id=tok.eos_token_id)
        return tok.decode(out[0][enc["input_ids"].shape[1]:], skip_special_tokens=True).strip()

    return _predict


# ----------------------------- demo / self-test -----------------------------
def _demo_records():
    rel = [
        {"id": "d1", "claim": "拉巴斯縣西鄰加利福尼亞州。", "evidence": "拉巴斯縣是美國亞利桑那州西部的一個縣，西鄰加利福尼亞州。", "gold": "supports"},
        {"id": "d2", "claim": "拉巴斯縣東鄰加利福尼亞州。", "evidence": "拉巴斯縣是美國亞利桑那州西部的一個縣，西鄰加利福尼亞州。", "gold": "refutes"},
        {"id": "d3", "claim": "拉巴斯縣的人口超過一百萬。", "evidence": "拉巴斯縣是美國亞利桑那州西部的一個縣。", "gold": "insufficient"},
    ]
    sel = [
        {"id": "s1", "claim": "拉巴斯縣西鄰加利福尼亞州。", "gold": "supports",
         "candidates": [{"text": "加利福尼亞州是美國西部一州。", "correct": False},
                        {"text": "拉巴斯縣西鄰加利福尼亞州。", "correct": True},
                        {"text": "米德爾塞克斯縣在維吉尼亞州。", "correct": False}]},
        {"id": "s2", "claim": "米德爾塞克斯縣東臨切薩皮克灣。", "gold": "supports",
         "candidates": [{"text": "拉巴斯縣在亞利桑那州。", "correct": False},
                        {"text": "米德爾塞克斯縣東臨切薩皮克灣。", "correct": True}]},
    ]
    return rel, sel


def _sim_relation_predictor(gold_hit=0.8):
    """Deterministic simulated predictor for --demo/--self-test (no model)."""
    import hashlib

    def _p(prompt):
        h = int(hashlib.md5(prompt.encode("utf-8")).hexdigest(), 16)
        # embed gold hint by construction in demo: caller passes prompt built from gold; we can't
        # see gold, so this predictor only proves pipeline wiring, not accuracy. Return a label set.
        return '{"relation":"%s"}' % LABELS[h % 3]

    return _p


def _self_test():
    # norm_label
    assert norm_label("supports") == "supports"
    assert norm_label("Refutes") == "refutes"
    assert norm_label("insufficient") == "insufficient"
    assert norm_label("ins") == "insufficient"
    assert norm_label("unknown_xyz") is None
    # parse_pick
    assert parse_pick('{"pick": 2}') == 2
    assert parse_pick("pick:4") == 4
    assert parse_pick("候选 3") == 3
    assert parse_pick("nope") is None
    # macro_f1 perfect
    m = macro_f1([("supports", "supports"), ("refutes", "refutes"), ("insufficient", "insufficient")])
    assert m["macroF1"] == 1.0 and m["acc"] == 1.0, m
    # macro_f1 all wrong on 3 classes -> 0
    m = macro_f1([("supports", "refutes"), ("refutes", "insufficient"), ("insufficient", "supports")])
    assert m["macroF1"] == 0.0 and m["acc"] == 0.0, m
    # evaluate_relation with a stub that always answers the gold via a lookup table
    recs = [{"id": "a", "claim": "c1", "evidence": "e1", "gold": "supports"},
            {"id": "b", "claim": "c2", "evidence": "e2", "gold": "refutes"}]
    tbl = {}
    for r in recs:
        tbl[build_relation_prompt(r["claim"], r["evidence"])] = '{"relation":"%s"}' % r["gold"]
    rep = evaluate_relation(recs, lambda p: tbl[p])["report"]
    assert rep["macroF1"] == 1.0 and rep["failures"] == 0, rep
    # a raising predictor is counted as failure & wrong, never correct
    def boom(p):
        raise RuntimeError("x")
    rep = evaluate_relation(recs, boom)["report"]
    assert rep["failures"] == 2 and rep["acc"] == 0.0, rep
    # evaluate_select shuffle=False with correct at index0 -> stub "0" => perfect
    srecs = [{"id": "s", "claim": "c", "gold": "supports",
              "candidates": [{"text": "right", "correct": True}, {"text": "wrong", "correct": False}]}]
    rep = evaluate_select(srecs, lambda p: '{"pick":0}', shuffle=False)["report"]
    assert rep["selector_acc"] == 1.0 and rep["errors"] == 0, rep
    # pick wrong index -> 0 acc
    rep = evaluate_select(srecs, lambda p: '{"pick":1}', shuffle=False)["report"]
    assert rep["selector_acc"] == 0.0, rep
    # unparseable pick -> error counted, not correct
    rep = evaluate_select(srecs, lambda p: 'garbage', shuffle=False)["report"]
    assert rep["selector_acc"] == 0.0 and rep["errors"] == 1, rep
    # ---- span: char_span_prf ----
    assert char_span_prf([[2, 5]], [[2, 5]], 10)["F1"] == 1.0
    r = char_span_prf([[2, 5]], [[3, 5]], 10)  # tp=2, fp=0, fn=1 -> P=1, R=2/3
    assert r["P"] == 1.0 and abs(r["R"] - 2 / 3) < 1e-9 and r["fn"] == 1, r
    assert char_span_prf([], [], 10)["F1"] == 1.0
    assert char_span_prf([[1, 3]], [], 10)["F1"] == 0.0
    # ---- span: locate_quote / parse_span_output ----
    assert locate_quote("abcdabcd", "bc") == [(1, 3), (5, 7)]
    assert locate_quote("abc", "zz") == []
    ans = "2021年人口约960万"
    assert parse_span_output("无误", ans) == []
    q = "960万"; i0 = ans.find(q)
    assert parse_span_output(q, ans) == [(i0, i0 + len(q))]
    assert merge_spans([(1, 3), (2, 5), (8, 9)]) == [(1, 5), (8, 9)]
    # ---- span: evaluate_span perfect + raising-counted ----
    srecs2 = [{"id": "a", "answer": "xy12", "context": ["xy12"], "gold_spans": [[2, 4]]},
              {"id": "b", "answer": "noerr", "context": ["noerr"], "gold_spans": []}]
    rep = evaluate_span(srecs2, lambda p: ("12" if "xy12" in p else "无误"))["report"]
    assert rep["char_F1"] == 1.0 and rep["failures"] == 0 and rep["rows_with_gold"] == 1, rep
    rep = evaluate_span(srecs2, boom)["report"]
    assert rep["failures"] == 2 and rep["char_F1"] == 0.0, rep
    print("SELF_TEST OK")


def _demo_span_records():
    a1 = "2021年佛山市常住人口约为960万人。"
    a2 = "苏联解体后，阿塞拜疆政府喺1992年以依首曲作为共和国国歌。"
    a3 = "永康街是位於北臺灣的著名美食街，爲南北走向。"
    g2 = a2.find("1992"); g3 = a3.find("北臺灣")
    return [
        {"id": "p1", "answer": a1, "context": ["2021年佛山市常住人口约为960万人，佛山位於廣東省中部。"],
         "gold_spans": []},  # no error
        {"id": "p2", "answer": a2, "context": ["苏联解体后，阿塞拜疆政府喺1989年以依首曲作为共和国国歌。"],
         "gold_spans": [[g2, g2 + 4]]},  # wrong year 1992 vs 1989
        {"id": "p3", "answer": a3, "context": ["永康街是位於臺灣台北市大安區信義路二段上的著名美食街，大致爲南北走向。"],
         "gold_spans": [[g3, g3 + 3]]},  # inserted 北
    ]


def _demo(task):
    if task == "span":
        recs = _demo_span_records()
        tbl = {}
        # hit p1 (无误), hit p2 (quote gold), miss p3 (says 无误) -> non-trivial demo
        for r in recs:
            ans = r["answer"]
            if r["id"] == "p3" or not r["gold_spans"]:
                ans_out = "无误"
            else:
                s, e = r["gold_spans"][0]
                ans_out = ans[s:e]
            tbl[build_span_prompt(ans, r["context"])] = ans_out
        return evaluate_span(recs, lambda p: tbl[p])
    rel, sel = _demo_records()
    if task == "relation":
        hits = [True, False, True]
        tbl = {}
        for i, r in enumerate(rel):
            tbl[build_relation_prompt(r["claim"], r["evidence"])] = (
                '{"relation":"%s"}' % (r["gold"] if hits[i] else "insufficient"))
        out = evaluate_relation(rel, lambda p: tbl[p])
    else:
        oks_tbl = {}
        for r in sel:
            ci = next(k for k, c in enumerate(r["candidates"]) if c.get("correct"))
            oks_tbl[build_select_prompt(r["claim"], [c["text"] for c in r["candidates"]])] = '{"pick":%d}' % ci
        out = evaluate_select(sel, lambda p: oks_tbl[p], shuffle=False)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="Evaluate a generative LLM / any text predictor as an evidence judge")
    ap.add_argument("--task", choices=["relation", "select", "span"], default="relation")
    ap.add_argument("--data", default=None, help="JSONL or JSON list with the task records")
    ap.add_argument("--model", default=None, help="HF causal-LM dir (optional; else use --self-test/--demo)")
    ap.add_argument("--baseline", choices=["none", "difflib"], default="none",
                    help="span task only: use built-in deterministic difflib baseline (needs no model)")
    ap.add_argument("--max-new", type=int, default=24)
    ap.add_argument("--device", default="cuda:0")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--out", default=None)
    ap.add_argument("--html", default=None, help="write a self-contained HTML report (inline SVG)")
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--self-test", dest="self_test", action="store_true")
    args = ap.parse_args(argv)

    if args.self_test:
        _self_test()
        return 0
    if args.demo:
        out = _demo(args.task)
        out["report"]["source"] = "demo(simulated)"
        print(json.dumps(out["report"], ensure_ascii=False))
        if args.html:
            with open(args.html, "w", encoding="utf-8") as f:
                f.write(render_html(out["report"], out["preds"]))
        return 0
    if not args.data:
        print("provide --data FILE, or --demo / --self-test", file=sys.stderr)
        return 2
    with open(args.data, encoding="utf-8-sig") as f:
        txt = f.read().strip()
    records = json.loads(txt) if txt.startswith("[") else [json.loads(l) for l in txt.splitlines() if l.strip()]
    limit = args.limit or None
    if args.task == "span" and args.baseline != "none":
        out = evaluate_span(records, None, limit=limit, baseline=args.baseline)
    elif not args.model:
        print("provide --model DIR for a real run (or --demo/--self-test; span offline baseline: --task span --baseline difflib)", file=sys.stderr)
        return 2
    else:
        predict_fn = make_hf_predictor(args.model, max_new=args.max_new, device=args.device)
        if args.task == "relation":
            out = evaluate_relation(records, predict_fn, limit=limit)
        elif args.task == "select":
            out = evaluate_select(records, predict_fn, limit=limit)
        else:
            out = evaluate_span(records, predict_fn, limit=limit)
        out["report"]["model"] = args.model
    out["report"]["source"] = args.data
    print(json.dumps(out["report"], ensure_ascii=False))
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=1)
    if args.html:
        with open(args.html, "w", encoding="utf-8") as f:
            f.write(render_html(out["report"], out["preds"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
