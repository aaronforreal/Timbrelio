# Integration validation report

*Hanif — Objective 2, PI4 and PI5.* Results of running the complete workflow on the real
conventional feature export, 6 December 2026.

## 1. What was run

| Item | Value |
|---|---|
| Source data | `tracks.json` from `Nicks_work` (Nick's conventional features, 7,994 tracks) |
| Command | `python -m timbrelio.integration.end_to_end tracks.json <work> --browser-src <browser>/src` |
| Browser code tested | `meet/browser-evaluation-track-ids` @ `4209ecf` (A9 + PR #12), and the merge of that with PR #11 |
| Environment | Linux, Python 3.13, numpy 2.5, pandas 3.0, scikit-learn 1.9; `umap-learn`, `hdbscan`, Streamlit and Plotly were not available |
| Seed | 42 |

Because UMAP was not installed, this run produced PCA maps only, with HDBSCAN taken from
scikit-learn. It is an **integration** run. It checks that the components connect and that
data survives each hand-off. It is not the evaluation of record, which comes from Meet's
runs with the pinned analysis dependencies.

## 2. Results

**0 errors, 2 warnings.** Full generated output:
[`evidence/validation-2026-12-06.md`](evidence/validation-2026-12-06.md).

### ID and metadata consistency (Objective 2, PI2)

| Stage → stage | Result |
|---|---|
| `tracks.json` → conventional feature table | all 7,994 IDs preserved |
| feature table → manifest | all 7,994 IDs preserved |
| manifest → Conventional/PCA map | all 7,994 IDs preserved |
| map → neighbour lists | all 7,994 IDs preserved; every track is a seed with 5 neighbours |
| titles, map vs manifest | identical for every track |
| ID format at the browser | six-digit text in all 50 sampled seeds and their neighbours |

### Saved artifacts load in the browser (Objective 2, PI3)

| Check | Result |
|---|---|
| Browser `read_coordinates` / `read_neighbours` accept the bundle | yes; 0.04 s and 0.05 s |
| Projections offered | PCA (UMAP absent in this run, as expected) |
| Sampled seeds returning 5 on-map neighbours | 50 / 50 |
| Slowest single neighbour lookup | 3–4 ms |
| Saved neighbours = recomputed original-space cosine neighbours | 100% of 200 sampled seeds |
| Same check against the merged PR #11 + browser tree | identical result |

### Pipeline timings (7,994 tracks × 91 features)

| Step | Seconds |
|---|---|
| Adapter (`tracks.json` → CSVs) | 1.7 |
| PCA | 0.2 |
| k-means (k=8) | 0.4 |
| HDBSCAN (15/5, scikit-learn) | 7.4 |
| Cosine 5-NN, all tracks | 1.0 |
| Validation incl. browser probe | 2.3 |

### Reproducibility (Objective 1, PI5)

Running the full workflow twice into separate folders gave identical neighbour files.
Every run writes `run.json` with seed, settings, package versions and the SHA-256 of
each input. No step overwrites earlier output.

### Test suites

| Suite | Result |
|---|---|
| Integration package (`tests/integration_checks`) | 12 passed |
| PR #11 branch (`meet/project-evaluation`) | 42 passed, 5 skipped (need analysis extras) |
| Browser branch (`4209ecf`) | 41 passed |
| PR #11 merged with browser branch | merges cleanly; 69 passed, 5 skipped |

In every suite, 5 UI test files could not be collected because Streamlit and Plotly were not
installed in this environment. They need to be rerun on a machine with the pinned
dependencies.

## 3. Requirement coverage

| ID | Status now | Evidence | What closes it |
|---|---|---|---|
| R1 | Partial (11 Dec: official genres joined by Meet; 6 exclusions listed) | 7,994/8,000 tracks, IDs aligned through every stage (I-04, I-05) | State in the report why the 6 tracks are excluded, or that the reason is unknown |
| R2 | Partial | Conventional: 91 features for all tracks | OpenL3 vectors for the same IDs (I-09) |
| R3 | Partial | Reproducible PCA and SOM maps | UMAP for both representations from Meet's run; browser SOM patch (I-10) |
| R4 | Partial | k-means and HDBSCAN labels for every track | Meet's metric tables; HDBSCAN settings (I-08) |
| R5 | **Pass** | Five original-space cosine neighbours per track, independently recomputed | — |
| R6 | Partial | Browser loaders, projection selection and neighbour lookup work on real data | Manual session on the merged build with audio |
| R7 | **Pass** | Seeds, settings, versions, input hashes; identical rerun | Clean-clone run of README commands on `main` |

## 4. Integration failures and unexpected behaviour found

See [`integration-issues.md`](integration-issues.md) for details.

- **Resolved:** padded IDs (I-01), 45 conventional features silently dropped (I-02), and
  Windows audio paths (I-03).
- **Unresolved defects or gaps:** no top-level genres in the export (I-04), six
  undocumented exclusions (I-05), no shared OpenL3/audio inputs (I-09), and browser PRs
  not yet merged (I-06).

## 5. Final run on the merged build

Repeat once the merge order in I-06 is done and the shared inputs exist:

```powershell
python -m pip install -e ".[dev,analysis]"
python -m pytest
python -m timbrelio.integration.end_to_end tracks.json artifacts\integration-final `
    --fma-tracks fma_metadata\tracks.csv --openl3 artifacts\openl3.csv `
    --browser-src src --audio-root C:\path\to\fma_small
```

Then complete the manual items in [`requirements-checklist.md`](requirements-checklist.md).
Record the `main` commit SHA, and update the table in section 3.

## 6. Rerun with the SOM map and derived genres (8 December 2026)

```bash
python -m timbrelio.integration.end_to_end tracks.json <work> --derive-genres \
    --browser-src <browser>/src
```

Same source data and environment as section 1, with two additions: the 20×20 SOM map
(`timbrelio.mir.som`) and `--derive-genres` (I-11). Full output:
[`evidence/validation-2026-12-08.md`](evidence/validation-2026-12-08.md),
[`evidence/run-2026-12-08.json`](evidence/run-2026-12-08.json).

- **0 errors, 2 warnings:** 72 tracks have no derivable genre, and audio paths were not checked.
- All 7,994 IDs are preserved through every stage, including PCA map → SOM map.
- SOM quality: quantization error 6.48, topographic error 0.082, no empty units, fitted in 2.8 s.
- Saved neighbours match recomputed original-space cosine neighbours for 100% of 200 sampled seeds.
- Integration package tests (`tests/integration_checks`): 19 passed, including 7 new MIR/SOM tests.
- Browser loaders on PR #12's head list `['PCA']` (SOM rows ignored). With
  [`browser-som-projection.patch`](browser-som-projection.patch) applied they list
  `['PCA', 'SOM']`, and 50/50 sampled seeds return five on-map neighbours (slowest 4 ms).

The MIR evaluation of these features (SOM quality, genre classification, retrieval) and the
same analysis on Freesound sound effects are reported in [`../mir/README.md`](../mir/README.md).

## 7. Rerun and merge test (11 December 2026)

Same command and data as section 6, rerun from this branch merged into Meet's
`meet/advanced-completion` (a local test merge; the team merge is planned later). Output:
[`evidence/validation-2026-12-11.md`](evidence/validation-2026-12-11.md),
[`evidence/run-2026-12-11.json`](evidence/run-2026-12-11.json).

- **0 errors, 2 warnings** (the same as 8 December). All 7,994 IDs preserved through every
  stage. With the SOM patch, the browser loaders list `['PCA', 'SOM']` and 50/50 sampled
  seeds return five neighbours (slowest 4 ms).
- **Same inputs as Meet.** PCA trustworthiness recomputed with his settings (k = 5,
  cosine) is 0.8328624, identical to his `projection_metrics.csv`.
- **Tests on the merged tree:** 64 passed, 5 skipped (need `umap`/`hdbscan`). The UI tests
  need Streamlit and Plotly and must be run on the final machine.
