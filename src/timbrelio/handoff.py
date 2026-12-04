"""Assemble aligned evaluation runs for the multi-representation browser."""
import argparse
import json
import tempfile
from pathlib import Path
from pathlib import PurePosixPath, PureWindowsPath

import numpy as np
import pandas as pd

from timbrelio.report import load_run, ranked_neighbours


def read_manifest(path):
    tracks = pd.read_csv(path, dtype=str, keep_default_na=False)
    if not {"track_id", "audio_path"}.issubset(tracks.columns):
        raise ValueError("Manifest needs track_id and audio_path columns")
    tracks["track_id"] = tracks.track_id.str.strip()
    if tracks.track_id.eq("").any() or tracks.track_id.duplicated().any():
        raise ValueError("Manifest needs unique, nonempty track IDs")
    tracks["audio_path"] = tracks.audio_path.str.strip()
    for value in tracks.audio_path:
        if value and ("\x00" in value or PurePosixPath(value).is_absolute() or PureWindowsPath(value).anchor
                      or ".." in PurePosixPath(value.replace("\\", "/")).parts):
            raise ValueError("Manifest audio paths must stay relative to the audio root")
    return tracks.set_index("track_id")


def assemble(conventional, openl3, manifest, destination, run="baseline", clustering="kmeans", choices=None):
    """Export both projections and their five original-space neighbours per seed."""
    if destination.exists():
        raise FileExistsError(destination)
    if clustering not in ("kmeans", "hdbscan"):
        raise ValueError("Unknown clustering method")
    tracks = read_manifest(manifest)
    maps, neighbours = [], []
    decisions = None
    if choices is not None:
        decisions = pd.read_csv(choices, dtype=str).set_index("representation", verify_integrity=True)
        if set(decisions.index) != {"Conventional", "OpenL3"}:
            raise ValueError("Provide configuration choices for both representations")
    reference = settings = None
    provenance = {}
    for name, folder in (("Conventional", conventional), ("OpenL3", openl3)):
        summary, labels, _ = load_run(folder, name)
        if run not in summary["configurations"]:
            raise ValueError(f"Unknown configured run: {run}")
        if reference is not None and (not labels.equals(reference) or settings != summary["configurations"][run]):
            raise ValueError("Runs must have matching track IDs, genres and settings")
        reference, settings = labels, summary["configurations"][run]
        if not labels.index.isin(tracks.index).all():
            raise ValueError("Missing manifest rows for one or more study tracks")
        map_run = decisions.loc[name, "umap_run"] if decisions is not None else run
        cluster_run = decisions.loc[name, "hdbscan_run"] if decisions is not None and clustering == "hdbscan" else run
        if decisions is not None and (map_run != "baseline" and not str(map_run).startswith("umap-")):
            raise ValueError("UMAP choices must name a UMAP sensitivity run or baseline")
        if decisions is not None and clustering == "hdbscan" and cluster_run != "baseline" and not str(cluster_run).startswith("hdb-"):
            raise ValueError("HDBSCAN choices must name a density sensitivity run or baseline")
        for key in (map_run, cluster_run):
            if key not in summary["configurations"]:
                raise ValueError(f"Unknown configuration: {key}")
        provenance[name] = {"umap_run": map_run, "cluster_run": cluster_run,
                            "umap_settings": summary["configurations"][map_run],
                            "cluster_settings": summary["configurations"][cluster_run]}
        assigned = pd.read_csv(folder / cluster_run / f"pca_{clustering}.csv",
                               dtype={"track_id": str}).set_index("track_id", verify_integrity=True)
        cluster_values = pd.to_numeric(assigned.cluster, errors="coerce")
        if (not assigned.index.sort_values().equals(labels.index) or not np.isfinite(cluster_values).all()
                or not cluster_values.mod(1).eq(0).all() or cluster_values.lt(-1).any()):
            raise ValueError("Incomplete cluster assignments")
        for projection in ("pca", "umap"):
            source = map_run if projection == "umap" else run
            frame = pd.read_csv(folder / source / f"{projection}_{clustering}.csv", dtype={"track_id": str})
            frame = frame.set_index("track_id", verify_integrity=True)
            if not frame.index.sort_values().equals(labels.index) or not np.isfinite(frame[["x", "y"]]).all().all():
                raise ValueError("Invalid coordinates or mismatched track IDs")
            if not frame.reindex(columns=["genre"]).fillna("").sort_index().equals(labels):
                raise ValueError("Map genres must match the study baseline")
            frame["cluster"] = assigned.cluster.reindex(frame.index)
            for column in ("audio_path", "audio_status", "artist", "title"):
                if column in tracks:
                    values = tracks[column].reindex(frame.index).replace("", np.nan)
                    frame[column] = values.combine_first(frame[column]) if column in frame else values
            maps.append(frame.assign(representation=name, projection=projection.upper()).reset_index())
        ranked = ranked_neighbours(folder, name, labels.index)
        neighbours.append(ranked)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        bundle = Path(tmp) / "bundle"
        bundle.mkdir()
        pd.concat(maps).to_csv(bundle / "coordinates.csv", index=False)
        pd.concat(neighbours).to_csv(bundle / "neighbours.csv", index=False)
        (bundle / "configuration.json").write_text(json.dumps({"run": run, "clustering": clustering,
                                                               "representations": provenance}, indent=2))
        bundle.rename(destination)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("conventional", "openl3", "manifest", "destination"):
        parser.add_argument(field, type=Path)
    parser.add_argument("--run", default="baseline")
    parser.add_argument("--clustering", choices=["kmeans", "hdbscan"], default="kmeans")
    parser.add_argument("--choices", type=Path)
    assemble(**vars(parser.parse_args()))


if __name__ == "__main__":
    main()
