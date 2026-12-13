# Meet’s evaluation workflow

See the [full paired FMA results](../evidence/paired-full/README.md) for the measured comparison, settings and server timings. We omitted listening and classmate sessions. The observation protocol and related paper instructions below describe future work.

Timbrelio compares how two audio feature representations retrieve similar tracks, preserve neighbours on a map, and support browsing. Run each representation on the same tracks with verified top-level genres. Archive the feature inputs and record the app commit, audio manifest, machine and dependency versions alongside the results.

OpenL3 extraction is implemented and owned by Meet. To start with audio instead
of an existing OpenL3 CSV, use the [audio-to-evaluation workflow](openl3.md).

## Run the experiments

### Paired evaluation command

After preparing the real conventional/OpenL3 inputs and manifest below, run:

```sh
python -m timbrelio.project prepared/conventional.csv prepared/openl3.csv prepared/manifest.csv results/project --seeds 42 43
```

This validates paired IDs, labels, finite features and relative audio paths before
starting. It runs both representations with each seed, publishes the complete
result atomically, and refuses to overwrite an existing destination. Outputs:

- `seed-42/` and `seed-43/`: complete studies and paired LaTeX metric tables.
- `sensitivity.csv`: projection and clustering measurements across seeds.
- `suggested-choices.csv`: measured recommendations to review against ARI,
  coverage and the other seed. They are not final configuration decisions.
- `browser-baseline/`: both representations and both projections with baseline
  k-means labels, original-space neighbours, and audio metadata.
- `evidence/`: header-only observation forms and instructions.
- `project.json`: input fingerprints and explicit remaining evaluation work.

All-noise HDBSCAN outcomes remain recorded. If no density configuration has a
defined silhouette, `project.json` explains why no recommendation was made;
the baseline browser export remains available. Investigate the data and density
parameters before choosing HDBSCAN. Generated forms contain no participant or
listening observations. Keep generated results, audio and identifiable notes
outside Git; `results/` and `evidence/` are ignored.

Review the cross-seed results and fill `evidence/choices.csv`. Export the final
browser bundle from the chosen seed with `timbrelio.handoff --choices` before
running the participant tasks. Use `timbrelio.paper` after collecting listening,
session and timing observations. It rejects incomplete metrics, invalid ranks,
missing assistance records and mismatched studies. Compile and review the paper
in the official template before submission. Code validation with synthetic data
does not establish FMA performance or participant results.

### Individual commands

Install with `python -m pip install -e ".[analysis,dev]"`. Nick’s branch `Nicks_work` supplies eight groups of mean/std arrays plus tempo and onset statistics in `tracks.json`. The export size can change; validate its contents and coverage before evaluation. Convert the export with:

```sh
python -m timbrelio.nick_features tracks.json conventional.csv
python -m timbrelio.study conventional.csv results/conventional-s42 --representation Conventional
python -m timbrelio.study openl3.csv results/openl3-s42 --representation OpenL3
```

The adapter preserves string IDs and exports all 91 conventional features: MFCC (40), centroid (2), ZCR (2), RMS (2), chroma (24), contrast (14), roll-off (2), bandwidth (2), tempo (1), and onset mean/std (2). All values must be finite and have the expected dimensions; incomplete exports are rejected. Join a verified FMA top-level `genre` column by ID before evaluation. Nick’s genre lists can contain multiple tags. OpenL3 needs a separate CSV with the same IDs and numeric embedding columns. Compare the ID sets and genre labels before comparing representation scores. Use separate output directories for each dataset, representation and seed. At least 31 tracks are required for the fixed grid.

Each run records baseline PCA, UMAP, k-means and HDBSCAN measurements. Four one-factor changes test UMAP neighbours (15 to 30), minimum distance (0.1 to 0.5), HDBSCAN minimum cluster size (15 to 30), and minimum samples (5 to 10). Other settings stay fixed. Use the projection and cluster metric CSVs to compare each variant with baseline. Prefer greater neighbour overlap and trustworthiness for maps. For clustering, evaluate silhouette alongside noise coverage and ARI. Record the observed trade-off, chosen settings and reason in the paper. Repeat with `--seed 43` to check whether the conclusion holds. First-run UMAP compilation can inflate runtime.

The five neighbours come from cosine distance on standardized original features. Precision@5 is the fraction with the seed’s top-level genre. Report the mean and eligible seed count in `study.json`. Seeds with missing labels anywhere in their top five are excluded. The listening CSV selects the lowest and highest eligible genre-agreement examples, breaking ties by track ID. Audition the seed and all five ranked clips, record timbre, rhythm or instrumentation, and identify useful and misleading matches from what is audible. Genre agreement alone cannot establish listening quality.

## Project usability study

Recruit 4–6 classmates and obtain voluntary participation. Use anonymous codes. Use the same integrated browser build, artifacts and playable seed for all participants. Check the controls before starting. Reset the app before each task and time from the end of the instruction to completion or abandonment. Record assistance and observations separately. Aaron’s three session records are labelled practice examples, not observed participant evidence. Use them only to rehearse the protocol; exclude their illustrative counts and timings from the measured study. Any future observed pilot must identify its exact build and inputs and be reported separately.

