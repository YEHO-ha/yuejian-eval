# -*- coding: utf-8 -*-
"""P5 safety / metric-freeze / rollback manifest helpers.

The module is deliberately read-only and side-effect free. It does not train,
delete data, call the network, or run a model; it only declares and checks the
frozen metric schema and the rollback references.
"""
from __future__ import annotations

import hashlib
import json

from .frozen import FROZEN_ENGINE_SHA

METRIC_SPEC_VERSION = "0.3.0"
RELATION_REQUIRED = ("total", "coverage", "scored", "macro_f1", "per_class")
SPAN_REQUIRED = ("n_rows", "precision", "recall", "f1", "char_tp", "char_fp", "char_fn",
                 "clean_false_alarm_rate", "clean_rows", "gold_unknown")
GENERIC_CLASSIFICATION_REQUIRED = ("total", "scored", "coverage", "accuracy", "macro_f1", "per_class")
GENERIC_SPAN_REQUIRED = ("total", "scored", "coverage", "char_precision", "char_recall", "char_f1")

ROLLBACK_BASELINES = {
    "rc6_canonical": "de4086e15d293110aa6e3c2801c0a1f23bb73194",
    "rc7_r2_1_1": "2e0bc08827903f5be99518102d1e760217a7127a",
    "agent_v0_1_0rc1": "595ffd5af99b9addea80754c7890f3d03efe4fbe",
    "agent_v0_2_0rc1": "c51334e",
}

FORBIDDEN_ACTIONS = ("training", "delete_gold", "external_data_export",
                     "paid_api_without_authorization", "publish_without_authorization")


def metric_spec():
    return {
        "version": METRIC_SPEC_VERSION,
        "relation": list(RELATION_REQUIRED),
        "span": list(SPAN_REQUIRED),
        "generic_classification": list(GENERIC_CLASSIFICATION_REQUIRED),
        "generic_character_span": list(GENERIC_SPAN_REQUIRED),
        "rules": {
            "macro_f1": "present-class macro; absent classes do not silently count as 0",
            "coverage": "scored / total; failed/unknown must stay in denominator",
            "span": "character TP/FP/FN from gold and predicted character offsets",
        },
    }


def metric_fingerprint():
    blob = json.dumps(metric_spec(), sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()


def assert_metric_schema(metrics, kind):
    required = {
        "relation": RELATION_REQUIRED,
        "span": SPAN_REQUIRED,
        "generic_classification": GENERIC_CLASSIFICATION_REQUIRED,
        "generic_character_span": GENERIC_SPAN_REQUIRED,
    }.get(kind)
    if required is None:
        raise ValueError("unknown metric kind: %s" % kind)
    if not isinstance(metrics, dict):
        raise ValueError("metrics must be an object")
    missing = [key for key in required if key not in metrics]
    if missing:
        raise ValueError("metrics missing required keys for %s: %s" % (kind, ", ".join(missing)))
    return True


def safety_manifest():
    return {
        "metric_spec_version": METRIC_SPEC_VERSION,
        "metric_spec_sha256": metric_fingerprint(),
        "metric_spec": metric_spec(),
        "frozen_engine_sha256": dict(FROZEN_ENGINE_SHA),
        "rollback_baselines": dict(ROLLBACK_BASELINES),
        "forbidden_actions": list(FORBIDDEN_ACTIONS),
        "policy": {
            "no_training_without_authorization": True,
            "no_external_data_export": True,
            "no_paid_api_without_authorization": True,
            "no_auto_gold_change": True,
            "no_auto_record_delete": True,
            "no_fabricated_human_trial": True,
        },
    }
