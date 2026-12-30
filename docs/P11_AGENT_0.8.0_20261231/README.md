# P11 — Evaluation Agent 0.8.0 candidate evidence

Baseline: private commit `253a726` (feature/evaluation-agent-0.8.0).
Package: `0.8.0rc1`; Agent: `0.8.0`; frozen engine remains `0.6.0rc1` and is byte-identical.

| ID | Item | Status | Evidence |
|---|---|---|---|
| P11-01 | Third-party plugin without frozen-engine edits | PASS | [P11_01_PLUGIN.json](P11_01_PLUGIN.json), `test_p11_external_plugin.py` |
| P11-02 | Unified text/image/point-cloud import + visual report | PASS | [P11_02_IMPORT_VISUAL.json](P11_02_IMPORT_VISUAL.json), `test_p11_task_manifest.py` |
| P11-03 | Human-trial packet, installers, tasks, feedback/log docs | **BLOCKED_NO_REAL_PARTICIPANT** | [P11_03_TRIAL.json](P11_03_TRIAL.json), `examples/p11_trial/` |
| P11-04 | Real local external model inference (not precomputed) | PASS | [P11_04_MODEL.json](P11_04_MODEL.json), `model_hf_local/` |
| P11-05 | Real point clouds: Open3D demo + 3DMatch redkitchen (incl. 506 pairs) | PASS (real data; bounded 1000-iteration full run) | [P11_05_POINTCLOUD.json](P11_05_POINTCLOUD.json) |
| P11-06 | Source/dependency/data licence audit | PARTIAL (verified inventory; point-cloud terms require review) | [P11_06_LICENSE_AUDIT.json](P11_06_LICENSE_AUDIT.json) |
| P11-07 | Independently usable candidate package | PASS | [P11_07_PACKAGING.json](P11_07_PACKAGING.json), `VERSION_HASH_LEDGER.md` |

Machine: 1362 tests pass, 1 skipped. No public release, no public push, no simulated participant,
no synthetic point cloud substituted for real data, and no claim of surpassing a native model.
