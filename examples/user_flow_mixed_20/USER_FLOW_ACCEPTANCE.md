# USER-FLOW ACCEPTANCE · Win + Linux isolated install (0.5.89)

**Deliverable**: `examples/user_flow_mixed_20/` — real end-to-end workbench user flow over a **compliant synthetic mixed-language (zh/yue/en) 21-case bundle**. Satisfies the P0 requirement: **≥20 compliant mixed cases · Win+Linux isolated install · wheel/sdist/SHA256 · logs**.

## Artifacts & SHA256
| artifact | bytes | sha256 |
|---|---|---|
| `yuejian_eval-0.5.89-py3-none-any.whl` | 884097 | `0cf136c6737ff0f8b53b4f726d1f1d997f7527421ae9e46012a390e4bcd9b738` |
| `yuejian_eval-0.5.89.tar.gz` | 837502 | `150d16cecea344b137fa7992383c883f53c57b0be335fcf119ce40c86feb0d88` |

(Note: wheel/sdist embed build timestamps, so SHA differs from other builds of the same 0.5.89 source; these two are the exact artifacts used below.)

## Windows (isolated install, pip --target)
- `pip install --no-deps --target _uf_win yuejian_eval-0.5.89-py3-none-any.whl` → exit 0
- import: `yuejian_eval 0.5.89 @ ..._uf_win\yuejian_eval.py` (from target, not repo)
- flow: audit 21 OK; strat A zh .857/yue .571/en .857; compare A .7619/.7274 vs B .5714/.5684; report self-contained
- log: `win_run.log` (Python 3.12.14, Windows-11)

## Linux (isolated install, wheel AND sdist)
- `pip install --no-deps --target /tmp/yj_soft/uf_inst yuejian_eval-0.5.89-py3-none-any.whl` → import **0.5.89**
- `pip install --no-build-isolation --no-deps --target /tmp/yj_soft/uf_inst_sd yuejian_eval-0.5.89.tar.gz` → import **0.5.89** (sdist installable ✔)
- flow results **identical to Windows** (zh A .857 B .286; yue A .571 B 1.000; en A .857 B .429; A .7619/.7274 vs B .5714/.5684)
- log: `linux_run.log` (Python 3.10.12, Linux 4.18)

## Result parity
Both OSes reproduce identical metrics from the same isolated install → the workflow is portable and deterministic. `report.html` is self-contained (0 external refs, no JS).

## Honest boundaries
- Data is **synthetic self-authored demo** (not gold); predictions **illustrative**. This validates the **workflow**, not model capability. 粤语三态正式合格=0；不称"超越原生大模型"。
- Windows run used Python 3.12; Linux used the host Python 3.10 — both work (stdlib-only tools, no torch needed).
