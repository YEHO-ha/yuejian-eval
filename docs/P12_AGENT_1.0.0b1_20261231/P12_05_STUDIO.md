# P12-05 — Studio workbench and visual acceptance

## Page set (unchanged 14)

`home, agent, datasets, models, plan, running, results, compare, errors, memory, export, settings, plugins, wizard`

No page was removed and no new page was added; P12 changes live inside existing
pages/endpoints.

## Real additions

- Results page now renders **real image anomaly artifacts**: heatmap/overlay/mask
  files served from the run's `eval/visuals` directory; missing files produce a
  clear empty state, never a synthetic image.
- Results page now renders **real point-cloud protocol evidence**: metrics cards
  (valid FMR, full FMR, custom RR) and a prediction sample table with status / IR /
  RRE / RTE.
- Artifact serving is restricted to the current run's eval directory via
  `commonpath`; path traversal fails with `artifact not found under this run`.
- Bootstrap reports version `1.0.0b1` and keeps the existing model/dataset
  connect, wizard, plan, run, pause/resume, history and export flows.

## Evidence

- Real headless Chrome screenshot: [studio_home.png](studio_home.png) (1600×1000).
  This is the actual served page at `http://127.0.0.1:8765/`, not a mockup.
- HTTP smoke: `/api/health`, `/api/agent/bootstrap`, `/api/agent/result` were
  exercised against the local server.

## Honest limit

A full click-through with a real GPU model run is not reproduced in this
document because no model is authorized in this environment. The screenshot and
HTTP checks cover the shell, page count, bootstrap and artifact plumbing; the
existing P11 end-to-end flow evidence remains the real model-run evidence.
