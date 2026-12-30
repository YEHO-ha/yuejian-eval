"""Example third-party metric plugin used by P11-1.

This file is intentionally outside the package.  It demonstrates that a plugin
can be added through the manifest contract without editing the frozen engine.
"""
from agent.plugins.base import MetricPlugin

MANIFEST = {
    "schema": "yuejian.plugin.v1",
    "id": "p11_demo_exact_match",
    "version": "1.0.0",
    "kind": "metric",
    "contract": {"input": {"pairs": "[gold,pred]"}, "output": {"exact_match": "number"}},
    "capabilities": {"metrics": ["exact_match"], "modalities": ["text"]},
    "permissions": ["read_dataset"],
    "tests": ["test_p11_external_plugin.py::test_external_plugin_loads_without_engine_change"],
    "provenance": "P11 third-party fixture; deterministic exact match only; no training",
}


class Plugin(MetricPlugin):
    manifest = MANIFEST

    def compute(self, pairs, task=None):
        rows = list(pairs or [])
        if not rows:
            return {"exact_match": None, "n": 0}
        good = sum(1 for gold, pred in rows if str(gold) == str(pred))
        return {"exact_match": round(good / float(len(rows)), 6), "n": len(rows)}
