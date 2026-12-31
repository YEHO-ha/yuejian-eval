# P12-03 — third-party plugin security

## What changed

- `agent/plugins/trust.py`: explicit authorization gate. A SHA256 match and
  directory root are identity checks only; execution additionally requires
  `allow_execution=True` or a trust-store entry marked `approved: true`.
- `agent/plugins/worker.py`: plugin import/invocation now occurs in a separate
  worker process. The worker prints one `YJ_PLUGIN_RESULT:` marker; plugin stdout
  is captured. Timeout, optional CPU/address-space limits (POSIX), and socket
  blocking by default are enforced.
- `agent/plugins/external.py`: `load_external_plugin` returns a worker proxy.
  It no longer calls `exec_module` in the parent process.
- `SECURITY.md`: states clearly that this is defense in depth, **not** a complete
  OS sandbox.

## Verified behavior

| check | result |
|---|---|
| hash + allowed root without explicit authorization | rejected `EXPLICIT_AUTHORIZATION_REQUIRED` |
| explicit authorization, normal plugin | worker proxy computes `exact_match=0.5` |
| infinite-loop plugin with 0.4 s timeout | worker times out; no hang |
| arbitrary pickle checkpoint in image loader | `torch.load(..., weights_only=True)` or fail closed |
| network | blocked in worker unless policy explicitly allows it |

## Residual risk

A plugin process runs as the same OS user and can still touch files that user can
access. It must not be represented as a sandbox. The trial/package does not ship
third-party plugins or unknown model code by default.
