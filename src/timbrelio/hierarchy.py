"""Offline nested partitions in standardized feature space, joined by track ID."""
import argparse
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler
from timbrelio.evaluate import load_features


def partition(ids, values, *, depth=3, min_leaf=25, seed=42):
    ids = list(ids)
    values = np.asarray(values, dtype=float)
    if len(set(ids)) != len(ids) or len(ids) != len(values) or not ids:
        raise ValueError('Expected nonempty unique IDs aligned with features')
    if values.ndim != 2 or not np.isfinite(values).all():
        raise ValueError('Expected finite feature matrix')
    if not 1 <= depth <= 8 or min_leaf < 2:
        raise ValueError('Depth must be 1–8 and min_leaf at least 2')
    x = StandardScaler().fit_transform(values)
    paths = np.array(['All'] * len(ids), dtype=object)
    result = pd.DataFrame({'track_id': ids})
    for level in range(1, depth + 1):
        previous = paths.copy()
        for parent in sorted(set(previous)):
            indices = np.flatnonzero(previous == parent)
            if len(indices) < 2 * min_leaf or len(np.unique(x[indices], axis=0)) < 2:
                continue
            labels = KMeans(n_clusters=2, n_init=10, random_state=seed).fit_predict(x[indices])
            if min(np.bincount(labels, minlength=2)) < min_leaf:
                continue
            # Canonical names depend on IDs, not arbitrary k-means label ordering.
            groups = sorted((indices[labels == label] for label in (0, 1)), key=lambda g: min(ids[i] for i in g))
            for number, group in enumerate(groups, 1):
                paths[group] = f'{parent}/{number}'
        result[f'hierarchy_{level}'] = paths.copy()
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('features', type=Path); p.add_argument('coordinates', type=Path); p.add_argument('output', type=Path)
    p.add_argument('--representation', required=True); p.add_argument('--seed', type=int, default=42)
    a = p.parse_args()
    meta, x, _ = load_features(a.features)
    tree = partition(meta.track_id, x, seed=a.seed)
    maps = pd.read_csv(a.coordinates, dtype={'track_id': str})
    target = maps.representation.eq(a.representation)
    if not set(maps.loc[target, 'track_id']).issubset(set(tree.track_id)):
        raise ValueError('Map IDs missing from features')
    lookup = tree.set_index('track_id')
    for col in tree.columns[1:]:
        maps.loc[target, col] = maps.loc[target, 'track_id'].map(lookup[col])
    maps.to_csv(a.output, index=False, mode='x')

if __name__ == '__main__': main()
