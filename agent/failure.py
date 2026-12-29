# -*- coding: utf-8 -*-
"""Bounded failure classification for Agent 0.4.

A failure is never retried just because it is a failure.  Only explicitly
transient classes may be retried, with a hard per-step and total budget.  Security
and contract failures are terminal for the step.
"""
from __future__ import annotations

from .contracts import AgentError

FAILURE_CLASSES = (
    "missing_parameter", "invalid_path", "permission_denied", "model_missing",
    "dataset_invalid", "process_failed", "timeout", "resource_exhausted",
    "contract_invalid", "transient", "security_violation", "unknown",
)
RETRYABLE = {"transient", "timeout", "resource_exhausted"}
TERMINAL = {"missing_parameter", "invalid_path", "permission_denied", "model_missing",
            "dataset_invalid", "contract_invalid", "security_violation"}


def classify_failure(exc=None, exit_code=None, stderr="", stage=""):
    message = str(exc) if exc is not None else ""
    message = (message + " " + str(stderr or "") + " " + str(stage or "")).lower()
    if "timeout" in message or "timed out" in message:
        return {"class": "timeout", "retryable": True, "reason": message[:300]}
    if "out of memory" in message or "cuda error" in message or "resource exhausted" in message:
        return {"class": "resource_exhausted", "retryable": True, "reason": message[:300]}
    if any(x in message for x in ("forbidden", "not allowed", "security", "requires explicit authorization", "shell")):
        return {"class": "security_violation", "retryable": False, "reason": message[:300]}
    if "permission" in message:
        return {"class": "permission_denied", "retryable": False, "reason": message[:300]}
    if "model" in message and ("not found" in message or "missing" in message or "does not exist" in message):
        return {"class": "model_missing", "retryable": False, "reason": message[:300]}
    if "dataset" in message and ("invalid" in message or "not found" in message or "does not exist" in message):
        return {"class": "dataset_invalid", "retryable": False, "reason": message[:300]}
    if any(x in message for x in ("outside", "not found", "does not exist", "missing file")):
        return {"class": "invalid_path", "retryable": False, "reason": message[:300]}
    if any(x in message for x in ("invalid plan", "plan needs", "spec", "schema", "contract")):
        return {"class": "contract_invalid", "retryable": False, "reason": message[:300]}
    if isinstance(exc, AgentError) and ("needs" in message or "cannot determine" in message):
        return {"class": "missing_parameter", "retryable": False, "reason": message[:300]}
    if exit_code not in (None, 0):
        return {"class": "process_failed", "retryable": False,
                "reason": "exit_code=%s %s" % (exit_code, message[:250])}
    if any(x in message for x in ("temporarily", "busy", "connection reset", "try again")):
        return {"class": "transient", "retryable": True, "reason": message[:300]}
    return {"class": "unknown", "retryable": False, "reason": message[:300]}


def retry_decision(failure, attempts, max_attempts=2):
    attempts = int(attempts or 0)
    max_attempts = max(1, int(max_attempts))
    if failure.get("retryable") and attempts < max_attempts:
        return {"retry": True, "next_attempt": attempts + 1, "max_attempts": max_attempts}
    return {"retry": False, "next_attempt": attempts, "max_attempts": max_attempts}
