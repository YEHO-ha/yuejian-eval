# -*- coding: utf-8 -*-
"""Config-driven generic research evaluation.

This is deliberately independent of YueJian-specific labels and model names.  A
task config specifies label mapping, input template, dataset field mapping,
adapter/model directory, inference parameters, evaluation protocol and output
directory.  Two local reference adapters are included for real-data flow tests:

* ``lexical_overlap_classifier`` (classification baseline)
* ``unsupported_ngram_span`` (character-span baseline)

They are deterministic baselines, not trained models; results must not be
reported as model superiority.  User adapters can be a Python module under an
explicit adapter root or an explicitly authorized command.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
import subprocess
import time
from collections import Counter

from .contracts import AgentError

DEFAULT_FIELDS = {"id": "id", "text": "text", "label": "gold", "context": "context", "spans": "gold_spans"}
DEFAULT_TEMPLATE = "{context}\n\n{text}"


def _read_json(path):
    try:
        with open(path, encoding="utf-8-sig") as fh:
            return json.load(fh)
    except (OSError, ValueError) as exc:
        raise AgentError("cannot read config %s: %s" % (path, exc))


def _resolve(value, base):
    if not isinstance(value, str) or not value.strip():
        return value
    value = os.path.expanduser(value)
    return os.path.abspath(value if os.path.isabs(value) else os.path.join(base, value))


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def load_task(config_path, task_name):
    raw = _read_json(config_path)
    base = os.path.dirname(os.path.abspath(config_path))
    tasks = raw.get("tasks") if isinstance(raw.get("tasks"), dict) else raw
    if not isinstance(tasks, dict) or task_name not in tasks:
        raise AgentError("generic task not found: %s" % task_name)
    task = dict(tasks[task_name])
    task["name"] = task_name
    task["config_path"] = os.path.abspath(config_path)
    task["_base"] = base
    task["kind"] = str(task.get("kind") or "classification")
    if task["kind"] not in ("classification", "character_span"):
        raise AgentError("unsupported generic task kind %r" % task["kind"])
    task["dataset"] = _resolve(task.get("dataset"), base)
    if not task["dataset"] or not os.path.isfile(task["dataset"]):
        raise AgentError("generic task dataset not found: %s" % task.get("dataset"))
    task["fields"] = dict(DEFAULT_FIELDS, **(task.get("fields") or {}))
    task["input_template"] = task.get("input_template") or DEFAULT_TEMPLATE
    task["inference"] = dict(task.get("inference") or {})
    task["protocol"] = dict(task.get("protocol") or {})
    task["labels"] = dict(task.get("labels") or {})
    task["output_dir"] = _resolve(task.get("output_dir") or ("runs/" + task_name), base)
    task["adapter"] = dict(task.get("adapter") or {})
    if task.get("model"):
        task["model"] = dict(task["model"])
        task["model"]["path"] = _resolve(task["model"].get("path"), base)
    return task


class LexicalOverlapClassifier:
    name = "lexical_overlap_classifier"
    network = False
    uses_model = False

    def __init__(self, params=None):
        self.threshold = float((params or {}).get("threshold", 0.60))

    def predict(self, rows, task):
        out = []
        token_re = re.compile(r"[A-Za-z0-9]+(?:['’\-][A-Za-z0-9]+)?")
        for row in rows:
            text = str(row.get(task["fields"]["text"]) or "")
            context = str(row.get(task["fields"]["context"]) or "")
            text_tokens = [x.lower() for x in token_re.findall(text)]
            context_tokens = set(x.lower() for x in token_re.findall(context))
            overlap = (sum(1 for x in text_tokens if x in context_tokens) / len(text_tokens)) if text_tokens else 0.0
            pred = 1 if overlap < self.threshold else 0
            out.append({"id": row.get(task["fields"]["id"]), "prediction": pred,
                        "score": round(1.0 - overlap, 6), "overlap": round(overlap, 6)})
        return out


class UnsupportedNgramSpan:
    name = "unsupported_ngram_span"
    network = False
    uses_model = False

    def __init__(self, params=None):
        params = params or {}
        self.min_words = int(params.get("min_words", 1))
        self.max_words = int(params.get("max_words", 5))
        self.token_re = re.compile(r"[A-Za-z0-9]+(?:['’\-][A-Za-z0-9]+)?")

    def predict(self, rows, task):
        out = []
        for row in rows:
            text = str(row.get(task["fields"]["text"]) or "")
            context = str(row.get(task["fields"]["context"]) or "").lower()
            matches = list(self.token_re.finditer(text))
            spans = []
            i = 0
            while i < len(matches):
                found = None
                for n in range(min(self.max_words, len(matches) - i), self.min_words - 1, -1):
                    parts = [matches[j].group(0) for j in range(i, i + n)]
                    phrase = " ".join(parts).lower()
                    if phrase not in context:
                        found = (matches[i].start(), matches[i + n - 1].end(), text[matches[i].start():matches[i + n - 1].end()])
                        break
                if found:
                    spans.append({"start": found[0], "end": found[1], "text": found[2]})
                    i += max(1, n)
                else:
                    i += 1
            # merge overlapping/adjacent spans
            merged = []
            for span in spans:
                if merged and span["start"] <= merged[-1]["end"]:
                    merged[-1]["end"] = max(merged[-1]["end"], span["end"])
                    merged[-1]["text"] = text[merged[-1]["start"]:merged[-1]["end"]]
                else:
                    merged.append(span)
            out.append({"id": row.get(task["fields"]["id"]), "spans": merged})
        return out


class PrecomputedAdapter:
    """Read a real model's precomputed predictions keyed by row id.

    This adapter is useful when a model was executed in an authorized environment
    and its prediction artifacts are available; it does not run or train a model.
    """
    network = False

    def __init__(self, spec, task):
        self.name = spec.get("name") or "precomputed"
        self.uses_model = bool(task.get("model"))
        self.path = _resolve(spec.get("predictions"), task["_base"])
        if not self.path or not os.path.isfile(self.path):
            raise AgentError("precomputed predictions file not found")
        self.rows = {}
        with open(self.path, encoding="utf-8-sig") as fh:
            for line in fh:
                if line.strip():
                    item = json.loads(line)
                    key = str(item.get("id"))
                    if key in self.rows:
                        raise AgentError("DUPLICATE_PREDICTION_ID: %s" % key)
                    self.rows[key] = item
        self.from_spans = bool(spec.get("prediction_from_spans", True))

    def predict(self, rows, task):
        out = []
        for row in rows:
            item = self.rows.get(str(row.get(task["fields"]["id"])))
            if item is None:
                raise AgentError("precomputed prediction missing for id %s" % row.get(task["fields"]["id"]))
            pred = dict(item)
            if task["kind"] == "classification" and "prediction" not in pred and self.from_spans:
                pred["prediction"] = 1 if pred.get("spans") else 0
            out.append(pred)
        return out


class LocalHFAdapter:
    """First-class local Hugging Face inference adapter (no network, no training).

    The adapter is deliberately explicit: the caller must provide a local model
    directory and a mode.  Labels come from the model's config, and a mismatch is
    reported instead of guessing.
    """
    network = False
    uses_model = True

    def __init__(self, spec, task):
        self.name = spec.get("name") or "hf_local"
        self.spec = dict(spec or {})
        self.params = dict(self.spec.get("params") or {})
        self.mode = str(self.params.get("mode") or "text_classification").lower()
        self.model_dir = (task.get("model") or {}).get("path")
        if not self.model_dir or not os.path.isdir(self.model_dir):
            raise AgentError("MODEL_NOT_FOUND: local model directory is missing")

    def predict(self, rows, task):
        from .model_adapters import HFClassificationAdapter
        req = []
        for row in rows:
            if self.mode == "nli":
                claim = row.get(task["fields"].get("premise", task["fields"].get("text", "premise")), "")
                evidence = row.get(task["fields"].get("hypothesis", task["fields"].get("context", "hypothesis")), "")
            else:
                claim = row.get(task["fields"].get("text", "text"), "")
                evidence = ""
            req.append({"id": row.get(task["fields"]["id"]), "claim": str(claim),
                        "evidence": str(evidence)})
        adapter = HFClassificationAdapter()
        result = adapter.predict(
            req, self.model_dir,
            batch_size=int(self.params.get("batch_size", task.get("inference", {}).get("batch_size", 16))),
            max_length=int(self.params.get("max_length", task.get("inference", {}).get("max_length", 384))),
            device=self.params.get("device") or "cpu")
        labels = [str(x) for x in (result.get("labels") or [])]
        if not labels:
            raise AgentError("MODEL_LABELS_MISSING: config.json has no id2label")
        out = []
        for row in result.get("rows") or []:
            scores = [float(x) for x in (row.get("scores") or [])]
            if not scores or len(scores) != len(labels):
                raise AgentError("MODEL_OUTPUT_SHAPE_MISMATCH")
            idx = max(range(len(scores)), key=lambda i: scores[i])
            out.append({"id": row.get("id"), "prediction": labels[idx],
                        "scores": {labels[i]: scores[i] for i in range(len(labels))},
                        "device": result.get("device")})
        return out


def _load_python_adapter(task):
    spec = task["adapter"]
    path = _resolve(spec.get("entry") or spec.get("path"), task["_base"])
    if not path or not os.path.isfile(path):
        raise AgentError("python adapter entry not found")
    roots = [_resolve(x, task["_base"]) for x in (task.get("adapter_roots") or [])]
    if roots and not any(os.path.commonpath([os.path.realpath(path), os.path.realpath(r)]) == os.path.realpath(r) for r in roots):
        raise AgentError("python adapter is outside configured adapter_roots")
    if spec.get("authorized") is not True:
        raise AgentError("python adapter requires authorized=true")
    mod_spec = importlib.util.spec_from_file_location("yj_generic_adapter", path)
    module = importlib.util.module_from_spec(mod_spec)
    mod_spec.loader.exec_module(module)
    fn = getattr(module, "predict", None)
    if not callable(fn):
        raise AgentError("python adapter must expose predict(rows, task)")
    class _Adapter:
        name = spec.get("name") or os.path.basename(path)
        network = False
        uses_model = bool(task.get("model"))
        def predict(self, rows, task):
            return fn(rows, task)
    return _Adapter()


def build_adapter(task):
    spec = task.get("adapter") or {}
    kind = str(spec.get("type") or "builtin").lower()
    if kind == "builtin":
        name = str(spec.get("name") or "lexical_overlap_classifier")
        if name == "lexical_overlap_classifier":
            return LexicalOverlapClassifier(spec.get("params"))
        if name == "unsupported_ngram_span":
            return UnsupportedNgramSpan(spec.get("params"))
        raise AgentError("unknown builtin adapter: %s" % name)
    if kind == "python":
        return _load_python_adapter(task)
    if kind == "hf_local":
        return LocalHFAdapter(spec, task)
    if kind == "precomputed":
        return PrecomputedAdapter(spec, task)
    if kind == "command":
        argv = spec.get("argv") or spec.get("command")
        if isinstance(argv, str):
            argv = [argv]
        if not isinstance(argv, list) or not argv:
            raise AgentError("command adapter needs argv")
        if spec.get("authorized") is not True:
            raise AgentError("command adapter requires authorized=true")
        if not os.path.isfile(argv[0]):
            raise AgentError("command adapter executable not found")
        class _CommandAdapter:
            name = "command"
            network = bool(spec.get("network", False))
            uses_model = bool(task.get("model"))
            def predict(self, rows, task):
                import tempfile
                with tempfile.TemporaryDirectory() as tmp:
                    inp, outp = os.path.join(tmp, "in.jsonl"), os.path.join(tmp, "out.jsonl")
                    with open(inp, "w", encoding="utf-8", newline="\n") as fh:
                        for row in rows:
                            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
                    args = list(argv) + ["--input", inp, "--output", outp]
                    if task.get("model", {}).get("path"):
                        args += ["--model", task["model"]["path"]]
                    proc = subprocess.run(args, capture_output=True, text=True, timeout=float(spec.get("timeout_seconds", 3600)))
                    if proc.returncode != 0:
                        raise AgentError("command adapter exited %d: %s" % (proc.returncode, proc.stderr[:300]))
                    got = []
                    with open(outp, encoding="utf-8") as fh:
                        for line in fh:
                            if line.strip():
                                got.append(json.loads(line))
                    return got
        return _CommandAdapter()
    raise AgentError("unsupported adapter type: %s" % kind)


def _read_rows(task):
    rows = []
    with open(task["dataset"], encoding="utf-8-sig") as fh:
        for lineno, line in enumerate(fh, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except ValueError as exc:
                raise AgentError("dataset row %d is not JSON: %s" % (lineno, exc))
            if not isinstance(row, dict):
                raise AgentError("dataset row %d must be an object" % lineno)
            rows.append(row)
    if not rows:
        raise AgentError("dataset is empty")
    return rows


def _render_input(row, task):
    values = {}
    for name, field in (task.get("fields") or {}).items():
        values[name] = row.get(field, "")
    template = task.get("input_template") or DEFAULT_TEMPLATE
    try:
        return template.format(**values)
    except (KeyError, ValueError) as exc:
        raise AgentError("input_template references unavailable field: %s" % exc)


def _label_map(task):
    mapping = task.get("labels", {}).get("mapping") or {}
    return {str(k): str(v) for k, v in mapping.items()}


def _map_label(value, mapping):
    key = str(value)
    return mapping.get(key, key)


def _classification_metrics(pairs):
    total = len(pairs)
    missing_predictions = sum(1 for g, p in pairs if p is None)
    invalid_gold = sum(1 for g, p in pairs if g is None)
    invalid_pred = sum(1 for g, p in pairs if p is None)
    scored = [(g, p) for g, p in pairs if g is not None and p is not None]
    labels = sorted(set(g for g, _ in scored))
    correct = sum(1 for g, p in scored if g == p)
    per = {}
    for label in labels:
        tp = sum(1 for g, p in scored if g == label and p == label)
        fp = sum(1 for g, p in scored if g != label and p == label)
        fn = sum(1 for g, p in scored if g == label and p != label)
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        per[label] = {"precision": round(precision, 6), "recall": round(recall, 6), "f1": round(f1, 6),
                      "support": sum(1 for g, _ in scored if g == label)}
    macro = sum(v["f1"] for v in per.values()) / len(per) if per else 0.0
    return {
        "kind": "classification", "total": total, "scored": len(scored), "coverage": (len(scored) / float(total)) if total else 0.0,
        "total_rows": total, "scored_rows": len(scored),
        "missing_predictions": missing_predictions, "invalid_gold": invalid_gold,
        "invalid_pred": invalid_pred,
        "accuracy": round(correct / len(scored), 6) if scored else None,
        "accuracy_scored": round(correct / len(scored), 6) if scored else None,
        "accuracy_full_as_wrong": round(correct / float(total), 6) if total else None,
        "macro_f1": round(macro, 6), "macro_f1_gold_labels": round(macro, 6),
        "per_class": per,
        "confusion": {g: {p: sum(1 for x, y in scored if x == g and y == p) for p in labels} for g in labels},
    }


def _char_sets(spans):
    chars = set()
    invalid = 0
    for span in spans or []:
        if not isinstance(span, dict):
            invalid += 1
            continue
        try:
            start, end = int(span.get("start")), int(span.get("end"))
        except (TypeError, ValueError):
            invalid += 1
            continue
        if 0 <= start < end:
            chars.update(range(start, end))
        else:
            invalid += 1
    return chars, invalid


def _span_metrics(pairs):
    tp = fp = fn = 0
    exact = 0
    invalid_span_count = 0
    rows_with_invalid = 0
    for gold, pred in pairs:
        g, gi = _char_sets(gold)
        p, pi = _char_sets(pred)
        invalid_span_count += gi + pi
        if gi or pi:
            rows_with_invalid += 1
        tp += len(g & p)
        fp += len(p - g)
        fn += len(g - p)
        if not gi and not pi and {
                tuple(sorted((x.get("start"), x.get("end")))) for x in (gold or []) if isinstance(x, dict)
        } == {tuple(sorted((x.get("start"), x.get("end")))) for x in (pred or []) if isinstance(x, dict)}:
            exact += 1
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    total = len(pairs)
    return {
        "kind": "character_span", "total": total, "scored": total,
        "coverage": 1.0 if total else 0.0,
        "total_rows": total, "scored_rows": total,
        "invalid_span_count": invalid_span_count,
        "rows_with_invalid_spans": rows_with_invalid,
        "char_precision": round(precision, 6), "char_recall": round(recall, 6),
        "char_f1": round(f1, 6), "exact_match": exact,
        "exact_match_valid": exact,
        "exact_match_full_as_wrong": exact,
    }


def run_task(config_path, task_name, out_dir=None, confirm=False):
    if not confirm:
        raise AgentError("generic evaluation requires confirm=True")
    task = load_task(config_path, task_name)
    target = _resolve(out_dir, os.getcwd()) if out_dir else task["output_dir"]
    if os.path.exists(target) and os.listdir(target):
        raise AgentError("output directory is not empty; refusing to overwrite: %s" % target)
    os.makedirs(target, exist_ok=True)
    rows = _read_rows(task)
    ids = [str(r.get(task["fields"]["id"])) for r in rows if isinstance(r, dict)]
    counts = Counter(ids)
    duplicate_ids = sorted([x for x, n in counts.items() if n > 1])
    if duplicate_ids:
        raise AgentError("DUPLICATE_DATASET_ID: row pairing is ambiguous for %s" % duplicate_ids[:10])
    prepared = []
    for row in rows:
        item = dict(row)
        item["_input"] = _render_input(row, task)
        prepared.append(item)
    rows = prepared
    adapter = build_adapter(task)
    started = time.strftime("%Y-%m-%dT%H:%M:%S")
    preds = adapter.predict(rows, task)
    if not isinstance(preds, list) or len(preds) != len(rows):
        raise AgentError("adapter returned wrong number of predictions")
    mapping = _label_map(task)
    field_id = task["fields"]["id"]
    output_rows = []
    pairs = []
    if task["kind"] == "classification":
        field_label = task["fields"]["label"]
        for row, pred in zip(rows, preds):
            gold = _map_label(row.get(field_label), mapping)
            got = _map_label(pred.get("prediction"), mapping)
            pairs.append((gold, got))
            from .provenance import from_row
            model_name = task.get("model")
            if isinstance(model_name, dict):
                model_name = model_name.get("name") or model_name.get("path")
            output_rows.append({"id": row.get(field_id), "gold": gold, "prediction": got,
                                "score": pred.get("score"), "overlap": pred.get("overlap"),
                                "provenance": from_row(row, adapter=adapter, model_id=model_name)})
    else:
        field_spans = task["fields"]["spans"]
        for row, pred in zip(rows, preds):
            gold = row.get(field_spans) or []
            got = pred.get("spans") or []
            pairs.append((gold, got))
            from .provenance import from_row
            model_name = task.get("model")
            if isinstance(model_name, dict):
                model_name = model_name.get("name") or model_name.get("path")
            output_rows.append({"id": row.get(field_id), "gold_spans": gold, "pred_spans": got,
                                "provenance": from_row(row, adapter=adapter, model_id=model_name)})
    metrics = _classification_metrics(pairs) if task["kind"] == "classification" else _span_metrics(pairs)
    with open(os.path.join(target, "predictions.jsonl"), "w", encoding="utf-8", newline="\n") as fh:
        for row in output_rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    metrics_path = os.path.join(target, "metrics.json")
    with open(metrics_path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(metrics, fh, ensure_ascii=False, indent=2)
    record = {
        "run_id": time.strftime("%Y%m%d-%H%M%S") + "-" + _sha256(task["dataset"])[:8],
        "task": task_name, "kind": task["kind"], "status": "completed",
        "dataset": task["dataset"], "dataset_sha256": _sha256(task["dataset"]),
        "config": task["config_path"], "adapter": adapter.name,
        "model": task.get("model"), "inference": task["inference"],
        "fields": task["fields"], "input_template": task["input_template"],
        "protocol": task["protocol"], "labels": task["labels"], "started_at": started,
        "finished_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "n_rows": len(rows), "metrics": metrics, "metrics_sha256": _sha256(metrics_path),
        "predictions": os.path.join(target, "predictions.jsonl"),
        "no_training": True, "network": bool(getattr(adapter, "network", False)),
    }
    with open(os.path.join(target, "run.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(record, fh, ensure_ascii=False, indent=2)
    with open(os.path.join(target, "report.md"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("# Generic evaluation: %s\n\n" % task_name)
        fh.write("Adapter: `%s` (deterministic reference baseline, not a trained model claim)\n\n" % adapter.name)
        fh.write("Dataset SHA256: `%s`\n\n" % record["dataset_sha256"])
        fh.write("```json\n%s\n```\n" % json.dumps(metrics, ensure_ascii=False, indent=2))
    return record


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description="Config-driven generic research evaluation")
    ap.add_argument("--config", required=True)
    ap.add_argument("--task", required=True)
    ap.add_argument("--out")
    ap.add_argument("--confirm", action="store_true")
    args = ap.parse_args(argv)
    record = run_task(args.config, args.task, args.out, args.confirm)
    print(json.dumps({k: record[k] for k in ("run_id", "task", "kind", "status", "n_rows", "metrics")},
                     ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
