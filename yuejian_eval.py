"""YueJian Eval: offline evaluation of external predictions."""
import argparse
import html
import json
from collections import Counter
from pathlib import Path

LABELS = ("supports", "refutes", "insufficient")


def check(ok, message):
    if not ok:
        raise ValueError(message)


def string(value):
    return isinstance(value, str) and bool(value.strip())


def positions(record):
    return {i for span in record["spans"] for i in range(span["start"], span["end"])}


def validate_label(record, sample):
    check(isinstance(record, dict) and record.get("relation") in LABELS, "invalid relation")
    ids = record.get("evidence_ids")
    valid = {e["id"] for e in sample["evidence"]}
    check(isinstance(ids, list) and all(string(x) and x in valid for x in ids)
          and len(ids) == len(set(ids)), "invalid citation")
    check(bool(ids) == (record["relation"] != "insufficient"), "citation required or unexpected")
    spans = record.get("spans")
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
                row = json.loads(line)
                check(isinstance(row, dict) and string(row.get("id")), "missing id")
                key = row["id"]
                check(key not in rows, "duplicate id")
                if samples is None:
                    check(all(string(row.get(k)) for k in ("question", "answer", "group_id"))
                          and row.get("lang") in ("zh", "yue", "en"), "invalid sample fields")
                    ev = row.get("evidence")
                    check(isinstance(ev, list) and all(isinstance(e, dict) and string(e.get("id"))
                          and string(e.get("text")) for e in ev), "invalid evidence")
                    check(len({e["id"] for e in ev}) == len(ev), "duplicate evidence")
                    if "reference" in row:
                        ref = row["reference"]
                        validate_label(ref, row)
                        check(bool(ref["spans"]) == (ref["relation"] == "refutes"),
                              "reference span inconsistent with relation")
                else:
                    check(key in samples, "unknown sample id")
                    if row.get("status") == "completed":
                        validate_label(row, samples[key])
                    else:
                        check(row.get("status") in ("failed", "abstained")
                              and string(row.get("reason")), "invalid status or missing reason")
                rows[key] = row
            except ValueError as error:
                raise ValueError(f"{Path(path).name}:{number}: {error}") from error
    check(rows or samples is not None, "empty dataset")
    return rows


def ratio(a, b):
    return a / b if b else None


def evaluate(samples, predictions):
    counts, gold, pred, hits = Counter(), Counter(), Counter(), Counter()
    tp = actual = guessed = false_alarms = unprocessed = 0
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
        x, y = positions(ref), positions(output)
        if a != "insufficient":
            tp += len(x & y)
            actual += len(x)
            guessed += len(y)
        false_alarms += int(a == "supports" and bool(y))
        info.update(reference=a, relation_ok=a == b, span_ok=x == y,
                    citation_ok=set(ref["evidence_ids"]) == set(output["evidence_ids"]))
    macro = None
    if all(gold[k] for k in LABELS):
        macro = sum(2 * hits[k] / (gold[k] + pred[k]) for k in LABELS) / 3
    return {"total": len(samples), "status": dict(counts),
            "coverage": ratio(counts["completed"], len(samples)),
            "scored": sum(gold.values()), "class_counts": dict(gold),
            "macro_f1": macro, "char_f1": ratio(2 * tp, actual + guessed),
            "normal_fpr": ratio(false_alarms, gold["supports"]),
            "unfinished_normal": unprocessed, "items": details}


def compare(old, new):
    for key, item in new["items"].items():
        prior = old["items"][key]
        changes = []
        for field in ("status", "prediction", "relation_ok", "span_ok", "citation_ok"):
            if prior.get(field) != item.get(field):
                changes.append(f"{field}: {prior.get(field)} → {item.get(field)}")
        item["changes"] = changes


def render(result, samples, predictions, include_text):
    esc = html.escape
    lines = ['<!doctype html><meta charset="utf-8"><title>YueJian Eval</title>',
             '<style>body{font:16px/1.6 system-ui;margin:4% auto;max-width:980px;color:#163651}'
             'summary{padding:10px;cursor:pointer;border-bottom:1px solid #ddd}'
             'pre{white-space:pre-wrap;overflow-wrap:anywhere}mark{background:#ffd597}</style>',
             '<h1>YueJian Eval · 证据评测</h1><p>展开查看详情。null 表示不可计算。</p>',
             '<pre>' + esc(json.dumps({k: v for k, v in result.items() if k != "items"},
                                      ensure_ascii=False, indent=2)) + '</pre>']
    for key, item in result["items"].items():
        row = samples[key]
        pred = predictions.get(key, {})
        errors = [k + "=false" for k, v in item.items() if v is False]
        title = ' · '.join([key, item["status"], item.get("prediction", ""), *errors])
        lines.append('<details><summary>' + esc(title) + '</summary>')
        lines.append('<pre>' + esc(json.dumps(item, ensure_ascii=False, indent=2)) + '</pre>')
        if include_text:
            lines.append('<p>' + esc(row["question"]) + '</p>')
            for label, obj in [('参考', row.get('reference')), ('预测', pred if item["status"] == 'completed' else None)]:
                if obj:
                    points = positions(obj)
                    text = ''.join('<mark>' + esc(c) + '</mark>' if i in points else esc(c)
                                   for i, c in enumerate(row["answer"]))
                    lines.append('<p>' + label + ' ' + text + ' · ' + esc(', '.join(obj["evidence_ids"])) + '</p>')
            for e in row["evidence"]:
                lines.append('<p>' + esc(e["id"] + ' ' + e["text"]) + '</p>')
            lines.append('<p>' + esc(str(pred.get("reason", ""))) + '</p>')
        lines.append('</details>')
    return ''.join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("samples", type=Path)
    parser.add_argument("--predictions", type=Path)
    parser.add_argument("--baseline", type=Path)
    parser.add_argument("--html", type=Path)
    parser.add_argument("--include-text", action="store_true")
    args = parser.parse_args()
    try:
        samples = load(args.samples)
        if not args.predictions:
            check(not (args.html or args.baseline or args.include_text), "supply --predictions")
            print(f"OK: {len(samples)} samples")
            return
        predictions = load(args.predictions, samples)
        result = evaluate(samples, predictions)
        if args.baseline:
            old = evaluate(samples, load(args.baseline, samples))
            compare(old, result)
            result["baseline"] = {k: v for k, v in old.items() if k != "items"}
        if args.html:
            with args.html.open("x", encoding="utf-8") as stream:
                stream.write(render(result, samples, predictions, args.include_text))
        print(json.dumps(result, ensure_ascii=True, indent=2))
    except (ValueError, OSError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
