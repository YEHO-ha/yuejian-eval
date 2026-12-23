"""Backend registry + a generic command (custom model) backend.

Why: the workbench must drive *any* model, not just the built-in local HF checkpoints.
Three families are supported through one config-driven entry point:

    {"kind": "mock"}                                   deterministic, tests/demos
    {"kind": "openai", "base_url": ..., "model": ...,   any OpenAI-compatible HTTP endpoint
     "api_key_env": "SOME_ENV_NAME"}                    (offline tests use the loopback mock server)
    {"kind": "command", "argv": ["python", "my_model.py"]}   ANY local program

`command` speaks a tiny contract over stdio: one JSON sample in, one JSON verdict out.
Anything that is not a clean, schema-valid verdict becomes `status="failed"` with a reason —
the workbench never invents a prediction.

Safety rules for `command`: no shell (argv list only), wall-clock timeout, output size cap,
explicit env allow-list (secrets are not forwarded by default), and inference fields only
(question/answer/evidence/lang) — gold reference, ids and split never leave the harness.
"""
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from yuejian_eval import LABELS  # noqa: E402

INFERENCE_FIELDS = ("question", "answer", "evidence", "lang", "task")


class BackendError(RuntimeError):
    pass


class CommandBackend:
    """Drive an external program: JSON on stdin, JSON verdict on stdout."""

    def __init__(self, argv, timeout=60, max_output_bytes=1_000_000, cwd=None,
                 env_allowlist=(), extra_env=None, max_input_bytes=200_000):
        if not isinstance(argv, (list, tuple)) or not argv:
            raise BackendError("argv must be a non-empty list (no shell strings)")
        if any(not isinstance(a, str) or not a for a in argv):
            raise BackendError("argv entries must be non-empty strings")
        self.argv = list(argv)
        self.timeout = timeout
        self.max_output_bytes = max_output_bytes
        self.cwd = cwd
        self.env_allowlist = tuple(env_allowlist)
        self.extra_env = dict(extra_env or {})
        self.max_input_bytes = max_input_bytes

    def capabilities(self):
        return {"relation": True, "localization": False, "citation": False,
                "continuous_scores": False, "source": "command:%s" % self.argv[0]}

    def _env(self):
        # Only pass a small, explicit set: never leak the whole environment (API keys etc.).
        base = {"PATH": os.environ.get("PATH", ""), "PYTHONIOENCODING": "utf-8",
                "LANG": os.environ.get("LANG", "C.UTF-8")}
        # Interpreter essentials some platforms need just to start a child process.
        for k in ("SYSTEMROOT", "SystemRoot", "TEMP", "TMP", "HOME", "USERPROFILE"):
            if k in os.environ:
                base[k] = os.environ[k]
        for k in self.env_allowlist:
            if k in os.environ:
                base[k] = os.environ[k]
        base.update(self.extra_env)
        return base

    @staticmethod
    def _payload(sample):
        return {k: sample[k] for k in INFERENCE_FIELDS if k in sample}

    def predict(self, sample):
        payload = json.dumps(self._payload(sample), ensure_ascii=False).encode("utf-8")
        if len(payload) > self.max_input_bytes:
            return {"status": "failed", "reason": "input too large (%d bytes)" % len(payload), "spans": []}
        try:
            proc = subprocess.run(self.argv, input=payload, capture_output=True,
                                  timeout=self.timeout, cwd=self.cwd, env=self._env())
        except subprocess.TimeoutExpired:
            return {"status": "failed", "reason": "timeout after %ss" % self.timeout, "spans": []}
        except OSError as exc:
            return {"status": "failed", "reason": "cannot run %s: %s" % (self.argv[0], exc), "spans": []}
        if proc.returncode != 0:
            err = proc.stderr.decode("utf-8", "replace")[:300]
            return {"status": "failed", "reason": "exit %d: %s" % (proc.returncode, err.strip()), "spans": []}
        raw = proc.stdout[: self.max_output_bytes]
        try:
            out = json.loads(raw.decode("utf-8"))
        except Exception as exc:
            return {"status": "failed", "reason": "stdout is not JSON: %s" % exc, "spans": []}
        return _validate_verdict(out, sample)


