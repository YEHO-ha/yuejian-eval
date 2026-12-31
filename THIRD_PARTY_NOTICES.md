# Third-Party Notices

This file is a factual inventory, not a legal opinion. The clean source candidate
is intended to exclude model weights, restricted raw datasets, internal paths,
accounts and credentials. Verify the final distribution with the project owner
before any public release.

## Code / formulas adapted or referenced

- **DTSNet** — MIT License, Copyright (c) 2025 Shuyuan Lin. Local source:
  `点云匹配`/`异常检测` workspace outside this repository. The image anomaly-map
  formula in `agent/p10_image_eval.py` is adapted from DTSNet. No DTSNet weights
  or dataset are bundled.
- **MCINet** — MIT License. Local reference under `点云匹配/official/MCINet`.
  Only the official 3DMatch evaluation protocol constants/formula were used to
  implement `official_transform_error` and the documented thresholds. No MCINet
  weights or code are bundled.
- **RAGTruth / RAGTruth_Eval** — MIT License, Copyright (c) 2023 Particle Media.
  A tiny synthetic/text fixture in this repository is self-authored; the
  `examples/ragtruth_generic` fixture carries its own MIT LICENSE and is a
  derived public sample, not a full dataset redistribution.

## Optional runtime dependencies (not vendored)

The project declares optional extras for ML, point-cloud and image workflows.
Typical packages include `numpy`, `pandas`, `PyYAML`, `scikit-learn`, `torch`,
`torchvision`, `transformers`, `opencv-python`, `open3d`, `Pillow`. Their
licenses are those of the upstream projects; installers must review the exact
resolved versions. The Beta wheel itself is pure Python and does not vendor
these binaries or model weights.

## Data with special terms — not in the clean candidate

- **7-Scenes**: non-commercial research terms; do not redistribute raw scenes.
- **Open3D sample data**: separate sample-data terms; not bundled.
- **SUN3D**: license not verified; not bundled.
- **MVTec AD**: separate dataset terms; not bundled.
- **YueJian internal datasets / model weights / server paths**: excluded from the
  public candidate and from the trial package.

## Project license

Original project code is MIT-licensed; see [LICENSE](../LICENSE). Copyright and
authorship evidence includes repository commits authored by `Dafeiyu`, `YEHO`,
`YEHOO-ha`, `YueJian`, `YueJian Agent`, and `大肥鱼`. This is an inventory of
existing repository history, not a legal conclusion about ownership.
