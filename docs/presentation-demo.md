# Presentation demo — Hanif's work (runs on the `Hanif-Muktadi` branch alone)

Nothing here needs the team merge. Setup: `pip install -e ".[dev,mir]"`, and Nick's
`tracks.json` (from the `Nicks_work` branch) in the repo folder.

## 1. One command: Nick's export → validated browser bundle (Objectives 1 and 2)

```bash
python -m timbrelio.integration.end_to_end tracks.json demo-run --derive-genres
```

Leave out `--browser-src` on this branch: the browser probe needs the neighbour module
from the combined browser, which this branch does not have. (With the combined browser,
add `--browser-src <combined>/src` to also check that it loads the bundle.)

About 20 seconds. Show the printed R1–R7 checklist and **0 errors**, then open
`demo-run/bundle/validation.md` (all 7,994 IDs preserved through every stage) and
`demo-run/bundle/run.json` (seed, versions and input SHA-256 for reproducibility).

## 2. The SOM map live in the browser (Objective 3, PI4)

This branch's browser shows one map per file, so split the bundle:

```bash
python scripts/split_maps.py demo-run/bundle/coordinates.csv demo-maps
```

Then, in two terminals (macOS/Linux shown; on Windows PowerShell use
`$env:TIMBRELIO_COORDINATES_PATH="demo-maps\coordinates_SOM.csv"` first):

```bash
TIMBRELIO_COORDINATES_PATH=demo-maps/coordinates_SOM.csv streamlit run app.py --server.port 8501
TIMBRELIO_COORDINATES_PATH=demo-maps/coordinates_PCA.csv streamlit run app.py --server.port 8502
```

Colour by genre and filter one genre in each. Talking point: the SOM spreads tracks over
the grid and keeps local similarity (trustworthiness 0.940 vs 0.833 for PCA at k = 5).
Note: this older browser shows track IDs without leading zeros (I-01); the combined build
fixes that.

## 3. Results to show on slides (Objective 3)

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
python -m pytest tests/integration_checks     # 20 passed
```

## If the team merges before the presentation

Merge this branch into `meet/advanced-completion` (keep both groups in `pyproject.toml`),
then `git apply docs/integration/combined-build-som.patch`. The combined browser then has a
PCA / UMAP / SOM switch on one page.
