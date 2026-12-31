# -*- coding: utf-8 -*-
"""P15 claim semantics: subject/event/metric/time/place/unit/scope comparison.

This module is a deterministic, auditable semantic shortlist.  It never turns
lexical overlap into truth and never turns an absent number into a refutation.
The existing frozen engine remains untouched; this is the software workbench's
claim-level reasoning layer and is explicitly marked RULE_HEURISTIC.
"""
from __future__ import annotations

import re

from .qualifier import analyze as analyze_qualifiers

NUMBER_RE = re.compile(
    r"(?:约|大約|大约|超过|超過|至少|不足|仅|僅|近|不到|多于|多於|少於|少于)?\s*"
    r"(?P<value>\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)"
    r"\s*(?P<unit>%|％|percent|百分点|亿元|萬元|万元|元|人|公里|km|million|billion|倍|岁|歲|年|月|日|个|個|名|家|次|米|吨|噸)?",
    re.I,
)

CAUSE_RE = re.compile(
    r"(?:增长|增長|下降|减少|減少|上升|增加|达到|達到|实现|實現|完成|超过|超過|低于|低於|高于|高於|"
    r"同比|环比|環比|累计|累計|占比|佔比|平均|中位数|中位數|增速|增长率|增長率|总额|總額|总值|總值|"
    r"是|為|为|有|在|於|于|被|获|獲|公布|公布|显示|顯示|表示|指出|报道|報道|完成|发生|發生)"
)

PLACE_RE = re.compile(
    r"(?:在|於|于|位于|位於|来自|來自|地处|地處)?"
    r"(?:中国|中國|香港|澳门|澳門|台湾|台灣|广东省|廣東省|广西|廣西|"
    r"[\u4e00-\u9fff]{2,12}(?:省|市|县|縣|区|區|镇|鎮|村|國|国|地区|地區))"
)

METRIC_RE = re.compile(
    r"(?:地区生产总值|地區生產總值|GDP|营收|營收|收入|利润|利潤|产量|產量|销量|銷量|"
    r"人口|就业|就業|失业率|失業率|增长率|增長率|增速|价格|價格|指数|指數|"
    r"覆盖率|覆蓋率|准确率|準確率|召回率|得分|分数|分數|比例|占比|佔比|"
    r"数量|數量|金额|金額|投资|投資|出口|进口|進口|产量|產量)"
)

STAT_RE = re.compile(
    r"(?:同比|环比|環比|累计|累計|占比|佔比|平均|中位数|中位數|增长率|增長率|增速|"
    r"总量|總量|总值|總值|绝对值|絕對值|百分点|百分點)"
)

MODAL_RE = re.compile(r"(?:可能|预计|預計|计划|計劃|拟|擬|将|將|有望|应该|應該|必须|必須|或|或许|或許)")
COND_RE = re.compile(r"(?:如果|若|假如|倘若|一旦|只要|除非|unless|if|provided that|當.{0,30}?(?:時|的时候)|当.{0,30}?(?:时|的时候))", re.I)
EXC_RE = re.compile(r"(?:除了?.{0,16}?(?:以外|之外|外)|除.{0,16}?外|except(?: for)?|excluding|with the exception of)", re.I)
NEG_RE = re.compile(r"(?:不|沒|没|無|无|未|非|否|缺乏|無法|无法|並非|并非|不再|not|never|no|none|without)", re.I)


def _find(pattern, text):
    return [(m.group(0), m.start(), m.end()) for m in pattern.finditer(text or "") if m.group(0).strip()]


def _norm(value):
    return re.sub(r"\s+", "", str(value or "")).lower()


def _numbers(text):
    out = []
    for m in NUMBER_RE.finditer(str(text or "")):
        raw = m.group("value").replace(",", "")
        try:
            value = float(raw)
        except ValueError:
            continue
        out.append({"text": m.group(0), "value": value, "unit": (m.group("unit") or "").lower(),
                    "start": m.start(), "end": m.end()})
    return out


def _first_span(text, pattern):
    m = pattern.search(text or "")
    if not m:
        return None
    return {"text": m.group(0), "start": m.start(), "end": m.end()}


def _clause_before_number(text, number_start):
    left = text[:number_start]
    cut = max(left.rfind("，"), left.rfind(","), left.rfind("。"), left.rfind("；"), left.rfind(";"))
    return left[cut + 1:].strip()


