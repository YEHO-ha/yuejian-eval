# -*- coding: utf-8 -*-
"""P8-07 project-isolated experiment memory on top of the append-only index.

The legacy functions in :mod:`agent.experiment_memory` remain valid.  This
module adds project isolation, notes, tags, tombstones, export, revisions and
a confirmation-only resume draft.  It never restores permissions or executes a
task automatically.
"""
from __future__ import annotations

import json
import os
import re
import time

from .contracts import AgentError
from .experiment_memory import build_record, summarize_records, to_markdown

EVENT_SCHEMA = "yuejian.agent.memory.event.v1"
EVENT_TYPES = ("record", "note", "tag", "delete")


def safe_project(project):
    text = re.sub(r"[^A-Za-z0-9_.-]+", "_", str(project or "default")).strip("._")
    if not text:
        raise AgentError("project name is empty or unsafe")
    return text[:80]


def project_memory_path(runs_root, project="default"):
    if not runs_root:
        raise AgentError("project memory needs runs_root")
    return os.path.join(os.path.abspath(runs_root), "_memory", "projects",
                        safe_project(project), "events.jsonl")


def _read_events(path):
    out = []
    if not path or not os.path.isfile(path):
        return out
    with open(path, encoding="utf-8-sig") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                item = json.loads(line)
            except ValueError:
                continue
            if isinstance(item, dict) and item.get("schema") == EVENT_SCHEMA:
                out.append(item)
    return out


def _write_event(path, event):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "a", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(event, ensure_ascii=False, sort_keys=True) + "\n")


