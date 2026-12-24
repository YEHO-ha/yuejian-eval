# Installing and verifying YueJian Eval

The core workbench is **dependency-free** (Python standard library only). Model-backed runs need the
optional ML extra. Everything else - data audit, unified evaluation, evidence stress tests, calibration
and routing reports, version regression, offline HTML reports - works offline on a machine with no model.

## 1. Quick start (any OS, no internet)

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
source .venv/bin/activate
pip install yuejian_eval-<version>-py3-none-any.whl     # from a local file: --no-index works
python -m yuejian_tools.smoke_ci                       # 34 checks, no ML, ~2 s
python -m unittest discover -p 'test_*.py'             # full unit suite
```

`python -m yuejian_tools.smoke_ci` prints one `PASS ...` line per gate and ends with
`ALL SMOKE CHECKS PASSED`. If that line is missing, the install is incomplete.

## 2. Model-backed runs

```bash
pip install "yuejian-eval[ml]"          # torch + transformers, only for local models
```

Then:

```bash
# judge a task-stress set with a local tristate model (positional decoding for derived models)
python -m yuejian_tools.task_stress run examples/stress_tasks/task_pairs_600.jsonl \
    --model=local:/path/to/model --out=preds.jsonl

# accuracy + delta vs a baseline, with SE and sigma
python -m yuejian_tools.task_stress compare examples/stress_tasks/task_pairs_600.jsonl \
    preds.jsonl examples/stress_tasks/task_preds_600_g25s17.jsonl --labels=mine,g25

# calibration + selective prediction + routing policy
python -m yuejian_tools.calib_report examples/stress_tasks/task_pairs_600.jsonl preds.jsonl --markdown

# does per-evidence aggregation beat concatenation for YOUR model?
python -m yuejian_tools.aggregate_audit corpus.jsonl --model=local:/path/to/model
```

## 3. Platform notes

| Platform | Status |
|---|---|
| Windows 10/11, CPython 3.12, clean venv | verified: install + 622 tests + 69 smoke gates + **12-step** `verify_install` (added `ab_seeds_cli`) |
| Linux (Ubuntu), CPython 3.10.12, `pip --target`, wheel `332138c5…` (704,389 B) | verified 2026-12-23: **portable 10/10 steps pass** (install / import_from_site / demo / check_examples / backend_cli 36@1.0 / preflight / lang_report / repro_audit / shortcut_auto / error_decomp) in a clean `/tmp` dir |
| Windows portable flow, wheel `1c06988…` (709,285 B) | verified 2026-12-23: **portable 11/11 steps pass** incl. `ab_seeds` (arm×seed McNemar → n=40, Δ−30.0pp, verdict `significant`); `verify_install` 12/12 also pass with this wheel (rebuild-in-temp sha `4fb6c31…`, 709,285 B) |
| macOS | **not verified** - no hardware in this project; the code is standard library, no compiled extensions |

Python **3.10+** is required (`tomllib` usage in tests degrades to a skip on 3.10 where it is absent).
The wheel is `py3-none-any`: pure Python, no build step, no platform wheels.

## 4. Known packaging guarantees (enforced by `test_packaging.py`)

- every module the console scripts point at exists in the source tree and in the wheel;
- `pyproject.toml` declares name, version, description, readme, license, `requires-python`, keywords,
  classifiers and project URLs; the version string matches `__version__` in the three CLI modules;
- the core declares **no** required third-party dependency; `ml` is optional;
- every file under `tools/data/**` is matched by a `package-data` glob, so a shipped wheel cannot lose
  the stress sets or the calibration fixtures;
- the core tools import cleanly while `torch`/`transformers`/`numpy`/`pandas` are absent.

## 5. Uninstall / isolate

```bash
pip uninstall -y yuejian-eval
```

The workbench writes only to paths you pass explicitly (`--out`, report directories); it never writes
into the install tree.

## 6. Verify your install end-to-end (`verify_install.py`)

One command builds the wheel, installs it into a **clean `--target` (no deps)**, and runs everything
**from the installed copy only** (the source tree is kept off `sys.path`):

```bash
python verify_install.py     # exit 0 only if every step passes; prints one JSON summary line
```

It asserts: the wheel builds (and prints its sha256); `import yuejian_eval` resolves *inside* the install
target; `python -m yuejian_tools.demo` runs offline and writes a self-contained Studio report; `python -m
yuejian_tools.check_examples` runs the packaged fixture (rc 0); and the real CLI scores **external**
files (copied fixtures) into a JSON report with `total=36`. This covers the "install it and run it on my
own data" path that in-process unit tests cannot. `test_verify_install.py` locks the self-containment
predicate; the full build+install check stays an operator script (kept out of the fast unit suite).
