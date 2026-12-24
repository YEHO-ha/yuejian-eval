"""Numeric slot-consistency detector: find the number(s) in an answer that the evidence does not contain.

This is the "fact slot" component done as a deterministic check with measured behaviour, NOT a model call. It extracts
numerals from the answer and from the evidence and returns the character spans of the answer numbers that cannot be
matched, so callers get a span (usable as "here is the mis-attributed number") rather than a bare flag.

Measured (2026-12-24, Cantonese numeric-misattribution set, 870 rows: 435 with a swapped number, 435 clean):
  * char-level P .9905 / R 1.0 / **F1 .9952**, row detection 1.0, **false alarm 0.0%** on the clean rows (surface);
    value matching (accepting a different surface with the same value, incl. 萬/千 multipliers) gives F1 .9945
  * cross-FORM stress test (evidence rewritten with Chinese numerals): F1 .9473 and **false alarm 7.8%** - the rule is
    still form sensitive; a fully form-agnostic normaliser remains unfinished work, not a solved problem
  * CORRECTION (2026-12-24, L36): an earlier note claimed "82.1% false alarms on a version-check subset". That was
    measured with an EMPTY evidence string, which is a bug in the harness, not a property of the rule. Measured properly
    on yue_test (800 rows, 532 changed spans): with the full multi-version context the rule goes SILENT (recall 0, false
    alarms 0 - every number also appears in some other version's record); after selecting the applicable record out of the
    context it reaches **precision 1.0 / recall .134** (only the numeric share of changes is catchable), false alarms 0.
    => On a version-check task this rule is a harmless high-precision add-on, never the detector; and the caller must
    supply the applicable record, not the whole context. => NEVER use this as a verdict on arbitrary data. It is a high-precision detector for the
    "same statement, different number" case, and it must be gated by the caller.

Why ship it at all: on that sub-task it is far stronger than any of our trained span models (best model: char F1 .7091 at
threshold .5), which is itself the finding - the sub-task is a slot-consistency construction, so an honest benchmark
report must say so instead of quoting model F1 there.

Usage:
  python -m yuejian_tools.slot_num --data examples/num_slot/yue_misattr_870.jsonl [--mode surface|value] [--out r.html]
"""
import argparse
import json
import re

__version__ = "0.5.17"

AR = re.compile(r"(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d+))?\s*(%|％|‰)?\s*(萬|万|億|亿|千|百)?")
CN_CHARS = "零〇一二三四五六七八九十百千萬万亿兩两"
CN_RE = re.compile("[" + CN_CHARS + "]+")
UNIT_AFTER = ("年月日號号個个層层人歲岁次米元蚊倍成座間间條条隻只張张份點点秒分時时天週周"
              "世期行到節节課课班隊队名樓楼室區区縣县省市國国軍军師师團团營营連连排組组項项"
              "条款章頁页卷冊册屆届級级度尺斤噸吨克升種种架位名人戶户股張倍場场幅篇首句字")
AR_MULT = {"萬": 10000, "万": 10000, "億": 100000000, "亿": 100000000, "千": 1000, "百": 100}
CN_DIGIT = {"零": 0, "〇": 0, "一": 1, "二": 2, "兩": 2, "两": 2, "三": 3, "四": 4, "五": 5,
            "六": 6, "七": 7, "八": 8, "九": 9}
CN_MULT = {"十": 10, "百": 100, "千": 1000, "萬": 10000, "万": 10000, "億": 100000000, "亿": 100000000}


def cn_to_int(s):
    """Chinese numeral -> int, or None when it is not a well-formed numeral (一樣, 三思, ...).

    Handles digit strings (一九九二 -> 1992, the year form) and unit numerals (十七 -> 17, 二百三十五 -> 235).
    """
    if not s:
        return None
    if all(ch in CN_DIGIT for ch in s):
        if len(s) == 1:
            return CN_DIGIT[s]
        v = 0
        for ch in s:
            v = v * 10 + CN_DIGIT[ch]
        return v
    total = section = digit = 0
    for ch in s:
        if ch in CN_DIGIT:
            digit = CN_DIGIT[ch]
        elif ch in CN_MULT:
            mult = CN_MULT[ch]
            if mult >= 10000:
                total = (total + section + digit) * mult
                section = digit = 0
            else:
                section += (digit if digit else 1) * mult
                digit = 0
        else:
            return None
    return total + section + digit


def _norm_arabic(int_part, dec=None, pct=None, mult=None):
    t = int_part.replace(",", "") + ("." + dec if dec else "")
    try:
        v = float(t)
    except ValueError:
        return None
    if mult:
        v *= AR_MULT[mult]
    if pct:
        v /= 100.0
    return round(v, 6)


def numerals(text):
    """[(start, end, value, surface)] for Arabic numerals (with 萬/千/百 multipliers) and Chinese numerals.

    The returned span/value cover the DIGITS and a percent sign, not the multiplier word, so "5萬" yields the span of
    "5" with value 50000 - the span is what a reader would point at, the value is what makes 五萬/5萬 comparable.
    """
    text = text or ""
    out = []
    for m in AR.finditer(text):
        v = _norm_arabic(m.group(1), m.group(2), m.group(3), m.group(4))
        if v is None:
            continue
        end = m.end(2) if m.group(2) else m.end(1)
        if m.group(3):
            end = m.end(3)
        surf = text[m.start(1):end]
        out.append((m.start(1), end, v, surf))
    for m in CN_RE.finditer(text):
        s, e = m.start(), m.end()
        run = m.group()
        # a lone digit char (一/二/...) is only a number when a unit follows (一樣/三思 are words);
        # 十/百/千/萬 are unambiguous multipliers and stand alone fine.
        if len(run) == 1 and run in CN_DIGIT and text[e:e + 1] not in UNIT_AFTER:
            continue
        # 千萬/百分/十分 are ordinary words ("never", "percent", "very"); a multipliers-only run only counts when a
        # unit immediately follows it (百萬人, 十萬蚊)
        if all(ch in CN_MULT for ch in run) and text[e:e + 1] not in UNIT_AFTER:
            continue
        v = cn_to_int(run)
        if v is None or (v == 0 and "零" not in run and "〇" not in run):
            continue          # a bare 萬/千/百 is not a number
        out.append((s, e, v, run))
    return out


