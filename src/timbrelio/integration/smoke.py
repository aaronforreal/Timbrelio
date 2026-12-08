"""Integration smoke run: shared feature tables -> browser-loadable bundle.

This exercises every hand-off (features -> standardize -> projections -> clusters ->
original-space neighbours -> browser CSVs) on real inputs, so integration problems
surface before the final evaluation runs. It is deliberately small and uses the
same methods and defaults as ``timbrelio.evaluate`` (seeded PCA/UMAP, k-means with
k=8, HDBSCAN 15/5, cosine 5-NN on standardized features). It also saves a third map,
``SOM``: each track placed at its best-matching unit of a 20x20 self-organizing map
(``timbrelio.mir.som``), with a small seeded offset inside the unit.

It is NOT the evaluation of record. The final maps, clusters and neighbours come
from Meet's ``timbrelio.project`` / ``timbrelio.handoff`` runs; this module only
proves the pieces fit together and gives the browser a real-data bundle to load.

Usage::

    python -m timbrelio.integration.smoke out_dir \
        --features Conventional=inputs/conventional.csv \
        [--features OpenL3=inputs/openl3.csv] \
        --manifest inputs/manifest.csv [--seed 42]

UMAP is used when ``umap-learn`` is installed; otherwise only PCA maps are written
and run.json records that UMAP was skipped. HDBSCAN uses the ``hdbscan`` package when
installed and scikit-learn's implementation otherwise.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import tempfile
import time
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.neighbors import NearestNeighbors
from sklearn.preprocessing import StandardScaler

from timbrelio.integration.contract import NEIGHBOUR_COUNT, read_table
from timbrelio.mir.som import som_coordinates


def _version(package: str) -> str | None:
    try:
        return version(package)
    except PackageNotFoundError:
        return None


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def load_feature_table(path: Path) -> tuple[list[str], np.ndarray]:
    frame = read_table(path)
    names = [c for c in frame.columns if c not in ("track_id", "title", "genre")]
    values = frame[names].apply(pd.to_numeric, errors="raise").to_numpy(dtype=float)
    return frame.track_id.str.strip().tolist(), values


def align(tables: dict[str, tuple[list[str], np.ndarray]]):
    """Keep only IDs present in every representation, in one sorted order."""
    common = sorted(set.intersection(*(set(ids) for ids, _ in tables.values())))
    aligned, excluded = {}, {}
    for name, (ids, values) in tables.items():
        position = {t: i for i, t in enumerate(ids)}
        aligned[name] = values[[position[t] for t in common]]
        excluded[name] = sorted(set(ids) - set(common))
    return common, aligned, excluded


def _hdbscan(min_cluster_size: int, min_samples: int):
    try:
        import hdbscan
        return hdbscan.HDBSCAN(min_cluster_size=min_cluster_size, min_samples=min_samples, core_dist_n_jobs=1), "hdbscan"
    except ImportError:
        from sklearn.cluster import HDBSCAN
        return HDBSCAN(min_cluster_size=min_cluster_size, min_samples=min_samples, copy=True), "scikit-learn"


def run(features: dict[str, Path], manifest_path: Path, destination: Path, seed: int = 42,
        clusters: int = 8, min_cluster_size: int = 15, min_samples: int = 5, umap_neighbors: int = 15,
        umap_min_dist: float = 0.1, map_clustering: str = "kmeans", som_size: int = 20) -> dict:
    if destination.exists():
        raise FileExistsError(destination)
    manifest = read_table(manifest_path).set_index("track_id")
    tables = {name: load_feature_table(path) for name, path in features.items()}
    ids, aligned, excluded = align(tables)
    try:
        import umap  # noqa: F401
        has_umap = True
    except ImportError:
        has_umap = False

    maps, neighbours, metrics = [], [], {}
    for name, raw in aligned.items():
        values = StandardScaler().fit_transform(raw)
        timings, coords = {}, {}
        start = time.perf_counter()
        coords["PCA"] = PCA(n_components=2, svd_solver="full", random_state=seed).fit_transform(values)
        timings["pca_seconds"] = time.perf_counter() - start
        if has_umap:
            import umap
            start = time.perf_counter()
            coords["UMAP"] = umap.UMAP(n_components=2, n_neighbors=umap_neighbors, min_dist=umap_min_dist,
                                       metric="cosine", random_state=seed, n_jobs=1).fit_transform(values)
            timings["umap_seconds"] = time.perf_counter() - start
        if som_size:
            start = time.perf_counter()
            coords["SOM"], som_quality = som_coordinates(values, som_size, som_size, seed=seed)
            timings["som_seconds"] = time.perf_counter() - start
        start = time.perf_counter()
        kmeans = KMeans(n_clusters=clusters, random_state=seed, n_init=10).fit_predict(values)
        timings["kmeans_seconds"] = time.perf_counter() - start
        model, hdb_impl = _hdbscan(min_cluster_size, min_samples)
        start = time.perf_counter()
        density = model.fit_predict(values)
        timings["hdbscan_seconds"] = time.perf_counter() - start
        labels = {"kmeans": kmeans, "hdbscan": density}[map_clustering]

        start = time.perf_counter()
        nn = NearestNeighbors(n_neighbors=NEIGHBOUR_COUNT, metric="cosine", algorithm="brute").fit(values)
        distance, index = nn.kneighbors()  # X=None excludes each track itself
        timings["neighbour_seconds"] = time.perf_counter() - start

        for projection, xy in coords.items():
            frame = pd.DataFrame({"track_id": ids, "representation": name, "projection": projection,
                                  "x": xy[:, 0], "y": xy[:, 1], "cluster": labels})
            for column in ("title", "artist", "genre", "audio_path", "audio_status"):
                if column in manifest:
                    frame[column] = manifest[column].reindex(ids).to_numpy()
            maps.append(frame)
        neighbours.append(pd.DataFrame({
            "seed_track_id": np.repeat(ids, NEIGHBOUR_COUNT),
            "representation": name,
            "neighbour_track_id": np.asarray(ids)[index.reshape(-1)],
            "rank": np.tile(np.arange(1, NEIGHBOUR_COUNT + 1), len(ids)),
            "distance": distance.reshape(-1),
        }))
        metrics[name] = {"dimensions": int(raw.shape[1]), "timings": timings,
                         "kmeans_clusters": int(len(set(kmeans))),
                         "hdbscan_clusters": int(len(set(density) - {-1})),
                         "hdbscan_noise_rate": float(np.mean(density == -1)),
                         "hdbscan_implementation": hdb_impl}
        if som_size:
            metrics[name]["som"] = som_quality

    run_info = {
        "purpose": "integration smoke run (not the evaluation of record)",
        "seed": seed,
        "config": {"clusters": clusters, "min_cluster_size": min_cluster_size, "min_samples": min_samples,
                   "umap_neighbors": umap_neighbors, "umap_min_dist": umap_min_dist,
                   "map_cluster_labels": map_clustering, "neighbour_metric": "cosine, standardized original space",
                   "som_grid": f"{som_size}x{som_size}" if som_size else None},
        "projections": (["PCA", "UMAP"] if has_umap else ["PCA"]) + (["SOM"] if som_size else []),
        "umap_skipped": not has_umap,
        "track_count": len(ids),
        "excluded_by_alignment": {k: len(v) for k, v in excluded.items()},
        "inputs": {name: {"path": path.name, "sha256": sha256(path)} for name, path in features.items()}
                  | {"manifest": {"path": manifest_path.name, "sha256": sha256(manifest_path)}},
        "versions": {"python": platform.python_version(),
                     **{p: _version(p) for p in ("numpy", "pandas", "scikit-learn", "umap-learn", "hdbscan")}},
        "representations": metrics,
    }
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        bundle = Path(tmp) / "bundle"
        bundle.mkdir()
        pd.concat(maps).to_csv(bundle / "coordinates.csv", index=False)
        pd.concat(neighbours).to_csv(bundle / "neighbours.csv", index=False, float_format="%.6f")
        (bundle / "run.json").write_text(json.dumps(run_info, indent=2))
        bundle.rename(destination)
    return run_info


def _pair(text: str) -> tuple[str, Path]:
    name, _, path = text.partition("=")
    if not path:
        raise argparse.ArgumentTypeError("use NAME=path, e.g. Conventional=inputs/conventional.csv")
    return name, Path(path)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--features", type=_pair, action="append", required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--map-clustering", choices=["kmeans", "hdbscan"], default="kmeans")
    parser.add_argument("--som-size", type=int, default=20, help="SOM grid side; 0 skips the SOM map")
    args = parser.parse_args(argv)
    info = run(dict(args.features), args.manifest, args.destination, seed=args.seed,
               map_clustering=args.map_clustering, som_size=args.som_size)
    print(json.dumps({k: info[k] for k in ("track_count", "projections", "umap_skipped")}))


if __name__ == "__main__":
    main()
