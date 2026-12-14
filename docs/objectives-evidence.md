# Hanif Muktadi — performance indicators and evidence

Every performance indicator (PI) in my three objectives (README §9), what was done, and
where the evidence is. Paths are relative to the repository root with PR #15 merged. Status as of
13 December 2026.

**Summary:** 15 PIs, all met. My work is on branch `hanif/integration-som-final`, which
replaces PR #15 (the restored PR #14). It is `codex/reopen-pr14` merged with `main` @
`4214e6e`, plus the two changes asked for in the review of #15: the SOM browser and
bundle-builder changes are now in the source (no patch file), and R5 can no longer pass on
incomplete or unverified neighbour lists. With the CI dependencies (`.[analysis,dev,mir]`)
the full suite gives **172 passed**. See `docs/integration/validation-report.md` §8.

**Track counts.** Nick's export has 7,994 of the 8,000 FMA Small tracks. The 6 missing IDs
are the dataset's own near-empty files (0–1.6 s of audio, on the FMA known-issues list; I-05). My integration and SOM results use all 7,994. Meet's paired
Conventional/OpenL3 evaluation uses 7,993, because track `107535` is silent after mono
conversion and was excluded from both representations. Both counts are correct for their
own analyses.

## Objective 1 — Integrate the project components

| PI | Level | What was done | Evidence | Status |
|---|---|---|---|---|
| PI1 | Basic | Inputs and outputs written down for all seven components: dataset pipeline, adapter, OpenL3, projection/clustering/retrieval, hand-off, validation, browser | `docs/integration/component-interfaces.md` | Met |
| PI2 | Basic | One data contract for every hand-off: IDs kept as six-digit text, relative audio paths, required columns, one validator per artifact | `src/timbrelio/integration/contract.py`, `docs/integration/data-contract.md` | Met |
| PI3 | Expected | Nick's export converted into one browser bundle (`coordinates.csv`, `neighbours.csv`, `run.json`). The browser's own loaders read it on all 7,994 real tracks | `src/timbrelio/integration/smoke.py`, `nick_adapter.py`; `docs/integration/validation-report.md` §2 | Met |
| PI4 | Expected | 12 integration issues found and logged. All 12 fixed or resolved, none open: padded IDs (I-01), dropped features (I-02), Windows audio paths (I-03), official genres (I-04), the 6 excluded tracks explained (I-05), merge order (I-06), HDBSCAN settings (I-08), shared OpenL3 inputs (I-09), genre labels (I-11), SOM display (I-10, I-12) | `docs/integration/integration-issues.md` (11 Dec update) | Met |
| PI5 | Advanced | One command runs the whole workflow, from `tracks.json` to a validated browser bundle. Every run records seed, settings, package versions and input SHA-256, and two runs give identical output | `src/timbrelio/integration/end_to_end.py`; `docs/integration/validation-report.md` (Reproducibility) | Met; merged tree tested from a fresh copy, 13 Dec |

## Objective 2 — Validate the integrated system

| PI | Level | What was done | Evidence | Status |
|---|---|---|---|---|
| PI1 | Basic | Checklist covering all seven functional requirements (R1–R7), with automatic and manual items. The validator also writes it automatically for each run | `docs/integration/requirements-checklist.md`; `src/timbrelio/integration/validate.py` | Met |
| PI2 | Basic | Track IDs and titles checked at every stage: all 7,994 IDs are kept from export to features, manifest, PCA map, SOM map and neighbours, and titles match for every track | `docs/integration/evidence/validation-2026-12-08.md` | Met |
| PI3 | Expected | Browser loaders accept the saved maps, cluster labels and neighbours. 50/50 sampled seeds return five on-map neighbours (slowest 4 ms), and saved neighbours match the recomputed ones for 100% of 200 seeds. Meet's real PCA + UMAP bundle (7,994 tracks) starts in his combined browser in 0.99 s | `docs/integration/validation-report.md` §2, §6, §7 | Met |
| PI4 | Expected | Full workflow run on the real data (6, 8 and 11 Dec), 0 errors each time. Failures, missing outputs and unexpected behaviour documented | `docs/integration/validation-report.md` §2, §4, §6, §7; `docs/integration/evidence/` | Met |
| PI5 | Advanced | Validation report covering requirement status, successful workflows, open defects, reproducibility and test results | `docs/integration/validation-report.md` | Met |

## Objective 3 — Self-organizing maps and MIR evaluation

| PI | Level | What was done | Evidence | Status |
|---|---|---|---|---|
| PI1 | Basic | Batch SOM with PCA initialisation, quantization error, topographic error, U-matrix, and the Islands of Music view (Smoothed Data Histograms, Pampalk et al. 2002). Tested on synthetic clusters | `src/timbrelio/mir/som.py`, `islands.py`; `tests/integration_checks/test_mir.py`; `docs/mir/figures/fig_som_u_matrix.png`, `fig_fma_islands.png` | Met |
| PI2 | Basic | SOM on 7,922 FMA Small tracks. Genre purity is 47.5% against 24.8% with shuffled labels, and trustworthiness is 0.913 (PCA: 0.820). With the project's settings (k=5, cosine, 7,994 tracks): SOM 0.940, UMAP 0.895, PCA 0.833. Five random initialisations give the same quality (purity 47.5–48.8%), though the exact layout differs | `docs/mir/results/results_fma.json`, `layout_metrics_k5_cosine.json`, `som_sensitivity.json`; report Table 1 | Met |
| PI3 | Expected | Four classifiers with artist-grouped cross-validation; the best (SVM) gets 49.7% ± 1.4 against 12.5% chance. Feature-group comparison, and precision@5 of 44.8% (37.4% excluding the same artist) | `src/timbrelio/mir/fma_experiments.py`; `docs/mir/figures/fig_confusion_svm.png`, `fig_feature_ablation.png`; report Table 2 | Met |
| PI4 | Expected | SOM saved as a third map in every pipeline run. The browser (`ui/projection.py`, `ui/data.py`, `app.py`) and Meet's real-bundle builder (`scripts/build_real_browser.py`) list SOM next to PCA and UMAP. `tests/integration_checks/test_som_browser.py` checks that a smoke-pipeline SOM map is listed by the loaders and selectable in the Streamlit app; on the 7,994-track bundle the loaders list PCA, UMAP and SOM (`evidence/validation-2026-12-13.md`) | `src/timbrelio/integration/smoke.py`; `docs/integration/combined-build-som.patch`; I-10, I-12 | Met |
| PI5 | Advanced | Same features, SOM, classification and retrieval on 2,000 Freesound clips (ESC-50, official folds). SVM gets 62.6% on 50 classes (2% chance) and 72.0% on 5 categories. The report compares music with sound effects | `src/timbrelio/mir/audio_features.py`, `freesound_experiments.py`; `docs/mir/figures/fig_freesound_som.png`; report Table 3 | Met |

## How to check

```bash
pip install -e ".[dev,mir]"
python -m pytest                                               # 172 passed
python -m timbrelio.integration.end_to_end tracks.json out --derive-genres
python -m timbrelio.mir.fma_experiments tracks.json out/fma
python -m timbrelio.mir.freesound_experiments ESC-50 out/freesound
python -m timbrelio.mir.som_sensitivity tracks.json out/som_sensitivity
```
