# P12-02 — deep point-cloud model availability probe

Status: **BLOCKED_NO_LEGAL_PRETRAINED_WEIGHTS**

## What was checked

- Local MCINet source: `C:\Users\YEHO\Documents\ChatGPT\点云匹配\official\MCINet`
  (MIT). Its README expects `../../pretrain/3dmatch.pth.tar`.
- Local DTSNet / point-cloud workspaces: no `.pth`, `.pt`, or `.ckpt` weights
  found by a recursive filename probe.
- No network download, no random-weight substitution, and no training was
  performed in P12.

## Decision

The shipped point-cloud path remains the **real FPFH + RANSAC baseline** on the
existing 3DMatch 506-pair fixture. No deep model was integrated because a
lawful pretrained checkpoint and its license/terms were not available locally.
A random-weight deep model would not be a scientific result and was rejected.

## Protocol work completed instead (P12-01)

- `agent/pointcloud_registration.py` now distinguishes the historical custom
  protocol from the official 3DMatch protocol.
- Official RR uses `sqrt(compute_transform_error(gt, covariance, pred)) < 0.2 m`
  with `gt.info` 6x6 covariance, not the unused `RRE < 15 deg` config value.
- FMR reports full denominator 506 and valid denominator 371; the 135 missing
  correspondence rows are failures in the full denominator, not silently
  dropped.
- P11 evidence is preserved; the P12 audit creates new files only.

## Unblock condition

Provide a lawful local checkpoint plus its license and checksum, or explicitly
authorize a download source. Until then this item stays BLOCKED.
