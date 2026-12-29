import json
import os
import tempfile
import unittest

from agent.memory_store import MemoryStore, purge_project


def _state(pid="p1", status="completed", model="g25", task="relation_eval"):
    return {
        "pipeline_id": pid, "status": status,
        "started_at": "2026-12-29T00:00:00", "finished_at": "2026-12-29T00:00:05",
        "spec": {"task": task, "model_id": model, "dataset": "smoke12",
                 "labels": ["supports", "refutes", "insufficient"]},
        "artifacts": {}, "steps": [], "preflight": {},
    }


class MemoryStoreTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="yj_mem_")
        self.a = MemoryStore(self.tmp, "project-a")
        self.b = MemoryStore(self.tmp, "project-b")

    def test_project_isolation_and_search(self):
        self.a.record_state(_state("p1"), tags=["baseline"])
        self.b.record_state(_state("p2", model="g18b"))
        self.assertEqual(len(self.a.records()), 1)
        self.assertEqual(len(self.b.records()), 1)
        self.assertEqual(self.a.search(model="g25")[0]["pipeline_id"], "p1")
        self.assertEqual(self.b.search(model="g25"), [])

    def test_notes_tags_and_export(self):
        self.a.record_state(_state())
        rid = self.a.records()[0]["record_id"]
        self.a.add_note(rid, "复核证据切片")
        self.a.add_tags(rid, ["need-review"])
        rec = self.a.records()[0]
        self.assertIn("复核证据切片", [n["text"] for n in rec["notes"]])
        self.assertIn("need-review", rec["tags"])
        out = os.path.join(self.tmp, "export.jsonl")
        self.a.export(out, "jsonl")
        with open(out, encoding="utf-8") as fh:
            self.assertEqual(len(fh.readlines()), 1)

    def test_purge_is_tombstone_not_physical_delete(self):
        self.a.record_state(_state())
        rid = self.a.records()[0]["record_id"]
        out = os.path.join(self.tmp, "before_purge.jsonl")
        result = purge_project(self.a, confirm=True, export_path=out)
        self.assertEqual(result["deleted"], 1)
        self.assertEqual(self.a.records(), [])
        self.assertTrue(os.path.isfile(out))
        self.assertTrue(os.path.isfile(self.a.path), "event log must remain after tombstone")

    def test_resume_is_draft_and_requires_confirmation(self):
        self.a.record_state(_state())
        rid = self.a.records()[0]["record_id"]
        draft = self.a.resume_plan(rid)
        self.assertEqual(draft["status"], "draft")
        self.assertTrue(draft["requires_confirmation"])
        self.assertFalse(draft["permissions_restored"])

    def test_revision_for_same_pipeline(self):
        self.a.record_state(_state(status="planned"))
        # same pipeline different status must get revision 2
        rec = _state(status="completed")
        rec["finished_at"] = "2026-12-29T00:00:06"
        self.a.append_record(rec)
        records = self.a.records()
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["revision"], 2)
        self.assertTrue(records[0]["supersedes"])


if __name__ == "__main__":
    unittest.main()