def _validate_verdict(out, sample):
    """Normalise/validate a backend verdict. Invalid -> failed (never guessed)."""
    if not isinstance(out, dict):
        return {"status": "failed", "reason": "verdict is not an object", "spans": []}
    status = out.get("status", "completed")
    if status != "completed":
        return {"status": "failed", "reason": str(out.get("reason", "backend reported %s" % status)), "spans": []}
    relation = out.get("relation")
    if relation not in LABELS:
        return {"status": "failed", "reason": "invalid relation %r (allowed: %s)" % (relation, "/".join(LABELS)),
                "spans": []}
    answer = sample.get("answer") or ""
    spans_in = out.get("spans") or []
    if not isinstance(spans_in, list):
        return {"status": "failed", "reason": "spans must be a list", "spans": []}
    spans = []
    for sp in spans_in:
        if not isinstance(sp, dict):
            return {"status": "failed", "reason": "span is not an object", "spans": []}
        text = sp.get("text")
        if isinstance(text, str) and text:
            start = sp.get("start")
            if not isinstance(start, int):
                start = answer.find(text)
            if start < 0 or answer[start:start + len(text)] != text:
                return {"status": "failed", "reason": "span %r is not an exact substring of the answer" % text,
                        "spans": []}
            spans.append({"start": start, "end": start + len(text), "text": text})
        else:
            start, end = sp.get("start"), sp.get("end")
            if not (isinstance(start, int) and isinstance(end, int) and 0 <= start < end <= len(answer)):
                return {"status": "failed", "reason": "span offsets invalid", "spans": []}
            spans.append({"start": start, "end": end, "text": answer[start:end]})
    ids = out.get("evidence_ids") or []
    known = {e.get("id") for e in (sample.get("evidence") or []) if isinstance(e, dict)}
    if any(i not in known for i in ids):
        return {"status": "failed", "reason": "evidence_ids contain unknown ids", "spans": []}
    rec = {"status": "completed", "relation": relation, "evidence_ids": list(ids), "spans": spans}
    if isinstance(out.get("scores"), list):
        rec["scores"] = out["scores"]
    if out.get("reason"):
        rec["reason"] = str(out["reason"])[:500]
    return rec


