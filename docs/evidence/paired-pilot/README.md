# Paired FMA Small pilot

We used the first 698 six-digit IDs in ascending order from the 7,994-track export. These were the cached embeddings available at the start of the pilot. All 698 passed identity and audio-hash checks. Both representations use identical tracks and official top-level genres. The sample includes 185 Folk tracks and eight Instrumental tracks. Tracks by the same artist can appear together. Restrict comparisons to this subset. The [7,994-track conventional study](../../evaluation/advanced-completion.md) has a different neighbour pool.

| Representation | Same-genre neighbours out of 3,490 | Precision@5 |
| --- | ---: | ---: |
| Conventional (91 features) | 1,946 | 55.76% |
| OpenL3 (512 features) | 2,366 | 67.79% |

OpenL3 returned 420 more genre matches, a difference of 12.03 percentage points. Each query uses five other tracks ranked by cosine distance after standardization. Retrieval runs in the original space, so both projection seeds give identical rankings. Genre agreement is a proxy. Perceptual similarity requires listening.

## Projection and clustering

[All 80 measurements](sensitivity.csv) cover five configurations, two representations, four methods and seeds 42 and 43. The study JSON files record feature hashes and settings. The analysis used Python 3.11, NumPy 1.26.4, pandas 2.2.3, scikit-learn 1.6.1, umap-learn 0.5.12 and hdbscan 0.8.44. See [model and cache metadata](extraction.json).

- UMAP with 15 neighbours and minimum distance 0.1 retained more original neighbours than the other UMAP variants on both seeds. Conventional overlap was 0.296–0.300 versus 0.084 for PCA. OpenL3 reached 0.394–0.409 versus 0.091 for PCA. Use UMAP initially and retain PCA for comparison.
- For conventional HDBSCAN, only the baseline (minimum size 15, minimum samples 5) produced clusters. It labelled 89.7% as noise. For OpenL3, increasing minimum samples to 10 improved silhouette from 0.201 to 0.274 but raised noise from 79.5% to 88.3% and lowered adjusted Rand index from 0.002 to −0.004. Keep the baseline for density comparisons to preserve coverage.
- Use eight-cluster k-means for the pilot browser. It assigned every track and gave higher adjusted Rand indices on both seeds (0.159–0.170 conventional, 0.168–0.173 OpenL3). HDBSCAN silhouette excludes noise, which particularly limits interpretation here.

## Browser checks

[Verified build and input hashes](verification.json) · [Raw timings](timings.csv)

The first Streamlit server render took 397 ms. Across five warm trials each, the median Rock filter took 40 ms and the median injected track selection took 82 ms. The verifier checked 2,792 map rows and 6,980 saved neighbour rows. For the last selected track it checked the five displayed ranks and six audio controls on both projections of both representations, then eleven controls in comparison mode. Timings exclude network and client rendering. The 6.49-second extraction step reused all 698 cached vectors. Fresh inference costs more. No human listening or classmate measurements are included.

## Reproduction

From the repository root, use the [OpenL3 environment](../../evaluation/openl3.md) and an empty destination. Supply the paths to Nick's JSON export, official FMA tracks.csv and the extracted fma_small directory. Use the full export instead of the pilot CSV for a separate full run.

```sh
python -m timbrelio.nick_features "$NICK_JSON" conventional.csv
python - <<'PY'
import csv
with open('conventional.csv', newline='') as source, open('pilot.csv', 'x', newline='') as target:
    rows = csv.DictReader(source)
    writer = csv.DictWriter(target, fieldnames=rows.fieldnames)
    writer.writeheader()
    writer.writerows(sorted(rows, key=lambda r: r['track_id'])[:698])
PY
python -m timbrelio.audio_project pilot.csv "$FMA_TRACKS" "$AUDIO_ROOT" results/pilot artifacts/openl3-cache
```

In the browser environment with the analysis extra installed, run from the same checkout.

```sh
python scripts/verify_paired_browser.py results/pilot "$AUDIO_ROOT" results/verified
python scripts/observation_kit.py results/pilot "$AUDIO_ROOT" results/kit
TIMBRELIO_BUNDLE=results/verified/browser TIMBRELIO_AUDIO_ROOT="$AUDIO_ROOT" scripts/start_real_browser.sh
```

Open the local results/kit/listen.html to audition clips and download listening.csv. Keep the page local because it references audio on that machine. Use results/kit/sessions.csv for the [three tasks](../../evaluation/README.md#project-usability-study). Remove unused participant rows before summarizing. Keep study records with their source build and cohort.
