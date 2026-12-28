"""YueJian Eval: offline evaluation of external predictions."""
from collections import defaultdict
from typing import Protocol
import hashlib
import argparse
import html
import json
from collections import Counter
from pathlib import Path

LABELS = ("supports", "refutes", "insufficient")
SCHEMA_VERSION = "0.1"
__version__ = "0.6.0rc1"
STATUSES = ("completed", "partial", "abstained", "failed", "missing")


def _reject_constant(value):
    raise ValueError(f"NaN/Infinity not allowed: {value}")


def check(ok, message):
    if not ok:
        raise ValueError(message)


def string(value):
    return isinstance(value, str) and bool(value.strip())


def positions(record):
    """Character positions covered by a record's spans.

    `spans` may be None on a *reference* that has no human span annotation (relation-only data).
    None (unknown) and [] (known-empty) both contribute no positions here; the difference between
    unknown and known-empty is handled in evaluate(), not by silently treating unknown as empty.
    """
    spans = record.get("spans")
    if not spans:
        return set()
    return {i for span in spans for i in range(span["start"], span["end"])}


def validate_label(record, sample, allow_unknown=False):
    """Validate a gold reference (allow_unknown=True) or a model output (allow_unknown=False).

    Unknown fields are represented by **null**, never a fabricated placeholder or an empty list that
    would pretend "known empty":
      - spans=None        -> span truth not annotated (relation-only dataset)
      - evidence_ids=None  -> gold evidence selection not annotated (insufficient != no evidence)
    A list (including []) is a *known* value and is validated as before.
    """
    check(isinstance(record, dict) and record.get("relation") in LABELS, "invalid relation")
    valid = {e["id"] for e in sample["evidence"]}
    ids = record.get("evidence_ids")
    if ids is None:
        check(allow_unknown, "invalid citation")
    else:
        check(isinstance(ids, list) and all(string(x) and x in valid for x in ids)
              and len(ids) == len(set(ids)), "invalid citation")
        check(bool(ids) == (record["relation"] != "insufficient"), "citation required or unexpected")
    spans = record.get("spans")
    if spans is None:
        check(allow_unknown, "expected spans list")
    else:
        check(isinstance(spans, list), "expected spans list")
        answer = sample["answer"]
        for s in spans:
            check(isinstance(s, dict), "invalid span")
            a, b = s.get("start"), s.get("end")
            check(type(a) is int and type(b) is int and 0 <= a < b <= len(answer)
                  and answer[a:b] == s.get("text"), "invalid Unicode span")


def validate_output(output, sample, require_citation=True):
    """Validate a MODEL output (not gold). When the adapter declares no citation capability
    (require_citation=False), a supports/refutes prediction may omit evidence_ids; any ids it
    *does* provide must still be valid. Spans are always checked against the answer."""
    check(isinstance(output, dict) and output.get("relation") in LABELS, "invalid relation")
    ids = output.get("evidence_ids") or []
    valid = {e["id"] for e in sample.get("evidence", [])}
    check(isinstance(ids, list) and all(string(x) and x in valid for x in ids)
          and len(ids) == len(set(ids)), "invalid citation")
    if require_citation:
        check(bool(ids) == (output["relation"] != "insufficient"), "citation required or unexpected")
    spans = output.get("spans")
    check(isinstance(spans, list), "expected spans list")
    answer = sample["answer"]
    for s in spans:
        check(isinstance(s, dict), "invalid span")
        a, b = s.get("start"), s.get("end")
        check(type(a) is int and type(b) is int and 0 <= a < b <= len(answer)
              and answer[a:b] == s.get("text"), "invalid Unicode span")


def load(path, samples=None):
    rows = {}
    with open(path, encoding="utf-8-sig") as stream:
        for number, line in enumerate(stream, 1):
            try:
                row = json.loads(line, parse_constant=_reject_constant)
                check(isinstance(row, dict) and string(row.get("id")), "missing id")
                key = row["id"]
                check(key not in rows, "duplicate id")
                if samples is None:
                    check(all(string(row.get(k)) for k in ("question", "answer", "group_id"))
                          and string(row.get("lang")), "invalid sample fields")
                    ev = row.get("evidence")
                    check(isinstance(ev, list) and all(isinstance(e, dict) and string(e.get("id"))
                          and string(e.get("text")) for e in ev), "invalid evidence")
                    check(len({e["id"] for e in ev}) == len(ev), "duplicate evidence")
                    if "reference" in row:
                        ref = row["reference"]
                        validate_label(ref, row, allow_unknown=True)
                        # A relation-only reference (spans/evidence_ids null = unknown) is allowed for ANY
                        # relation. There is intentionally NO rule forcing "refutes <=> non-empty spans":
                        # that old rule is what turned a sentence-level label into a fake whole-answer span.
                        if row.get("relation_only") or ref.get("relation_only"):
                            check(ref.get("spans") is None and ref.get("evidence_ids") is None,
                                  "relation_only reference must carry unknown (null) spans and evidence_ids")
                else:
                    check(key in samples, "unknown sample id")
                    if row.get("status") == "completed":
                        try:
                            validate_label(row, samples[key])
                        except ValueError as error:
                            if "citation" in str(error):
                                validate_output(row, samples[key], require_citation=False)
                            else:
                                raise
                    else:
                        check(row.get("status") in ("failed", "abstained", "partial")
                              and string(row.get("reason")), "invalid status or missing reason")
                rows[key] = row
            except ValueError as error:
                raise ValueError(f"{Path(path).name}:{number}: {error}") from error
    check(rows or samples is not None, "empty dataset")
    return rows


