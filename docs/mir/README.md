# MIR analysis — SOM, classification and retrieval (Hanif, Objective 3)

This responds to the design-specification feedback (*"explore Self-organizing Maps and
… a dataset of sound effects from the freesound website"*) and the progress-report
feedback (*"add some basic MIR functionality"*).

| | FMA Small (music) | ESC-50 (Freesound sound effects) |
|---|---|---|
| Items | 7,922 tracks, 8 genres, 2,254 artists | 2,000 clips, 50 classes / 5 categories, 1,524 source files |
| Features | Nick's 91 librosa descriptors | Same descriptors (90, no tempo), extracted by `timbrelio.mir.audio_features` |
| Evaluation split | 5-fold CV grouped by artist | ESC-50's 5 official folds (grouped by Freesound source file) |
| SOM | 20×20: QE 6.47, TE 0.086, genre purity 47.5% (shuffled 24.8%) | 15×15: QE 6.02, TE 0.064, class purity 45.9% (shuffled 17.1%) |
| Trustworthiness (k=10) | SOM 0.913 · PCA 0.820 | SOM 0.909 · PCA 0.784 |
| Best classifier (SVM) | 49.7% ± 1.4 (chance 12.5%) | 62.6% ± 3.7 on 50 classes (chance 2%); 72.0% on 5 categories |
| SOM unit-vote classifier | 38.7% ± 2.3 | 28.4% ± 2.0 (50 classes); 52.4% (5 categories) |
| Retrieval precision@5 | 44.8% (37.4% excluding same artist) | 47.5% (40.9% excluding same source file) |

SOMs follow the course notebook `kadenze_mir_c2_s6_6_som.ipynb` and Islands of Music (Pampalk, Rauber & Merkl 2002), both listed in the DP3 project description.

The report section is [`report_section.tex`](report_section.tex), with its bibliography in
[`references.bib`](references.bib). Figures are in `figures/` and the raw numbers in `results/`.

## Reproduce

```bash
pip install -e ".[dev,mir]"
# FMA Small: tracks.json from the Nicks_work branch
python -m timbrelio.mir.fma_experiments tracks.json out/fma
# Freesound: clone the ESC-50 dataset (audio is CC BY-NC, so it is not committed here)
git clone --depth 1 https://github.com/karolpiczak/ESC-50
python -m timbrelio.mir.freesound_experiments ESC-50 out/freesound
python -m timbrelio.mir.islands fma tracks.json out/islands
python -m timbrelio.mir.islands freesound out/freesound/esc50_features.csv out/islands
python -m pytest tests/integration_checks
```

Each command runs on a laptop CPU in about 2–3 minutes. All splits and SOM fits are
deterministic, and a rerun reproduces `results/*.json` exactly, apart from timings.

## Code (`src/timbrelio/mir/`)

| Module | Purpose |
|---|---|
| `som.py` | Batch SOM (PCA initialisation, shrinking Gaussian neighbourhood), quantization and topographic error, U-matrix, Smoothed Data Histogram, browser coordinates |
| `islands.py` | Islands of Music view: SDH density (s = 3, as in Pampalk et al. 2002), contours, peaks labelled by majority label |
| `genres.py` | Maps FMA sub-genre tags to the 8 top-level genres (no conflicting roots; 931–1,000 tracks per genre) |
| `audio_features.py` | NumPy/SciPy MFCC, chroma, spectral contrast, centroid, roll-off, bandwidth, ZCR, RMS and onset strength |
| `fma_experiments.py` | SOM size sweep, trustworthiness, 4 classifiers, feature-group ablation, retrieval |
| `freesound_experiments.py` | The same analysis on ESC-50, with the official folds |

## Integration

- The smoke run now saves a third map, `SOM`, for every representation
  (`--som-size`, default 20). See I-10 in
  [`../integration/integration-issues.md`](../integration/integration-issues.md) and the
  3-line browser patch [`../integration/browser-som-projection.patch`](../integration/browser-som-projection.patch).
- `--derive-genres` fills the browser's genre filter from the tag hierarchy until the official
  `tracks.csv` is shared (I-11).
- `results/fma_som20_assignments.csv` gives each track's SOM unit.
- `results/esc50_features.csv` holds the extracted ESC-50 features with the ESC-50 metadata.

## Limitations

- **Genre labels:** FMA genres are derived from tags, not from the official `genre_top`.
- **Feature extraction:** the ESC-50 features come from our own implementation of
  librosa's definitions, so the values are close to librosa's but not identical.
- **Not yet done:** OpenL3 comparison (it needs Meet's embeddings) and SOM sensitivity to
  initialisation.
