# -*- coding: utf-8 -*-
"""Bounded graph execution with pause, cancel and checkpoint resume.

The runner is injected (``runner(node) -> artifacts``) so tests and the Agent can
share the same state machine while real tools remain behind the executor's
allow-list.  No infinite loop is possible: total started steps and per-node
attempts are bounded.
"""
from __future__ import annotations

import json
import os
import time

from .contracts import AgentError
from .failure import classify_failure, retry_decision
from .task_graph import initial_state, ready_nodes, set_node_state, status_map, validate_graph

STATE_FILE = "graph_state.json"


def _write(path, state):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(state, fh, ensure_ascii=False, indent=2)
        fh.write("\n")


def _load(path):
    with open(path, encoding="utf-8-sig") as fh:
        return json.load(fh)


def request_control(state_path, action):
    if action not in ("pause", "cancel"):
        raise AgentError("unknown graph control %r" % action)
    state = _load(state_path)
    if state.get("status") in ("completed", "cancelled", "failed"):
        return state
    state.setdefault("control", {})["%s_requested" % action] = True
    _write(state_path, state)
    return state


def _sync_control(state, state_path):
    """An external pause/cancel may have been written while a node was running."""
    if os.path.isfile(state_path):
        try:
            disk = _load(state_path)
            state.setdefault("control", {}).update(disk.get("control") or {})
        except Exception:
            pass


def _stop(state, state_path):
    control = state.get("control") or {}
    if control.get("cancel_requested"):
        state["status"] = "cancelled"
        state["finished_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        _write(state_path, state)
        return True
    if control.get("pause_requested"):
        state["status"] = "paused"
        _write(state_path, state)
        return True
    return False


def run_graph(graph, run_dir, runner, max_steps=50, resume=False):
    """Execute a dependency graph with bounded retry and checkpointing."""
    if not callable(runner):
        raise AgentError("graph runner must be callable")
    state_path = os.path.join(run_dir, STATE_FILE)
    if resume and os.path.isfile(state_path):
        state = _load(state_path)
        if state.get("status") == "paused":
            state["status"] = "running"
            state["control"]["pause_requested"] = False
        # A process killed in-flight leaves 'running'; make those nodes retryable.
        for node in state.get("nodes") or []:
            if node.get("status") == "running":
                node["status"] = "pending"
    else:
        base = graph if isinstance(graph, dict) else {"nodes": graph}
        base = dict(base)
        base["max_attempts"] = int(base.get("max_attempts", 2))
        base["max_steps"] = int(max_steps)
        state = initial_state(base)
        state["max_steps"] = int(max_steps)
    _write(state_path, state)
    max_steps = int(state.get("max_steps") or max_steps)
    while state.get("status") not in ("completed", "cancelled", "failed"):
        if _stop(state, state_path):
            break
        if int(state.get("steps_started") or 0) >= max_steps:
            state["status"] = "failed"
            state["error"] = "max_steps_exhausted"
            break
        ready = ready_nodes(state)
        if not ready:
            pending = [n for n in state["nodes"] if n.get("status") in ("pending", "retrying")]
            if pending:
                state["status"] = "failed"
                state["error"] = "dependency_blocked: %s" % [n["id"] for n in pending]
            else:
                state["status"] = "completed"
            break
        # Execute only one ready node per loop; this keeps state transitions explicit.
        node = ready[0]
        node_id = node["id"]
        node["attempts"] = int(node.get("attempts") or 0) + 1
        state["steps_started"] = int(state.get("steps_started") or 0) + 1
        set_node_state(state, node_id, "running")
        _write(state_path, state)
        try:
            artifacts = runner(node) or {}
            if not isinstance(artifacts, dict):
                raise AgentError("runner must return an artifacts dict")
            set_node_state(state, node_id, "completed", artifacts=artifacts,
                           finished_at=time.strftime("%Y-%m-%dT%H:%M:%S"))
        except Exception as exc:
            failure = classify_failure(exc)
            set_node_state(state, node_id, "retrying" if retry_decision(failure, node["attempts"], state["max_attempts"])["retry"] else "failed",
                           last_failure=failure)
            state["last_failure"] = failure
            if not retry_decision(failure, node["attempts"], state["max_attempts"])["retry"]:
                state["status"] = "failed"
                state["error"] = "step_failed: %s: %s" % (node_id, failure.get("reason"))
        _sync_control(state, state_path)
        _write(state_path, state)
    if state.get("status") == "running":
        states = status_map(state)
        state["status"] = "completed" if all(s == "completed" for s in states.values()) else "failed"
    state["finished_at"] = state.get("finished_at") or time.strftime("%Y-%m-%dT%H:%M:%S")
    _write(state_path, state)
    return state


def resume_graph(state_path, runner, max_steps=50):
    if not os.path.isfile(state_path):
        raise AgentError("graph state not found: %s" % state_path)
    state = _load(state_path)
    run_dir = os.path.dirname(os.path.abspath(state_path))
    graph = {"nodes": [{"id": n["id"], "tool": n.get("tool"), "depends_on": n.get("depends_on") or []}
                       for n in state.get("nodes") or []]}
    return run_graph(graph, run_dir, runner, max_steps=max_steps, resume=True)
