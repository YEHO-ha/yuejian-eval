# -*- coding: utf-8 -*-
"""Real LLM transport adapters for the Evaluation Agent.

Two transports are supported:

* ``openai_compatible``: an OpenAI-compatible HTTP endpoint.  Loopback endpoints
  are treated as local model servers; non-loopback endpoints require an explicit
  ``remote_authorized: true`` grant in the local config *and* the
  ``YJ_AGENT_ALLOW_LLM=1`` environment gate.
* ``command``: a local executable/argv that reads the prompt from stdin and writes
  one JSON plan to stdout.  It must be explicitly authorized in local config.

No endpoint, model, API key or path is hard-coded.  The module is import-safe with
no config; in that state the planner is BLOCKED rather than pretending to be an
LLM.  API keys are read only from the configured environment variable and are
never written to logs or returned in status.
"""
from __future__ import annotations

import json
import os
import re
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from .contracts import AgentError

LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1", "0.0.0.0"}


def _is_loopback(endpoint):
    try:
        host = urlparse(str(endpoint or "")).hostname
    except ValueError:
        return False
    return bool(host) and host.lower() in LOOPBACK_HOSTS


def _normalise_endpoint(endpoint):
    endpoint = str(endpoint or "").strip()
    if not endpoint:
        raise AgentError("llm.endpoint is empty")
    parsed = urlparse(endpoint)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise AgentError("llm.endpoint must be an http(s) URL: %s" % endpoint)
    if parsed.path.rstrip("/") in ("", "/v1"):
        endpoint = endpoint.rstrip("/") + "/chat/completions"
    return endpoint


class LLMBackend:
    """Transport interface; implementations perform a real call when available."""

    name = "abstract"
    real = True

    def status(self):
        raise NotImplementedError

    def complete(self, prompt, timeout=60):
        raise NotImplementedError


class OpenAICompatibleBackend(LLMBackend):
    name = "openai_compatible"

    def __init__(self, section):
        self.section = section if isinstance(section, dict) else {}
        self.endpoint = self.section.get("endpoint")
        self.model = self.section.get("model")
        self.api_key_env = self.section.get("api_key_env")
        self.authorized = self.section.get("authorized") is True
        self.remote_authorized = self.section.get("remote_authorized") is True
        self.allow = os.environ.get("YJ_AGENT_ALLOW_LLM") == "1"
        self.timeout = float(self.section.get("timeout_seconds") or 60)
        self.max_tokens = int(self.section.get("max_tokens") or 2048)
        self.temperature = float(self.section.get("temperature") if self.section.get("temperature") is not None else 0)

    def status(self):
        if not (self.endpoint and self.model):
            return {"available": False, "verified": False, "kind": "llm", "status": "blocked",
                    "reason": "no configured LLM endpoint/model"}
        if not self.authorized:
            return {"available": False, "verified": False, "kind": "llm", "status": "blocked",
                    "reason": "LLM endpoint is not authorized in local config"}
        if not _is_loopback(self.endpoint) and not self.remote_authorized:
            return {"available": False, "verified": False, "kind": "llm", "status": "blocked",
                    "reason": "remote LLM endpoint requires remote_authorized=true"}
        if not self.allow:
            return {"available": False, "verified": False, "kind": "llm", "status": "blocked",
                    "reason": "YJ_AGENT_ALLOW_LLM is not 1; real LLM call not authorized for this run"}
        if not _is_loopback(self.endpoint) and self.api_key_env and not os.environ.get(self.api_key_env):
            return {"available": False, "verified": False, "kind": "llm", "status": "blocked",
                    "reason": "configured API key environment variable is not set"}
        return {"available": True, "verified": False, "kind": "llm",
                "status": "configured",
                "reason": "endpoint configured and authorized; a real call is required before claiming LLM results",
                "transport": self.name, "endpoint": _scrub_url(self.endpoint)}

    def complete(self, prompt, timeout=None):
        status = self.status()
        if not status.get("available"):
            raise AgentError("LLM backend unavailable: %s" % status.get("reason"))
        endpoint = _normalise_endpoint(self.endpoint)
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": "You are a deterministic task planner. Return only a JSON object."},
                {"role": "user", "content": prompt},
            ],
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
        }
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
        if self.api_key_env:
            key = os.environ.get(self.api_key_env)
            if key:
                headers["Authorization"] = "Bearer " + key
        req = Request(endpoint, data=json.dumps(payload).encode("utf-8"), headers=headers, method="POST")
        try:
            with urlopen(req, timeout=float(timeout or self.timeout)) as resp:
                raw = resp.read().decode("utf-8", "replace")
        except Exception as exc:  # network failures are surfaced, not hidden
            raise AgentError("LLM endpoint call failed: %s" % exc)
        try:
            data = json.loads(raw)
        except ValueError:
            raise AgentError("LLM endpoint returned non-JSON HTTP body")
        content = None
        choices = data.get("choices") if isinstance(data, dict) else None
        if isinstance(choices, list) and choices:
            first = choices[0]
            if isinstance(first, dict):
                message = first.get("message")
                if isinstance(message, dict):
                    content = message.get("content")
                if content is None:
                    content = first.get("text")
        if content is None and isinstance(data, dict):
            content = data.get("output_text") or data.get("response")
        if not isinstance(content, str) or not content.strip():
            raise AgentError("LLM endpoint response has no text content")
        return content


