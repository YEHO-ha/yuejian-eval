# P0 Security and Generalization Audit — 20261229

Scope: `yuejian-eval` branch `feature/evaluation-agent-0.2.0`, based on the retained `agent-v0.1.0rc1` rollback tag. RC6 and RC7-R2.1.1 frozen engine files were not modified.

## What changed

- Added `agent/config.py`: local-only config loader. Models, dataset aliases, allowed roots, data roots, runs root and authorization are loaded from `YJ_AGENT_CONFIG` or git-ignored `agent/local_config.json`.
- Removed hard-coded server paths and private model entries from `agent/model_registry.py` and `agent/task_parser.py`.
- Added `agent/frozen.py`: exact frozen-engine SHA baseline used before execution.
- Hardened `agent/executor.py`:
  - validates the configured model alias/path in the executor, not only the parser;
  - resolves real paths and symlinks, checks allowed roots;
  - checks model task type, configured weight SHA256 and user authorization;
  - validates dataset real path and data roots;
  - requires run directories under a configured `runs_root` and refuses non-empty directories;
  - checks frozen engine SHA **before** planning/execution as well as after.
- Hardened `agent/acceptance.py`:
  - reads the actual prediction JSONL and dataset;
  - checks sample-ID completeness/duplicates, coverage, failure denominator;
  - verifies recorded artifact SHA values when present;
  - recomputes relation per-class metrics from report items;
  - checks span row coverage/failure counts and metric coherence.
- Added `agent/local_config.example.json` and ignored `agent/local_config.json`, `*.local.json`, `_local/` in `.gitignore`.
- Updated Agent tests to use temporary local configs and added security/acceptance tests.

## Committed-content audit

`git grep` over tracked files found:

- Test-only dummy secret strings (`ghp_...`, `AKIA...`, `sk-...`, `password=...`) inside `test_zip_security_r2.py` and the corresponding deliberately redacted security report. These are fixtures, not live credentials.
- Historical `docs/e2e_*`, `docs/REAL_RUN*`, `docs/BUILD_ENVIRONMENT.md` and similar artifacts contain old absolute server paths and receipt paths. They are historical private research records, not part of the public Agent package. They were not rewritten (no Git history rewrite); before any public export they should be migrated to a private repo or replaced by the local-config mechanism. This is recorded as a remaining P0 export task, not presented as already cleaned.
- No `BEGIN PRIVATE KEY`, live API key, password file, model weight, or private SSH key was found in tracked source during this audit.

## Verification

- `python -m py_compile` passed for the changed modules.
- Agent test discovery: `Ran 35 tests ... OK (skipped=1)`.
- Negative unit tests prove the executor rejects unregistered paths, task mismatch, weight-SHA mismatch, missing authorization, run directories outside runs root, and a mismatched frozen engine before any command runs.
- Positive unit test proves a configured relation model with matching weight SHA and authorization plans successfully and records the security binding.

## Remaining P0 export boundary

The branch remains private. The hard-coded path cleanup is complete for the Agent package and its tests; historical `docs/` artifacts are explicitly classified as private evidence and still need migration before a public export. No credentials or weights are committed.
