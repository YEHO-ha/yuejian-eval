# License Inventory — YUEJIAN Eval (P12 Beta)

> Read before any redistribution. Items marked **verify** need rights confirmation before public release. This is an inventory, not legal advice.

## This project
| Component | License |
|---|---|
| Code (`yuejian_eval.py`, `local_backend.py`, `adapters.py`, `runner.py`, `safety.py`, `agent/*`, `tools/*`) | MIT (see `LICENSE`) |
| Public demo/trial fixtures authored for P12 | CC BY 4.0 for original text; synthetic images/point-cloud rows are project-owned |
| `examples/ragtruth_generic` sample | MIT (Particle Media, 2023); derived public sample |

## Runtime dependencies (not bundled)
| Dependency | License | Note |
|---|---|---|
| Python standard library | PSF | core CLI remains stdlib-only |
| `numpy` | BSD-3-Clause | metrics core |
| `pandas`, `PyYAML`, `scikit-learn` | BSD-3-Clause / MIT / BSD-3-Clause | optional analysis extras |
| `torch`, `torchvision` | BSD-3-Clause | optional image/model inference |
| `transformers` | Apache-2.0 | optional local model inference |
| `opencv-python` | Apache-2.0 (wheel metadata: verify) | image path |
| `open3d` | MIT (verify wheel metadata) | optional point-cloud I/O/registration |
| `Pillow` | HPND | trial image fixture generation |

## Third-party code/formulas
| Component | License | Use |
|---|---|---|
| DTSNet | MIT, Copyright (c) 2025 Shuyuan Lin | image anomaly-map formula adapted; no weights/data bundled |
| MCINet | MIT | official 3DMatch evaluation protocol reference; no code/weights bundled |
| RAGTruth / RAGTruth_Eval | MIT, Copyright (c) 2023 Particle Media | derived public sample only |

## Restricted data — NOT in the clean candidate
| Data | License / provenance | Note |
|---|---|---|
| Open3D `DemoICPPointClouds` | Open3D sample-data terms (verify) | not redistributed |
| 3DMatch `7-scenes-redkitchen` | 7-Scenes non-commercial research only | raw PLY not redistributed |
| 3DMatch SUN3D scenes | LICENSE_UNVERIFIED | do not redistribute |
| MVTec AD | separate dataset terms | not bundled |
| YueJian v7 internal weights | internal research weights | not public; rights confirmation required |
| Internal CFEVER/CFEVER-derived data | per upstream terms (verify) | not in this software repo |

## Redistribution status
- **Software source: PRIVATE candidate.** Public release requires explicit user
  confirmation and a final ownership/license review.
- **Real remote API: BLOCKED_REMOTE** — no paid/remote API credentials or budget.
- **Trial package:** self-owned synthetic fixtures only; no restricted raw data,
  model weights, internal addresses, accounts or credentials.
- Do not upload secrets, credentials, restricted weights, or original historical
  materials.