def ratio(a, b):
    return a / b if b else None


def _hash(obj):
    blob = json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()


def fingerprint(samples, predictions=None, config=None):
    """Stable run fingerprint for resume/cache. Never include secrets in config."""
    fields = ("id", "question", "answer", "evidence", "lang", "group_id", "split")
    inp = _hash([{k: s.get(k) for k in fields} for s in samples.values()])
    ref = _hash([s.get("reference") for s in samples.values()])
    man = _hash(sorted((s["id"], s.get("group_id") or "", s.get("split") or "") for s in samples.values()))
    cfg = _hash(config or {})
    run_id = hashlib.sha256((inp + ref + cfg).encode("utf-8")).hexdigest()[:16]
    return {"input_hash": inp, "reference_hash": ref, "group_manifest": man,
            "config_hash": cfg, "run_id": run_id, "schema_version": SCHEMA_VERSION}


def evaluate(samples, predictions):
    counts, gold, pred, hits = Counter(), Counter(), Counter(), Counter()
    tp = actual = guessed = false_alarms = unprocessed = 0
    span_scored = supports_span_known = char_scored = span_unknown = 0
    details = {}
    for key, sample in samples.items():
        output = predictions.get(key, {"status": "missing"})
        status = output["status"]
        counts[status] += 1
        info = details[key] = {"status": status, "lang": sample["lang"]}
        ref = sample.get("reference")
        if status != "completed":
            if ref and ref["relation"] == "supports":
                unprocessed += 1
            continue
        info["prediction"] = output["relation"]
        if not ref:
            continue
        a, b = ref["relation"], output["relation"]
        gold[a] += 1
        pred[b] += 1
        hits[a] += int(a == b)
        # Span / citation truth may be *unknown* (null) on relation-only references. Unknown is NOT
        # known-empty: such samples are excluded from the span/citation denominator (NA) but still count
        # for relation metrics. A known list (including []) is scored as before.
        spans_known = ref.get("spans") is not None
        eids_known = ref.get("evidence_ids") is not None
        span_scored += 1
        if not spans_known:
            span_unknown += 1
        span_ok = citation_ok = None
        if spans_known:
            x, y = positions(ref), positions(output)
            if a != "insufficient":
                tp += len(x & y)
                actual += len(x)
                guessed += len(y)
                char_scored += 1
            span_ok = x == y
            if a == "supports":
                supports_span_known += 1
                false_alarms += int(bool(y))
        if eids_known:
            citation_ok = set(ref["evidence_ids"]) == set(output.get("evidence_ids") or [])
        info.update(reference=a, relation_ok=a == b, span_ok=span_ok, citation_ok=citation_ok)
    macro = None
    if all(gold[k] for k in LABELS):
        macro = sum(2 * hits[k] / (gold[k] + pred[k]) for k in LABELS) / 3
    per_class = {k: {"precision": ratio(hits[k], pred[k]),
                     "recall": ratio(hits[k], gold[k]),
                     "f1": ratio(2 * hits[k], gold[k] + pred[k])} for k in LABELS}
    return {"total": len(samples), "status": dict(counts),
            "coverage": ratio(counts["completed"], len(samples)),
            "scored": sum(gold.values()), "class_counts": dict(gold),
            "char_precision": ratio(tp, guessed), "char_recall": ratio(tp, actual),
            "macro_f1": macro, "char_f1": ratio(2 * tp, actual + guessed),
            "char_scored": char_scored, "span_scored": span_scored, "span_unknown": span_unknown,
            "per_class": per_class,
            "normal_fpr": ratio(false_alarms, supports_span_known),
            "worst_case_normal_fpr": ratio(false_alarms + unprocessed, supports_span_known),
            "unfinished_normal": unprocessed, "items": details}


def compare(old, new):
    for key, item in new["items"].items():
        prior = old["items"][key]
        changes = []
        for field in ("status", "prediction", "relation_ok", "span_ok", "citation_ok"):
            if prior.get(field) != item.get(field):
                changes.append(f"{field}: {prior.get(field)} → {item.get(field)}")
        item["changes"] = changes
        if prior["status"] != "completed" or item["status"] != "completed":
            outcome = "未完成"
        elif "relation_ok" not in item:
            outcome = "预测变化" if changes else "预测不变"
        else:
            outcome = {(True, True): "保持正确", (False, True): "修复",
                       (True, False): "退化", (False, False): "持续错误"}[
                           prior["relation_ok"], item["relation_ok"]]
        item["outcome"] = outcome
    new["regression"] = dict(Counter(v["outcome"] for v in new["items"].values()))


class Adapter(Protocol):
    def predict(self, sample: dict) -> dict: ...


def infer(samples, backend: Adapter):
    """Model adapters only receive inference fields. No gold labels or IDs."""
    from copy import deepcopy
    try:
        caps = backend.capabilities() or {}
    except Exception:
        caps = {}
    require_citation = caps.get("citation", True)
    for key, row in samples.items():
        try:
            output = backend.predict(deepcopy({k: row[k] for k in ("question", "answer", "evidence", "lang")}))
            if output.get("status") == "completed":
                validate_output(output, row, require_citation=require_citation)
            else:
                check(output.get("status") in ("failed", "abstained", "partial")
                      and string(output.get("reason")), "invalid output")
            yield {**output, "id": key}
        except Exception as exc:
            yield {"id": key, "status": "failed", "reason": type(exc).__name__}


