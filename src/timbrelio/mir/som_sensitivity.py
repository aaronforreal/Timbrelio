"""SOM sensitivity to initialisation on FMA Small (Hanif, Objective 3).

The main analysis uses a deterministic PCA (linear) initialisation. This checks how much
the results depend on that choice by refitting the same 20x20 SOM from five random
initialisations (seeds 0-4) on the same standardized features:

* quality: quantization error, topographic error, empty units;
* genre grouping: unit purity against the mean of 20 shuffled-label baselines;
* layout: trustworthiness at k = 10 (as in ``fma_experiments``);
* stability: adjusted Rand index between the unit assignments of every pair of fits
  (label-invariant, so a rotated or mirrored map with the same grouping still scores 1),
  and neighbourhood agreement: of the track pairs placed on the same or adjacent units
  in one fit, the share also placed on the same or adjacent units in the other fit,
  next to the chance rate for that second fit.

    python -m timbrelio.mir.som_sensitivity tracks.json out/som_sensitivity
"""
import argparse
import itertools
import json
import time
from pathlib import Path

import numpy as np
from sklearn.manifold import trustworthiness
from sklearn.metrics import adjusted_rand_score
from sklearn.preprocessing import StandardScaler

from timbrelio.mir.fma_experiments import SEED, load, unit_purity
from timbrelio.mir.som import SOM


def fit_one(Z, y, size, init, seed, rng):
    start = time.perf_counter()
    som = SOM(size, size, init=init, seed=seed).fit(Z)
    seconds = time.perf_counter() - start
    bmu = som.bmu(Z)
    jitter = np.random.default_rng(seed).uniform(-0.3, 0.3, (len(Z), 2))
    return bmu, {
        "init": init, "seed": seed, "grid": f"{size}x{size}",
        "quantization_error": som.quantization_error(Z),
        "topographic_error": som.topographic_error(Z),
        "empty_units": int(size * size - len(np.unique(bmu))),
        "genre_purity": unit_purity(bmu, y),
        "purity_shuffled_labels": float(np.mean([unit_purity(bmu, rng.permutation(y)) for _ in range(20)])),
        "trustworthiness_k10": float(trustworthiness(Z, som.grid[bmu] + jitter, n_neighbors=10)),
        "fit_seconds": seconds,
    }


def neighbourhood_agreement(grid_a, grid_b, anchors):
    """P(close in B | close in A) and the base rate P(close in B), close = Chebyshev distance <= 1."""
    hits = close_a = close_b = total = 0
    for i in anchors:
        a = np.abs(grid_a - grid_a[i]).max(1) <= 1
        b = np.abs(grid_b - grid_b[i]).max(1) <= 1
        a[i] = b[i] = False
        hits += int((a & b).sum()); close_a += int(a.sum()); close_b += int(b.sum()); total += len(a) - 1
    return hits / close_a, close_b / total


def summarize(rows, key):
    values = np.array([r[key] for r in rows], dtype=float)
    return {"mean": float(values.mean()), "std": float(values.std(ddof=1)) if len(values) > 1 else 0.0,
            "min": float(values.min()), "max": float(values.max())}


def run(X, y, size=20, seeds=(0, 1, 2, 3, 4)):
    Z = StandardScaler().fit_transform(X)
    rng = np.random.default_rng(SEED)
    fits = [fit_one(Z, y, size, "pca", 0, rng)] + [fit_one(Z, y, size, "random", s, rng) for s in seeds]
    grids = [SOM(size, size).grid[b] for b, _ in fits]
    anchors = np.random.default_rng(SEED).choice(len(Z), min(500, len(Z)), replace=False)
    agreement = []
    for i, j in itertools.combinations(range(len(fits)), 2):
        kept, chance = neighbourhood_agreement(grids[i], grids[j], anchors)
        agreement.append({"a": fits[i][1]["init"] + str(fits[i][1]["seed"]),
                          "b": fits[j][1]["init"] + str(fits[j][1]["seed"]),
                          "kept": kept, "chance": chance})
    rows = [r for _, r in fits]
    random_rows = rows[1:]
    pairs = [(rows[i]["init"] + str(rows[i]["seed"]), rows[j]["init"] + str(rows[j]["seed"]),
              float(adjusted_rand_score(fits[i][0], fits[j][0])))
             for i, j in itertools.combinations(range(len(fits)), 2)]
    random_pairs = [a for p, q, a in pairs if p.startswith("random") and q.startswith("random")]
    pca_vs_random = [a for p, q, a in pairs if p.startswith("pca")]
    keys = ("quantization_error", "topographic_error", "genre_purity",
            "purity_shuffled_labels", "trustworthiness_k10")
    return {
        "tracks": int(len(Z)), "dimensions": int(Z.shape[1]), "grid": f"{size}x{size}",
        "fits": rows,
        "random_init_summary": {k: summarize(random_rows, k) for k in keys},
        "assignment_ari": {
            "random_vs_random": {"mean": float(np.mean(random_pairs)), "min": float(np.min(random_pairs)),
                                 "max": float(np.max(random_pairs))},
            "pca_vs_random": {"mean": float(np.mean(pca_vs_random)), "min": float(np.min(pca_vs_random)),
                              "max": float(np.max(pca_vs_random))},
            "pairs": pairs,
        },
        "neighbourhood_agreement": {
            "kept_mean": float(np.mean([a["kept"] for a in agreement])),
            "kept_min": float(np.min([a["kept"] for a in agreement])),
            "chance_mean": float(np.mean([a["chance"] for a in agreement])),
            "pairs": agreement,
        },
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("source", type=Path, help="Nick's tracks.json")
    parser.add_argument("out", type=Path)
    parser.add_argument("--size", type=int, default=20)
    args = parser.parse_args(argv)
    X, y, _, _, _, meta = load(args.source)
    result = {"data": meta, **run(X, y, args.size)}
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "som_sensitivity.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({k: result[k] for k in ("random_init_summary", "neighbourhood_agreement")}, indent=2)[:3000])


if __name__ == "__main__":
    main()