def mismatch_spans(answer, evidence, mode="surface"):
    """Character spans of answer numerals that the evidence does not support.

    mode="surface" compares the numeral as written (default; best measured on our data)
    mode="value"   also accepts a different surface with the same value (robust to Arabic/Chinese mixing, but a value
                   that legitimately appears elsewhere in the evidence will mask a real swap - see the module docstring)
    """
    evidence = evidence or ""
    ev_nums = numerals(evidence)
    ev_vals = {v for _, _, v, _ in ev_nums}
    spans = []
    for s, e, v, surf in numerals(answer):
        if surf in evidence:
            continue
        if mode == "value" and v in ev_vals:
            continue
        spans.append((s, e))
    return spans


def _gold_chars(row, spans_field="spans"):
    gold = set()
    for sp in (row.get(spans_field) or []):
        if isinstance(sp, dict):
            gold.update(range(int(sp["start"]), int(sp["end"])))
        else:
            gold.update(range(int(sp[0]), int(sp[1])))
    return gold


def audit(rows, mode="surface", answer_field="answer", evidence_field="evidence", spans_field="spans"):
    """Character P/R/F1 + row-level detection / false alarm / precision for a labelled set."""
    tp = fp = fn = 0
    n_pos = n_neg = det_pos = fa_neg = n_fired = 0
    for r in rows:
        gold = _gold_chars(r, spans_field)
        pred = set()
        for s, e in mismatch_spans(r.get(answer_field) or "", r.get(evidence_field) or "", mode):
            pred.update(range(s, e))
        tp += len(gold & pred)
        fp += len(pred - gold)
        fn += len(gold - pred)
        if gold:
            n_pos += 1
            det_pos += 1 if pred else 0
        else:
            n_neg += 1
            fa_neg += 1 if pred else 0
        n_fired += 1 if pred else 0
    prec = tp / max(tp + fp, 1)
    rec = tp / max(tp + fn, 1)
    return {"n": len(rows), "n_pos": n_pos, "n_neg": n_neg, "mode": mode,
            "char_tp": tp, "char_fp": fp, "char_fn": fn,
            "precision": round(prec, 4), "recall": round(rec, 4),
            "f1": round(2 * prec * rec / max(prec + rec, 1e-9), 4),
            "row_detect_pos": round(det_pos / max(n_pos, 1), 4),
            "row_false_alarm_neg": round(fa_neg / max(n_neg, 1), 4),
            "row_precision": round(n_pos and det_pos / max(n_fired, 1) or 0.0, 4)}


def load(path):
    with open(path, encoding="utf-8-sig") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def main(argv=None):
    ap = argparse.ArgumentParser(description="Numeric slot-consistency detector (spans) + audit on labelled rows.")
    ap.add_argument("--data", required=True, help="JSONL rows with answer/evidence (+ optional spans for an audit)")
    ap.add_argument("--mode", default="surface", choices=["surface", "value"])
    ap.add_argument("--answer-field", default="answer")
    ap.add_argument("--evidence-field", default="evidence")
    ap.add_argument("--spans-field", default="spans")
    ap.add_argument("--json-out")
    ap.add_argument("--out", help="optional offline HTML report")
    a = ap.parse_args(argv)
    rows = load(a.data)
    labelled = any((r.get(a.spans_field) is not None) for r in rows)
    rep = audit(rows, a.mode, a.answer_field, a.evidence_field, a.spans_field) if labelled else {
        "n": len(rows), "mode": a.mode, "labelled": False,
        "rows_with_mismatch": sum(1 for r in rows if mismatch_spans(r.get(a.answer_field) or "",
                                                                   r.get(a.evidence_field) or "", a.mode))}
    rep["labelled"] = bool(labelled)
    if a.json_out:
        with open(a.json_out, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(rep, fh, ensure_ascii=False, indent=2)
    if a.out:
        try:
            from .report_html import write_report
        except ImportError:
            try:
                from tools.report_html import write_report
            except ImportError:
                from report_html import write_report
        blocks = [{"type": "text", "title": "Numeric slot consistency",
                   "text": ("mode=%s; n=%d (pos %d / neg %d); char P=%.4f R=%.4f F1=%.4f; row detection %.4f; "
                            "false alarm on clean rows %.4f" % (rep.get("mode"), rep["n"], rep.get("n_pos", 0),
                                                               rep.get("n_neg", 0), rep.get("precision", 0),
                                                               rep.get("recall", 0), rep.get("f1", 0),
                                                               rep.get("row_detect_pos", 0),
                                                               rep.get("row_false_alarm_neg", 0)))},
                  {"type": "bars", "title": "Precision / Recall / F1",
                   "data": {"precision": rep.get("precision", 0), "recall": rep.get("recall", 0),
                            "f1": rep.get("f1", 0)}, "max": 1.0}]
        write_report({"title": "YUEJIAN numeric slot audit", "subtitle": a.mode + " matching", "blocks": blocks}, a.out)
        rep["out"] = str(a.out)
    print(json.dumps(rep, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
