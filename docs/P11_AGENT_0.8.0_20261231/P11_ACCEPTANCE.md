# P11 acceptance note (candidate, not public release)

Accepted for internal research use with the following explicit boundaries:

- **P11-01 PASS**: external plugin loader verifies allowed roots, SHA256, manifest, kind and registry; frozen engine hashes unchanged.
- **P11-02 PASS**: unified manifest covers text/NLI/image/point-cloud; visual HTML is self-contained and embeds real image pixels; no CDN.
- **P11-03 BLOCKED_NO_REAL_PARTICIPANT**: packet, installers, quickstart, three tasks, survey and log instructions exist; no simulated participant.
- **P11-04 PASS**: real local mDeBERTa NLI inference on CPU with actual weights, both direct adapter and installed-wheel `generic-eval`; no precomputed-only claim.
- **P11-05 PASS with limits**: real Open3D Demo ICP (no official GT, so RRE/RTE null) and real 3DMatch redkitchen 506-pair FPFH+RANSAC with bounded 1000 iterations (IR .1765, FMR .4205, RR 0). The run is CPU-feasible but not a strongest-possible registration result. Raw data is not redistributed.
- **P11-06 PARTIAL**: source/dependency inventory is audited; Open3D/3DMatch data terms and SUN3D are explicitly unverified/non-commercial and must be reviewed before any public release.
- **P11-07 PASS**: unique 0.8.0rc1 wheel, clean offline install, real end-to-end checks, version/hash ledger, 1362 tests (1 skipped).

Not satisfied / not claimed:
- No real human participant.
- No public release or public push.
- No claim of surpassing a native large model or Cantonese tristate target.
- No synthetic point cloud presented as real evidence.