def audit(samples):
    labels, languages = Counter(), Counter()
    groups, contents, splits = defaultdict(set), defaultdict(set), defaultdict(set)
    for key, row in samples.items():
        relation = row.get("reference", {}).get("relation", "unlabeled")
        labels[relation] += 1
        languages[row["lang"]] += 1
        body = json.dumps([row["question"], row["answer"], row["evidence"]], sort_keys=True)
        groups[body].add(key)
        contents[body].add(relation)
        if "split" in row:
            check(string(row["split"]), "invalid split")
            splits[row["group_id"]].add(row["split"])
    return {"languages": dict(languages), "relations": dict(labels),
            "duplicate_inputs": [sorted(ids) for ids in groups.values() if len(ids) > 1],
            "label_conflicts": [sorted(groups[k]) for k, v in contents.items() if len(v - {"unlabeled"}) > 1],
            "cross_split_groups": sorted(k for k, v in splits.items() if len(v) > 1)}


def stress(samples, edits):
    """Create unlabeled probes with explicit edits; never infer expected truth."""
    from copy import deepcopy
    probes = {}
    for i, edit in enumerate(edits):
        key, kind = edit["id"], edit["kind"]
        check(kind in ("entity", "number", "time", "negation", "remove"), "unknown stress type")
        check(key in samples, "unknown sample")
        row = deepcopy(samples[key])
        row.pop("reference", None)
        row.pop("split", None)
        row["id"] = f"{key}--{kind}-{i}"
        row["parent_id"], row["perturbation"] = key, kind
        ev = row["evidence"]
        target = next((e for e in ev if e["id"] == edit["evidence_id"]), None)
        check(target is not None, "unknown evidence")
        if kind == "remove":
            ev.remove(target)
        else:
            a, b = edit["before"], edit["after"]
            check(string(a) and isinstance(b, str) and a != b and target["text"].count(a) == 1,
                  "edit must match once and change the text")
            target["text"] = target["text"].replace(a, b)
            check(string(target["text"]), "empty evidence")
        probes[row["id"]] = row
    return probes


STRESS_EXPECTED = {"entity": "refutes", "number": "refutes", "time": "refutes",
                   "negation": "refutes", "remove": "insufficient", "distractor": "insufficient"}
STRESS_KINDS = tuple(STRESS_EXPECTED)
DISTRACTOR_TEXT = {"zh": "该活动改期安排将在稍后另行公告。",
                   "yue": "該活動改期安排將於稍後另行公告。",
                   "en": "The event may be rescheduled to a later date."}


def _make_pair(samples, edit, index):
    from copy import deepcopy
    key, kind = edit["id"], edit["kind"]
    check(kind in STRESS_EXPECTED, "unknown stress type")
    check(key in samples, "unknown sample")
    parent = samples[key]
    row = deepcopy(parent)
    reference = parent.get("reference")
    parent_relation = reference.get("relation") if reference else None
    original_evidence = deepcopy(row.get("evidence", []))
    ev = row["evidence"]
    target = next((e for e in ev if e["id"] == edit.get("evidence_id")), None)
    check(target is not None, "unknown evidence")
    if kind == "distractor":
        target["text"] = DISTRACTOR_TEXT.get(row.get("lang"), DISTRACTOR_TEXT["zh"])
    elif kind == "remove":
        ev.remove(target)
    else:
        a, b = edit["before"], edit["after"]
        check(string(a) and isinstance(b, str) and a != b and target["text"].count(a) == 1,
              "edit must match once and change the text")
        target["text"] = target["text"].replace(a, b)
        check(string(target["text"]), "empty evidence")
    return {"pair_id": f"{key}--{kind}-{index}", "parent_id": key, "kind": kind,
            "lang": row.get("lang"), "group_id": row.get("group_id"),
            "question": row["question"], "answer": row["answer"],
            "evidence": deepcopy(ev), "original_evidence": original_evidence,
            "expected_relation": STRESS_EXPECTED[kind], "parent_relation": parent_relation}


def stress_pairs(samples, edits):
    """Paired probes whose expected relation is defined by the edit construction,
    NOT inferred from any model. Probe rows carry no gold reference."""
    return [_make_pair(samples, edit, i) for i, edit in enumerate(edits)]


def build_stress_pairs(samples, manual_edits=None, include_auto=True):
    """Auto-generate remove+distractor probes for every sample with evidence, plus manual
    edits, yielding >=30 multilingual pairs for paired stress evaluation."""
    pairs = []
    if include_auto:
        for key in samples:
            evidence = samples[key].get("evidence") or []
            if not evidence:
                continue
            first = evidence[0]["id"]
            pairs.append(_make_pair(samples, {"id": key, "kind": "remove", "evidence_id": first}, len(pairs)))
            pairs.append(_make_pair(samples, {"id": key, "kind": "distractor", "evidence_id": first}, len(pairs)))
    for edit in manual_edits or []:
        pairs.append(_make_pair(samples, edit, len(pairs)))
    return pairs


