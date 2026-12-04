# Meet's objective coverage

The code provides the workflows below. Completion of the empirical objectives
also requires the listed real inputs and observations. Synthetic tests validate
software behavior; they do not establish findings about FMA or classmates.

| Criterion | Implementation | Evidence still required |
|---|---|---|
| Objective 1 PI1: reproducible PCA/UMAP | `evaluate.py`, seeded UMAP and deterministic PCA; repeatability integration test | Maps from the real aligned feature inputs |
| Objective 1 PI2: k-means/HDBSCAN | `evaluate.py`, labels exported by stable track ID | Real cluster assignments and coverage |
| Objective 1 PI3: projection comparisons | Trustworthiness, original-space neighbour overlap, fit time; paired tables | Interpret both representations on the same real tracks |
| Objective 1 PI4: cluster comparisons | Silhouette excluding noise, ARI with known genres, noise rate | Interpret separation, label agreement and coverage together |
| Objective 1 PI5: sensitivity and choices | Five fixed configurations, at least two seeds via `project.py`, measured recommendations | Review cross-seed trade-offs and justify final settings |
| Objective 2 PI1: reproducible experiments | Configurations, seeds, package versions, input fingerprints, run directories and metric validation | Archive actual inputs, machine and browser build provenance |
| Objective 2 PI2: listening examples | Deterministic candidates, original-space top-five validation, paper integration | Audition the pairs and record useful/misleading audible observations |
| Objective 2 PI3: usability | Three task protocol, 4–6 participant validation, completion and median times, assistance and comments | Observe voluntary classmate sessions on the final integrated build |
| Objective 2 PI4: combined reporting | Paired metric tables, sensitivity results, listening and usability sections, timing medians | Real extraction/startup/filter/selection observations and final interpretation |
| Objective 2 PI5: limitations and ISMIR | Limitations text, escaped LaTeX source, official-template compilation in CI | Review author credits, results and conclusions; compile the completed paper |

## Integration contracts

- Nick's JSON adapter preserves padded string IDs and reads his eight conventional
  feature arrays. Official FMA Small top-level genres are joined by exact ID.
- Meet now also owns OpenL3 extraction. `embeddings.py` loads the pretrained model
  and exports cached mean embeddings. `audio_project.py` starts from Nick's
  conventional export and FMA audio, logs excluded clips, aligns both feature
  sets to the same valid IDs, and runs both representations across seeds.
  The separate Python 3.11 runtime keeps TensorFlow out of the browser.
- The handoff exports both PCA/UMAP maps for both representations, integer cluster
  labels, five ranked original-space neighbours, and relative audio paths.
- The current `main` filter behavior is retained in this branch. The full playback,
  projection switching and neighbour comparison browser is tested at companion
  PR #12's commit `4209ecfb1457dd689d16c2d95820db8474a6e985`.
- CI tests the evaluation branch, the combined browser, exported IDs/ranks/playback,
  zero-result filters and reset, and compilation with the official ISMIR template.

Generated experiment outputs are published atomically and existing destinations
are rejected. Corrupt or incomplete measurements cannot be silently selected or
included in the paper. All-noise HDBSCAN results remain valid measurements with
an undefined silhouette; they cannot produce a fabricated recommendation.

No merge to `main` or completed participant study is implied by this document.
