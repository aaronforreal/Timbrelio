# End-to-end requirements checklist

*Hanif — Objective 2, PI1.* One check list for the seven functional requirements in the
README. **Auto** items are checked by `python -m timbrelio.integration.validate`. **Manual**
items are ticked by a person on the final integrated build, recording the build SHA.

Build: `main` @ `4214e6e` merged with PR #15 and `combined-build-som.patch`  Date: 13 December 2026  Checked by: Hanif Muktadi

Evidence keys: **[V]** = validator run on the merged build, 13 Dec (`validation-report.md` §8); **[M]** = Meet's paired run (`docs/evidence/paired-full/`); **[T]** = test suite on the merged build (161 passed, 5 skipped).

## R1 — Load and preprocess FMA Small

- [x] **Auto** Every feature/manifest `track_id` is a unique six-digit text ID. — [V]
- [x] **Auto** Track count reported, and dropped IDs listed stage by stage (expected 8,000; current export 7,994). — [V]; the 6 dropped IDs are explained in I-05
- [x] **Auto** No missing or non-finite feature values. — [V]
- [x] **Auto** Manifest has a top-level `genre` for every track (official `tracks.csv` joined). — [M] official `genre_top` joined for all 7,993 paired tracks
- [x] **Manual** The excluded tracks are listed in the report with a reason (invalid, corrupt, silent). — 6 near-empty files (I-05) + 1 silent track `107535` [M]
- [x] **Manual** Audio is mono, resampled to a fixed rate (Nick: 22,050 Hz; OpenL3: 48 kHz). — [M] `extraction.json`

## R2 — Extract features

- [x] **Auto** Conventional table has 91 feature columns. — [V]
- [x] **Auto** OpenL3 table has 512 feature columns. — [M]
- [x] **Auto** Both tables contain the same track IDs after alignment. — [M] 7,993 matched IDs

## R3 — Create maps

- [x] **Auto** `coordinates.csv` has PCA and UMAP for both Conventional and OpenL3. — [M] 31,972 map rows
- [x] **Auto** Every map covers the same track IDs, with finite x/y. — [V] [M]
- [x] **Auto** The seed is recorded in run metadata, and a rerun with the same seed reproduces the output. — [V] [T]
- [x] **Auto** `coordinates.csv` also has a `SOM` map for every representation (Objective 3, PI4). — [V] (Conventional; the SOM uses the conventional features)
- [x] **Manual** With `browser-som-projection.patch` applied, the map can be switched to SOM. — app offers PCA and SOM in Projection [V]; `test_som_browser.py` [T]

## R4 — Cluster tracks

- [x] **Auto** Cluster labels are whole numbers ≥ −1 for every mapped track. — [V]
- [x] **Manual** k-means and HDBSCAN metrics (silhouette, ARI, noise rate) are recorded in Meet's run `summary.json` and the report tables. — [M] `sensitivity.csv`

## R5 — Retrieve similar tracks

- [x] **Auto** Every mapped track has exactly five ranked neighbours per representation. — [V] [M] 79,930 neighbours
- [x] **Auto** No seed is its own neighbour, and every neighbour is on the map. — [V]
- [x] **Auto** A sample of saved neighbours matches neighbours recomputed in standardized original space (cosine), not 2-D map distance. — [V] 100% of 200 seeds

## R6 — Browse interactively

- [x] **Auto** The browser's own loaders accept the bundle and switch between PCA and UMAP. — [V] [M]
- [x] **Auto** Sampled seeds return five on-map neighbours with padded IDs. — [V] 50/50 seeds
- [x] **Auto** Audio paths resolve beneath `TIMBRELIO_AUDIO_ROOT` (run with `--audio-root`). — [M] six audio controls per map checked
- [x] **Manual** Zoom, pan and reset work on the map. — app run on the real 7,994-track bundle, 13 Dec: the map opens in pan mode with scroll-zoom on and Plotly’s reset (home) control; no errors
- [x] **Manual** Genre and cluster filters work together, and Reset filters recovers from zero results. — same run: all 7,994 tracks → Rock 999 → Rock + cluster 0: 33 → Reset filters: 7,994; zero-result message and recovery covered by `test_app_handles_zero_filter_results` [T]
- [x] **Manual** Selecting a track shows its details and plays its audio. — [M] audio controls checked; [T] UI tests
- [x] **Manual** The seed and its five neighbours play from one view, and "Locate on map" keeps the seed. — [M] five ranks and six audio controls; [T]
- [x] **Manual** The Conventional / OpenL3 comparison view shows both lists for the same seed. — [M] eleven audio controls in comparison mode
- [x] **Manual** Filtering and selection respond within 2 s with all ~8,000 tracks. — [M] Rock filter 59 ms, selection 117 ms (median)

## R7 — Reproduce results

- [x] **Auto** Run metadata records seed, configuration, package versions and input SHA-256. — [V] `run.json`
- [x] **Manual** README commands run from a clean clone: install → features → evaluation → bundle → validate → `streamlit run app.py`. — [V] fresh copy, new Python 3.12 environment
- [x] **Manual** No audio, absolute machine paths or participant records are committed. — checked 13 Dec: no audio files or user paths in `main`

## Commands

```powershell
python -m pip install -e ".[dev,analysis]"
python -m timbrelio.integration.end_to_end tracks.json artifacts\integration `
    --fma-tracks fma_metadata\tracks.csv --browser-src src --audio-root C:\path\to\fma_small
```
