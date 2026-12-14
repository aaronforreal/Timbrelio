"""SOM vs PCA layout quality with the project's projection settings (Hanif, Objective 3).

Uses the same standardized features, k = 5 and cosine distance as Meet's evaluate.py,
so the numbers can be compared with his docs/evidence/advanced/projection_metrics.csv.

    python scripts/som_layout_metrics.py <work>/inputs/conventional.csv > layout_metrics_k5_cosine.json
"""
import json
import sys

import numpy as np
import pandas as pd
from sklearn.decomposition import PCA
from sklearn.manifold import trustworthiness
from sklearn.neighbors import NearestNeighbors
from sklearn.preprocessing import StandardScaler

from timbrelio.mir.som import som_coordinates


def neighbours(values, k, metric):
    return NearestNeighbors(n_neighbors=k, metric=metric).fit(values).kneighbors(return_distance=False)


def neighbor_overlap(original, projection, k):
    # Same definition as Meet's evaluate.neighbor_overlap.
    a, b = neighbours(original, k, "cosine"), neighbours(projection, k, "euclidean")
    return float(np.mean([len(set(x) & set(y)) / k for x, y in zip(a, b)]))


table = pd.read_csv(sys.argv[1], dtype={"track_id": str})
features = table.drop(columns=[c for c in ("track_id", "title", "genre") if c in table])
X = StandardScaler().fit_transform(features.to_numpy(dtype=float))
out = {"tracks": len(X), "features": X.shape[1], "k": 5, "metric": "cosine"}
pca = PCA(n_components=2, svd_solver="full").fit_transform(X)
out["PCA"] = {"trustworthiness": float(trustworthiness(X, pca, n_neighbors=5, metric="cosine")),
              "neighbor_overlap": neighbor_overlap(X, pca, 5)}
xy, quality = som_coordinates(X, 20, 20, seed=42)
out["SOM 20x20"] = {"trustworthiness": float(trustworthiness(X, xy, n_neighbors=5, metric="cosine")),
                    "neighbor_overlap": neighbor_overlap(X, xy, 5), **quality}
print(json.dumps(out, indent=2))
