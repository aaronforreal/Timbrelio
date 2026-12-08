# Hanif Muktadi — performance indicators and evidence

Every performance indicator (PI) in my three objectives (README §9), what was done, and
where the evidence is. Paths are relative to the repository root on the `Hanif-Muktadi`
branch. Status as of 8 December 2026.

**Summary:** 15 PIs. 13 are met. 2 are met for everything available now and will be
completed on the final merged build: UMAP maps depend on Meet's run, and the clean-clone
run depends on the merge (I-06).

## Objective 1 — Integrate the project components

| PI | Level | What was done | Evidence | Status |
|---|---|---|---|---|
| PI1 | Basic | Inputs and outputs written down for all seven components: dataset pipeline, adapter, OpenL3, projection/clustering/retrieval, hand-off, validation, browser | `docs/integration/component-interfaces.md` | Met |
| PI2 | Basic | One data contract for every hand-off: IDs kept as six-digit text, relative audio paths, required columns, one validator per artifact | `src/timbrelio/integration/contract.py`, `docs/integration/data-contract.md` | Met |
| PI3 | Expected | Nick's export converted into one browser bundle (`coordinates.csv`, `neighbours.csv`, `run.json`). The browser's own loaders read it on all 7,994 real tracks | `src/timbrelio/integration/smoke.py`, `nick_adapter.py`; `docs/integration/validation-report.md` §2 | Met |
| PI4 | Expected | 11 integration issues found and logged. Fixed or resolved: padded IDs (I-01), dropped features (I-02), Windows audio paths (I-03), SOM map in the browser (I-10), missing genre labels (I-11) | `docs/integration/integration-issues.md` | Met |
| PI5 | Advanced | One command runs the whole workflow, from `tracks.json` to a validated browser bundle. Every run records seed, settings, package versions and input SHA-256, and two runs give identical output | `src/timbrelio/integration/end_to_end.py`; `docs/integration/validation-report.md` (Reproducibility) | Met; final clean-clone run on the merged build pending (I-06) |

## Objective 2 — Validate the integrated system

| PI | Level | What was done | Evidence | Status |
|---|---|---|---|---|
| PI1 | Basic | Checklist covering all seven functional requirements (R1–R7), with automatic and manual items. The validator also writes it automatically for each run | `docs/integration/requirements-checklist.md`; `src/timbrelio/integration/validate.py` | Met |
| PI2 | Basic | Track IDs and titles checked at every stage: all 7,994 IDs are kept from export to features, manifest, PCA map, SOM map and neighbours, and titles match for every track | `docs/integration/evidence/validation-2026-12-08.md` | Met |
| PI3 | Expected | Browser loaders accept the saved maps, cluster labels and neighbours. 50/50 sampled seeds return five on-map neighbours (slowest 4 ms), and saved neighbours match the recomputed ones for 100% of 200 seeds | `docs/integration/validation-report.md` §2 and §6 | Met for PCA and SOM; UMAP after Meet's run |
| PI4 | Expected | Full workflow run on the real data (6 and 8 Dec), 0 errors. Failures, missing outputs and unexpected behaviour documented | `docs/integration/validation-report.md` §2, §4, §6; `docs/integration/evidence/` | Met |
| PI5 | Advanced | Validation report covering requirement status, successful workflows, open defects, reproducibility and test results | `docs/integration/validation-report.md` | Met |

## Objective 3 — Self-organizing maps and MIR evaluation

| PI | Level | What was done | Evidence | Status |
|---|---|---|---|---|
| PI1 | Basic | Batch SOM with PCA initialisation, quantization error, topographic error, U-matrix, and the Islands of Music view (Smoothed Data Histograms, Pampalk et al. 2002). Tested on synthetic clusters | `src/timbrelio/mir/som.py`, `islands.py`; `tests/integration_checks/test_mir.py`; `docs/mir/figures/fig_som_u_matrix.png`, `fig_fma_islands.png` | Met |
| PI2 | Basic | SOM on 7,922 FMA Small tracks. Genre purity is 47.5% against 24.8% with shuffled labels, and trustworthiness is 0.913 (PCA: 0.820) | `docs/mir/figures/fig_som_genre_map.png`; `docs/mir/results/results_fma.json`; report Table 1 | Met |
| PI3 | Expected | Four classifiers with artist-grouped cross-validation; the best (SVM) gets 49.7% ± 1.4 against 12.5% chance. Feature-group comparison, and precision@5 of 44.8% (37.4% excluding the same artist) | `src/timbrelio/mir/fma_experiments.py`; `docs/mir/figures/fig_confusion_svm.png`, `fig_feature_ablation.png`; report Table 2 | Met |
| PI4 | Expected | SOM saved as a third map in every pipeline run. A browser patch shows it, tested on the real bundle | `src/timbrelio/integration/smoke.py`; `docs/integration/browser-som-projection.patch`; I-10 | Met; patch to be applied by Aaron |
| PI5 | Advanced | Same features, SOM, classification and retrieval on 2,000 Freesound clips (ESC-50, official folds). SVM gets 62.6% on 50 classes (2% chance) and 72.0% on 5 categories. The report compares music with sound effects | `src/timbrelio/mir/audio_features.py`, `freesound_experiments.py`; `docs/mir/figures/fig_freesound_som.png`; report Table 3 | Met |

## How to check

```bash
pip install -e ".[dev,mir]"
python -m pytest tests/integration_checks                      # 19 tests
python -m timbrelio.integration.end_to_end tracks.json out --derive-genres
python -m timbrelio.mir.fma_experiments tracks.json out/fma
python -m timbrelio.mir.freesound_experiments ESC-50 out/freesound
```
