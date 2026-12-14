# Integration validation result

Bundle: `<work>/bundle` (local test merge with `meet/advanced-completion`)

Errors: **0**, warnings: **2**

## Requirement checklist

| ID | Status | Evidence |
|---|---|---|
| R1 | partial | 7994 of 8000 FMA Small tracks with aligned IDs; top-level genres derived from the FMA tag hierarchy, official tracks.csv not yet joined |
| R2 | partial | representations present: Conventional |
| R3 | partial | projections saved: PCA, SOM for Conventional; seed 42 |
| R4 | partial | k-means and HDBSCAN fitted in the run; evaluation metrics are recorded by Meet's evaluate/project runs |
| R5 | pass | five ranked neighbours per seed, recomputed and matched in standardized original space |
| R6 | partial | browser loaders accept the bundle, switch projections and return neighbours; zoom, filtering and audio playback still need a manual session |
| R7 | pass | run.json records seed, configuration, package versions and input SHA-256 |

## Findings

| Level | Artifact | Finding |
|---|---|---|
| warning | manifest | 72 tracks have no top-level genre |
| warning | audio | 7994 relative audio paths not checked; pass --audio-root |
| info | features/Conventional | 7994 tracks x 91 features |
| info | coordinates.csv | Conventional/PCA: 7994 tracks |
| info | coordinates.csv | Conventional/SOM: 7994 tracks |
| info | neighbours.csv | Conventional: saved neighbours match recomputed original-space cosine neighbours for 100.0% of 200 sampled seeds |
| info | source export -> Conventional features | all 7994 IDs preserved |
| info | Conventional features -> manifest | all 7994 IDs preserved |
| info | manifest -> Conventional/PCA map | all 7994 IDs preserved |
| info | Conventional/PCA map -> Conventional/SOM map | all 7994 IDs preserved |
| info | Conventional/SOM map -> Conventional neighbours | all 7994 IDs preserved |
| info | metadata | titles match the manifest for every mapped track |
| info | browser loaders | coordinates loaded in 0.07s, neighbours in 0.06s |
| info | browser loaders | Conventional: projections ['PCA', 'SOM']; 50/50 sampled seeds return five on-map neighbours with padded IDs; slowest lookup 4 ms |
