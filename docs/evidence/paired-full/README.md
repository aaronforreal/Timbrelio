# Full paired FMA Small evaluation

Nick's conventional export contained 7,994 of the 8,000 FMA Small IDs. Track `107535` was silent after mono conversion, so we excluded it from both representations. All 7,993 remaining tracks had an official top-level genre and served as queries. The [standalone conventional study](../../evaluation/advanced-completion.md) used a different pool. The [698-track pilot](../paired-pilot/README.md) is a subset of this run.

## Retrieval

Each query returned five other tracks by cosine distance on standardized original features. We recounted genre matches from both seeds' saved rankings. The rankings were identical across seeds because the projections do not determine retrieval.

| Representation | Same-genre matches out of 39,965 | Precision@5 |
| --- | ---: | ---: |
| Conventional (91 features) | 17,694 | 44.27% |
| OpenL3 (512 features) | 23,451 | 58.68% |

OpenL3 returned 5,757 additional same-genre matches (+14.41 percentage points). It scored higher on 4,078 queries, tied on 2,491 and scored lower on 1,424. Tracks by the same artist could appear together. These scores describe genre agreement within this collection. We omitted the classmate study and did not collect listening judgments. The results cannot establish perceptual similarity, listener preference or usability.

## Map and cluster choices

[Measurements for seeds 42 and 43](sensitivity.csv) · [Per-seed suggestions](suggested-choices.csv) · [Input fingerprints and verified build](verification.json)

Use UMAP with 15 neighbours and minimum distance 0.1 for the exploratory map. It had the highest trustworthiness and five-neighbour overlap among the tested maps for both representations on both seeds. Conventional overlap reached 8.37% versus 1.51% for PCA. OpenL3 reached 15.83–16.20% versus 1.61% for PCA. Even the best map misses most original neighbours, so the browser uses saved original-space ranks for recommendations.

Keep eight-cluster k-means for browsing. It assigned every track and had higher genre agreement on both seeds (adjusted Rand index about 0.105 conventional and 0.199–0.202 OpenL3) than the HDBSCAN configurations. For the optional density overlay, use minimum cluster size 15 and minimum samples 5 to preserve more coverage. Both representations yielded two clusters. Raising minimum samples to 10 improved silhouette on assigned tracks but left more tracks unassigned, which explains why the automated silhouette-first suggestions differ from the coverage choice.

| Representation | Silhouette, 5 → 10 samples | Unassigned, 5 → 10 samples |
| --- | ---: | ---: |
| Conventional | 0.134 → 0.154 | 43.94% → 49.42% |
| OpenL3 | 0.228 → 0.244 | 18.58% → 24.03% |

Raising minimum cluster size to 30 at five samples left all conventional tracks and 72.66% of OpenL3 tracks unassigned.

## Browser verification and reproduction

The Streamlit server check validated 31,972 map rows and 79,930 ranked neighbours, built separate hierarchies and checked five displayed ranks and six audio controls on each map for the last selected query. Comparison mode exposed eleven audio controls. The first render took 385 ms. Over five warm trials per operation, the median Rock filter took 59 ms and injected track selection took 117 ms. These [timings](timings.csv) exclude client rendering and network latency. The resumed extraction took 12,182 seconds, reusing 698 cached embeddings. Earlier inference time is excluded.

Follow the [OpenL3 workflow](../../evaluation/openl3.md) with the full JSON export and seeds 42 and 43. In the browser environment, run `python scripts/verify_paired_browser.py results/audio-project fma_small results/verified-full` with a fresh output directory. Compare prepared input hashes against [verification.json](verification.json) and the model and requested manifest against [extraction.json](extraction.json).
