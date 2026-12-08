# End-to-end requirements checklist

*Hanif — Objective 2, PI1.* One check list for the seven functional requirements in the
README. **Auto** items are checked by `python -m timbrelio.integration.validate`. **Manual**
items are ticked by a person on the final integrated build, recording the build SHA.

Build SHA: `________`  Date: `________`  Checked by: `________`

## R1 — Load and preprocess FMA Small

- [ ] **Auto** Every feature/manifest `track_id` is a unique six-digit text ID.
- [ ] **Auto** Track count reported, and dropped IDs listed stage by stage (expected 8,000; current export 7,994).
- [ ] **Auto** No missing or non-finite feature values.
- [ ] **Auto** Manifest has a top-level `genre` for every track (official `tracks.csv` joined).
- [ ] **Manual** The excluded tracks are listed in the report with a reason (invalid, corrupt, silent).
- [ ] **Manual** Audio is mono, resampled to a fixed rate (Nick: 22,050 Hz; OpenL3: 48 kHz).

## R2 — Extract features

- [ ] **Auto** Conventional table has 91 feature columns.
- [ ] **Auto** OpenL3 table has 512 feature columns.
- [ ] **Auto** Both tables contain the same track IDs after alignment.

## R3 — Create maps

- [ ] **Auto** `coordinates.csv` has PCA and UMAP for both Conventional and OpenL3.
- [ ] **Auto** Every map covers the same track IDs, with finite x/y.
- [ ] **Auto** The seed is recorded in run metadata, and a rerun with the same seed reproduces the output.
- [ ] **Auto** `coordinates.csv` also has a `SOM` map for every representation (Objective 3, PI4).
- [ ] **Manual** With `browser-som-projection.patch` applied, the map can be switched to SOM.

## R4 — Cluster tracks

- [ ] **Auto** Cluster labels are whole numbers ≥ −1 for every mapped track.
- [ ] **Manual** k-means and HDBSCAN metrics (silhouette, ARI, noise rate) are recorded in Meet's run `summary.json` and the report tables.

## R5 — Retrieve similar tracks

- [ ] **Auto** Every mapped track has exactly five ranked neighbours per representation.
- [ ] **Auto** No seed is its own neighbour, and every neighbour is on the map.
- [ ] **Auto** A sample of saved neighbours matches neighbours recomputed in standardized original space (cosine), not 2-D map distance.

## R6 — Browse interactively

- [ ] **Auto** The browser's own loaders accept the bundle and switch between PCA and UMAP.
- [ ] **Auto** Sampled seeds return five on-map neighbours with padded IDs.
- [ ] **Auto** Audio paths resolve beneath `TIMBRELIO_AUDIO_ROOT` (run with `--audio-root`).
- [ ] **Manual** Zoom, pan and reset work on the map.
- [ ] **Manual** Genre and cluster filters work together, and Reset filters recovers from zero results.
- [ ] **Manual** Selecting a track shows its details and plays its audio.
- [ ] **Manual** The seed and its five neighbours play from one view, and "Locate on map" keeps the seed.
- [ ] **Manual** The Conventional / OpenL3 comparison view shows both lists for the same seed.
- [ ] **Manual** Filtering and selection respond within 2 s with all ~8,000 tracks.

## R7 — Reproduce results

- [ ] **Auto** Run metadata records seed, configuration, package versions and input SHA-256.
- [ ] **Manual** README commands run from a clean clone: install → features → evaluation → bundle → validate → `streamlit run app.py`.
- [ ] **Manual** No audio, absolute machine paths or participant records are committed.

## Commands

```powershell
python -m pip install -e ".[dev,analysis]"
python -m timbrelio.integration.end_to_end tracks.json artifacts\integration `
    --fma-tracks fma_metadata\tracks.csv --browser-src src --audio-root C:\path\to\fma_small
```