class MemoryStore(object):
    def __init__(self, runs_root, project="default"):
        self.runs_root = os.path.abspath(runs_root)
        self.project = safe_project(project)
        self.path = project_memory_path(self.runs_root, self.project)

    # -- append ---------------------------------------------------------
    def append_record(self, record, tags=None):
        events = _read_events(self.path)
        active = self._materialize(events)
        key = (record.get("pipeline_id"), record.get("status"), record.get("finished_at"))
        if key[0] and any((r.get("pipeline_id"), r.get("status"), r.get("finished_at")) == key
                          for r in active):
            return False
        previous = [r for r in active if r.get("pipeline_id") == record.get("pipeline_id")]
        revision = (max([int(r.get("revision") or 1) for r in previous], default=0) + 1
                    if previous else 1)
        item = dict(record)
        item["schema"] = "yuejian-agent-experiment/v2"
        item["project"] = self.project
        item["revision"] = revision
        item["supersedes"] = previous[-1].get("record_id") if previous else None
        item["record_id"] = item.get("record_id") or ("%s-r%d" % (item.get("pipeline_id") or "run", revision))
        item["recorded_at"] = item.get("recorded_at") or time.strftime("%Y-%m-%dT%H:%M:%S")
        item["tags"] = list(tags or item.get("tags") or [])
        _write_event(self.path, {"schema": EVENT_SCHEMA, "event": "record",
                                 "project": self.project, "record": item})
        return True

    def record_state(self, state, run_dir=None, tags=None):
        rec = build_record(state, run_dir=run_dir)
        self.append_record(rec, tags=tags)
        return rec

    # -- materialize ----------------------------------------------------
    def events(self):
        return _read_events(self.path)

    def _materialize(self, events=None):
        events = self.events() if events is None else events
        records = {}
        deleted = set()
        notes = {}
        tags = {}
        for ev in events:
            etype = ev.get("event")
            if etype == "record":
                rec = dict(ev.get("record") or {})
                rid = rec.get("record_id")
                if rid:
                    records[rid] = rec
            elif etype == "delete":
                deleted.add(ev.get("record_id"))
            elif etype == "note":
                notes.setdefault(ev.get("record_id"), []).append({
                    "text": ev.get("text"), "recorded_at": ev.get("recorded_at")})
            elif etype == "tag":
                tags.setdefault(ev.get("record_id"), set()).update(ev.get("tags") or [])
        out = []
        for rid, rec in records.items():
            if rid in deleted:
                continue
            rec = dict(rec)
            rec["notes"] = notes.get(rid, [])
            rec["tags"] = sorted(set(rec.get("tags") or []) | tags.get(rid, set()))
            out.append(rec)
        # latest revision per pipeline is the default view
        latest = {}
        for rec in out:
            pid = rec.get("pipeline_id") or rec.get("record_id")
            if pid not in latest or int(rec.get("revision") or 1) >= int(latest[pid].get("revision") or 1):
                latest[pid] = rec
        return [latest[k] for k in latest]

    def records(self, include_deleted=False):
        records = self._materialize()
        if include_deleted:
            return self.events()
        return records

    # -- query / notes / tags ------------------------------------------
    def search(self, keyword=None, task=None, model=None, dataset=None, status=None,
               tags=None, since=None, until=None, limit=None, project=None):
        if project and safe_project(project) != self.project:
            raise AgentError("project isolation: requested %r, store is %r" % (project, self.project))
        out = []
        needle = str(keyword or "").lower()
        for r in self.records():
            if task and str(r.get("task")) != str(task):
                continue
            if model and str(r.get("model_id")) != str(model):
                continue
            if dataset and str(r.get("dataset")) != str(dataset):
                continue
            if status and str(r.get("status")) != str(status):
                continue
            if tags and not set(tags).issubset(set(r.get("tags") or [])):
                continue
            if since and str(r.get("recorded_at") or "") < str(since):
                continue
            if until and str(r.get("recorded_at") or "") > str(until):
                continue
            if needle:
                blob = json.dumps(r, ensure_ascii=False).lower()
                if needle not in blob:
                    continue
            out.append(r)
        return out[-int(limit):] if limit else out

    def add_note(self, record_id, text):
        if not record_id or not str(text or "").strip():
            raise AgentError("note needs record_id and text")
        _write_event(self.path, {"schema": EVENT_SCHEMA, "event": "note",
                                 "project": self.project, "record_id": record_id,
                                 "text": str(text), "recorded_at": time.strftime("%Y-%m-%dT%H:%M:%S")})

    def add_tags(self, record_id, tags):
        values = [str(x).strip() for x in (tags or []) if str(x).strip()]
        if not record_id or not values:
            raise AgentError("tag needs record_id and tags")
        _write_event(self.path, {"schema": EVENT_SCHEMA, "event": "tag",
                                 "project": self.project, "record_id": record_id,
                                 "tags": values, "recorded_at": time.strftime("%Y-%m-%dT%H:%M:%S")})

    def delete(self, record_id, reason=None, confirm=False):
        if not confirm:
            raise AgentError("delete requires confirm=True")
        _write_event(self.path, {"schema": EVENT_SCHEMA, "event": "delete",
                                 "project": self.project, "record_id": record_id,
                                 "reason": reason or "user requested", "recorded_at": time.strftime("%Y-%m-%dT%H:%M:%S")})

    # -- export / summary / resume -------------------------------------
    def export(self, out_path, fmt="jsonl"):
        records = self.records()
        os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
        if fmt == "jsonl":
            with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
                for r in records:
                    fh.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")
        elif fmt == "json":
            with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
                json.dump({"schema": "yuejian.agent.memory.export.v1", "project": self.project,
                           "records": records}, fh, ensure_ascii=False, indent=2)
                fh.write("\n")
        elif fmt == "md":
            with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(to_markdown(records))
        else:
            raise AgentError("unsupported export format: %s" % fmt)
        return out_path

    def summary(self, group_by="model_id"):
        return summarize_records(self.records(), group_by=group_by)

    def resume_plan(self, record_id):
        records = [r for r in self.records() if r.get("record_id") == record_id]
        if not records:
            raise AgentError("record not found in project %s: %s" % (self.project, record_id))
        rec = records[0]
        spec = {
            "task": rec.get("task"),
            "model_id": rec.get("model_id"),
            "dataset": rec.get("dataset"),
            "labels": rec.get("labels"),
            "max_length": rec.get("max_length"),
        }
        spec = {k: v for k, v in spec.items() if v is not None}
        return {
            "status": "draft",
            "requires_confirmation": True,
            "project": self.project,
            "source_record_id": record_id,
            "source_pipeline_id": rec.get("pipeline_id"),
            "spec": spec,
            "permissions_restored": False,
            "warnings": ["resume is a draft; no old permission, training task or withdrawn conclusion is restored",
                         "the user must approve and run the plan explicitly"],
        }


def purge_project(store, record_ids=None, confirm=False, export_path=None):
    """Controlled clear: export first, then tombstones; no physical deletion."""
    if not confirm:
        raise AgentError("purge requires confirm=True")
    if export_path:
        store.export(export_path, "jsonl")
    ids = record_ids or [r.get("record_id") for r in store.records()]
    for rid in ids:
        store.delete(rid, reason="purge", confirm=True)
    return {"deleted": len(ids), "export_path": export_path, "physical_delete": False}
