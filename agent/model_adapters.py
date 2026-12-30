# -*- coding: utf-8 -*-
"""Controlled model-access adapters for Agent 0.6 (P9-04).

Default behavior is deny-by-default for code execution.  External precomputed
predictions and pure metric evaluation do not import torch, transformers, or any
GPU runtime.  Optional adapters report ``blocked_dependency`` / ``blocked_policy``
instead of silently degrading.
"""
from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass, asdict
from typing import Any, Dict, List, Optional

from .contracts import AgentError


@dataclass
class AdapterStatus:
    adapter: str
    status: str
    reason: str = ""
    needs_gpu: bool = False
    network: bool = False
    arbitrary_code: bool = False
    details: Dict[str, Any] | None = None

    def to_dict(self):
        return asdict(self)


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


class PredictionFileAdapter:
    """Join an external predictions JSONL/JSON file; never requires a GPU."""
    name = "external_predictions"
    needs_gpu = False
    network = False
    arbitrary_code = False

    def status(self):
        return AdapterStatus(self.name, "available", "reads local predictions only")

    def load(self, path, limit=None):
        if not path or not os.path.isfile(path):
            raise AgentError("prediction file does not exist: %s" % path)
        rows = []
        lower = str(path).lower()
        with open(path, encoding="utf-8-sig") as fh:
            if lower.endswith(".json"):
                data = json.load(fh)
                if isinstance(data, dict):
                    data = data.get("predictions") or data.get("rows") or data.get("data")
                if not isinstance(data, list):
                    raise AgentError("JSON predictions must be an array")
                rows = data
            else:
                for line in fh:
                    if line.strip():
                        rows.append(json.loads(line))
        if limit:
            rows = rows[:int(limit)]
        if any(not isinstance(r, dict) for r in rows):
            raise AgentError("every prediction row must be an object")
        return {"status": "ok", "rows": rows, "n": len(rows), "format": lower.rsplit(".", 1)[-1],
                "sha256": _sha256(path), "needs_gpu": False}


class HFClassificationAdapter:
    """HF sequence-classification model adapter with explicit label inspection."""
    name = "hf_classification"
    needs_gpu = True
    network = False
    arbitrary_code = False
    optional_dependency = "transformers"

    def status(self):
        try:
            import transformers  # noqa: F401
            import torch  # noqa: F401
            return AdapterStatus(self.name, "available", "transformers and torch installed",
                                 self.needs_gpu, details={"trust_remote_code": False})
        except Exception as exc:
            return AdapterStatus(self.name, "blocked_dependency",
                                 "transformers/torch unavailable: %s" % exc, self.needs_gpu)

    def inspect(self, model_dir):
        """Inspect config/tokenizer/label mapping without loading weights."""
        if not os.path.isdir(model_dir):
            raise AgentError("model directory does not exist: %s" % model_dir)
        config_path = os.path.join(model_dir, "config.json")
        if not os.path.isfile(config_path):
            raise AgentError("model config.json is missing: %s" % model_dir)
        with open(config_path, encoding="utf-8-sig") as fh:
            config = json.load(fh)
        id2label = config.get("id2label") or {}
        labels = [id2label.get(str(i), id2label.get(i)) for i in range(len(id2label))]
        tokenizer_files = [name for name in ("tokenizer.json", "tokenizer_config.json", "vocab.txt",
                                              "sentencepiece.bpe.model") if os.path.isfile(os.path.join(model_dir, name))]
        weights = [name for name in os.listdir(model_dir)
                   if name.endswith((".safetensors", ".bin", ".ckpt", ".pt", ".pth"))]
        return {"model_dir": os.path.abspath(model_dir), "config": config,
                "labels": labels, "tokenizer_files": tokenizer_files, "weights": weights,
                "trust_remote_code": False,
                "label_mapping_checked": bool(labels)}

    def predict(self, rows, model_dir, batch_size=16, max_length=384, device=None):
        status = self.status()
        if not status.details and status.status != "available":
            raise AgentError(status.reason)
        import torch
        import transformers
        info = self.inspect(model_dir)
        if not info["weights"]:
            raise AgentError("model has no weight file")
        tokenizer = transformers.AutoTokenizer.from_pretrained(model_dir, local_files_only=True)
        model = transformers.AutoModelForSequenceClassification.from_pretrained(
            model_dir, local_files_only=True, trust_remote_code=False)
        device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        model.to(device)
        model.eval()
        out = []
        for start in range(0, len(rows), batch_size):
            batch = rows[start:start + batch_size]
            texts = [str(r.get("claim", "")) + "\n" + str(r.get("evidence", "")) for r in batch]
            enc = tokenizer(texts, truncation=True, max_length=max_length, padding=True, return_tensors="pt")
            enc = {k: v.to(device) for k, v in enc.items()}
            with torch.no_grad():
                logits = model(**enc).logits
            probs = torch.softmax(logits, dim=-1).cpu().tolist()
            for row, p in zip(batch, probs):
                out.append({"id": row.get("id"), "scores": p, "status": "completed"})
        return {"status": "ok", "rows": out, "labels": info["labels"], "device": device}


