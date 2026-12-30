# P10-04 Real-Data Audit — MVTec AD

Generated: 2026-12-30

## What was checked

This audit re-read the existing P10-04 evidence and verified the checkpoint hashes
on the server.  No model was trained and no heatmap was generated from synthetic
or random data.

| Category | Real images | Real masks | Checkpoint | Checkpoint SHA256 |
|---|---:|---:|---|---|
| bottle | 83 | yes | `/data/audio/yehaochuan/dtsnet/experiments/bottle_candidate_200_20261203_131846/bottle/last.pth` | `a82c515bccebea11999f7a0a271aca596efb87ed0546c5f8c1e90343c69dd89a` |
| carpet | 117 | yes | `/data/audio/yehaochuan/dtsnet/experiments/carpet_server_20261201_202337/carpet/last.pth` | `df8874ba21de2513137bfcd13f57668023bc651d95f7a0bc7717b2034e39da9e` |

The two checkpoint hashes are the same values recorded in
`P10_04_IMAGE_ANOMALY.json`; the server `sha256sum` readback is the direct
verification.

## Metrics retained from P10_04_IMAGE_ANOMALY.json

| Category | image AUROC | image AP | pixel AUROC | pixel AP | image FPR | image miss |
|---|---:|---:|---:|---:|---:|---:|
| bottle | 0.9992063492063492 | 0.999751984126984 | 0.9879018226085651 | 0.8095799521315987 | 0.05 | 0.0 |
| carpet | 1.0 | 1.0 | 0.9927156668755114 | 0.6624831911842424 | 0.07142857142857142 | 0.0 |

## Visual evidence

Real overlay/heatmap/mask files exist under:

- `docs/P10_AGENT_0.7.0_20261230/p10_image/bottle/visuals/`
- `docs/P10_AGENT_0.7.0_20261230/p10_image/carpet/visuals/`

The audit did not create fabricated heatmaps; the files are from the recorded
checkpoint inference and are linked in `P10_04_IMAGE_ANOMALY.json`.

## Scope

Evaluation only.  No training, no new GPU work, and no claim of model
superiority.  The official DTSNet per-image PRO is not the same metric as image
AP/AUROC; only AUROC is compared directly in the evidence.