| Task | Instruction | Observable completion |
| --- | --- | --- |
| filter | Show only Rock, colour by genre, read a visible track ID, then restore all tracks. | Correct filter and colour settings, matching ID, full map restored. |
| listen | Play the seed and the first two playable neighbours starting at rank 1. Locate the second and report the selected ID. | Playback in rank order, neighbour highlighted, original seed still selected. |
| projection | Select a track on PCA, switch to UMAP, describe one visible difference, then return to PCA. | ID checked across projections or missing-track notice recognized, difference described, PCA restored. |

Use CSV columns `participant,task,completed,seconds,assistance,comment`. Task keys are in the table. Record yes/no and elapsed seconds, including abandoned attempts. Run `python -m timbrelio.usability sessions.csv usability-summary.csv`. Report completion over all attempts and median time among completions. Group recurring comments by task, count distinct participants reporting each issue, and include exceptions. Keep identifiable notes out of Git.

## Paper and outstanding evidence

Use the [official ISMIR LaTeX template](https://github.com/ismir/paper_templates_archive/tree/6895566a4fe81248e60896badf673af54ee9c698/2026/latex) and insert `report-sections.tex` after its abstract. The source covers methods, results to collect, and limitations. The final paper needs full conventional and OpenL3 runs, listened examples, extraction and browser timings from the respective components, and the observed classmate sessions. For browser timings, report app startup and repeated filter/selection latency separately, with machine, track count and warm/cold state.

Generate the paper’s numeric tables with `python -m timbrelio.report results/conventional-s42 results/openl3-s42 evaluation-tables.tex`. The command checks matching track IDs, genre labels and configurations, then compares Precision@5 on the intersection of eligible seeds. Place the generated file beside the paper’s main TeX file and include it with `\input{evaluation-tables}` in the results section.

## Browser handoff

Run both studies on the same labelled IDs and seed. Prepare a CSV manifest with
`track_id,audio_path` and optional `audio_status,artist,title`. Use the original
zero-padded IDs and paths relative to the browser's audio root. Include every
study track, leaving audio_path empty when unavailable. An example command is

    python -m timbrelio.handoff results/conventional-s42 results/openl3-s42 manifest.csv bundle --clustering hdbscan --choices evidence/choices.csv

Omit --choices for the baseline. Each map uses the selected UMAP coordinates
and clustering labels joined by track ID. The bundle records both settings.
Use the multi-projection browser with string-ID loading. Set
TIMBRELIO_COORDINATES_PATH to bundle/coordinates.csv, TIMBRELIO_NEIGHBOURS_PATH
to bundle/neighbours.csv and TIMBRELIO_AUDIO_ROOT to your audio root.
Leave TIMBRELIO_OPENL3_NEIGHBOURS_PATH unset for the combined neighbour file.
The starter on main accepts a single map; use a single baseline coordinate CSV there.

## Build the observed evaluation paper

Place the following UTF-8 CSVs in evidence/. Use anonymous participant codes.
Keep raw observations and media outside the public repository.

| File | Header and meaning |
|---|---|
| choices.csv | representation,umap_run,umap_reason,hdbscan_run,hdbscan_reason. One decision for each representation. Compare scores for baseline and its one-factor variants, then record the trade-off that justifies each selection. |
| listening.csv | representation,seed_track_id,neighbour_track_id,assessment,observation. Audition the saved pair and describe the audible evidence. Include both useful and misleading assessments. |
| sessions.csv | participant,task,completed,seconds,assistance,comment. Use the three task keys above and record one row per attempt. Remove identifying details from comments before generating a paper. |
| timings.csv | operation,seconds,build,machine,track_count,state. Use extraction, startup, filter and selection. Record one measurement per row and identify the cache state. |

    python -m timbrelio.paper results/conventional-s42 results/openl3-s42 evidence evaluation.tex

Place evaluation.tex inside the full course-approved template directory (including its figures) and compile with
pdflatex. The paper includes paired retrieval and baseline tables, measured
sensitivity variants, justified choices, rank-checked listening examples,
participant completion and comments, timing medians and limitations.
Review quotations, author credits and interpretation before submission.

For the standard FMA archive layout, prepare the aligned feature inputs and
manifest together, using the official two-header-row fma_metadata/tracks.csv:

    python -m timbrelio.nick_features tracks.json raw-conventional.csv
    python -m timbrelio.fma_inputs raw-conventional.csv raw-openl3.csv fma_metadata/tracks.csv prepared

Use prepared/conventional.csv and prepared/openl3.csv as the study inputs,
prepared/manifest.csv for the handoff, and the extracted fma_small directory
as the audio root. The preparation step checks identical six-digit ID sets,
restricts them to the Small subset, joins official genre_top, title and artist,
and sorts both representations consistently. Missing top-level labels remain
missing. It derives expected audio paths; the browser checks clip availability.

To derive a reproducible starting decision from the observed grid:

    python -m timbrelio.choices results/conventional-s42 results/openl3-s42 evidence/choices.csv

The default map rule prioritizes five-neighbour overlap, then trustworthiness.
The HDBSCAN rule requires a defined silhouette, maximizes it, then minimizes
noise at equal silhouette. Exact ties prefer baseline. This is a stated project
decision rule. Inspect ARI, coverage and the second seed before accepting it:
a small silhouette improvement can coexist with substantially lower coverage.
Edit the chosen run and reason together when those trade-offs warrant it.
If all density configurations are ineligible the command stops; review the
density grid before using HDBSCAN results in the final handoff.