class CommandBackend(LLMBackend):
    name = "command"

    def __init__(self, section):
        self.section = section if isinstance(section, dict) else {}
        argv = self.section.get("argv") or self.section.get("command")
        if isinstance(argv, str):
            argv = [argv]
        self.argv = [str(x) for x in argv] if isinstance(argv, list) else []
        self.authorized = self.section.get("authorized") is True
        self.allow = os.environ.get("YJ_AGENT_ALLOW_LLM") == "1"
        self.timeout = float(self.section.get("timeout_seconds") or 60)

    def status(self):
        if not self.argv:
            return {"available": False, "verified": False, "kind": "llm", "status": "blocked",
                    "reason": "no configured LLM command argv"}
        if not os.path.isfile(self.argv[0]):
            return {"available": False, "verified": False, "kind": "llm", "status": "blocked",
                    "reason": "LLM command executable does not exist"}
        if not self.authorized:
            return {"available": False, "verified": False, "kind": "llm", "status": "blocked",
                    "reason": "LLM command is not authorized in local config"}
        if not self.allow:
            return {"available": False, "verified": False, "kind": "llm", "status": "blocked",
                    "reason": "YJ_AGENT_ALLOW_LLM is not 1; real LLM call not authorized for this run"}
        return {"available": True, "verified": False, "kind": "llm", "status": "configured",
                "transport": self.name, "command": os.path.basename(self.argv[0]),
                "reason": "command configured and authorized; a real call is required before claiming LLM results"}

    def complete(self, prompt, timeout=None):
        status = self.status()
        if not status.get("available"):
            raise AgentError("LLM backend unavailable: %s" % status.get("reason"))
        import subprocess
        try:
            proc = subprocess.run(self.argv, input=prompt, text=True, capture_output=True,
                                  timeout=float(timeout or self.timeout))
        except Exception as exc:
            raise AgentError("LLM command call failed: %s" % exc)
        if proc.returncode != 0:
            raise AgentError("LLM command exited %d: %s" % (proc.returncode, (proc.stderr or "")[:300]))
        if not proc.stdout.strip():
            raise AgentError("LLM command returned empty output")
        return proc.stdout


def _scrub_url(value):
    """Show a URL without credentials in status artifacts."""
    text = str(value or "")
    return re.sub(r"//[^/@]+@", "//***@", text)


def build_backend(cfg):
    section = (cfg or {}).get("llm") if isinstance(cfg, dict) else None
    if not isinstance(section, dict) or not section:
        return None
    transport = str(section.get("transport") or "openai_compatible").lower()
    if transport in ("openai", "openai_compatible", "http", "local_http"):
        return OpenAICompatibleBackend(section)
    if transport in ("command", "local_command", "exec"):
        return CommandBackend(section)
    return None
