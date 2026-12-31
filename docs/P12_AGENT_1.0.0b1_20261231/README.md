# P12 — YueJian Eval 1.0 Beta candidate (2026-12-31)

Status: **private Beta candidate**. Public release has not occurred and requires
explicit user confirmation.

| item | document |
|---|---|
| P12-01 metric protocol / denominator audit | [P12_01_METRIC_PROTOCOL_AUDIT.md](P12_01_METRIC_PROTOCOL_AUDIT.md) |
| P12-02 deep point-cloud probe | [P12_02_DEEP_POINTCLOUD_PROBE.md](P12_02_DEEP_POINTCLOUD_PROBE.md) |
| P12-03 plugin security | [P12_03_PLUGIN_SECURITY.md](P12_03_PLUGIN_SECURITY.md) |
| P12-04 real scenarios / planner comparison | [P12_04_REAL_SCENARIOS.md](P12_04_REAL_SCENARIOS.md) |
| P12-05 Studio visual acceptance | [P12_05_STUDIO.md](P12_05_STUDIO.md) |
| P12-06 independent trial | [P12_06_TRIAL.md](P12_06_TRIAL.md) |
| P12-07 license / SBOM | [P12_07_LICENSE_AUDIT.json](P12_07_LICENSE_AUDIT.json) · [P12_07_SBOM.json](P12_07_SBOM.json) |
| P12-08 release / rollback | [P12_08_RELEASE.md](P12_08_RELEASE.md) · [P12_08_ACCEPTANCE.json](P12_08_ACCEPTANCE.json) |

## Headline numbers

- FMR full = 156/506 = **0.3083004**; valid = 156/371 = **0.42048518**.
- Official 3DMatch RR = **1/506 = 0.00197628** using covariance-based
  `sqrt(transform_error) < 0.2 m`; custom RR (RRE<5°, RTE<0.3 m) = 0.
- P11 evidence was not modified; P12 audit outputs are new files.

## Honest blocked items

- Deep point-cloud model: `BLOCKED_NO_LEGAL_PRETRAINED_WEIGHTS`.
- LLM planner arm: `BLOCKED_NO_AUTHORIZED_LLM_ENDPOINT`.
- Human trial feedback: `BLOCKED_NO_REAL_PARTICIPANT`.
- Public release: pending user confirmation and final rights review.
