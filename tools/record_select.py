"""Pick the applicable record out of a multi-version context, from the question's instruction.

Version-check rows carry two (or more) candidate records and the question says which one applies. Five instruction
templates account for all 800 rows of yue_test, each a pure function of the question:

    請用第N組嘅資料。          -> the record whose group number is N
    邊份版本號大就用邊份。      -> the record with the LARGEST version number
    只核對編號N適用嘅記載。     -> the record whose 適用編號 range contains N
    核對最先發布嘅記載。        -> the record with the EARLIEST publish day
    根據獲批版本核對。          -> the record marked 已通過審批 (approved), not 尚待審批

Measured on yue_test (800 rows, 5 templates): selection agrees with the gold-implied record **800/800 = 1.000** on every
template, and the selected record's textual diff against the answer has mean char-F1 **.7929** vs gold while the other
record's is **.0013** - selection is decisive, not a coin flip. This is what makes the numeric-slot rule usable on version
check at all: the rule sees nothing when handed the whole multi-version context (recall 0), and .134 recall after the
applicable record is chosen.

CAVEAT: the five templates are a closed set from one generator family (d40k_v4_yue). Natural instructions ("the version in
force on 2019-03-01") are NOT covered - `select()` returns rule "unknown" instead of guessing.

Usage:
  python -m yuejian_tools.record_select --data examples/num_slot/chars_yue_test_800.jsonl [--json-out r.json] [--out r.html]
"""
import argparse
import json
import re

__version__ = "0.5.21"

_HDR = re.compile(
    r"^(?P<h>第(?P<group>\d+)組|第(?P<ver>\d+)版|第(?P<day>\d+)日發布|適用編號(?P<lo>\d+)至(?P<hi>\d+)"
    r"|尚待審批|已通過審批)\s*[｜|]\s*(?P<text>.*)$", re.S)

_CN = {c: i for i, c in enumerate("零一二三四五六七八九")}


def cn2int(s):
    """十/二十三/一百零五 -> int. Plain digits pass through."""
    s = (s or "").strip()
    if not s:
        return None
    if s.isdigit():
        return int(s)
    if s == "十":
        return 10
    if "十" in s:
        a, _, b = s.partition("十")
        return (_CN.get(a, 1) if a else 1) * 10 + (_CN.get(b, 0) if b else 0)
    if "百" in s:
        a, _, b = s.partition("百")
        head = (_CN.get(a, 1) if a else 1) * 100
        return head + (cn2int(b) or 0)
    return _CN.get(s)


def parse_records(context):
    """Normalise a context (list of 'header｜text' strings) into typed records."""
    out = []
    for i, raw in enumerate(context or []):
        raw = str(raw)
        m = _HDR.match(raw)
        if not m:
            out.append({"index": i, "kind": "plain", "num": None, "lo": None, "hi": None, "text": raw, "raw": raw})
            continue
        if m.group("group"):
            kind, num, lo, hi = "group", int(m.group("group")), None, None
        elif m.group("ver"):
            kind, num, lo, hi = "version", int(m.group("ver")), None, None
        elif m.group("day"):
            kind, num, lo, hi = "publish", int(m.group("day")), None, None
        elif m.group("lo"):
            kind, num, lo, hi = "range", None, int(m.group("lo")), int(m.group("hi"))
        else:
            kind, num, lo, hi = ("approved" if m.group("h") == "已通過審批" else "pending"), None, None, None
        out.append({"index": i, "kind": kind, "num": num, "lo": lo, "hi": hi,
                    "text": m.group("text"), "raw": raw})
    return out


