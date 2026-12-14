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
| R1 | **Pass** | 7,994/8,000 tracks, IDs aligned through every stage; official genres joined (I-04); 6 missing IDs are the dataset's known near-empty files (0–1.6 s of audio, I-05); 1 silent track excluded in the paired run | — |
| R2 | **Pass** | Conventional: 91 features; OpenL3: 512 features for the same 7,993 IDs (`docs/evidence/paired-full`) | — |
| R3 | **Pass** | PCA, UMAP (Meet, seeds 42 and 43, both representations) and SOM maps; SOM selectable in the browser (I-10 fixed) | — |
| R4 | **Pass** | k-means and HDBSCAN labels for every track; Meet's silhouette/ARI/noise tables and chosen settings (I-08) | — |
| R5 | **Pass** | Five original-space cosine neighbours per track, independently recomputed | — |
| R6 | **Pass** | Browser loaders, projection selection and neighbour lookup on real data; Meet's server check of 31,972 map rows, 79,930 neighbours and audio controls; UI tests pass on merged `main` | — |
| R7 | **Pass** | Seeds, settings, versions, input hashes; identical rerun; merged `main` installs and passes the suite (§8) | — |

## 4. Integration failures and unexpected behaviour found

See [`integration-issues.md`](integration-issues.md) for details.

- **Resolved:** padded IDs (I-01), 45 conventional features silently dropped (I-02), and
  Windows audio paths (I-03).
- **Resolved later:** top-level genres (I-04), shared OpenL3 inputs (I-09), browser PRs
  merged (I-06), SOM display (I-10, I-12). See §8.
- **Also resolved:** the six missing IDs are the six near-empty files on the FMA known-issues list (I-05). No defect is open.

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
  SOM support (now in the browser source) they list
  `['PCA', 'SOM']`, and 50/50 sampled seeds return five on-map neighbours (slowest 4 ms).

The MIR evaluation of these features (SOM quality, genre classification, retrieval) and the
same analysis on Freesound sound effects are reported in [`../mir/README.md`](../mir/README.md).

## 7. Rerun and merge test (11 December 2026)

Same command and data as section 6, rerun from this branch merged into Meet's
`meet/advanced-completion` (a local test merge; the team merge is planned later). Output:
[`evidence/validation-2026-12-11.md`](evidence/validation-2026-12-11.md),
[`evidence/run-2026-12-11.json`](evidence/run-2026-12-11.json).

- **0 errors, 2 warnings** (the same as 8 December). All 7,994 IDs preserved through every
  stage. With SOM support, the browser loaders list `['PCA', 'SOM']` and 50/50 sampled
  seeds return five neighbours (slowest 4 ms).
- **Same inputs as Meet.** PCA trustworthiness recomputed with his settings (k = 5,
  cosine) is 0.8328624, identical to his `projection_metrics.csv`.
- **Tests on the merged tree:** 64 passed, 5 skipped (need `umap`/`hdbscan`). The UI tests
  need Streamlit and Plotly and must be run on the final machine.

## 8. Merge check on `main` (13 December 2026)

PR #15 (my restored PR #14, `codex/reopen-pr14`) tested merged on top of `main` @ `4214e6e`,
which already contains Meet's paired FMA evaluation (#16).

- **Merge:** no conflicts. The SOM browser and bundle-builder changes are committed as source (see §9).
- **Tests:** `python -m pytest` in a Python 3.12 environment with `.[dev,mir]`:
  **161 passed, 5 skipped**. The skipped tests need the optional `umap`/`hdbscan` extras.
  This includes the Streamlit UI tests that could not run on 6–11 December, and the new
  `test_som_browser.py`.
- **Track counts:** my runs use Nick's 7,994 tracks. Meet's paired evaluation uses 7,993
  after excluding silent track `107535`. Comparisons between representations use 7,993.
- **Issues:** I-06, I-08, I-09, I-10 and I-12 closed (see `integration-issues.md`).
- **Fresh-copy run (R7):** a fresh copy of the merged tree, installed into a new Python
  3.12 environment, passed the suite and ran
  `python -m timbrelio.integration.end_to_end tracks.json demo-run --derive-genres --browser-src src`
  with **0 errors**: all 7,994 IDs preserved, 100% of 200 sampled seeds match recomputed
  neighbours, and the browser loaders list `PCA` and `SOM`. The app started with that bundle
  and offered `PCA` and `SOM` in its Projection control.
- **Missing tracks:** closed (I-05).

## 9. Review fixes for the replacement PR (13 December 2026)

Aaron's review of PR #15 asked for two changes. Both are on `hanif/integration-som-final`.

1. **SOM in the browser is real source, not a patch.** `ui/projection.py`, `ui/data.py`,
   `app.py` and `scripts/build_real_browser.py` now support the SOM map; the patch files
   were removed. `test_som_browser.py` builds a bundle with Hanif's smoke pipeline and checks
   that the browser loaders list SOM and that SOM can be chosen in the Streamlit app's
   Projection control.
2. **R5 reports only the checks that ran.** A seed with fewer than five neighbours is now an
   error, and R5 fails. A representation whose neighbours were not recomputed in original
   space (no feature table, or saved similarities) is reported as "not verified" and R5 is
   *partial*, not *pass*. R5 passes only when every mapped track has five neighbours and every
   representation matched the recomputed neighbours. Four regression tests cover this,
   including the reported case (one neighbour per seed, no features).

Both groups of new tests fail on the code before the fix and pass after it. Full suite with
the CI dependencies: **172 passed**. Real-data rerun on 7,994 tracks: **0 errors**; R5
*pass* with evidence "5 ranked neighbours for every mapped track in Conventional;
Conventional: saved neighbours match recomputed original-space cosine neighbours for 100.0%
of 200 sampled seeds"; the browser loaders list PCA, UMAP and SOM
([`evidence/validation-2026-12-13.md`](evidence/validation-2026-12-13.md),
[`evidence/run-2026-12-13.json`](evidence/run-2026-12-13.json)).
