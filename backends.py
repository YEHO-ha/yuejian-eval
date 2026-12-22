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
        if "api_key" in cfg:
            raise BackendError("do not put api_key in config; use api_key_env (an env var NAME)")
        return OpenAICompatibleAdapter(base_url=cfg["base_url"], model=cfg["model"],
                                       api_key_env=cfg.get("api_key_env"),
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
    raise BackendError("unknown backend kind %r (mock|openai|command|local)" % kind)