class LocalTorchAdapter:
    """Controlled local PyTorch checkpoint; weights-only load, no pickled code."""
    name = "local_torch"
    needs_gpu = True
    network = False
    arbitrary_code = False

    def status(self):
        try:
            import torch  # noqa: F401
            return AdapterStatus(self.name, "available", "torch installed", self.needs_gpu,
                                 details={"weights_only": True})
        except Exception as exc:
            return AdapterStatus(self.name, "blocked_dependency", "torch unavailable: %s" % exc, self.needs_gpu)

    def load_state(self, checkpoint):
        status = self.status()
        if status.status != "available":
            raise AgentError(status.reason)
        import torch
        return torch.load(checkpoint, map_location="cpu", weights_only=True)


class LocalGenerativeLLMAdapter:
    """Local generative model adapter; local files only, no remote code."""
    name = "local_generative"
    needs_gpu = True
    network = False
    arbitrary_code = False

    def status(self):
        try:
            import transformers  # noqa: F401
            import torch  # noqa: F401
            return AdapterStatus(self.name, "available", "transformers and torch installed",
                                 self.needs_gpu, details={"local_files_only": True, "trust_remote_code": False})
        except Exception as exc:
            return AdapterStatus(self.name, "blocked_dependency", "transformers/torch unavailable: %s" % exc,
                                 self.needs_gpu)


class OpenAICompatibleAdapter:
    """Authorized OpenAI-compatible endpoint; disabled unless explicitly enabled."""
    name = "openai_compatible"
    needs_gpu = False
    network = True
    arbitrary_code = False

    def status(self):
        if os.environ.get("YJ_ALLOW_NETWORK") != "1":
            return AdapterStatus(self.name, "blocked_policy",
                                 "network model access is disabled; set YJ_ALLOW_NETWORK=1 only for an authorized endpoint",
                                 network=True)
        if not os.environ.get("YJ_OPENAI_BASE_URL") or not os.environ.get("YJ_OPENAI_API_KEY"):
            return AdapterStatus(self.name, "blocked_config",
                                 "YJ_OPENAI_BASE_URL / YJ_OPENAI_API_KEY are not configured",
                                 network=True)
        return AdapterStatus(self.name, "available", "authorized endpoint configured", network=True)

    def complete(self, prompt, model=None, timeout=60):
        status = self.status()
        if status.status != "available":
            raise AgentError(status.reason)
        # Keep requests stdlib-only; do not leak secrets into logs.
        import urllib.request
        body = json.dumps({"model": model or os.environ.get("YJ_OPENAI_MODEL", "default"),
                           "messages": [{"role": "user", "content": prompt}],
                           "temperature": 0}).encode("utf-8")
        req = urllib.request.Request(os.environ["YJ_OPENAI_BASE_URL"].rstrip("/") + "/chat/completions",
                                     data=body, headers={"Content-Type": "application/json",
                                                         "Authorization": "Bearer " + os.environ["YJ_OPENAI_API_KEY"]})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return data["choices"][0]["message"]["content"]


class CustomPythonAdapter:
    """Custom Python adapter is blocked by default and never auto-executed."""
    name = "custom_python"
    needs_gpu = False
    network = False
    arbitrary_code = True

    def status(self):
        approved = os.environ.get("YJ_ALLOW_CUSTOM_CODE") == "1"
        path = os.environ.get("YJ_CUSTOM_ADAPTER")
        if not approved:
            return AdapterStatus(self.name, "blocked_policy",
                                 "custom Python execution is disabled by default",
                                 arbitrary_code=True)
        if not path or not os.path.isfile(path):
            return AdapterStatus(self.name, "blocked_config", "YJ_CUSTOM_ADAPTER is missing",
                                 arbitrary_code=True)
        return AdapterStatus(self.name, "available", "explicitly approved custom adapter",
                             arbitrary_code=True, details={"sha256": _sha256(path)})

    def load(self):
        status = self.status()
        if status.status != "available":
            raise AgentError(status.reason)
        if _sha256(os.environ["YJ_CUSTOM_ADAPTER"]) != os.environ.get("YJ_CUSTOM_ADAPTER_SHA256"):
            raise AgentError("custom adapter SHA256 does not match the approved hash")
        import importlib.util
        spec = importlib.util.spec_from_file_location("yj_custom_adapter", os.environ["YJ_CUSTOM_ADAPTER"])
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module


def adapter_matrix():
    adapters = [PredictionFileAdapter(), HFClassificationAdapter(), LocalTorchAdapter(),
                LocalGenerativeLLMAdapter(), OpenAICompatibleAdapter(), CustomPythonAdapter()]
    out = []
    for a in adapters:
        st = a.status().to_dict()
        st["arbitrary_code"] = a.arbitrary_code
        out.append(st)
    return out
