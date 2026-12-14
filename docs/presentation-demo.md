# Presentation demo — Hanif's work

Works on `main` once PR #15 is merged, or on a local copy of `codex/reopen-pr14` merged
with `main` and `combined-build-som.patch` applied. Needs Python 3.11 or 3.12.

Setup (once):

```bash
pip install -e ".[dev,mir]"
git show origin/Nicks_work:tracks.json > tracks.json
```

## 1. One command: Nick's export → validated browser bundle (Objectives 1 and 2)

```bash
python -m timbrelio.integration.end_to_end tracks.json demo-run --derive-genres --browser-src src
```

About 20 seconds. Show:

- the printed result: **0 errors**, 2 warnings (72 tracks have no derived top-level genre;
  audio paths are not checked without `--audio-root`);
- `demo-run/bundle/validation.md`: all 7,994 IDs preserved through every stage, saved
  neighbours match recomputed ones for 100% of 200 sampled seeds, the browser loaders list
  `PCA` and `SOM`, and 50/50 sampled seeds return five neighbours;
- `demo-run/bundle/run.json`: seed, settings, package versions and input SHA-256.

R1–R4 and R6 show as *partial* in this one run because it uses only the conventional
features. The full status, using Meet's OpenL3 and UMAP runs, is in
`docs/integration/validation-report.md` §3 and §8 (all seven pass).

## 2. The SOM map in the browser (Objective 3, PI4)

```bash
streamlit run app.py
```

Switch the map between PCA, UMAP and SOM, colour by genre, and select a track to show its
five neighbours. Talking point: the SOM spreads tracks over the grid and keeps local
similarity best (trustworthiness at k = 5, cosine: SOM 0.940, UMAP 0.895, PCA 0.833).

## 3. Figures for the slides (Objective 3)

| Slide | File |
|---|---|
| SOM coloured by genre | `docs/mir/figures/fig_som_genre_map.png` |
| U-matrix | `docs/mir/figures/fig_som_u_matrix.png` |
| Islands of Music: music vs sound effects | `docs/mir/figures/fig_fma_islands.png`, `fig_freesound_islands.png` |
| Classification | `docs/mir/figures/fig_confusion_svm.png`, `fig_feature_ablation.png` |
| Numbers | `docs/mir/README.md` (top table) |
| PI evidence | `docs/objectives-evidence.md` |

## 4. Tests

```bash
python -m pytest        # 161 passed, 5 skipped (UMAP/HDBSCAN extras)
```
