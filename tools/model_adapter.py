# -*- coding: utf-8 -*-
"""RC7 unified Model Adapter contract (Issue #2).

One contract shared by CLI / SDK / Studio. It does NOT re-implement any metric: predictions
are handed to the existing `yuejian_eval` engine. It wraps the *existing real adapters*:

  * baseline-heuristic : deterministic lexical baseline. NOT a trained model (is_model=False),
                         clearly labelled so it can never be counted as G6 evidence.
  * local-hf           : real local HuggingFace sequence-classification checkpoint
                         (`local_backend.LocalRelationAdapter`), lazy torch/transformers.
  * openai-compatible  : real HTTP chat-completions (`tools.api_backend`), key only from env,
                         fail-closed egress (G_REMOTE), retries with backoff, per-row errors.

Honesty rules baked in:
  * dry-run returns request previews, never fake predictions.
  * missing torch/transformers -> status missing_dependency, never silently degrade.
  * missing API credentials -> status auth_error; real egress without G_REMOTE -> BLOCKED.
  * a failed row is never written as an empty prediction counted as success.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import sys

SCHEMA_VERSION = "rc7.adapter.v1"
LABELS = ("supports", "refutes", "insufficient")
TASKS = ("classification", "span")

STATUS_READY = "ready"
STATUS_MISSING_DEP = "missing_dependency"
STATUS_MISSING_MODEL = "missing_model"
STATUS_AUTH_ERROR = "auth_error"
STATUS_INVALID_CONFIG = "invalid_config"
STATUS_UNAVAILABLE = "unavailable"
STATUS_PREVIEW = "preview_only"

_WEIGHT_SUFFIXES = (".safetensors", ".bin", ".pt", ".pth", ".ckpt", ".onnx")


class AdapterError(Exception):
    def __init__(self, code, message, fix=""):
        super().__init__(message)
        self.code = code
        self.message = message
        self.fix = fix

    def as_dict(self):
        return {"error_code": self.code, "message": self.message, "fix": self.fix}


def has_module(name):
    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ValueError):
        return False


def weights_sha256(model_dir):
    """Streaming SHA256 over every weight file (sorted); empty string if none found."""
    if not model_dir or not os.path.isdir(model_dir):
        return ""
    h = hashlib.sha256()
    found = False
    for name in sorted(os.listdir(model_dir)):
        p = os.path.join(model_dir, name)
        if os.path.isfile(p) and name.lower().endswith(_WEIGHT_SUFFIXES):
            found = True
            h.update(name.encode("utf-8"))
            with open(p, "rb") as fh:
                for chunk in iter(lambda: fh.read(1024 * 1024), b""):
                    h.update(chunk)
    return h.hexdigest() if found else ""


def _tokens_present(model_dir):
    names = set(os.listdir(model_dir)) if model_dir and os.path.isdir(model_dir) else set()
    tokenizer = bool(names & {"tokenizer.json", "tokenizer_config.json", "vocab.txt",
                              "spiece.model", "sentencepiece.bpe.model"})
    return tokenizer


def _norm_label(value):
    low = str(value or "").strip().lower()
    for lab in sorted(LABELS, key=len, reverse=True):
        if lab in low:
            return lab
    return None


def _row(sid, status, relation=None, spans=None, scores=None, error_code=None,
         message=None, retryable=False):
    return {"id": sid, "status": status, "relation": relation,
            "spans": list(spans or []), "scores": scores,
            "error_code": error_code, "message": message, "retryable": bool(retryable)}


class BaseAdapter:
    adapter_id = "base"
    display_name = "Base"
    adapter_type = "base"
    is_model = False
    task_types = ("classification",)

    def __init__(self, config=None):
        self.config = dict(config or {})

    # --- contract -------------------------------------------------------
    def metadata(self):
        return {
            "adapter_id": self.adapter_id,
            "display_name": self.display_name,
            "adapter_type": self.adapter_type,
            "is_model": self.is_model,
            "task_types": list(self.task_types),
            "schema_version": SCHEMA_VERSION,
            "model_id": self.config.get("model_id") or self.config.get("model_dir") or self.config.get("model") or "",
            "model_version": self.config.get("model_version", ""),
        }

    def status(self):
        return {"status": STATUS_READY, "detail": "", "fix": ""}

    def validate_config(self):
        return {"ok": True, "status": STATUS_READY, "errors": [], "warnings": []}

    def connect_test(self):
        st = self.status()
        return {"ok": st["status"] == STATUS_READY, **st}

    def predict_batch(self, samples, task="classification", progress=None, cancel=None):
        raise NotImplementedError

    # --- shared helpers -------------------------------------------------
    def _preflight(self, samples, task):
        if task not in self.task_types:
            raise AdapterError("task_mismatch",
                               "adapter %s does not support task %r" % (self.adapter_id, task),
                               "choose task in %s" % (list(self.task_types),))
        if not samples:
            raise AdapterError("empty_input", "no samples to infer", "provide at least one sample")
        seen = set()
        for i, s in enumerate(samples):
            sid = str(s.get("id") or "").strip()
            if not sid:
                raise AdapterError("missing_sample_id", "sample at index %d has no id" % i,
                                   "add a stable id field to every sample")
            if sid in seen:
                raise AdapterError("duplicate_sample_id", "duplicate id %r" % sid,
                                   "make sample ids unique")
            seen.add(sid)

    def _finish(self, task, rows, cancelled=False):
        failed = [r for r in rows if r["status"] == "failed"]
        completed = [r for r in rows if r["status"] == "completed"]
        if cancelled:
            status = "cancelled"
        elif failed and completed:
            status = "partial"
        elif failed and not completed:
            status = "failed"
        else:
            status = "success"
        return {"schema_version": SCHEMA_VERSION, "task": task, "status": status,
                "adapter": self.metadata(), "counts": {"total": len(rows), "completed": len(completed),
                "failed": len(failed), "cancelled": len(rows) - len(completed) - len(failed)},
                "predictions": rows, "failed": failed}


class BaselineHeuristicAdapter(BaseAdapter):
    """Deterministic lexical baseline. A real deterministic function, but NOT a trained model."""
    adapter_id = "baseline-heuristic"
    display_name = "词面基线（非模型，仅流程验证）"
    adapter_type = "baseline"
    is_model = False

    _INSUFF = ("无法确定", "不足以", "未提及", "没有提到", "insufficient", "no evidence", "does not say")
    _REFUTE = ("反驳", "否认", "contradict", "incorrect", "不成立", "并非", "false", "wrong", "refutes")

    def _classify(self, sample):
        text = (str(sample.get("claim") or sample.get("question") or "") + " " +
                str(sample.get("answer") or "") + " " +
                " ".join(str(e.get("text", "")) if isinstance(e, dict) else str(e)
                         for e in (sample.get("evidence") or []))).lower()
        if any(w.lower() in text for w in self._INSUFF):
            return "insufficient"
        if any(w.lower() in text for w in self._REFUTE):
            return "refutes"
        return "supports"

    def predict_batch(self, samples, task="classification", progress=None, cancel=None):
        self._preflight(samples, task)
        rows, total = [], len(samples)
        for i, s in enumerate(samples):
            if cancel and cancel():
                return self._finish(task, rows, cancelled=True)
            try:
                rows.append(_row(s["id"], "completed", relation=self._classify(s)))
            except Exception as exc:
                rows.append(_row(s["id"], "failed", error_code="inference_error",
                                 message="%s: %s" % (type(exc).__name__, exc), retryable=True))
            if progress:
                progress("词面基线推理", i + 1, total)
        return self._finish(task, rows)


class LocalHFAdapter(BaseAdapter):
    """Real local HuggingFace checkpoint; torch/transformers lazy and optional."""
    adapter_id = "local-hf"
    display_name = "本地 HuggingFace 模型（真实推理）"
    adapter_type = "local-hf"
    is_model = True

    def __init__(self, config=None):
        super().__init__(config)
        self.model_dir = self.config.get("model_dir") or ""
        self.label_order = tuple(self.config.get("label_order") or LABELS)
        self.max_length = int(self.config.get("max_length", 512))
        self.device = self.config.get("device") or None
        self._impl = None

    def metadata(self):
        md = super().metadata()
        md.update({"model_id": self.config.get("model_id") or self.model_dir,
                   "model_version": self.config.get("model_version", ""),
                   "weights_sha256": weights_sha256(self.model_dir) if self.model_dir else "",
                   "config_echo": {k: self.config.get(k) for k in
                                   ("max_length", "device", "batch_size", "dtype") if self.config.get(k) is not None}})
        return md

    def validate_config(self):
        errors, warnings = [], []
        if not self.model_dir:
            errors.append({"code": "missing_model_dir", "message": "model_dir is required",
                           "fix": "choose a local model directory containing config.json + weights"})
        elif not os.path.isdir(self.model_dir):
            errors.append({"code": "model_dir_not_found", "message": self.model_dir,
                           "fix": "point to an existing local directory"})
        else:
            if not os.path.isfile(os.path.join(self.model_dir, "config.json")):
                errors.append({"code": "missing_config", "message": "config.json missing",
                               "fix": "use a complete HuggingFace checkpoint"})
            if not any(n.lower().endswith(_WEIGHT_SUFFIXES) for n in os.listdir(self.model_dir)):
                errors.append({"code": "missing_weights", "message": "no weight file (*.safetensors/*.bin)",
                               "fix": "download/copy weights; automatic download is disabled"})
            if not _tokens_present(self.model_dir):
                warnings.append({"code": "missing_tokenizer", "message": "tokenizer files look absent"})
        if not has_module("torch") or not has_module("transformers"):
            errors.append({"code": "missing_dependency",
                           "message": "torch/transformers not installed in this environment",
                           "fix": "pip install 'yuejian-eval[ml]' (CPU) or use a machine with them"})
        return {"ok": not errors, "status": STATUS_READY if not errors else
                (STATUS_MISSING_DEP if any(e["code"] == "missing_dependency" for e in errors)
                 else STATUS_MISSING_MODEL), "errors": errors, "warnings": warnings}

    def status(self):
        v = self.validate_config()
        return {"status": v["status"], "detail": "; ".join(e["message"] for e in v["errors"]),
                "fix": "; ".join(e["fix"] for e in v["errors"])}

    def connect_test(self):
        v = self.validate_config()
        if not v["ok"]:
            return {"ok": False, "status": v["status"], "detail": v["errors"], "fix": v["warnings"]}
        return {"ok": True, "status": STATUS_READY, "detail": "config/tokenizer/weights present; deps installed",
                "weights_sha256": weights_sha256(self.model_dir)}

    def predict_batch(self, samples, task="classification", progress=None, cancel=None):
        v = self.validate_config()
        if not v["ok"]:
            raise AdapterError(v["errors"][0]["code"], v["errors"][0]["message"], v["errors"][0]["fix"])
        self._preflight(samples, task)
        from local_backend import LocalRelationAdapter
        if self._impl is None:
            self._impl = LocalRelationAdapter(self.model_dir, label_order=self.label_order,
                                              max_length=self.max_length, device=self.device)
        rows, total = [], len(samples)
        for i, s in enumerate(samples):
            if cancel and cancel():
                return self._finish(task, rows, cancelled=True)
            try:
                out = self._impl.predict(s)
                rows.append(_row(s["id"], "completed", relation=out.get("relation"),
                                 spans=out.get("spans") or [], scores=out.get("scores")))
            except Exception as exc:  # one bad row must not hide the rest
                rows.append(_row(s["id"], "failed", error_code="inference_error",
                                 message="%s: %s" % (type(exc).__name__, exc), retryable=True))
            if progress:
                progress("本地模型推理", i + 1, total)
        return self._finish(task, rows)


class OpenAICompatibleAdapter(BaseAdapter):
    """Real OpenAI-compatible endpoint via tools.api_backend; secrets only from env; egress gated."""
    adapter_id = "openai-compatible"
    display_name = "OpenAI 兼容 API（需用户显式授权联网）"
    adapter_type = "openai-compatible"
    is_model = True

    def __init__(self, config=None):
        super().__init__(config)
        self.base_url = (self.config.get("base_url") or "").strip()
        self.model = (self.config.get("model") or "").strip()
        self.api_key_env = self.config.get("api_key_env") or ""

    def _cfg(self):
        return {"base_url": self.base_url, "model": self.model, "api_key_env": self.api_key_env,
                "timeout": int(self.config.get("timeout", 60)),
                "retries": int(self.config.get("max_retries", self.config.get("retries", 2))),
                "temperature": float(self.config.get("temperature", 0.0)),
                "max_tokens": int(self.config.get("max_tokens", 256)),
                "labels": list(LABELS), "prompt": self.config.get("prompt")}

    def validate_config(self):
        errors = []
        if not self.base_url or not self.base_url.lower().startswith(("http://", "https://")):
            errors.append({"code": "invalid_base_url", "message": "base_url must start with http(s)://",
                           "fix": "set base_url to your OpenAI-compatible /chat/completions endpoint"})
        if not self.model:
            errors.append({"code": "missing_model", "message": "model is required",
                           "fix": "set the served model name"})
        status = STATUS_READY
        if self.api_key_env and not os.environ.get(self.api_key_env):
            errors.append({"code": "missing_api_key",
                           "message": "environment variable %s is not set" % self.api_key_env,
                           "fix": "export %s=... locally; never paste keys into the app" % self.api_key_env})
            status = STATUS_AUTH_ERROR
        return {"ok": not errors, "status": status if errors else STATUS_READY,
                "errors": errors, "warnings": []}

    def metadata(self):
        md = super().metadata()
        md["endpoint_host"] = self.base_url.split("//", 1)[-1].split("/", 1)[0] if self.base_url else ""
        md["key_present"] = bool(self.api_key_env and os.environ.get(self.api_key_env))
        return md

    def status(self):
        v = self.validate_config()
        return {"status": v["status"], "detail": "; ".join(e["message"] for e in v["errors"]),
                "fix": "; ".join(e["fix"] for e in v["errors"])}

    def preview(self, samples):
        """Render exact requests without network (safe preview). Never returns predictions."""
        from tools import api_backend
        cfg = self._cfg()
        return [api_backend.build_request(s, cfg) for s in samples]

    def connect_test(self, dry_run=True):
        v = self.validate_config()
        if not v["ok"]:
            return {"ok": False, "status": v["status"], "detail": v["errors"]}
        if dry_run:
            return {"ok": True, "status": STATUS_PREVIEW, "detail":
                    "configuration valid; dry-run only. Real call requires G_REMOTE=1 and explicit user consent."}
        if os.environ.get("G_REMOTE", "").strip().lower() not in ("1", "true", "yes", "on", "authorized"):
            return {"ok": False, "status": STATUS_AUTH_ERROR,
                    "detail": "external egress not authorized (set G_REMOTE=1 and confirm data will leave this machine)"}
        return {"ok": True, "status": STATUS_READY, "detail": "ready for real calls (authorized)"}

    def predict_batch(self, samples, task="classification", progress=None, cancel=None,
                      dry_run=False, authorized=None):
        if task not in self.task_types:
            raise AdapterError("task_mismatch", "openai-compatible adapter supports classification only",
                               "use classification task")
        if dry_run:
            raise AdapterError("dry_run_not_predictions",
                               "dry-run renders requests only; it must not be recorded as predictions",
                               "disable dry-run and authorize egress to produce real predictions")
        v = self.validate_config()
        if not v["ok"]:
            raise AdapterError(v["errors"][0]["code"], v["errors"][0]["message"], v["errors"][0]["fix"])
        self._preflight(samples, task)
        from tools import api_backend
        cfg = self._cfg()
        rows, total = [], len(samples)
        for i, s in enumerate(samples):
            if cancel and cancel():
                return self._finish(task, rows, cancelled=True)
            try:
                recs = api_backend.predict([s], cfg, dry_run=False, authorized=authorized)
                rec = recs[0]
            except PermissionError as exc:
                raise AdapterError("egress_not_authorized", str(exc),
                                   "set G_REMOTE=1 only if you consent to sending data to this endpoint")
            except Exception as exc:
                rec = {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}
            if rec.get("ok") and rec.get("label") in LABELS:
                rows.append(_row(s["id"], "completed", relation=rec["label"]))
            else:
                rows.append(_row(s["id"], "failed", error_code="remote_error",
                                 message=str(rec.get("error") or "invalid response"), retryable=True))
            if progress:
                progress("远程 API 推理", i + 1, total)
        return self._finish(task, rows)




class LocalTokenSpanAdapter(BaseAdapter):
    """Real local token-classification checkpoint -> character spans on the answer.

    Designed for checkpoints such as EuroBertForTokenClassification (label 1 = positive/hallucinated
    token). Supports custom code via `code_dir` containing configuration_*.py + modeling_*.py.
    This is a REAL model path (is_model=True); it never fabricates spans when loading fails.
    """
    adapter_id = "local-hf-span"
    display_name = "本地 Span 模型（真实 token 级推理）"
    adapter_type = "local-hf-span"
    is_model = True
    task_types = ("span",)

    def __init__(self, config=None):
        super().__init__(config)
        self.model_dir = self.config.get("model_dir") or ""
        self.code_dir = self.config.get("code_dir") or ""
        self.max_length = int(self.config.get("max_length", 256))
        self.threshold = float(self.config.get("threshold", 0.5))
        self.positive_index = int(self.config.get("positive_index", 1))
        self._tok = self._model = self._torch = None

    def metadata(self):
        md = super().metadata()
        md.update({"model_id": self.config.get("model_id") or self.model_dir,
                   "weights_sha256": weights_sha256(self.model_dir) if self.model_dir else "",
                   "threshold": self.threshold, "positive_index": self.positive_index})
        return md

    def validate_config(self):
        errors = []
        if not self.model_dir:
            errors.append({"code": "missing_model_dir", "message": "model_dir is required",
                           "fix": "choose a local token-classification checkpoint"})
        elif not os.path.isdir(self.model_dir):
            errors.append({"code": "model_dir_not_found", "message": self.model_dir,
                           "fix": "point to an existing directory"})
        else:
            if not os.path.isfile(os.path.join(self.model_dir, "config.json")):
                errors.append({"code": "missing_config", "message": "config.json missing", "fix": "use a complete checkpoint"})
            if not any(n.lower().endswith(_WEIGHT_SUFFIXES) for n in os.listdir(self.model_dir)):
                errors.append({"code": "missing_weights", "message": "no weight file", "fix": "copy weights; auto-download disabled"})
            if not _tokens_present(self.model_dir):
                errors.append({"code": "missing_tokenizer", "message": "tokenizer files missing", "fix": "include tokenizer.json"})
        if not has_module("torch") or not has_module("transformers"):
            errors.append({"code": "missing_dependency", "message": "torch/transformers not installed",
                           "fix": "pip install 'yuejian-eval[ml]'"})
        if self.code_dir and not os.path.isdir(self.code_dir):
            errors.append({"code": "code_dir_not_found", "message": self.code_dir, "fix": "point to modeling code dir"})
        return {"ok": not errors, "status": STATUS_READY if not errors else
                (STATUS_MISSING_DEP if any(e["code"] == "missing_dependency" for e in errors) else STATUS_MISSING_MODEL),
                "errors": errors, "warnings": []}

    def status(self):
        v = self.validate_config()
        return {"status": v["status"], "detail": "; ".join(e["message"] for e in v["errors"]),
                "fix": "; ".join(e["fix"] for e in v["errors"])}

    def connect_test(self):
        v = self.validate_config()
        return {"ok": v["ok"], "status": v["status"], "detail": v["errors"] or "config/weights/tokenizer present",
                "weights_sha256": weights_sha256(self.model_dir) if self.model_dir else ""}

    def _load(self):
        import torch
        from transformers import AutoTokenizer, AutoModelForTokenClassification
        self._tok = AutoTokenizer.from_pretrained(self.model_dir, trust_remote_code=True, local_files_only=True)
        if self.code_dir:
            import types, importlib.util
            name = "eurobert_local"
            pkg = types.ModuleType(name); pkg.__path__ = [self.code_dir]; sys.modules[name] = pkg
            loaded = {}
            for base in os.listdir(self.code_dir):
                if base.endswith(".py") and (base.startswith("configuration_") or base.startswith("modeling_")):
                    modname = base[:-3]
                    spec = importlib.util.spec_from_file_location(name + "." + modname, os.path.join(self.code_dir, base))
                    mod = importlib.util.module_from_spec(spec)
                    sys.modules[name + "." + modname] = mod
                    spec.loader.exec_module(mod)
                    loaded[modname] = mod
            conf_mod = next(m for k, m in loaded.items() if k.startswith("configuration_"))
            model_mod = next(m for k, m in loaded.items() if k.startswith("modeling_"))
            conf_cls = next(getattr(conf_mod, n) for n in dir(conf_mod) if n.endswith("Config") and n != "PretrainedConfig")
            model_cls = getattr(model_mod, "EuroBertForTokenClassification")
            cfg = conf_cls.from_pretrained(self.model_dir)
            self._model = model_cls.from_pretrained(self.model_dir, config=cfg)
        else:
            self._model = AutoModelForTokenClassification.from_pretrained(self.model_dir, local_files_only=True)
        self._model.eval()
        self._torch = torch

    def _spans_from_text(self, text, answer_start):
        enc = self._tok(text, return_tensors="pt", return_offsets_mapping=True,
                        truncation=True, max_length=self.max_length)
        offsets = enc.pop("offset_mapping")[0].tolist()
        with self._torch.no_grad():
            logits = self._model(**enc).logits[0]
        probs = self._torch.softmax(logits, dim=-1)
        spans = []
        cur = None
        for (start, end), p in zip(offsets, probs.tolist()):
            if start == end:
                continue
            positive = (max(range(len(p)), key=lambda i: p[i]) == self.positive_index
                        and p[self.positive_index] >= self.threshold)
            if positive and start >= answer_start:
                s, e = start - answer_start, end - answer_start
                if cur and s <= cur[1] + 1:
                    cur[1] = max(cur[1], e)
                else:
                    if cur:
                        spans.append(cur)
                    cur = [s, e]
            elif cur:
                spans.append(cur); cur = None
        if cur:
            spans.append(cur)
        answer_len = len(text) - answer_start
        out = []
        for s, e in spans:
            s, e = max(0, s), min(answer_len, e)
            if e > s:
                out.append({"start": s, "end": e, "text": text[answer_start + s:answer_start + e]})
        return out

    def predict_batch(self, samples, task="classification", progress=None, cancel=None):
        v = self.validate_config()
        if not v["ok"]:
            raise AdapterError(v["errors"][0]["code"], v["errors"][0]["message"], v["errors"][0]["fix"])
        self._preflight(samples, task)
        if self._model is None:
            self._load()
        rows, total = [], len(samples)
        for i, s in enumerate(samples):
            if cancel and cancel():
                return self._finish(task, rows, cancelled=True)
            try:
                question = str(s.get("question") or s.get("claim") or "")
                answer = str(s.get("answer") or "")
                text = question + "\n" + answer
                spans = self._spans_from_text(text, len(question) + 1)
                rows.append(_row(s["id"], "completed", spans=spans))
            except Exception as exc:
                rows.append(_row(s["id"], "failed", error_code="inference_error",
                                 message="%s: %s" % (type(exc).__name__, exc), retryable=True))
            if progress:
                progress("本地 Span 推理", i + 1, total)
        return self._finish(task, rows)


_ADAPTERS = {
    BaselineHeuristicAdapter.adapter_id: BaselineHeuristicAdapter,
    LocalHFAdapter.adapter_id: LocalHFAdapter,
    OpenAICompatibleAdapter.adapter_id: OpenAICompatibleAdapter,
    LocalTokenSpanAdapter.adapter_id: LocalTokenSpanAdapter,
}


def get_adapter(adapter_id, config=None):
    cls = _ADAPTERS.get(adapter_id)
    if not cls:
        raise AdapterError("unknown_adapter", "unknown adapter %r" % adapter_id,
                           "choose one of %s" % sorted(_ADAPTERS))
    return cls(config)


def catalog(configs=None):
    """Return every adapter with its live status. Secrets are never included."""
    out = []
    configs = configs or {}
    for aid, cls in _ADAPTERS.items():
        try:
            inst = cls(configs.get(aid) or {})
            md = inst.metadata()
            st = inst.status()
            md.update({"status": st["status"], "status_detail": st["detail"], "fix": st["fix"]})
        except Exception as exc:  # catalog must never crash the UI
            md = {"adapter_id": aid, "status": STATUS_UNAVAILABLE, "status_detail": str(exc)}
        out.append(md)
    return out


def run_batch(adapter, samples, task="classification", progress=None, cancel=None, **kw):
    return adapter.predict_batch(samples, task=task, progress=progress, cancel=cancel, **kw)


def to_engine_preds(result, task="classification"):
    """Convert adapter output to yuejian_eval prediction rows; failed rows are omitted
    (they are reported separately, never counted as blank predictions)."""
    out = []
    for r in result.get("predictions", []):
        if r["status"] != "completed":
            continue
        if task == "span":
            out.append({"id": r["id"], "status": "completed", "spans": r.get("spans") or []})
        else:
            out.append({"id": r["id"], "status": "completed", "relation": r["relation"]})
    return out



def dumps(obj):
    return json.dumps(obj, ensure_ascii=False, indent=2)

def main(argv=None):
    """Shared CLI: list / status / predict using the exact same contract as Studio and SDK."""
    import argparse
    ap = argparse.ArgumentParser(description="RC7 unified model adapter CLI")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list", help="list adapters and live status")
    sp = sub.add_parser("status", help="validate one adapter")
    sp.add_argument("--adapter", required=True)
    sp.add_argument("--config", help="adapter config JSON")
    pp = sub.add_parser("predict", help="batch predict to JSONL (engine format)")
    pp.add_argument("--adapter", required=True)
    pp.add_argument("--config", help="adapter config JSON")
    pp.add_argument("--samples", required=True, help="samples JSONL")
    pp.add_argument("--task", default="classification", choices=list(TASKS))
    pp.add_argument("--out", required=True)
    pp.add_argument("--dry-run", action="store_true", help="render OpenAI requests only; never predictions")
    a = ap.parse_args(argv)
    cfg = {}
    if getattr(a, "config", None):
        cfg = json.load(open(a.config, encoding="utf-8-sig"))
    if a.cmd == "list":
        print(dumps(catalog({"local-hf": cfg, "local-hf-span": cfg, "openai-compatible": cfg})))
        return 0
    adapter = get_adapter(a.adapter, cfg)
    if a.cmd == "status":
        print(dumps({"metadata": adapter.metadata(), "validate": adapter.validate_config(),
                     "status": adapter.status(), "connect": adapter.connect_test()}))
        return 0
    samples = [json.loads(l) for l in open(a.samples, encoding="utf-8-sig") if l.strip()]
    if a.dry_run:
        if a.adapter != "openai-compatible":
            raise SystemExit("--dry-run is only for openai-compatible")
        print(dumps(adapter.preview(samples)))
        return 0
    result = adapter.predict_batch(samples, task=a.task)
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        for row in to_engine_preds(result, task=a.task):
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(dumps({"status": result["status"], "counts": result["counts"], "out": a.out,
                 "adapter": result["adapter"]}))
    return 0 if result["status"] in ("success", "partial") else 1


if __name__ == "__main__":
    import sys
    sys.exit(main())

