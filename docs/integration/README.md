# System integration and end-to-end validation

*Hanif Muktadi (Graduate) — Role: System Integration and End-to-End Pipeline Validation.*

This folder and `src/timbrelio/integration/` connect the four parts of Timbrelio:

1. Nick's dataset pipeline and conventional features
2. Meet's OpenL3 extraction, projection, clustering and evaluation
3. Aaron's interactive browser

The code checks that data passes between them intact.

## Quick start

The integration code needs `scikit-learn`, which the `analysis` extra installs (it is added
by PR #11). Before #11 is merged, run `python -m pip install scikit-learn`. UMAP maps
are produced only when `umap-learn` is installed.

```powershell
python -m pip install -e ".[dev,analysis]"

# Nick's export -> shared tables -> browser bundle -> validation report
python -m timbrelio.integration.end_to_end tracks.json artifacts\integration `
    --fma-tracks fma_metadata\tracks.csv --browser-src src --audio-root C:\path\to\fma_small

# open the result in the browser
$env:TIMBRELIO_COORDINATES_PATH = "artifacts\integration\bundle\coordinates.csv"
$env:TIMBRELIO_NEIGHBOURS_PATH  = "artifacts\integration\bundle\neighbours.csv"
$env:TIMBRELIO_AUDIO_ROOT       = "C:\path\to\fma_small"
streamlit run app.py

# tests for this package
python -m pytest tests/integration_checks
```

The steps can also be run separately:

| Module | Purpose |
|---|---|
| `python -m timbrelio.integration.nick_adapter` | `tracks.json` → `conventional.csv` (91 features) + `manifest.csv` |
| `python -m timbrelio.integration.smoke` | feature tables → `coordinates.csv`, `neighbours.csv`, `run.json` |
| `python -m timbrelio.integration.validate` | bundle → `validation.json` / `validation.md` (exit 1 on errors) |

`validate` also accepts Meet's `handoff.py` output, so you can check the final
evaluation bundle the same way.

## Objective coverage

| Performance indicator | Deliverable |
|---|---|
| **O1 PI1** Document component inputs/outputs | [`component-interfaces.md`](component-interfaces.md) |
| **O1 PI2** Consistent file and data interface | [`data-contract.md`](data-contract.md), `integration/contract.py` |
| **O1 PI3** Unified structure the app can load | `integration/nick_adapter.py`, `integration/smoke.py` → `coordinates.csv` + `neighbours.csv`, loaded by the browser's own loaders |
| **O1 PI4** Identify and resolve integration issues | [`integration-issues.md`](integration-issues.md) (I-01 to I-09) |
| **O1 PI5** Reproducible end-to-end workflow | `integration/end_to_end.py`; identical reruns; `run.json` provenance |
| **O2 PI1** End-to-end checklist for R1–R7 | [`requirements-checklist.md`](requirements-checklist.md) |
| **O2 PI2** IDs and metadata consistent through the pipeline | `contract.cross_stage_ids`, metadata check in `validate.py` |
| **O2 PI3** App loads projections, labels and neighbours | browser probe in `validate.py` |
| **O2 PI4** Execute the workflow and document failures | [`validation-report.md`](validation-report.md), [`evidence/`](evidence/) |
| **O2 PI5** Integration validation report | [`validation-report.md`](validation-report.md) |

Generated bundles go under `artifacts/`, which Git ignores. Only the small validation
summaries in `evidence/` are committed.
