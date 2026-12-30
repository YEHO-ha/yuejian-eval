# -*- coding: utf-8 -*-
"""Dataset format adapters for Agent 0.6 (P9-04).

Base install uses only the standard library.  Parquet and Hugging Face datasets
are optional capabilities: if their dependencies are missing, the adapter
returns an explicit ``blocked_dependency`` object instead of crashing or
silently converting the file.
"""
from __future__ import annotations

import csv
import json
import os
from dataclasses import dataclass, asdict
from typing import Any, Dict, List, Optional

from .contracts import AgentError


@dataclass
class DatasetRows:
    rows: List[Dict[str, Any]]
    format: str
    path: str
    field_names: List[str]
    id_field: Optional[str] = None

    def to_dict(self):
        d = asdict(self)
        d["n_rows"] = len(self.rows)
        return d


def _error(message):
    raise AgentError(message)


def _field_names(rows):
    fields = []
    for row in rows:
        for key in row:
            if key not in fields:
                fields.append(key)
    return fields


def _finalize(rows, path, fmt, id_field="id"):
    if not rows:
        _error("dataset is empty: %s" % path)
    if any(not isinstance(r, dict) for r in rows):
        _error("every dataset row must be a JSON object/CSV record: %s" % path)
    return DatasetRows(rows=rows, format=fmt, path=os.path.abspath(path),
                       field_names=_field_names(rows),
                       id_field=id_field if any(id_field in r for r in rows) else None)


class JsonlDatasetAdapter:
    version = "1.0.0"
    format = "jsonl"

    def supports(self, path):
        return str(path).lower().endswith((".jsonl", ".ndjson"))

    def read(self, path, limit=None):
        rows = []
        with open(path, encoding="utf-8-sig") as fh:
            for lineno, line in enumerate(fh, 1):
                if not line.strip():
                    continue
                try:
                    row = json.loads(line)
                except ValueError as exc:
                    _error("dataset row %d is not JSON: %s" % (lineno, exc))
                if not isinstance(row, dict):
                    _error("dataset row %d must be an object" % lineno)
                rows.append(row)
                if limit and len(rows) >= int(limit):
                    break
        return _finalize(rows, path, "jsonl")


class JsonDatasetAdapter:
    version = "1.0.0"
    format = "json"

    def supports(self, path):
        return str(path).lower().endswith(".json")

    def read(self, path, limit=None):
        with open(path, encoding="utf-8-sig") as fh:
            try:
                data = json.load(fh)
            except ValueError as exc:
                _error("dataset is not valid JSON: %s" % exc)
        if isinstance(data, dict):
            # Accept {rows: [...]} or {data: [...]}, but never invent a row.
            data = data.get("rows") if isinstance(data.get("rows"), list) else data.get("data")
        if not isinstance(data, list):
            _error("JSON dataset must be an array or an object with rows/data array")
        rows = list(data[:int(limit)]) if limit else list(data)
        return _finalize(rows, path, "json")


class CsvDatasetAdapter:
    version = "1.0.0"
    format = "csv"

    def supports(self, path):
        return str(path).lower().endswith(".csv")

    def read(self, path, limit=None):
        rows = []
        with open(path, encoding="utf-8-sig", newline="") as fh:
            reader = csv.DictReader(fh)
            if not reader.fieldnames:
                _error("CSV dataset has no header: %s" % path)
            for row in reader:
                rows.append(dict(row))
                if limit and len(rows) >= int(limit):
                    break
        return _finalize(rows, path, "csv")


class ParquetDatasetAdapter:
    version = "1.0.0"
    format = "parquet"
    optional_dependency = "pyarrow"

    def supports(self, path):
        return str(path).lower().endswith(".parquet")

    def dependency_status(self):
        try:
            import pyarrow  # noqa: F401
            return {"ok": True, "missing": []}
        except Exception:
            return {"ok": False, "missing": ["pyarrow"], "status": "blocked_dependency"}

    def read(self, path, limit=None):
        status = self.dependency_status()
        if not status["ok"]:
            return {"status": "blocked_dependency", "reason": "pyarrow is not installed",
                    "path": os.path.abspath(path)}
        import pyarrow.parquet as pq
        table = pq.read_table(path)
        if limit:
            table = table.slice(0, int(limit))
        rows = table.to_pylist()
        return _finalize(rows, path, "parquet")


class HFDatasetAdapter:
    version = "1.0.0"
    format = "huggingface"
    optional_dependency = "datasets"

    def __init__(self, name=None, split="test"):
        self.name = name
        self.split = split

    def dependency_status(self):
        try:
            import datasets  # noqa: F401
            return {"ok": True, "missing": []}
        except Exception:
            return {"ok": False, "missing": ["datasets"], "status": "blocked_dependency"}

    def read(self, name=None, limit=None):
        status = self.dependency_status()
        if not status["ok"]:
            return {"status": "blocked_dependency", "reason": "datasets is not installed",
                    "name": name or self.name}
        from datasets import load_dataset
        ds = load_dataset(name or self.name, split=self.split)
        if limit:
            ds = ds.select(range(min(int(limit), len(ds))))
        return _finalize([dict(x) for x in ds], str(name or self.name), "huggingface")


def adapter_for(path):
    lower = str(path).lower()
    if lower.endswith((".jsonl", ".ndjson")):
        return JsonlDatasetAdapter()
    if lower.endswith(".json"):
        return JsonDatasetAdapter()
    if lower.endswith(".csv"):
        return CsvDatasetAdapter()
    if lower.endswith(".parquet"):
        return ParquetDatasetAdapter()
    raise AgentError("unsupported dataset extension: %s" % path)


def read_rows(path, limit=None, format=None):
    """Public format-agnostic reader; returns ``DatasetRows``."""
    if format == "huggingface" or str(path).startswith("hf://"):
        result = HFDatasetAdapter(name=path.replace("hf://", "")).read(limit=limit)
        if isinstance(result, dict):
            raise AgentError(result.get("reason", "Hugging Face dataset unavailable"))
        return result
    adapter = adapter_for(path)
    if isinstance(adapter, ParquetDatasetAdapter):
        result = adapter.read(path, limit=limit)
        if isinstance(result, dict):
            raise AgentError(result.get("reason", "Parquet dataset unavailable"))
        return result
    return adapter.read(path, limit=limit)


def capability_matrix():
    return [
        {"format": "jsonl", "status": "supported", "dependency": "stdlib"},
        {"format": "json", "status": "supported", "dependency": "stdlib"},
        {"format": "csv", "status": "supported", "dependency": "stdlib"},
        {"format": "parquet", "status": "optional", "dependency": "pyarrow"},
        {"format": "huggingface_dataset", "status": "optional", "dependency": "datasets"},
    ]
