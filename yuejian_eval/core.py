"""Validate JSONL and score two runs on one fixed reference set."""
import json
from collections import Counter, defaultdict
from pathlib import Path

LABELS = ("supports", "refutes", "insufficient")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique_keys(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "duplicate JSON key")
    return obj


def invalid_number(_):
    raise ValueError("non-finite JSON number")


def string(value):
    return isinstance(value, str) and bool(value.strip())


def rows(path, kind):
    seen = set()
    with Path(path).open("rb") as source:
        for number, raw in enumerate(source, 1):
            try:
                row = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique_keys,
                                 parse_constant=invalid_number)
                require(isinstance(row, dict) and string(row.get("id")), "expected object with id")
                json.dumps(row, ensure_ascii=False, allow_nan=False).encode()
                require(row["id"] not in seen, "duplicate id")
                seen.add(row["id"])
            except (UnicodeError, json.JSONDecodeError, RecursionError):
                raise ValueError(f"{kind} line {number}: invalid UTF-8 or JSON") from None
            except ValueError as exc:
                raise ValueError(f"{kind} line {number}: {exc}") from None
            yield f"{kind} line {number}", row


def positions(item, answer, loc):
    require(isinstance(item, dict) and item.get("relation") in LABELS,
            f"{loc}: invalid relation")
    spans = item.get("spans")
    require(isinstance(spans, list), f"{loc}: expected spans array")
    result = set()
    for span in spans:
        require(isinstance(span, dict), f"{loc}: invalid span")
        a, b = span.get("start"), span.get("end")
        require(type(a) is int and type(b) is int and 0 <= a < b <= len(answer)
                and answer[a:b] == span.get("text"), f"{loc}: invalid Unicode span")
        result.update(range(a, b))
    return result


def dataset(path):
    data = {}
    groups = defaultdict(set)
    for loc, row in rows(path, "data"):
        require(all(string(row.get(k)) for k in ("lang", "answer", "question")),
                f"{loc}: expected lang, answer and question")
        evidence = row.get("evidence")
        require(isinstance(evidence, list) and all(
            isinstance(e, dict) and string(e.get("id")) and string(e.get("text"))
            for e in evidence), f"{loc}: invalid evidence")
        ids = {e["id"] for e in evidence}
        require(len(ids) == len(evidence), f"{loc}: duplicate evidence id")
        ref = row.get("reference")
        gold = positions(ref, row["answer"], loc)
        links = ref.get("evidence_ids")
        require(isinstance(links, list) and all(string(i) and i in ids for i in links)
                and len(set(links)) == len(links)
                and bool(links) == (ref["relation"] != "insufficient"),
                f"{loc}: invalid reference citations")
        require(not gold or ref["relation"] == "refutes", f"{loc}: unexpected gold span")
        if "split" in row:
            require(string(row["split"]) and string(row.get("group_id")),
                    f"{loc}: split requires group_id")
            groups[row["group_id"]].add(row["split"])
        data[row["id"]] = (row, gold)
    require(data, "empty dataset")
    require(not groups or all("split" in r for r, _ in data.values()), "partial split metadata")
    require(all(len(s) == 1 for s in groups.values()), "group_id crosses splits")
    return data


def audit(path):
    data = dataset(path)
    return {"total": len(data), "languages": dict(Counter(r["lang"] for r, _ in data.values())),
            "relations": dict(Counter(r["reference"]["relation"] for r, _ in data.values()))}


def predictions(path, data, kind):
    result = {}
    for loc, pred in rows(path, kind):
        key = pred["id"]
        require(key in data, f"{loc}: unknown id")
        status = pred.get("status")
        require(status in ("completed", "failed", "abstained"), f"{loc}: invalid status")
        if status == "completed":
            marks = positions(pred, data[key][0]["answer"], loc)
            result[key] = (status, pred["relation"], marks)
        else:
            require(pred.get("relation") is None and pred.get("spans") is None,
                    f"{loc}: unfinished prediction must omit relation and spans")
            result[key] = (status, None, set())
    return result


MISSING = ("missing", None, frozenset())


def ratio(a, b):
    return a / b if b else None


def score(data, run):
    statuses, actual, guessed, hits = Counter(), Counter(), Counter(), Counter()
    overlap = marked = expected = supported = false_marks = support_total = 0
    for key, (row, gold) in data.items():
        status, label, marks = run.get(key, MISSING)
        truth = row["reference"]["relation"]
        statuses[status] += 1
        support_total += truth == "supports"
        if status != "completed":
            continue
        actual[truth] += 1
        guessed[label] += 1
        hits[label] += label == truth
        overlap += len(gold & marks)
        marked += len(marks)
        expected += len(gold)
        if truth == "supports":
            supported += 1
            false_marks += bool(marks)
    f1 = {k: ratio(2 * hits[k], actual[k] + guessed[k]) for k in LABELS}
    done = statuses["completed"]
    return {"total": len(data), **{k: statuses[k] for k in
            ("completed", "failed", "abstained", "missing")},
            "coverage": done / len(data), "correct": sum(hits.values()),
            "accuracy_completed": ratio(sum(hits.values()), done),
            "completed_by_class": {k: actual[k] for k in LABELS}, "f1": f1,
            "macro_f1": sum(f1.values()) / 3 if all(actual[k] for k in LABELS) else None,
            "character_f1": ratio(2 * overlap, marked + expected),
            "support_false_highlight_rate": ratio(false_marks, supported),
            "support_unfinished": support_total - supported}


def summary(data, run):
    languages = defaultdict(dict)
    for key, pair in data.items():
        languages[pair[0]["lang"]][key] = pair
    return {"overall": score(data, run),
            "languages": {lang: score(part, run) for lang, part in languages.items()}}


def evaluate(dataset_path, prediction_path):
    data = dataset(dataset_path)
    return summary(data, predictions(prediction_path, data, "predictions"))


def compare(dataset_path, before_path, after_path):
    data = dataset(dataset_path)
    before = predictions(before_path, data, "before")
    after = predictions(after_path, data, "after")
    counts = Counter()
    cases = []
    for key, (row, _) in data.items():
        a, b = before.get(key, MISSING), after.get(key, MISSING)
        truth = row["reference"]["relation"]
        if None in (a[1], b[1]):
            change = "incomplete"
        elif a[1] == truth:
            change = "kept_correct" if b[1] == truth else "regression"
        else:
            change = "fixed" if b[1] == truth else "still_wrong"
        counts[change] += 1
        cases.append({"id": key, "lang": row["lang"], "reference": truth,
                      "before": a[1] or a[0], "after": b[1] or b[0], "change": change,
                      "span_changed": a[2] != b[2] if change != "incomplete" else None})
    return {"before": summary(data, before), "after": summary(data, after),
            "changes": dict(counts), "cases": cases}