def evaluate_stress(pairs, backend):
    """Run a backend on each probe and on its parent; report stress accuracy (probe relation
    matches construction-expected) and hold accuracy (parent keeps its gold relation)."""
    def run(fields):
        try:
            output = backend.predict(dict(fields))
            return output.get("relation") if output.get("status") == "completed" else None
        except Exception:
            return None

    by_kind = defaultdict(lambda: {"n": 0, "ok": 0})
    stress_ok = hold_ok = hold_n = 0
    items = []
    for pair in pairs:
        pred = run({k: pair[k] for k in ("question", "answer", "evidence", "lang")})
        ok = pred == pair["expected_relation"]
        stress_ok += ok
        by_kind[pair["kind"]]["n"] += 1
        by_kind[pair["kind"]]["ok"] += ok
        hold = None
        if pair["parent_relation"]:
            pred0 = run({k: pair[k] for k in ("question", "answer", "lang")} | {"evidence": pair["original_evidence"]})
            hold = pred0 == pair["parent_relation"]
            hold_n += 1
            hold_ok += hold
        items.append({"pair_id": pair["pair_id"], "kind": pair["kind"], "pred": pred,
                      "expected": pair["expected_relation"], "stress_ok": ok, "hold_ok": hold})
    n = len(pairs)
    return {"pairs": n, "stress_correct": stress_ok, "stress_acc": ratio(stress_ok, n),
            "hold_total": hold_n, "hold_correct": hold_ok, "hold_acc": ratio(hold_ok, hold_n),
            "by_kind": {k: {"n": v["n"], "stress_acc": ratio(v["ok"], v["n"])} for k, v in by_kind.items()},
            "items": items}


def summary(samples, predictions):
    result = evaluate(samples, predictions)
    result["by_language"] = {}
    for lang in sorted({v["lang"] for v in samples.values()}):
        part = evaluate({k: v for k, v in samples.items() if v["lang"] == lang}, predictions)
        part.pop("items")
        result["by_language"][lang] = part
    return result


def calibration(predictions, samples):
    """Confidence calibration + selective-prediction report from predictions carrying 'scores'.

    Returns None when no completed row exposes a scores list of len(LABELS). ECE is 10-bin
    multiclass confidence calibration error; selective = accuracy on top-confidence subset.
    """
    rows = []
    for sid, sample in samples.items():
        out = predictions.get(sid, {})
        if out.get("status") != "completed":
            continue
        scores = out.get("scores")
        if not (isinstance(scores, list) and len(scores) == len(LABELS)):
            continue
        order = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)
        rows.append({"gold": sample["reference"]["relation"], "pred": out["relation"],
                     "conf": scores[order[0]]})
    if not rows:
        return None
    n = len(rows)
    acc = sum(r["pred"] == r["gold"] for r in rows) / n
    bins = 10
    stats = [[0, 0.0, 0] for _ in range(bins)]
    for r in rows:
        i = min(bins - 1, int(r["conf"] * bins))
        stats[i][0] += 1
        stats[i][1] += r["conf"]
        stats[i][2] += (r["pred"] == r["gold"])
    ece = sum((cnt / n) * abs(correct / cnt - sum_conf / cnt)
              for cnt, sum_conf, correct in stats if cnt)
    ordered = sorted(rows, key=lambda r: r["conf"], reverse=True)
    selective = {}
    for cov in (1.0, 0.9, 0.8, 0.7, 0.5):
        k = max(1, int(round(cov * n)))
        subset = ordered[:k]
        selective[str(cov)] = round(sum(r["pred"] == r["gold"] for r in subset) / k, 4)
    return {"n": n, "accuracy": round(acc, 4), "ece": round(ece, 4),
            "selective_by_confidence": selective}


def selective_policy(predictions, samples, thresholds=(0.5, 0.6, 0.7, 0.8, 0.9)):
    """Per-confidence-threshold routing policy: coverage, auto-accuracy on covered rows,
    how many total errors and refutes<->insufficient confusion errors get deferred to a human.
    Returns None when no completed prediction exposes scores."""
    rows = []
    for sid, sample in samples.items():
        out = predictions.get(sid, {})
        if out.get("status") != "completed":
            continue
        scores = out.get("scores")
        if not (isinstance(scores, list) and len(scores) == len(LABELS)):
            continue
        gold = sample["reference"]["relation"]
        err = out["relation"] != gold
        ri = (out["relation"] in ("refutes", "insufficient")
              and gold in ("refutes", "insufficient") and err)
        rows.append({"conf": max(scores), "err": err, "ri": ri})
    if not rows:
        return None
    n = len(rows)
    total_err = sum(r["err"] for r in rows)
    ri_err = sum(r["ri"] for r in rows)
    by = {}
    for t in thresholds:
        covered = [r for r in rows if r["conf"] >= t]
        deferred = [r for r in rows if r["conf"] < t]
        auto = (sum(not r["err"] for r in covered) / len(covered)) if covered else None
        by[str(t)] = {
            "coverage": round(len(covered) / n, 4),
            "auto_accuracy": (round(auto, 4) if auto is not None else None),
            "deferred": len(deferred),
            "error_deferral": (round(sum(r["err"] for r in deferred) / total_err, 4) if total_err else None),
            "refins_error_deferral": (round(sum(r["ri"] for r in deferred) / ri_err, 4) if ri_err else None),
        }
    return {"n": n, "total_errors": total_err, "refins_errors": ri_err, "by_threshold": by}


def ensemble_predictions(preds_a, preds_b, label_order):
    """Probability-average two models' completed predictions whose scores align by label_order."""
    out = {}
    for sid, pa in preds_a.items():
        pb = preds_b.get(sid)
        if not pb or pa.get("status") != "completed" or pb.get("status") != "completed":
            continue
        sa, sb = pa.get("scores"), pb.get("scores")
        if not (isinstance(sa, list) and isinstance(sb, list) and len(sa) == len(sb) == len(label_order)):
            continue
        avg = [(x + y) / 2.0 for x, y in zip(sa, sb)]
        best = max(range(len(avg)), key=lambda j: avg[j])
        out[sid] = {"status": "completed", "relation": label_order[best],
                    "evidence_ids": [], "spans": [], "scores": avg}
    return out


