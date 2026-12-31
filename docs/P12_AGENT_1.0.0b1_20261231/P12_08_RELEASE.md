# P12-08 — Beta candidate package and acceptance

## Candidate

- Wheel: `dist_p12/yuejian_eval-1.0.0b1-py3-none-any.whl`
- Size: 1,211,956 bytes
- SHA256: `4eb3f65ee27efdb334766fb47021e9789a23de71c5eceeaa309805bbb1f9af28`
- Package version: `1.0.0b1`; Agent version: `1.0.0b1`
- Frozen engine: `0.6.0rc1`; `yuejian_eval.py`, `backends.py`,
  `span_backend.py` SHA256s unchanged from RC7 (see `P12_08_ACCEPTANCE.json`).
- Old accepted wheel `dist_p11/yuejian_eval-0.8.0rc1-py3-none-any.whl`
  (SHA256 `b250cf18...f212`) remains in place.

## Installs

| platform | method | result |
|---|---|---|
| Windows 11 | fresh venv + `pip install --no-deps` wheel, numpy installed | `agent 1.0.0b1`, engine `0.6.0rc1`, trial COMPLETED |
| Linux server | `pip install --no-deps --target`, `PYTHONPATH` target | `agent 1.0.0b1`, trial COMPLETED |

The trial runner intentionally uses synthetic fixtures; it is not a benchmark.

## Acceptance matrix

| item | status |
|---|---|
| P12-01 metric protocols / denominators / 506-pair audit | PASS |
| P12-02 deep point-cloud model | BLOCKED_NO_LEGAL_PRETRAINED_WEIGHTS |
| P12-03 plugin trust / separate worker / timeout | PASS |
| P12-04 five real Agent scenarios + planner comparison | PASS; LLM arm BLOCKED_NO_AUTHORIZED_LLM_ENDPOINT |
| P12-05 Studio 14 pages + real artifact panels + screenshot | PASS (real model click-through not claimed) |
| P12-06 independent three-scenario trial | PASS; human feedback BLOCKED_NO_REAL_PARTICIPANT |
| P12-07 license / SBOM / clean-candidate inventory | PARTIAL_PRIVATE_CANDIDATE; public release needs user confirmation |
| P12-08 wheel / Windows + Linux install / rollback | PASS |

## Rollback

1. Uninstall `yuejian-eval 1.0.0b1`.
2. Reinstall `dist_p11/yuejian_eval-0.8.0rc1-py3-none-any.whl`.
3. Restore the P11 documentation and evidence directories; they were not
   modified by P12.
4. Remove `dist_p12/` only if the Beta is abandoned; keep the SHA above for audit.

## Not claimed

- No public release occurred.
- No model training, no new GPU work, no deep point-cloud model, no fabricated
  benchmark score.
- No real human trial feedback is claimed.
