# -*- coding: utf-8 -*-
"""Dependency graph primitives for Agent 0.4.

The graph is data-only: nodes carry the same step fields as a plan, and the
execution state records status, attempts, failure class and artifacts.  No node is
allowed to depend on a later or unknown node.
"""
from __future__ import annotations

from .contracts import AgentError

STATUSES = ("pending", "ready", "running", "completed", "failed", "retrying",
            "paused", "cancelled", "skipped")


def _nodes(graph):
    if isinstance(graph, dict):
        nodes = graph.get("nodes")
    else:
        nodes = graph
    if not isinstance(nodes, list) or not nodes:
        raise AgentError("graph needs a non-empty nodes list")
    return nodes


def validate_graph(graph):
    nodes = _nodes(graph)
    ids = []
    for node in nodes:
        if not isinstance(node, dict):
            raise AgentError("graph node must be an object")
        sid = str(node.get("id") or "").strip()
        if not sid:
            raise AgentError("graph node needs id")
        ids.append(sid)
    if len(ids) != len(set(ids)):
        raise AgentError("graph has duplicate node id")
    by_id = {str(n["id"]): n for n in nodes}
    for node in nodes:
        for dep in node.get("depends_on") or []:
            if dep not in by_id:
                raise AgentError("node %s depends on unknown %s" % (node.get("id"), dep))
    # Kahn topological sort, preserving declaration order for ties.
    remaining = {sid: set(str(x) for x in (by_id[sid].get("depends_on") or [])) for sid in ids}
    ordered = []
    while remaining:
        ready = [sid for sid in ids if sid in remaining and not remaining[sid]]
        if not ready:
            raise AgentError("graph contains a cycle")
        for sid in ready:
            ordered.append(by_id[sid])
            remaining.pop(sid, None)
        for deps in remaining.values():
            deps.difference_update(ready)
    return {"ok": True, "order": [str(n["id"]) for n in ordered], "n_nodes": len(nodes)}


def initial_state(graph):
    graph = graph if isinstance(graph, dict) else {"nodes": graph}
    validate_graph(graph)
    nodes = []
    for node in graph["nodes"]:
        nodes.append({
            "id": str(node["id"]), "tool": node.get("tool"), "depends_on": list(node.get("depends_on") or []),
            "status": "pending", "attempts": 0, "last_failure": None, "artifacts": {},
        })
    return {"version": 2, "status": "running", "control": {"pause_requested": False,
                                                          "cancel_requested": False},
            "max_attempts": int(graph.get("max_attempts", 2)),
            "max_steps": int(graph.get("max_steps", 50)),
            "steps_started": 0, "nodes": nodes}


def status_map(state):
    return {str(n["id"]): n.get("status") for n in state.get("nodes") or []}


def ready_nodes(state):
    done = {n["id"] for n in state.get("nodes") or [] if n.get("status") == "completed"}
    ready = []
    for node in state.get("nodes") or []:
        if node.get("status") not in ("pending", "retrying"):
            continue
        if all(str(dep) in done for dep in node.get("depends_on") or []):
            ready.append(node)
    return ready


def set_node_state(state, node_id, status, **extra):
    if status not in STATUSES:
        raise AgentError("invalid node status: %s" % status)
    for node in state.get("nodes") or []:
        if str(node.get("id")) == str(node_id):
            node["status"] = status
            node.update(extra)
            return node
    raise AgentError("node not found: %s" % node_id)