def extract_semantics(text):
    text = str(text or "")
    q = analyze_qualifiers(text)
    nums = _numbers(text)
    first_num = nums[0]["start"] if nums else len(text)
    prefix = text[:first_num]
    cause = CAUSE_RE.search(prefix)
    if cause:
        subject = prefix[:cause.start()].strip(" ，,。；;：:")
        event = cause.group(0)
    else:
        subject = ""
        event = ""
    metric_match = METRIC_RE.search(text)
    metric_span = None
    if metric_match:
        metric_span = {"text": metric_match.group(0), "start": metric_match.start(), "end": metric_match.end()}
    elif nums:
        left = _clause_before_number(text, nums[0]["start"])
        if left:
            metric_span = {"text": left[-20:], "start": max(0, nums[0]["start"] - min(len(left), 20)),
                           "end": nums[0]["start"]}
    time_item = next((x for x in q["items"] if x["type"] == "time"), None)
    negation = next((x for x in q["items"] if x["type"] == "negation"), None)
    scope = next((x for x in q["items"] if x["type"] == "scope"), None)
    cond = next((x for x in q["items"] if x["type"] == "condition"), None)
    exc = next((x for x in q["items"] if x["type"] == "exception"), None)
    place = _first_span(text, PLACE_RE)
    stat = _first_span(text, STAT_RE)
    modal = _first_span(text, MODAL_RE)
    units = sorted({x["unit"] for x in nums if x["unit"]})
    return {
        "schema": "yuejian.claim_semantics.v1",
        "status": "RULE_HEURISTIC",
        "method": "rule_span_semantics_v1",
        "text": text,
        "subject": {"text": subject, "start": 0, "end": len(subject)} if subject else None,
        "event": {"text": event, "start": cause.start(), "end": cause.end()} if cause else None,
        "metric": metric_span,
        "numbers": nums,
        "values": [x["value"] for x in nums],
        "units": units,
        "time": time_item,
        "place": place,
        "negation": bool(negation),
        "negation_span": negation,
        "modality": modal,
        "condition": cond,
        "exception": exc,
        "scope": scope,
        "statistical_scope": stat,
        "qualifiers": q,
        "limitations": ["rule coverage is finite", "semantic fields are reviewable shortlists, not truth labels"],
    }


def _same_text(a, b):
    if not a or not b:
        return False
    return _norm(a["text"]) == _norm(b["text"]) or _norm(a["text"]) in _norm(b["text"]) or _norm(b["text"]) in _norm(a["text"])


def _number_matches(claim_nums, evidence_nums):
    """Return (matched_values, missing_values, conflicting_values)."""
    matched = []
    missing = []
    conflicts = []
    for c in claim_nums:
        same_unit = [e for e in evidence_nums if (not c["unit"] and not e["unit"]) or c["unit"] == e["unit"]]
        if not same_unit:
            missing.append(c)
            continue
        if any(abs(c["value"] - e["value"]) < 1e-9 for e in same_unit):
            matched.append(c)
        else:
            conflicts.append({"claim": c, "evidence": same_unit})
    return matched, missing, conflicts