class _EnsembleBackend:
    """Backend adapter that averages two local adapters' probabilities (for stress-eval etc.)."""

    def __init__(self, a, b, label_order):
        self.a, self.b, self.order = a, b, label_order

    def predict(self, fields):
        merged = ensemble_predictions({"_": self.a.predict(fields)},
                                      {"_": self.b.predict(fields)}, self.order)
        return merged.get("_", {"status": "failed"})


def render(result, samples, predictions, include_text, baseline=None):
    esc = html.escape
    names = {"supports": "支持", "refutes": "反驳", "insufficient": "证据不足",
             "missing": "缺失", "abstained": "弃判", "failed": "失败"}
    def status(row):
        return names.get(row.get("relation") if row.get("status") == "completed"
                         else row.get("status"), "缺失")
    def pct(n):
        return "—" if n is None else f"{n:.1%}"
    def metric(row):
        return "".join(f"<td>{val}</td>" for val in [row["total"], row["scored"],
                       *[pct(row[k]) for k in ("coverage", "macro_f1", "char_f1", "normal_fpr")]])
    def show(row, out):
        if out.get("status") != "completed":
            return esc(str(out.get("reason", "缺失")))
        pts = positions(out)  # spans may be None (unknown) -> no marks
        body = "".join("<mark>"+esc(c)+"</mark>" if i in pts else esc(c)
                       for i,c in enumerate(row["answer"]))
        ids = out.get("evidence_ids")
        ids_txt = "（证据引用未知）" if ids is None else ", ".join(ids)
        return body + " · " + esc(ids_txt)
    lines = ["""<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>YueJian Studio</title><style>
body{margin:0;background:#f3f6fa;color:#142f42;font:16px/1.65 system-ui}
main{max-width:1050px;margin:auto;padding:4vw}header{color:#096761;font-weight:700}
table,details{background:white;border-radius:8px;width:100%;margin:10px 0}
td,th{padding:10px;border-bottom:1px solid #dfebee;text-align:right;white-space:nowrap}
th:first-child{text-align:left}summary{padding:13px;cursor:pointer}
summary b{color:#00716d}details p{padding:0 15px;overflow-wrap:anywhere}
details[data-tag=退化] b{color:#b43430}mark{background:#ffda98}
input,select{padding:9px;border:1px solid #9cb3c3;border-radius:5px;font:inherit}
small{color:#456378}</style><main><header>YUEJIAN / STUDIO　·　本地离线报告</header>
<h1>证据核验与版本回归</h1>"""]
    if result.get("demo"):
        lines.append("<b>模拟预测演示 · 所有数字仅用于核对评测程序，不代表模型性能。</b>")
    lines.append("<div style='overflow:auto'><table><tr><th>范围</th><th>总数</th><th>已评分</th><th>完成率</th><th>三态 F1</th><th>字符 F1</th><th>正常误报率</th></tr>")
    for name, part in [("当前", result), ("基线", result.get("baseline")), *result.get("by_language", {}).items()]:
        if part is not None:
            lines.append("<tr><th>"+esc(name)+"</th>"+metric(part)+"</tr>")
    lines.append("</table></div><small>— 表示不可计算。修复与退化按三态判断统计。未完成样本单列。</small>")
    st = result.get("status") or {}
    if st:
        parts = "，".join(f"{names.get(k, k)} {v}" for k, v in st.items() if v)
        lines.append("<small>状态分布：%s　·　最坏情况正常误报率 %s</small>"
                     % (esc(parts), pct(result.get("worst_case_normal_fpr"))))
    cal = result.get("calibration")
    if cal:
        lines.append("<small>校准 ECE %s　·　50%%覆盖准确率 %s</small>"
                     % (esc(str(cal.get("ece"))), pct((cal.get("selective_by_confidence") or {}).get("0.5"))))
    sp = result.get("selective_policy")
    if sp:
        t7 = (sp.get("by_threshold") or {}).get("0.7") or {}
        lines.append("<small>弃判@0.7 覆盖 %s　·　自动准确率 %s　·　捕获错误 %s</small>"
                     % (pct(t7.get("coverage")), pct(t7.get("auto_accuracy")), pct(t7.get("error_deferral"))))
    pc = result.get("per_class") or {}
    if pc:
        lines.append("<h2>分类别指标（三态）</h2><div style='overflow:auto'><table>"
                     "<tr><th>关系</th><th>精确率</th><th>召回率</th><th>F1</th></tr>")
        for lab in LABELS:
            m = pc.get(lab, {})
            lines.append("<tr><th>" + esc(names.get(lab, lab)) + "</th>" +
                         "".join("<td>" + pct(m.get(k)) + "</td>" for k in ("precision", "recall", "f1")) + "</tr>")
        lines.append("</table></div>")
    tags = Counter()
    cards = []
    for key, item in result["items"].items():
        row, out = samples[key], predictions.get(key, {})
        prev = (baseline or {}).get(key, {})
        tag = item.get("outcome", "未完成" if item["status"] != "completed" else "已完成")
        tags[tag] += 1
        pair = status(prev)+" → " if baseline is not None else ""
        issues = " · ".join(label for field,label in [("span_ok","位置不符"),("citation_ok","引用不符"),("relation_ok","关系不符")] if item.get(field) is False)
        cards.append(f'<details data-tag="{tag}" data-lang="{esc(row["lang"])}"><summary><b>{tag}</b>　{esc(key)}　{pair}{status(out)}　{issues}</summary>')
        if "reference" in item:
            cards.append("<p>参考判断 · "+names[item["reference"]]+"</p>")
        if include_text:
            cards.append("<p>"+esc(row["question"])+"</p>")
            for e in row["evidence"]:
                cards.append("<p>"+esc(e["id"]+" · "+e["text"])+"</p>")
            if baseline is not None:
                cards.append("<p>基线 · "+show(row,prev)+"</p>")
            cards.append("<p>当前 · "+show(row,out)+"</p>")
            if "reference" in row:
                cards.append("<p>参考 · "+show(row,dict(row["reference"],status="completed"))+"</p>")
        else:
            cards.append("<p>原文已隐藏。仅在可信环境启用 --include-text。</p>")
        cards.append("</details>")
    lines.append('<h2>逐条复核</h2><input id="query" placeholder="搜索编号或内容"> ')
    for field, title, options in [("tag","全部结果",tags),("lang","全部语言",Counter(r["lang"] for r in samples.values()))]:
        lines.append(f'<select id="{field}"><option value="">{title}</option>')
        lines.extend(f'<option value="{esc(k)}">{esc(k)} ({v})</option>' for k,v in options.items())
        lines.append('</select> ')
    return ''.join(lines+cards)+"""</main><script>
const el=id=>document.getElementById(id);
function filterRows(){for(const d of document.querySelectorAll('details')){
d.hidden=['tag','lang'].some(k=>el(k).value && d.dataset[k]!==el(k).value)||
!d.textContent.toLowerCase().includes(el('query').value.toLowerCase())}}
document.addEventListener('input',filterRows);document.addEventListener('change',filterRows)
</script></html>"""


