# Backends — driving many models and APIs

YueJian Eval separates the **workbench** from the **model**. A backend is any object with
`capabilities()` and `predict(sample) -> verdict`. The same CLI, metrics and Studio report work
regardless of which backend produced the predictions.

## 1. Backend registry (`backends.build_backend`)

Pass a JSON spec with `--backend-config <file.json>` (or build it in Python). Five kinds are supported:

| kind | what it drives | needs |
|---|---|---|
| `mock` | deterministic canned verdicts (tests/demos) | nothing |
| `openai` | any OpenAI Chat-Completions compatible HTTPS endpoint | network + `api_key_env` (env var **name**) |
| `command` | ANY local program: one JSON sample on stdin → one JSON verdict on stdout | the program |
| `local` | v7 pairwise two-stage local HF dirs | torch/transformers |
| `local_tristate` | one HF sequence-classification relation model, positional label order | torch/transformers |

### Examples

```json
{"kind": "mock", "default": {"status": "completed", "relation": "insufficient",
                             "evidence_ids": [], "spans": []}}
```

```json
{"kind": "openai", "base_url": "https://api.example.com/v1", "model": "my-model",
 "api_key_env": "MY_API_KEY", "timeout": 30}
```

```json
{"kind": "command", "argv": ["python", "my_model.py"], "timeout": 60,
 "env_allowlist": ["MY_API_KEY"]}
```

```json
{"kind": "local_tristate", "model_dir": "/path/to/model",
 "labels": ["supports", "refutes", "insufficient"], "max_length": 384, "device": "cpu"}
```

```json
{"kind": "local", "stage1_dir": "/path/s1", "stage2_dir": "/path/s2", "threshold": 0.5}
```

## 2. CLI usage

```bash
yuejian samples.jsonl --backend-config backend.json --report out.json --html out.html
```

- `--backend-config` is **mutually exclusive** with `--predictions`, `--local-model`, `--pairwise-*`.
- Everything else (`--report`, `--report-format`, `--html`, `--include-text`, `--save-predictions`,
  `--soft-band`) composes normally.
- A `verdict()`-style backend (e.g. `local_tristate`) is adapted to `predict()` automatically.

## 3. Verdict contract

`predict(sample)` returns a dict; `sample` carries **inference fields only** (question/answer/evidence/lang — never gold, ids or split):

- `{"status": "completed", "relation": "supports|refutes|insufficient", "evidence_ids": [...], "spans": [{"start","end","text"}], "scores": [...]?}`
- or `{"status": "failed|abstained|partial", "reason": "<short>"}`

Invalid verdicts (bad relation, span not an exact substring, unknown evidence id, citation rule
violated) are rejected as `status="failed"` — the workbench **never invents** a prediction.

## 4. Safety defaults (fail-closed)

- **HTTPS only**, and only to allowlisted hosts (`allow_hosts`) unless the policy is widened.
- **Plain HTTP is refused** except for an explicit loopback mock: `"allow_http_loopback_mock": true`
  (offline tests/demos). This flag defaults to `false`.
- `tls_verify` defaults to `true`; redirects are refused; secrets are read from env by **name** and scrubbed.
- `command` runs `argv` (no shell), with a wall-clock timeout, output-size cap and an explicit env
  allow-list (the process does not inherit your secrets by default).
- Input cap (`max_input_bytes`) and a token/usage budget guard runaway calls.

## 5. Python API

```python
from backends import build_backend
adapter = build_backend({"kind": "openai", "base_url": "...", "model": "...",
                         "api_key_env": "MY_API_KEY"})
from yuejian_eval import load, infer, summary
samples = load("samples.jsonl")
preds = {o["id"]: {k: v for k, v in o.items() if k != "id"} for o in infer(samples, adapter)}
print(summary(samples, preds))
```

## 6. Offline proof

The wheel ships the `backends`, `adapters`, `mock_server` modules, so install-and-run works offline.
`test_backend_cli.py` drives a real openai-kind adapter against the loopback mock server (real HTTP,
no external network); `verify_install.py` additionally runs `--backend-config` (mock) against the
installed copy and requires `total=36, coverage=1.0`.