def compare_semantics(claim, evidence):
    c = extract_semantics(claim)
    e = extract_semantics(evidence)
    conflicts = []
    supports = []
    scope_mismatch = []

    # A shared template plus identical numbers is still not support when the
    # leading entity/subject differs (e.g. A公司 vs B公司).  Keep this narrow:
    # only a short prefix before the first number is treated as an entity cue.
    c_prefix = str(claim or "")[:c["numbers"][0]["start"]].strip(" ，,。；;：:") if c["numbers"] else ""
    e_prefix = str(evidence or "")[:e["numbers"][0]["start"]].strip(" ，,。；;：:") if e["numbers"] else ""
    if (c_prefix and e_prefix and len(c_prefix) <= 20 and len(e_prefix) <= 20
            and not (_norm(c_prefix) == _norm(e_prefix)
                     or _norm(c_prefix) in _norm(e_prefix) or _norm(e_prefix) in _norm(c_prefix))):
        scope_mismatch.append({"field": "entity_prefix", "claim": c_prefix, "evidence": e_prefix})

    # Subject / event scope mismatch is a verification gap, not a refutation.
    if c["subject"] and e["subject"] and not _same_text(c["subject"], e["subject"]):
        scope_mismatch.append({"field": "subject", "claim": c["subject"], "evidence": e["subject"]})
    elif c["event"] and e["event"] and _norm(c["event"]["text"]) != _norm(e["event"]["text"]) \
            and not _same_text(c["subject"], e["subject"]):
        scope_mismatch.append({"field": "event", "claim": c["event"], "evidence": e["event"]})
    else:
        if c["subject"] and e["subject"]:
            supports.append({"field": "subject", "claim": c["subject"], "evidence": e["subject"]})
        if c["event"] and e["event"]:
            supports.append({"field": "event", "claim": c["event"], "evidence": e["event"]})

    if c["metric"] and e["metric"]:
        if _same_text(c["metric"], e["metric"]) or _norm(c["metric"]["text"]) in _norm(evidence):
            supports.append({"field": "metric", "claim": c["metric"], "evidence": e["metric"]})
        else:
            scope_mismatch.append({"field": "metric", "claim": c["metric"], "evidence": e["metric"]})

    for field in ("time", "place", "statistical_scope"):
        cv, ev = c.get(field), e.get(field)
        if cv and ev:
            if _norm(cv["text"]) == _norm(ev["text"]):
                supports.append({"field": field, "claim": cv, "evidence": ev})
            else:
                conflicts.append({"field": field, "claim": cv, "evidence": ev})
        elif cv and not ev:
            scope_mismatch.append({"field": field, "claim": cv, "evidence": None})

    matched_nums, missing_nums, numeric_conflicts = _number_matches(c["numbers"], e["numbers"])
    if matched_nums:
        supports.append({"field": "quantity", "claim": [x["text"] for x in matched_nums],
                         "evidence": [x["text"] for x in matched_nums]})
    if numeric_conflicts:
        # A different value is only a conflict when the metric/scope is aligned.
        if not scope_mismatch or all(x.get("field") not in ("subject", "metric") for x in scope_mismatch):
            for item in numeric_conflicts:
                conflicts.append({"field": "quantity", "claim": item["claim"], "evidence": item["evidence"]})

    if c.get("negation") != e.get("negation") and c.get("negation_span") and e.get("negation_span"):
        if not scope_mismatch:
            conflicts.append({"field": "negation", "claim": c["negation_span"], "evidence": e["negation_span"]})

    # Support requires proposition-level alignment, not just token overlap.
    exact = _norm(claim) in _norm(evidence) or _norm(evidence) in _norm(claim)
    key_support = [x["field"] for x in supports]
    has_metric = "metric" in key_support or not c["metric"]
    has_value = bool(matched_nums) or not c["numbers"]
    enough = exact or (has_metric and has_value and len(key_support) >= 2)
    if conflicts and not scope_mismatch:
        relation = "refutes"
        reason_codes = ["EXPLICIT_CONFLICT_" + x["field"].upper() for x in conflicts]
    elif scope_mismatch:
        relation = "insufficient"
        reason_codes = ["EVIDENCE_SCOPE_MISMATCH"]
        if missing_nums:
            reason_codes.append("NUMBER_NOT_IN_EVIDENCE")
    elif enough and not conflicts:
        relation = "supports"
        reason_codes = ["SEMANTIC_FIELDS_MATCH"]
    elif missing_nums and not e["numbers"]:
        relation = "insufficient"
        reason_codes = ["NUMBER_NOT_IN_EVIDENCE"]
    else:
        relation = "insufficient"
        reason_codes = ["INSUFFICIENT_SEMANTIC_SUPPORT"]
    return {
        "schema": "yuejian.claim_semantics.v1",
        "status": "RULE_HEURISTIC",
        "method": "rule_span_semantics_v1",
        "relation": relation,
        "reason_codes": reason_codes,
        "review_status": "pending_verification" if relation == "insufficient" else "auto_checked",
        "claim": c,
        "evidence": e,
        "supports": supports,
        "conflicts": conflicts,
        "scope_mismatch": scope_mismatch,
        "matched_numbers": [x["text"] for x in matched_nums],
        "missing_numbers": [x["text"] for x in missing_nums],
        "doubt_spans": _doubt_spans_from_items(c, conflicts, missing_nums),
        "limitations": ["heuristic semantic shortlist; not calibrated confidence", "rule coverage is finite"],
    }


def _doubt_spans_from_items(claim_sem, conflicts, missing_nums):
    spans = []
    seen = set()
    for conflict in conflicts:
        claim_value = conflict.get("claim")
        if isinstance(claim_value, dict):
            key = (claim_value.get("start"), claim_value.get("end"), conflict.get("field"))
            if key not in seen:
                seen.add(key)
                spans.append({"start": claim_value.get("start", 0), "end": claim_value.get("end", 0),
                              "text": claim_value.get("text", ""), "kind": conflict.get("field"),
                              "reason": "explicit_%s_conflict" % conflict.get("field"),
                              "certainty": "shortlist"})
    for item in missing_nums:
        key = (item["start"], item["end"], "quantity")
        if key not in seen:
            seen.add(key)
            spans.append({"start": item["start"], "end": item["end"], "text": item["text"],
                          "kind": "quantity", "reason": "number_not_in_evidence",
                          "certainty": "shortlist"})
    spans.sort(key=lambda x: (x["start"], x["end"]))
    return spans


def compare_semantics_batch(rows, claim_field="claim", evidence_field="evidence"):
    out = []
    for row in rows or []:
        claim = row.get(claim_field) or row.get("answer") or ""
        evidence = row.get(evidence_field) or row.get("context") or ""
        out.append(compare_semantics(claim, evidence))
    return out