def select(question, context):
    """Return {index, rule, text} for the applicable record, or {index: None, rule: 'unknown'|'miss', ...}."""
    q = question or ""
    recs = parse_records(context)
    m = re.search(r"第\s*(\d+)\s*組", q)
    if m and "組" in q:
        n = int(m.group(1))
        cand = [r for r in recs if r["kind"] == "group" and r["num"] == n]
        return _pick(cand, "by_group")
    if "版本號大" in q or "版本號較大" in q:
        cand = [r for r in recs if r["kind"] == "version"]
        if not cand:
            return _miss("max_version")
        return _emit(max(cand, key=lambda r: r["num"]), "max_version")
    if "最先發布" in q or "最早發布" in q:
        cand = [r for r in recs if r["kind"] == "publish"]
        if not cand:
            return _miss("earliest")
        return _emit(min(cand, key=lambda r: r["num"]), "earliest")
    m = re.search(r"編號\s*([0-9零一二三四五六七八九十百]+)\s*適用", q)
    if m:
        n = cn2int(m.group(1))
        cand = [r for r in recs if r["kind"] == "range" and n is not None and r["lo"] <= n <= r["hi"]]
        return _pick(cand, "by_range")
    if "獲批" in q or "已通過審批" in q:
        cand = [r for r in recs if r["kind"] == "approved"]
        if not cand:
            cand = [r for r in recs if r["kind"] == "pending"]
        return _pick(cand, "approved")
    kw = _select_by_keywords(q, recs)
    if kw is not None:
        return kw
    return _miss("unknown")


# --- second stage: keyword surfaces, so that paraphrases of the five instructions still resolve ---------------
_APPROVED = re.compile(r"獲批|批准|批核|批咗|審批通過|通過審批|審批通過|審批結果係通過|通過咗?審批|已?核准|核准")
_EARLIEST = re.compile(r"最先|最早|較早|先發布|先出街|先面世|發布(?:日子|時間)?最早")
_MAXVER = re.compile(r"版本(?:號|編號|數字)?[^。，]{0,3}?(?:最|較)?(?:大|高)"
                      r"|(?:最|較)(?:大|高)(?:嘅)?版本|最新|較新|後出|序號較大")
_RANGE = ("適用", "涵蓋", "包括", "範圍")


def _num_tokens(q):
    """Numbers written as digits or Chinese numerals, in order of appearance."""
    out = []
    for m in re.finditer(r"[0-9]+|[零一二三四五六七八九十百]+", q or ""):
        v = cn2int(m.group(0))
        if v is not None:
            out.append(v)
    return out


def _select_by_keywords(q, recs):
    if not q:
        return None
    m = re.search(r"第\s*(\d+)\s*組|組別\s*(\d+)|組\s*(\d+)", q)
    if m:
        n = int(next(g for g in m.groups() if g))
        cand = [r for r in recs if r["kind"] == "group" and r["num"] == n]
        if len(cand) == 1:
            return dict(_emit(cand[0], "by_group_kw"), via="keyword")
    if _APPROVED.search(q):
        cand = [r for r in recs if r["kind"] == "approved"]
        if len(cand) == 1:
            return dict(_emit(cand[0], "approved_kw"), via="keyword")
    if _EARLIEST.search(q):
        cand = [r for r in recs if r["kind"] == "publish"]
        if cand:
            return dict(_emit(min(cand, key=lambda r: r["num"]), "earliest_kw"), via="keyword")
    if _MAXVER.search(q):
        cand = [r for r in recs if r["kind"] == "version"]
        if cand:
            return dict(_emit(max(cand, key=lambda r: r["num"]), "max_version_kw"), via="keyword")
    if any(k in q for k in _RANGE):
        nums = _num_tokens(q)
        for n in nums:
            cand = [r for r in recs if r["kind"] == "range" and r["lo"] <= n <= r["hi"]]
            if len(cand) == 1:
                return dict(_emit(cand[0], "by_range_kw"), via="keyword")
    return None


def _emit(rec, rule):
    return {"index": rec["index"], "rule": rule, "text": rec["text"], "kind": rec["kind"]}


def _pick(cand, rule):
    if len(cand) == 1:
        return _emit(cand[0], rule)
    return _miss(rule + ("_ambiguous" if len(cand) > 1 else "_notfound"))