class LocalClassificationBackend:
    """Drive ONE HuggingFace sequence-classification relation model, with the label order you declare.

    Why this exists: a project rule learned the hard way is that a fine-tuned model's `config.id2label`
    can be stale, so decoding MUST be positional against an order the operator states explicitly. This
    backend takes that order from config and never guesses it:

        {"kind": "local_tristate", "model_dir": "...", "labels": ["supports", "refutes", "insufficient"],
         "max_length": 384, "device": "cpu"}

    `labels` is required - with two labels the backend is a binary relation model, with three it is tristate.
    Torch/transformers are imported lazily, so `import backends` still works with no ML stack installed.
    """

    def __init__(self, cfg):
        model_dir = cfg.get("model_dir") or cfg.get("path") or cfg.get("stage1_dir")
        if not model_dir:
            raise BackendError("local_tristate needs 'model_dir'")
        labels = cfg.get("labels")
        if not (isinstance(labels, (list, tuple)) and len(labels) in (2, 3)
                and all(isinstance(x, str) and x for x in labels)):
            raise BackendError("local_tristate needs 'labels' with 2 or 3 relation names, e.g. "
                               "['supports','refutes','insufficient']")
        if len(set(labels)) != len(labels):
            raise BackendError("local_tristate labels must be distinct")
        self.model_dir = model_dir
        self.labels = tuple(labels)
        self.max_length = int(cfg.get("max_length", 384))
        self.device = cfg.get("device") or ("cuda" if os.environ.get("CUDA_VISIBLE_DEVICES") else "cpu")
        self._model = None
        self._tok = None

    def capabilities(self):
        return {"relation": True, "localization": False, "citation": False,
                "continuous_scores": True, "source": "local_tristate:%s" % self.model_dir,
                "labels": list(self.labels)}

    def _load(self):
        if self._model is not None:
            return
        import torch
        from transformers import AutoModelForSequenceClassification, AutoTokenizer
        self._torch = torch
        self._tok = AutoTokenizer.from_pretrained(self.model_dir)
        self._model = AutoModelForSequenceClassification.from_pretrained(self.model_dir).to(self.device).eval()

    def predict(self, premise, hypothesis):
        """(premise, hypothesis) -> (relation, probs, label_order)."""
        self._load()
        torch = self._torch
        with torch.no_grad():
            enc = self._tok(premise, hypothesis, truncation=True, max_length=self.max_length,
                            return_tensors="pt")
            enc = {k: v.to(self.device) for k, v in enc.items()}
            logits = self._model(**enc).logits[0].float().cpu().tolist()
        if len(logits) != len(self.labels):
            raise BackendError("model produced %d logits but %d labels were declared"
                               % (len(logits), len(self.labels)))
        top = max(logits)
        exps = [pow(2.718281828459045, x - top) for x in logits]
        total = sum(exps) or 1.0
        probs = [e / total for e in exps]
        best = max(range(len(probs)), key=lambda i: probs[i])
        return self.labels[best], probs, list(self.labels)

    def verdict(self, sample):
        """Adapter-shaped call used by the runner: one sample in, one schema verdict out."""
        premise = " ".join(e.get("text", "") if isinstance(e, dict) else str(e)
                           for e in (sample.get("evidence") or []))
        hypothesis = sample.get("answer") or sample.get("claim") or ""
        relation, probs, order = self.predict(premise, hypothesis)
        return {"status": "completed", "relation": relation, "evidence_ids": [],
                "spans": [], "scores": [round(p, 6) for p in probs], "order": order}


def build_backend(cfg):
    """Config dict -> adapter. No secrets inline: only env var NAMES are accepted."""
    if not isinstance(cfg, dict):
        raise BackendError("backend config must be an object")
    kind = (cfg.get("kind") or "").strip().lower()
    if kind == "mock":
        from adapters import MockAdapter
        return MockAdapter(responses=cfg.get("responses"), default=cfg.get("default"))
    if kind == "openai":
        from adapters import OpenAICompatibleAdapter
        from safety import NetworkPolicy
        if "api_key" in cfg:
            raise BackendError("do not put api_key in config; use api_key_env (an env var NAME)")
        policy = NetworkPolicy(
            allow_hosts=tuple(cfg.get("allow_hosts", ())),
            allow_http_loopback_mock=bool(cfg.get("allow_http_loopback_mock", False)),
            tls_verify=bool(cfg.get("tls_verify", True)),
        )
        return OpenAICompatibleAdapter(base_url=cfg["base_url"], model=cfg["model"],
                                       api_key_env=cfg.get("api_key_env"),
                                       policy=policy,
                                       prompt_version=cfg.get("prompt_version", "v1"),
                                       timeout=cfg.get("timeout", 30))
    if kind == "command":
        return CommandBackend(cfg["argv"], timeout=cfg.get("timeout", 60),
                              cwd=cfg.get("cwd"), env_allowlist=cfg.get("env_allowlist", ()))
    if kind == "local":
        from local_backend import PairwiseTwoStageAdapter
        return PairwiseTwoStageAdapter(cfg["stage1_dir"], cfg["stage2_dir"],
                                       threshold=cfg.get("threshold", 0.5),
                                       max_length=cfg.get("max_length", 256))
    if kind == "local_tristate":
        return LocalClassificationBackend(cfg)
    raise BackendError("unknown backend kind %r (mock|openai|command|local|local_tristate)" % kind)
