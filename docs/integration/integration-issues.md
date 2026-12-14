# Integration issues log

*Hanif — Objective 1, PI4.* Issues found while connecting the components, how each was
resolved, and what is still open. Checked against the branches as of 6 December 2026 (I-10 and I-11 added 8 December;
statuses updated and I-12 added 11 December; I-06, I-08, I-09, I-10 and I-12 closed 13 December).

| ID | Issue | Where | Status |
|---|---|---|---|
| I-01 | Padded IDs turned into numbers | browser loaders, CSV import | Fixed (PR #12) and guarded |
| I-02 | Only 46 of 91 conventional features reached the evaluation | `nick_features.py` | Fixed (Aaron `2f1aba0`); evaluation now uses all 91 |
| I-03 | Windows, root-prefixed audio paths | `tracks.json` | Resolved in adapter |
| I-04 | Genre tags are not the top-level reference genres | `tracks.json` | Resolved in Meet's evaluation (official `genre_top` joined by padded ID) |
| I-05 | 6 tracks missing with no invalid-file log | Nick's loader | Resolved — Nick's `invalid_tracks.json` lists the 6 IDs; the FMA maintainers' known-issues list gives the cause: the files hold 0–1.6 s of audio |
| I-06 | Browser work spread across stacked, unmerged PRs | PRs #3–#13 | Resolved — all browser PRs are on `main`; my PR #15 merges with it with no conflicts and the full suite passes (161 passed, 5 skipped, 13 Dec) |
| I-07 | Three runtimes with different Python/package pins | pyproject, OpenL3 | Managed by CSV-only hand-offs |
| I-08 | HDBSCAN defaults leave many tracks as noise | clustering | Resolved — Meet's sensitivity study chose min cluster size 15, min samples 5 for the overlay and 8-cluster k-means for browsing (`docs/evidence/paired-full`) |
| I-09 | No OpenL3 vectors or FMA audio in a shared location yet | team | Resolved — Meet's paired run covers OpenL3 and Conventional for the same 7,993 tracks, with input hashes (`docs/evidence/paired-full/verification.json`) |
| I-10 | Browser ignores the saved SOM map | `ui/projection.py`, `app.py` | Fixed in source on `hanif/integration-som-final`; regression tests in `test_som_browser.py` |
| I-11 | No genre labels without the official `tracks.csv` | `tracks.json` | Resolved with `--derive-genres`; official join done in Meet's evaluation |
| I-12 | Meet's real-data bundle builder exports no SOM map | `scripts/build_real_browser.py` | Fixed in source on `hanif/integration-som-final`; regression tests in `test_som_browser.py` |

## I-01 Padded track IDs lost through CSV type inference

**Problem.** pandas reads `000002` as the integer `2` unless told otherwise. Selecting `000002`
then found no neighbours (Meet's review on PR #6).
**Resolution.** PR #12 reads coordinate, seed and neighbour IDs as text, with a regression
test (`tests/ui/test_padded_ids.py`). The data contract makes text IDs mandatory everywhere,
`contract.read_table` always reads IDs as text, and the validator reports any ID that is not
six digits. On the real export, all 7,994 IDs reach the browser still padded.

## I-02 Earlier adapter dropped six of Nick's ten feature groups

**Problem.** `timbrelio.nick_features.convert` (PR #11) reads only MFCC, centroid, ZCR and
RMS, which is 46 values per track. Nick's export also contains chroma, spectral contrast,
roll-off, bandwidth, tempo and onset (his Objective 2, PI3), for 91 values in total. Run on
the real `tracks.json`, the earlier adapter returns 7,994 × 46; the integration adapter
returns 7,994 × 91.
**Resolution.** `integration/nick_adapter.py` keeps all 91 columns, using the same
`track_id` + numeric-column table that `evaluate.load_features` already accepts.
**Decision for the team.** Meet's evaluation should use the 91-column table. The 46-column
set can still serve as the "reduced feature set" in Nick's Objective 2, PI5 comparison.

## I-03 Audio paths not usable by the browser

**Problem.** `filepath` is `fma_small\000\000002.mp3`. The browser requires relative POSIX
paths beneath `TIMBRELIO_AUDIO_ROOT` and rejects backslashes and escaping paths.
**Resolution.** The adapter writes `000/000002.mp3` in the manifest. It also checks that the
path matches the FMA layout for that ID.

## I-04 Genre tags are not the evaluation's reference labels

**Problem.** Nick's `genres` field lists FMA genre *tags*: 113 distinct names, with up to six
per track. 3,344 tracks carry none of the eight FMA Small top-level genre names. The
evaluation (ARI, Precision@5) needs the official `track.genre_top`, which is what Meet's
`fma_inputs.py` joins.
**Resolution.** The adapter keeps the tags in `genre_tags` for display only and leaves
`genre` blank. It joins `genre_top` by exact ID when `--fma-tracks` is given.
**Open.** Someone must run the adapter with the official `fma_metadata/tracks.csv`.

## I-05 Six FMA Small tracks missing, with no record of why

**Problem.** `tracks.json` holds 7,994 of the 8,000 tracks. `track_loader.py` collects failures
in `invalid_files` but never writes them out, so it is not documented which six IDs failed
or why.
**Resolution so far.** The adapter writes `rejected.json` for anything it rejects, and the
validator reports dropped IDs between stages.
**Resolved (13 Dec).** Nick's `invalid_tracks.json` lists the six IDs, and they are exactly
the six `fma_small` files on the FMA dataset's known-issues list (FMA wiki, “Excerpts shorter than 30s and erroneous audio length metadata”: https://github.com/mdeff/fma/wiki). Because of wrong
length metadata in the dataset itself, these files hold almost no audio:

| Track | Audio length |
|---|---|
| 098565 | 1.6 s |
| 098567 | 0.5 s |
| 098569 | 1.5 s |
| 099134 | 0 s |
| 108925 | 0 s |
| 133297 | 0 s |

The loader is right to reject them; the FMA wiki recommends ignoring these files. So R1
covers every usable FMA Small track.

## I-06 Browser features spread across stacked, unmerged PRs

**Problem.** `main` contains only A1–A3. A4–A9 are stacked branches (#4–#10). #12 targets
the A9 branch, and #11 targets `main`.
**Checks done (6 Dec).**
- `meet/browser-evaluation-track-ids` (`4209ecf`, PR #12's head) contains the full A9 head
  plus the padded-ID fix, and `tests/ui/test_padded_ids.py` passes.
- The A9 branch itself does **not** yet contain #12. It does once Aaron merges #12 into A9.
- Merging PR #11 (`meet/project-evaluation`) with `4209ecf` gives **no conflicts**. On the
  combined tree, 69 tests pass and 5 are skipped (they need the analysis extras). 5 test
  files could not be collected here because Streamlit and Plotly were not installed in the
  validation environment. These are not test failures.
- Hanif's real-data bundle loads through the combined tree's browser loaders.

**Proposed merge order.** (1) #13 sidebar copy → `main`; (2) #12 → A9 branch; (3) A9 (#10)
retargeted to `main`, which carries A4–A8; (4) #11 → `main`; (5) this integration PR → `main`;
(6) rerun `python -m pytest` and the end-to-end validation on `main`. Then tag that commit
as the usability-session build.

## I-07 Runtimes

The browser pins Python 3.11–3.12, `numpy==1.26.4` and `pandas==2.2.3`. Analysis adds
`scikit-learn`, `umap-learn` and `hdbscan`, and OpenL3 needs a separate Python 3.11 +
TensorFlow environment. Components exchange only CSV/JSON, so they never share a process.
The integration code avoids version-specific pandas features, and its own tests pass under
pandas 3. Under pandas 3, `handoff.py` raises deprecation warnings for
`set_index(verify_integrity=True)`. These are harmless on the pinned pandas 2.2.3.

## I-08 HDBSCAN defaults on the conventional features

In the smoke run (91 standardized dimensions, `min_cluster_size=15`, `min_samples=5`),
HDBSCAN found 2 clusters and labelled 42% of tracks as noise. This is evidence for Meet's
sensitivity study (his Objective 1, PI5), not a defect. The browser already shows `-1` as
"Noise".

## I-09 Missing shared inputs

No OpenL3 vectors, FMA audio, official `tracks.csv` or timing measurements are in a
location the team can all reach (Meet asked for these on PR #11). Until they are shared,
R2, R3 (UMAP for both representations) and R6 playback can only be partially validated.

## I-10 SOM map is saved but the browser does not show it yet

**Problem.** The smoke run now saves a third map, `SOM` (20×20 self-organizing map,
`timbrelio.mir.som`), for every representation. The browser lists only `PCA` and `UMAP`
(`SUPPORTED_PROJECTIONS` in `src/timbrelio/ui/projection.py` and a hard-coded filter in
`app.py`), so it silently ignores the SOM rows. Nothing breaks.
**Fix.** First prepared as a 3-line patch against `meet/browser-evaluation-track-ids` @
`4209ecf`; now committed as source (13 Dec). With it, the browser loaders list
`['PCA', 'SOM']` on the real 7,994-track bundle and all 50 sampled seeds return five
on-map neighbours ([evidence](evidence/validation-2026-12-08.md)). Owner: Aaron (browser).

## I-11 Genre labels without the official tracks.csv

**Problem.** `tracks.json` stores FMA genre *tags* (mostly sub-genres), so the browser's genre
filter and colouring were empty until the official `tracks.csv` is shared (I-09).
**Fix.** `--derive-genres` maps each tag to its FMA root (`timbrelio.mir.genres`). On the real
export this resolves 7,922 of 7,994 tracks with no conflicting roots and 931–1,000 tracks per
genre. The other 72 carry only cross-cutting tags such as *Holiday*. The manifest records
`genre_source`, and the validator keeps R1 at *partial* until the official labels are joined.

## Update, 11 December 2026

Meet pushed `meet/advanced-completion` (`2ccc4f4`): Aaron's A9 browser + PR #12 (padded IDs)
+ Meet's evaluation, with hierarchical browsing and MTG-Jamendo. It does not include this
branch yet; the team will merge later.

- **I-02** fixed by Aaron (`2f1aba0`); **I-04** official genres joined in Meet's evaluation;
  **I-05** Nick's `invalid_tracks.json` lists 098565, 098567, 098569, 099134, 108925 and
  133297 (the same six Meet reports; the cause is not recorded).
- **Merge test.** Merging this branch into `meet/advanced-completion` gives one conflict
  only, in `pyproject.toml` (both add an optional dependency group; keep both). On the
  merged tree all non-UI tests pass (64 passed, 5 skipped for missing `umap`/`hdbscan`).
- **I-12 Real-data bundle has no SOM map.** Meet's `scripts/build_real_browser.py` writes
  PCA and UMAP rows only, so the SOM (Objective 3, PI4) would be missing from the browser
  classmates use. The fix (first a patch, now committed as source) adds an offline
  20×20 SOM with the same IDs, HDBSCAN labels, hierarchy and audio paths as PCA, applies
  the I-10 browser change, and adds two tests. Apply after the merge with
  the source change on `hanif/integration-som-final`.

## Update, 13 December 2026

PR #14 was briefly merged and reverted on 11 December so it could be reviewed separately
(`codex/reopen-pr14`, PR #15). On 13 December I tested it merged on top of `main` @ `4214e6e`
with the SOM browser changes: no conflicts. The
merged tree passes the whole suite, including the Streamlit UI tests and
`tests/integration_checks/test_som_browser.py`: 161 passed, 5 skipped (optional
`umap`/`hdbscan` extras). This closes I-06, I-10 and I-12 (the SOM changes are now committed as source). I-08 and I-09 are closed by
Meet's paired FMA evaluation. I-05 is also closed: the 6 missing IDs are the 6 files the
FMA maintainers list as holding 0–1.6 s of audio. No integration issue is open.

## I-13 R5 could pass on incomplete or unverified neighbour lists (found in review, 13 Dec)

**Problem.** Aaron's review of PR #15 found that R5 passed whenever there were no
neighbour errors. With one neighbour per seed and no feature table, the validator reported
zero errors and R5 *pass*, with evidence claiming five recomputed neighbours.
**Fix.** Short lists are now errors, and R5 fails on them. Representations not checked in
original space are reported as "not verified", and R5 is *partial*. The R5 evidence now lists
only the checks that ran. Covered by four regression tests in `test_integration.py`.
**Status.** Fixed.
