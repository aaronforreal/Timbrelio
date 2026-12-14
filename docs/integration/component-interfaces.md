# Component interfaces

*Hanif — Objective 1, PI1.* Inputs and outputs of every Timbrelio component, taken from
the code on each branch as of 6 December 2026. The file formats themselves are defined in
[`data-contract.md`](data-contract.md).

```text
FMA Small audio + fma_metadata/tracks.csv
        |
        v
[1] Dataset pipeline + conventional features (Nick)        -> tracks.json
        |
        v
[2] Integration adapter (Hanif)                             -> conventional.csv, manifest.csv
        |                          \
        v                           v
[3] OpenL3 extraction (Meet)    [4] Projection / clustering / retrieval (Meet)
    -> openl3.csv                   -> per-run maps, labels, neighbours, metrics
        \___________________________/
                    |
                    v
[5] Browser hand-off (Meet, handoff.py)  or  integration smoke run (Hanif)
        -> coordinates.csv, neighbours.csv, configuration/run JSON
                    |
                    v
[6] Validation (Hanif)  -> validation.json, validation.md
                    |
                    v
[7] Interactive browser (Aaron)  reads coordinates.csv, neighbours.csv, audio root
```

## 1. Dataset pipeline and conventional features — Nick (`Nicks_work`)

| | |
|---|---|
| Code | `track.py`, `track_loader.py` |
| Input | `fma_small/<000-155>/<id>.mp3`, `fma_metadata/tracks.csv`, `fma_metadata/genres.csv` |
| Processing | librosa load at 22,050 Hz mono; per-track mean and std of each frame feature |
| Output | `tracks.json`: list of records, one per valid track |
| Record fields | `track id` (6-digit string), `filepath` (Windows path incl. `fma_small\`), `sample rate`, `title`, `artist`, `album`, `genres` (list of FMA genre tag names), and 91 feature values: `mfcc_mean/std` (20 each), `chroma_mean/std` (12 each), `contrast_mean/std` (7 each), one value each for `centroid`, `zcr`, `rms`, `rolloff`, `bandwidth` mean/std, plus scalars `tempo`, `onset_mean`, `onset_std` |
| Resumable | yes — reloads `tracks.json` and skips processed IDs |
| Invalid files | collected in `invalid_files` in memory; not written to disk |

## 2. Integration adapter — Hanif (`src/timbrelio/integration/nick_adapter.py`)

| | |
|---|---|
| Input | `tracks.json`; optionally official `tracks.csv` for top-level genres |
| Output | `conventional.csv` (`track_id` + 91 numeric columns), `manifest.csv` (`track_id, title, artist, album, genre, genre_tags, audio_path, audio_status`), `rejected.json` |
| Guarantees | IDs stay six-digit text; audio paths become `000/000002.mp3`; bad records are logged, not fatal; never overwrites |

## 3. OpenL3 extraction — Meet (`meet/project-evaluation`, PR #11)

| | |
|---|---|
| Code | `embeddings.py`, `audio_project.py`, runtime in `requirements-openl3.txt` (Python 3.11 + TensorFlow) |
| Input | FMA audio, conventional feature export, official FMA metadata |
| Settings | pretrained music/mel128, 512-dim, 48 kHz mono, 1 s windows, 0.5 s hop, mean pooled |
| Output | OpenL3 feature CSV aligned to the same valid IDs as the conventional features; per-track cache; excluded-clip log |

## 4. Projection, clustering and retrieval — Meet (`evaluate.py`, `project.py`)

| | |
|---|---|
| Input | feature CSV: `track_id`, optional `title`/`genre`, numeric feature columns |
| Processing | StandardScaler -> PCA and UMAP (seeded, cosine) -> k-means (k=8) and HDBSCAN (15/5) -> cosine 5-NN in standardized original space |
| Output | per run folder: `pca_<method>.csv`, `umap_<method>.csv` (`track_id, x, y, genre, cluster`), `neighbours.csv`, `summary.json` with metrics, configuration, seeds and package versions |
| Requires | `scikit-learn`, `umap-learn`, `hdbscan` (`pip install -e ".[analysis]"`) |

## 5. Browser hand-off — Meet (`handoff.py`) / Hanif (`integration/smoke.py`)

| | |
|---|---|
| Input | Meet: Conventional and OpenL3 run folders + manifest. Smoke run: one or more feature CSVs + manifest |
| Output | `coordinates.csv` (one row per track per representation per projection), `neighbours.csv` (five ranked rows per seed per representation, `distance`), and `configuration.json` / `run.json` |
| Difference | `handoff.py` produces the evaluation-of-record bundle and needs both representations. The smoke run builds the same schema from whatever is available, so integration can be tested now. |

## 6. Validation — Hanif (`integration/validate.py`)

| | |
|---|---|
| Input | bundle folder, manifest, feature CSVs, optional `tracks.json`, browser `src/` folder, audio root |
| Output | `validation.json`, `validation.md`; exit code 1 on any error |

## 7. Interactive browser — Aaron (A3–A9, final state on `meet/browser-evaluation-track-ids`)

| | |
|---|---|
| Entry point | `streamlit run app.py` |
| Configuration | `TIMBRELIO_COORDINATES_PATH`, `TIMBRELIO_NEIGHBOURS_PATH`, optional `TIMBRELIO_OPENL3_NEIGHBOURS_PATH`, `TIMBRELIO_AUDIO_ROOT` |
| Reads | `coordinates.csv` (required `track_id, x, y`; uses `representation, projection, title, artist, genre, cluster, audio_path, audio_status`), `neighbours.csv` (A6 schema), audio files beneath the audio root |
| Writes | nothing; no projection or retrieval is computed at runtime |
