# -*- coding: utf-8 -*-
"""P17 core-experience regressions: diagnostics, review queue, read-only data."""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
import unittest

from agent.model_diagnostics import _overall
from agent.review_store import list_reviews, save_queue, decide
from agent.data_diagnostics import diagnose_dataset


class P17RegressionTest(unittest.TestCase):
    def test_confusion_matrix_macro_f1_and_error_breakdown(self):
        rows = [
            {"gold": "supports", "prediction": "supports", "correct": True},
            {"gold": "supports", "prediction": "refutes", "correct": False},
            {"gold": "refutes", "prediction": "refutes", "correct": True},
            {"gold": "insufficient", "prediction": "supports", "correct": False},
        ]
        out = _overall(rows)
        self.assertEqual(out["accuracy"], 0.5)
        self.assertEqual(out["confusion_matrix"]["labels"], ["insufficient", "refutes", "supports"])
        self.assertEqual(out["confusion_matrix"]["matrix"][2], [0, 1, 1])
        self.assertAlmostEqual(out["macro_f1"], 0.388889, places=6)
        self.assertEqual(out["error_breakdown"][0]["gold"], "supports")

    def test_review_filters_status_stats_and_full_export(self):
        old = os.environ.get("YJ_WORKSPACE")
        tmp = tempfile.mkdtemp(prefix="p17-review-")
        os.environ["YJ_WORKSPACE"] = tmp
        try:
            save_queue("ds1", [
                {"issue_code": "dup_id", "row_ids": ["a"], "suggested_action": "check a"},
                {"issue_code": "near_dup", "row_ids": ["b"], "suggested_action": "check b"},
            ])
            items = list_reviews(dataset_id="ds1", cfg={"workspace_root": tmp})
            self.assertEqual(items[0]["status"], "open")
            decide(items[0]["review_id"], "confirmed", cfg={"workspace_root": tmp})
            page = list_reviews(dataset_id="ds1", cfg={"workspace_root": tmp}, page=1, page_size=10)
            self.assertEqual(page["status_stats"]["open"], 1)
            self.assertEqual(page["status_stats"]["confirmed"], 1)
            filtered = list_reviews(dataset_id="ds1", cfg={"workspace_root": tmp},
                                    keyword="check b", page=1, page_size=10)
            self.assertEqual(filtered["total"], 1)
            self.assertEqual(filtered["items"][0]["issue_code"], "near_dup")
        finally:
            if old is None:
                os.environ.pop("YJ_WORKSPACE", None)
            else:
                os.environ["YJ_WORKSPACE"] = old

    def test_governance_source_is_read_only_and_scan_has_coverage_fields(self):
        path = tempfile.mktemp(suffix=".jsonl")
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            for i in range(4):
                fh.write(json.dumps({"id": str(i), "claim": "c", "evidence": "e",
                                     "label": "supports"}, ensure_ascii=False) + "\n")
        before = hashlib.sha256(open(path, "rb").read()).hexdigest()
        try:
            report = diagnose_dataset(path, dataset_id="readonly", scan_mode="quick",
                                      version_root=tempfile.mkdtemp(prefix="p17-v-"),
                                      review_root=tempfile.mkdtemp(prefix="p17-r-"))
            scan = report["audit"]["scan"]
            self.assertIn("total_rows", scan)
            self.assertIn("uncovered_rows", scan)
            self.assertIn("near_duplicate_groups", scan)
            self.assertEqual(report["dataset_sha256"], before)
            self.assertEqual(hashlib.sha256(open(path, "rb").read()).hexdigest(), before)
        finally:
            if os.path.exists(path):
                os.remove(path)

    def test_prediction_probs_are_scored_and_model_alias_is_returned(self):
        from agent import p14_workspace
        from agent.workbench_service import create_prediction_run
        tmp = tempfile.mkdtemp(prefix="p17-pred-")
        cfg = {"workspace_root": tmp}
        ds = p14_workspace.register_dataset(
            "ds", data=('{"id":"1","claim":"c1","evidence":"e1","gold":"supports"}\n'
                        '{"id":"2","claim":"c2","evidence":"e2","gold":"refutes"}\n').encode("utf-8"),
            filename="ds.jsonl", cfg=cfg)
        self.assertEqual(ds["alias"], "ds")
        p14_workspace.register_predictions(
            "pred", "ds", data=('{"id":"1","order":["supports","refutes","insufficient"],"probs":[0.8,0.1,0.1]}\n'
                                  '{"id":"2","order":["supports","refutes","insufficient"],"probs":[0.2,0.7,0.1]}\n').encode("utf-8"),
            filename="pred.jsonl", cfg=cfg)
        run = create_prediction_run("pred", dataset_alias="ds", cfg=cfg)
        metrics = run["record"]["metrics"]
        self.assertEqual(metrics["valid_scored_rows"], 2)
        self.assertEqual(metrics["accuracy"], 1.0)
        self.assertEqual(run["record"]["label_order"], ["supports", "refutes", "insufficient"])
        self.assertEqual(run["record"]["label_order_source"], "prediction_row_order")
        self.assertEqual(run["record"]["label_mapping"]["canonical_order"],
                         ["supports", "refutes", "insufficient"])
        self.assertEqual(run["record"]["app_version"], "1.0.0b5")
        model_dir = os.path.join(tmp, "model")
        os.makedirs(model_dir)
        with open(os.path.join(model_dir, "config.json"), "w", encoding="utf-8", newline="\n") as fh:
            json.dump({"id2label": {"0": "entailment", "1": "neutral", "2": "contradiction"}}, fh)
        open(os.path.join(model_dir, "model.safetensors"), "wb").close()
        model = p14_workspace.register_model("m1", model_dir, task="relation_eval", cfg=cfg)
        self.assertEqual(model["alias"], "m1")
        self.assertEqual(p14_workspace.list_models(cfg)[0]["alias"], "m1")

    def test_p17_ui_avoids_raw_object_and_json_walls_in_main_text(self):
        from agent.studio_ui import STUDIO_HTML
        self.assertNotIn("依据：</b>'+esc14(JSON.stringify", STUDIO_HTML)
        self.assertNotIn("x.code||x", STUDIO_HTML)
        self.assertIn("本条核验依据原始 JSON", STUDIO_HTML)
        self.assertIn("声明抽取", STUDIO_HTML)
        self.assertIn("真实模型输出（raw，未校准）", STUDIO_HTML)
        self.assertIn("开始体检", STUDIO_HTML)
        self.assertIn("p15ReviewStatusFilter", STUDIO_HTML)


if __name__ == "__main__":
    unittest.main()