def export_report(result, fmt="json", share=False):
    """Render a summary report (json/csv/md). share=True omits per-item detail from JSON."""
    data = {k: v for k, v in result.items() if k != "items"}
    if fmt == "json":
        payload = dict(data)
        if not share:
            payload["items"] = result.get("items", {})
        return json.dumps(payload, ensure_ascii=False, indent=2)
    if fmt == "md":
        keys = ("schema_version", "total", "coverage", "scored", "macro_f1", "char_f1",
                "char_precision", "char_recall", "normal_fpr", "worst_case_normal_fpr")
        lines = ["# YueJian Eval report", "", "| field | value |", "|---|---|"]
        lines += [f"| {k} | {data.get(k)} |" for k in keys]
        lines += ["", "## per-class", "| class | precision | recall | f1 |", "|---|---|---|---|"]
        for k in LABELS:
            v = (result.get("per_class") or {}).get(k, {})
            lines.append(f"| {k} | {v.get('precision')} | {v.get('recall')} | {v.get('f1')} |")
        cal = data.get("calibration")
        if cal:
            lines += ["", "## calibration", f"- ECE: {cal.get('ece')}",
                      f"- selective_by_confidence: {cal.get('selective_by_confidence')}"]
        sp = data.get("selective_policy")
        if sp:
            lines += ["", "## selective_policy (by confidence threshold)"]
            for t, v in (sp.get("by_threshold") or {}).items():
                lines.append(f"- t={t}: coverage {v.get('coverage')} auto_acc {v.get('auto_accuracy')} "
                             f"err_def {v.get('error_deferral')}")
        return "\n".join(lines) + "\n"
    if fmt == "csv":
        import csv as _csv
        import io
        buf = io.StringIO()
        writer = _csv.writer(buf)
        writer.writerow(["id", "status", "lang", "prediction", "reference",
                         "relation_ok", "span_ok", "citation_ok", "outcome"])
        for sid, item in result.get("items", {}).items():
            writer.writerow([sid, item.get("status"), item.get("lang"), item.get("prediction"),
                             item.get("reference"), item.get("relation_ok"), item.get("span_ok"),
                             item.get("citation_ok"), item.get("outcome", "")])
        return buf.getvalue()
    raise ValueError("unknown report format: %s" % fmt)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version="yuejian-eval " + __version__)
    parser.add_argument("samples", type=Path, nargs="?")
    parser.add_argument("--predictions", type=Path)
    parser.add_argument("--baseline", type=Path)
    parser.add_argument("--html", type=Path)
    parser.add_argument("--include-text", action="store_true")
    parser.add_argument("--stress", type=Path, help="JSON edit list, output unlabeled JSONL")
    parser.add_argument("--demo", action="store_true", help="mark synthetic runs")
    parser.add_argument("--plan", action="store_true", help="print run fingerprint and dataset shape, do not run")
    parser.add_argument("--report", type=Path, help="write a summary report (json/csv/md)")
    parser.add_argument("--report-format", choices=("json", "csv", "md"), default="json")
    parser.add_argument("--local-model", type=Path, help="run a local HF tristate model dir (needs torch/transformers)")
    parser.add_argument("--backend-config", type=Path,
                        help="JSON backend config driven through the registry (kind mock|openai|command|local|local_tristate)")
    parser.add_argument("--label-order", default="supports,refutes,insufficient",
                        help="positional class order of the local model outputs, or 'auto' to derive from config id2label names")
    parser.add_argument("--max-length", type=int, default=512)
    parser.add_argument("--device", default=None, help="cpu / cuda / cuda:0 (default: auto)")
    parser.add_argument("--baseline-local-model", type=Path, help="run a second local model as baseline for regression")
    parser.add_argument("--ensemble-local-model", type=Path, help="probability-average with --local-model (two-model ensemble)")
    parser.add_argument("--pairwise-stage1", type=Path, help="v7 pairwise stage1 dir (insufficient-vs-has-evidence binary)")
    parser.add_argument("--pairwise-stage2", type=Path, help="v7 pairwise stage2 dir (supports-vs-refutes binary)")
    parser.add_argument("--pairwise-threshold", type=float, default=0.5, help="stage1 insufficient threshold (default 0.5)")
    parser.add_argument("--profile", type=Path, help="JSON profile (stage1/stage2/threshold/max_length/label_order) for pairwise")
    parser.add_argument("--soft-band", action="store_true", help="annotate a 4-band label (incl partially_supported) from continuous scores")
    parser.add_argument("--soft-band-hi", type=float, default=0.70, help="strong-band threshold (default 0.70)")
    parser.add_argument("--soft-band-lo", type=float, default=0.30, help="partial-band lower threshold (default 0.30)")
    parser.add_argument("--soft-band-weak-refutes", action="store_true", help="also emit the symmetric partially_refutes band")
    parser.add_argument("--save-predictions", type=Path, help="write the produced predictions as JSONL")
    parser.add_argument("--stress-eval", type=Path, help="evaluate a stress-pairs JSONL with --local-model")
    parser.add_argument("--list-tools", action="store_true",
                        help="list installed yuejian_tools module names (JSON) and exit")
    args = parser.parse_args()
    if getattr(args, "list_tools", False):
        import pkgutil
        try:
            import yuejian_tools as _tools_pkg
        except ImportError:  # source checkout: tools/ is not named yuejian_tools
            import tools as _tools_pkg
        names = sorted(m.name for m in pkgutil.iter_modules(_tools_pkg.__path__))
        print(json.dumps({"yuejian_eval": __version__, "n_tools": len(names), "tools": names}, ensure_ascii=False, indent=2))
        return 0
    if args.profile:
        prof = json.loads(args.profile.read_text(encoding="utf-8-sig"))
        base = args.profile.parent

        def _resolve(value):
            if not value:
                return None
            p = Path(value)
            return p if p.is_absolute() else (base / p)

        if prof.get("stage1") and not args.pairwise_stage1:
            args.pairwise_stage1 = _resolve(prof["stage1"])
        if prof.get("stage2") and not args.pairwise_stage2:
            args.pairwise_stage2 = _resolve(prof["stage2"])
        if prof.get("threshold") is not None and args.pairwise_threshold == 0.5:
            args.pairwise_threshold = float(prof["threshold"])
        if prof.get("max_length") and args.max_length == 512:
            args.max_length = int(prof["max_length"])
        if prof.get("label_order") and args.label_order == "supports,refutes,insufficient":
            args.label_order = prof["label_order"]
        if prof.get("soft_band"):
            args.soft_band = True
            if isinstance(prof["soft_band"], dict):
                args.soft_band_hi = float(prof["soft_band"].get("hi", args.soft_band_hi))
                args.soft_band_lo = float(prof["soft_band"].get("lo", args.soft_band_lo))
    try:
        if args.stress_eval:
            check(not (args.predictions or args.html or args.baseline or args.include_text or args.stress or args.plan
                       or args.baseline_local_model or args.save_predictions or args.backend_config),
                  "--stress-eval runs alone")
            check(args.local_model, "--stress-eval needs --local-model")
            from local_backend import LocalRelationAdapter
            from labels import resolve_order
            order = resolve_order(args.label_order, args.local_model)
            pairs = [json.loads(line) for line in
                     args.stress_eval.read_text(encoding="utf-8-sig").splitlines() if line.strip()]
            check(isinstance(pairs, list) and pairs, "empty stress-eval pairs")
            adapter = LocalRelationAdapter(str(args.local_model), label_order=order,
                                           max_length=args.max_length, device=args.device)
            if args.ensemble_local_model:
                adapter2 = LocalRelationAdapter(str(args.ensemble_local_model), label_order=order,
                                                max_length=args.max_length, device=args.device)
                adapter = _EnsembleBackend(adapter, adapter2, order)
            report = evaluate_stress(pairs, adapter)
            report.pop("items", None)
            if args.report:
                args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
            print(json.dumps(report, ensure_ascii=True, indent=2))
            return
        check(args.samples is not None, "supply a samples file (or use --stress-eval)")
        samples = load(args.samples)
        if args.plan:
            check(not (args.predictions or args.html or args.baseline or args.include_text or args.stress or args.local_model
                       or args.baseline_local_model or args.save_predictions or args.ensemble_local_model or args.backend_config),
                  "--plan is standalone")
            print(json.dumps({"plan": fingerprint(samples, config={"cmd": "plan"}),
                              "n": len(samples),
                              "languages": sorted({v["lang"] for v in samples.values()}),
                              "statuses": list(STATUSES)}, indent=2))
            return
        if args.stress:
            check(not (args.predictions or args.html or args.baseline or args.include_text or args.local_model
                       or args.baseline_local_model or args.save_predictions or args.ensemble_local_model or args.backend_config), "stress runs separately")
            edits = json.loads(args.stress.read_text(encoding="utf-8-sig"))
            check(isinstance(edits, list) and edits, "expected nonempty edit list")
            for row in stress(samples, edits).values():
                print(json.dumps(row, ensure_ascii=True))
            return
        pairwise_active = bool(args.pairwise_stage1 or args.pairwise_stage2)
        if pairwise_active:
            check(args.pairwise_stage1 and args.pairwise_stage2,
                  "--pairwise-stage1 and --pairwise-stage2 must be given together")
            check(not (args.local_model or args.ensemble_local_model or args.predictions or args.backend_config),
                  "--pairwise-* cannot be combined with --local-model/--ensemble-local-model/--predictions/--backend-config")
        if args.local_model and args.predictions:
            parser.error("--predictions and --local-model are mutually exclusive")
        if args.backend_config and (args.predictions or args.local_model or pairwise_active):
            parser.error("--backend-config is mutually exclusive with --predictions/--local-model/--pairwise-*")
        if args.ensemble_local_model:
            check(args.local_model, "--ensemble-local-model requires --local-model")
            check(not args.predictions, "--ensemble-local-model not with --predictions")
        if not (args.predictions or args.local_model or pairwise_active or args.backend_config):
            check(not (args.html or args.baseline or args.include_text), "supply --predictions or --local-model")
            print(json.dumps(audit(samples), indent=2))
            return
        if pairwise_active:
            from local_backend import PairwiseTwoStageAdapter
            adapter = PairwiseTwoStageAdapter(str(args.pairwise_stage1), str(args.pairwise_stage2),
                                              threshold=args.pairwise_threshold,
                                              max_length=args.max_length, device=args.device)
            predictions = {out["id"]: {k: v for k, v in out.items() if k != "id"}
                           for out in infer(samples, adapter)}
        elif args.local_model:
            from local_backend import LocalRelationAdapter
            from labels import resolve_order
            order = resolve_order(args.label_order, args.local_model)
            adapter = LocalRelationAdapter(str(args.local_model), label_order=order,
                                           max_length=args.max_length, device=args.device)
            predictions = {out["id"]: {k: v for k, v in out.items() if k != "id"}
                           for out in infer(samples, adapter)}
            if args.ensemble_local_model:
                adapter2 = LocalRelationAdapter(str(args.ensemble_local_model), label_order=order,
                                                max_length=args.max_length, device=args.device)
                preds2 = {out["id"]: {k: v for k, v in out.items() if k != "id"}
                          for out in infer(samples, adapter2)}
                predictions = ensemble_predictions(predictions, preds2, order)
        elif args.backend_config:
            from backends import build_backend
            cfg = json.loads(args.backend_config.read_text(encoding="utf-8-sig"))
            adapter = build_backend(cfg)
            if not hasattr(adapter, "predict") and hasattr(adapter, "verdict"):
                class _VerdictShim:  # adapt verdict(sample)->predict(sample) for the runner-style backends
                    def __init__(self, base):
                        self.base = base
                    def capabilities(self):
                        return self.base.capabilities()
                    def predict(self, sample):
                        return self.base.verdict(sample)
                adapter = _VerdictShim(adapter)
            predictions = {out["id"]: {k: v for k, v in out.items() if k != "id"}
                           for out in infer(samples, adapter)}
        else:
            predictions = load(args.predictions, samples)
        if args.save_predictions:
            with args.save_predictions.open("w", encoding="utf-8") as stream:
                for key, out in predictions.items():
                    stream.write(json.dumps({"id": key, **out}, ensure_ascii=False) + "\n")
        result = summary(samples, predictions)
        if args.soft_band:
            from local_backend import soft_band
            counts = {}
            for out in predictions.values():
                sc = out.get("scores")
                if sc and len(sc) == 3:
                    band = soft_band(sc, hi=args.soft_band_hi, lo=args.soft_band_lo, weak_refutes=args.soft_band_weak_refutes)
                    out["band"] = band
                    counts[band] = counts.get(band, 0) + 1
            if counts:
                result["soft_band"] = {"hi": args.soft_band_hi, "lo": args.soft_band_lo, "counts": counts,
                                       "note": "auxiliary experimental annotation; gold 3-class metrics unchanged"}
        cal = calibration(predictions, samples)
        if cal:
            result["calibration"] = cal
        sp = selective_policy(predictions, samples)
        if sp:
            result["selective_policy"] = sp
        result["schema_version"] = SCHEMA_VERSION
        result["audit"] = audit(samples)
        result["demo"] = args.demo or (args.predictions is not None and args.predictions.name in ("demo-a.jsonl", "demo-b.jsonl"))
        result["sha256"] = {k: hashlib.sha256(v.read_bytes()).hexdigest()
                            for k,v in vars(args).items() if k in ("samples","predictions","baseline") and v}
        baseline = None
        if args.baseline and args.baseline_local_model:
            parser.error("--baseline and --baseline-local-model are mutually exclusive")
        if args.baseline:
            baseline = load(args.baseline, samples)
        elif args.baseline_local_model:
            from local_backend import LocalRelationAdapter
            from labels import resolve_order
            border = resolve_order(args.label_order, args.baseline_local_model)
            base_adapter = LocalRelationAdapter(str(args.baseline_local_model), label_order=border,
                                                max_length=args.max_length, device=args.device)
            baseline = {out["id"]: {k: v for k, v in out.items() if k != "id"}
                        for out in infer(samples, base_adapter)}
        if baseline is not None:
            old = summary(samples, baseline)
            compare(old, result)
            result["baseline"] = {k: v for k, v in old.items() if k != "items"}
        if args.html:
            with args.html.open("x", encoding="utf-8") as stream:
                stream.write(render(result, samples, predictions, args.include_text, baseline))
        if args.report:
            args.report.write_text(export_report(result, args.report_format), encoding="utf-8")
        print(json.dumps(result, ensure_ascii=True, indent=2))
    except (ValueError, OSError, KeyError, TypeError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
