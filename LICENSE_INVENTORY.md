# License Inventory — YUEJIAN Eval

> Read before any redistribution. Items marked **verify** need rights confirmation before public release.

## This project
| Component | License |
|---|---|
| Code (`yuejian_eval.py`, `local_backend.py`, `adapters.py`, `runner.py`, `safety.py`, `tools/*`) | MIT (see `LICENSE`) |
| Public demo fixtures (`data/examples.jsonl`, demo-*.jsonl) | CC BY 4.0 |

## Runtime dependencies (not bundled)
| Dependency | License | Note |
|---|---|---|
| Python standard library | PSF | runtime of the CLI needs only stdlib |
| `torch` (optional, local model backend) | BSD-3-Clause | only for real model inference |
| `transformers` (optional, local model backend) | Apache-2.0 | only for real model inference |

## Models (internal, not redistributed)
| Model | License / provenance | Note |
|---|---|---|
| Base encoder `mDeBERTa-v3-base-mnli-xnli` (Microsoft) | MIT (verify upstream model card) | see HuggingFace model card |
| YueJian v7 pairwise weights | internal research weights | not public; rights confirmation required before release |

## Data (not bundled in this repo)
| Data | License / provenance | Note |
|---|---|---|
| zh-yue Wikipedia snapshot derivate (CFEVER relation pool / `n05_canto_*`) | CC BY-SA 3.0 (verify) | controlled synthetic tristate; shared in the research repo, not here |
| CFEVER claims | per CFEVER dataset terms (verify) | research use only |
| RAGTruth / FAVA references | per original dataset terms (verify) | not redistributed |

## Redistribution status
- **Software: PRIVATE.** Not pushed to a public repo pending ownership/license confirmation (Issue#6 P5).
- **Real remote API: BLOCKED_REMOTE** — no paid/remote API credentials or budget (Issue#6 P1).
- Do not upload secrets, credentials, restricted weights, or original historical materials.
