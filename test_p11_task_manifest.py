# -*- coding: utf-8 -*-
import base64
import json
import os
import tempfile
import unittest

from agent.contracts import AgentError
from agent.task_manifest import SCHEMA, load_manifest, validate_manifest, manifest_template
from agent.visual_report import write_visual_report


class ManifestTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.data = os.path.join(self.tmp.name, "rows.jsonl")
        with open(self.data, "w", encoding="utf-8", newline="\n") as fh:
            fh.write('{"id":"1","text":"hello","gold":"ok"}\n')

    def tearDown(self):
        self.tmp.cleanup()

    def test_text_manifest_resolves_real_input(self):
        m = {"schema": SCHEMA, "kind": "text_classification",
             "inputs": {"dataset": "rows.jsonl"}, "fields": {"id": "id", "text": "text"}}
        out = validate_manifest(m, base_dir=self.tmp.name)
        self.assertTrue(os.path.isfile(out["inputs"]["dataset"]))

    def test_missing_input_is_explicit(self):
        m = {"schema": SCHEMA, "kind": "image_anomaly",
             "inputs": {"images": "missing.png"}}
        with self.assertRaises(AgentError):
            validate_manifest(m, base_dir=self.tmp.name)

    def test_unknown_kind_rejected(self):
        with self.assertRaises(AgentError):
            validate_manifest({"schema": SCHEMA, "kind": "unknown", "inputs": {}})

    def test_visual_report_embeds_real_png_and_metrics(self):
        png = base64.b64decode(
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=")
        path = os.path.join(self.tmp.name, "pixel.png")
        with open(path, "wb") as fh:
            fh.write(png)
        out = os.path.join(self.tmp.name, "report.html")
        write_visual_report({"metrics": {"accuracy": 0.75}, "images": [path]}, out)
        text = open(out, encoding="utf-8").read()
        self.assertIn("data:image/png;base64,", text)
        self.assertIn("accuracy", text)
        self.assertNotIn("cdn.", text.lower())

    def test_template_is_explicitly_not_data(self):
        template = manifest_template("pointcloud_registration")
        self.assertEqual(template["schema"], SCHEMA)
        self.assertEqual(template["inputs"], {})
        with self.assertRaises(AgentError):
            validate_manifest(template)


if __name__ == "__main__":
    unittest.main()