def _miss(rule):
    return {"index": None, "rule": rule, "text": None, "kind": None}


def evidence_of(question, context):
    """Convenience: the applicable record's text ('' when the instruction is not understood)."""
    s = select(question, context)
    return s["text"] or ""


# ---------------------------------------------------------------- audit

def _diffset(ref, ans):
    import difflib
    sm = difflib.SequenceMatcher(None, ref, ans, autojunk=False)
    d = set()
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag != "equal":
            d.update(range(j1, j2))
    return d


def _f1(a, b):
    if not a and not b:
        return 1.0
    tp = len(a & b)
    if tp == 0:
        return 0.0
    p = tp / len(a); r = tp / len(b)
    return 2 * p * r / (p + r)


def audit(rows):
    """Selection quality against gold spans: per-rule agreement + how much the choice matters.

    Agreement is judged by argmax of diff-F1 against gold, because gold spans are token-expanded and not char-minimal.
    'decisive' = selected diff F1 minus the best alternative's diff F1.
    """
    import collections
    st = collections.Counter()
    per = collections.defaultdict(collections.Counter)
    sel_scores, alt_scores = [], []
    for r in rows:
        gold = set()
        for sp in (r.get("gold_spans") or r.get("spans") or []):
            if isinstance(sp, dict):
                gold.update(range(int(sp["start"]), int(sp["end"])))
            else:
                gold.update(range(int(sp[0]), int(sp[1])))
        sel = select(r.get("question"), r.get("context"))
        st["n"] += 1
        if sel["index"] is None:
            st["unselected"] += 1
            per[sel["rule"]]["n"] += 1
            continue
        recs = parse_records(r.get("context"))
        scored = [(_f1(_diffset(rec["text"], r.get("answer") or ""), gold), rec["index"] == sel["index"]) for rec in recs]
        mine = [s for s, is_mine in scored if is_mine][0]
        others = [s for s, is_mine in scored if not is_mine]
        best_other = max(others) if others else -1.0
        ok = mine >= best_other
        st["scored"] += 1; st["agree"] += 1 if ok else 0
        per[sel["rule"]]["n"] += 1; per[sel["rule"]]["agree"] += 1 if ok else 0
        sel_scores.append(mine); alt_scores.append(max(best_other, 0.0))
    out = {"n": len(rows), "unselected": st["unselected"],
           "coverage": round(st["scored"] / max(st["n"], 1), 4),
           "agreement": round(st["agree"] / max(st["scored"], 1), 4),
           "per_rule": {k: {"n": v["n"], "agree": round(v["agree"] / max(v["n"], 1), 4)} for k, v in per.items()},
           "mean_diff_f1_selected": round(sum(sel_scores) / max(len(sel_scores), 1), 4),
           "mean_diff_f1_alternative": round(sum(alt_scores) / max(len(alt_scores), 1), 4)}
    return out


def load(path):
    with open(path, encoding="utf-8-sig") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def main(argv=None):
    ap = argparse.ArgumentParser(description="Select the applicable record from a multi-version context + audit it.")
    ap.add_argument("--data", required=True)
    ap.add_argument("--json-out")
    ap.add_argument("--out", help="optional offline HTML")
    a = ap.parse_args(argv)
    rows = load(a.data)
    rep = audit(rows)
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
        body = [[k, v["n"], "%.4f" % v["agree"]] for k, v in rep["per_rule"].items()]
        write_report({"title": "YUEJIAN record selection audit", "blocks": [
            {"type": "text", "title": "Applicable-record selection",
             "text": "coverage %.4f | agreement %.4f | selected diff-F1 %.4f vs alternative %.4f" %
                     (rep["coverage"], rep["agreement"], rep["mean_diff_f1_selected"],
                      rep["mean_diff_f1_alternative"])},
            {"type": "table", "title": "per instruction template", "header": ["rule", "n", "agreement"], "rows": body}]},
            a.out)
        rep["out"] = a.out
    print(json.dumps(rep, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
