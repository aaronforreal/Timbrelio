# OpenL3 extraction and Meet's dependent evaluation

Meet owns this additional dependency. It supplies the learned representation
for the projection/clustering comparisons, sensitivity analysis, retrieval and
listening candidates, and paired reporting in his original objectives.

## Environment

Use Python **3.11** in a separate environment. OpenL3 0.4.2's upstream build uses
`imp`, which Python 3.12 removed. The pinned TensorFlow/Keras 2 runtime lives in
`requirements-openl3.txt`; it is not a browser dependency. On Linux install
`libsndfile1` and FFmpeg. Installation downloads the upstream pretrained weights
and needs network access and disk space.

```sh
python3.11 -m venv .venv-openl3
# macOS/Linux
source .venv-openl3/bin/activate
# Windows: .venv-openl3\Scripts\Activate.ps1
python -m pip install -r requirements-openl3.txt
python -m pip install -e ".[analysis,dev]"
```

## Start from conventional features and FMA audio

Supply Nick's JSON export or a conventional feature CSV, official two-header-row
`fma_metadata/tracks.csv`, and the extracted `fma_small` folder. All conventional
IDs must be six-digit IDs in the FMA Small subset. The fixed sensitivity grid
requires at least 31 usable tracks after audio exclusions.

```sh
python -m timbrelio.audio_project tracks.json fma_metadata/tracks.csv fma_small results/audio-project artifacts/openl3-cache --seeds 42 43
```

The command:

1. Reads conventional features and joins official genres, titles and audio paths.
2. Extracts pretrained OpenL3 `music`/`mel128`, 512-dimensional window embeddings.
3. Uses the first 30 seconds, channel-mean mono, 48 kHz audio, `soxr_hq`
   resampling, centered one-second windows with a 0.5-second hop, and the mean
   of every window vector for one track vector. It does not train a model.
4. Logs missing, corrupt, silent or invalid clips and removes the same IDs from
   both representations. It never pads missing embeddings with zeros.
5. Runs PCA/UMAP, k-means/HDBSCAN, original-space Precision@5, neighbour overlap,
   trustworthiness, cluster metrics and sensitivity configurations for each seed.
6. Exports paired LaTeX tables, listening candidates, configuration suggestions,
   a browser preview and empty observation forms.

`workflow.json` records the requested, retained and excluded counts.
`embeddings/tracks.csv` records every track's status, audio hash, cache hit and
time. `embeddings/extraction.json` records parameters, package versions, model
weight SHA-256, aggregation, and total runtime. The learned representation's
provenance is included in each study and in the generated paper's methods.

`evaluation/` uses the same structure as `timbrelio.project`. Point the combined
browser at `evaluation/browser-baseline/{coordinates,neighbours}.csv` and set
`TIMBRELIO_AUDIO_ROOT` to `fma_small`. This preview uses baseline k-means; review
cross-seed sensitivity and export final choices with `timbrelio.handoff` before
the observed browsing study.

## Extract separately or resume

A CSV manifest needs `track_id,audio_path`, with paths relative to the audio
root. This lower-level command also supports a non-FMA collection for software
checks; conclusions must identify the collection actually used.

```sh
python -m timbrelio.embeddings manifest.csv fma_small results/openl3 artifacts/openl3-cache
```

Cache identity includes track ID, audio bytes, extraction settings, package
versions and model weights. Changed or corrupt entries are recomputed; completed
entries survive an interrupted run. Outputs are staged and existing destinations
are rejected. Restart into a new destination using the same cache. Keep cache
and audio outside Git. Model initialization/inference or cache write failures
abort the run instead of mislabelling every track as invalid audio.

When fewer than 31 usable clips remain, the combined workflow stops before
evaluation and retains cache entries. The standalone extraction command can
publish the per-track diagnostic log, including when no tracks are usable.

## Validation and remaining observations

Unit tests check pooling, exact IDs, exclusions, cache invalidation, corrupt
caches and failure boundaries. CI installs the actual pretrained runtime,
generates MP3 fixtures, checks stereo conversion/resampling, extracts genuine
OpenL3 vectors, resumes them, runs paired studies across two seeds and opens the
bundle in the combined browser with playback controls. Generated audio and
genre labels are software fixtures, not findings about FMA.

The implementation does not supply actual FMA audio or metadata. Measured FMA
results, reviewed settings, audible listening assessments, observed sessions
with 4–6 classmates and final interpretation still require the real inputs.
Use [the evaluation guide](README.md) for the evidence forms and paper command.

Primary references: [OpenL3 tutorial](https://openl3.readthedocs.io/en/latest/tutorial.html),
[API](https://openl3.readthedocs.io/en/latest/api.html),
[upstream v0.4.2](https://github.com/marl/openl3/tree/b0bf9b627ed943414324af2ba350917d764207c3).
