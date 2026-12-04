"""Generate ISMIR-ready results tables from two aligned study runs."""
import argparse
import json
from pathlib import Path

import pandas as pd
import numpy as np


def load_run(folder, expected):
    summary = json.loads((folder / "study.json").read_text())
    if summary["representation"] != expected:
        raise ValueError(f"Expected a {expected} study in {folder}")
    scores = pd.read_csv(folder / "retrieval_by_seed.csv", dtype={"track_id": str}).set_index("track_id")
    baseline = pd.read_csv(folder / "baseline/pca_kmeans.csv", dtype={"track_id": str})
    if baseline.track_id.isna().any() or baseline.track_id.duplicated().any():
        raise ValueError("Baseline track IDs must be present and unique")
    labels = baseline.set_index("track_id").reindex(columns=["genre"]).fillna("").sort_index()
    if not scores.index.is_unique or not scores.index.isin(labels.index).all():
        raise ValueError("Retrieval scores must identify unique tracks in the baseline")
    values = pd.to_numeric(scores.precision_at_5, errors="coerce")
    if not np.isfinite(values).all() or not values.between(0, 1).all():
        raise ValueError("Precision@5 scores must be finite numbers between zero and one")
    scores["precision_at_5"] = values
    return summary, labels, scores.precision_at_5


def metric_table(folder, group, configurations):
    """Validate every expected method/run before recommending or reporting results."""
    methods = {"projection": {"pca", "umap"}, "cluster": {"kmeans", "hdbscan"}}[group]
    bounds = ({"trustworthiness": (0, 1), "neighbor_overlap": (0, 1)} if group == "projection"
              else {"silhouette": (-1, 1), "adjusted_rand_index": (-1, 1), "noise_rate": (0, 1)})
    frame = pd.read_csv(folder / f"{group}_metrics.csv")
    required = {"run", "method", "runtime_seconds", *bounds}
    if not required.issubset(frame.columns):
        raise ValueError(f"Missing columns in {group} metrics")
    expected = {(run, method) for run in configurations for method in methods}
    actual = list(zip(frame.run, frame.method))
    if len(actual) != len(set(actual)) or set(actual) != expected:
        raise ValueError(f"{group} metrics need exactly one row per configured run and method")
    for column, (low, high) in {**bounds, "runtime_seconds": (0, float("inf"))}.items():
        numeric = pd.to_numeric(frame[column], errors="coerce")
        nullable = column in {"silhouette", "adjusted_rand_index"}
        present = numeric.notna()
        invalid_missing = ~present & (frame[column].notna() | (not nullable))
        if invalid_missing.any() or not np.isfinite(numeric[present]).all() or not numeric[present].between(low, high).all():
            raise ValueError(f"Invalid {column} in {group} metrics")
        frame[column] = numeric
    return frame


def ranked_neighbours(folder, representation, track_ids):
    """Read a complete original-space top five, retaining exact string IDs."""
    ranked = pd.read_csv(folder / "neighbours.csv", dtype={"seed_track_id": str, "neighbour_track_id": str})
    required = {"seed_track_id", "representation", "neighbour_track_id", "rank", "distance"}
    if not required.issubset(ranked.columns) or "similarity" in ranked:
        raise ValueError(f"Invalid top-five columns for {representation}")
    ranks = pd.to_numeric(ranked["rank"], errors="coerce")
    distances = pd.to_numeric(ranked.distance, errors="coerce")
    ranked["rank"], ranked["distance"] = ranks, distances
    groups = ranked.groupby("seed_track_id")
    if (not ranked.representation.eq(representation).all() or ranked.seed_track_id.isna().any()
            or not groups.size().index.equals(track_ids.sort_values())
            or not groups["rank"].apply(lambda values: sorted(values) == [1, 2, 3, 4, 5]).all()
            or not groups.neighbour_track_id.nunique().eq(5).all()
            or not ranked.neighbour_track_id.isin(track_ids).all()
            or ranked.seed_track_id.eq(ranked.neighbour_track_id).any()
            or not np.isfinite(distances).all() or not distances.between(0, 2).all()):
        raise ValueError(f"Invalid top-five results for {representation}")
    ranked["rank"] = ranks.astype(int)
    return ranked


def format_metric(value):
    return f"{value:.3f}" if pd.notna(value) else "--"


def result_tables(conventional, openl3):
    folders = {"Conventional": conventional, "OpenL3": openl3}
    runs = [load_run(folder, name) for name, folder in folders.items()]
    (left, labels, scores), (right, other_labels, other_scores) = runs
    if left["configurations"] != right["configurations"] or not labels.equals(other_labels):
        raise ValueError("Paired reporting requires matching configurations, track IDs and genres")
    common = scores.index.intersection(other_scores.index)
    tables = []
    def table(caption, headers, rows):
        tables.extend([r"\begin{table*}[t]", r"\centering",
                       r"\begin{tabular}{" + "l" * len(headers) + "}",
                       " & ".join(headers) + r" \\ \hline"])
        tables.extend(" & ".join(row) + r" \\" for row in rows)
        tables.extend([r"\end{tabular}", r"\caption{" + caption + "}", r"\end{table*}"])
    table("Genre agreement on the same eligible seeds in both representations.",
          ["Representation", "Tracks", "Eligible seeds", "Precision@5"],
          [[name, str(len(labels)), str(len(common)), format_metric(series.loc[common].mean())]
           for name, series in zip(folders, (scores, other_scores))])
    for group, columns, headings in [
        ("projection", ["trustworthiness", "neighbor_overlap", "runtime_seconds"],
         ["Trustworthiness", "Overlap", "Fit time (s)"]),
        ("cluster", ["silhouette", "adjusted_rand_index", "noise_rate", "runtime_seconds"],
         ["Silhouette", "ARI", "Noise rate", "Fit time (s)"]),
    ]:
        rows = []
        for name, folder in folders.items():
            summary = left if name == "Conventional" else right
            frame = metric_table(folder, group, summary["configurations"])
            for _, row in frame[frame.run == "baseline"].iterrows():
                method = row["method"]
                if method not in ("pca", "umap", "kmeans", "hdbscan"):
                    raise ValueError("Unknown baseline method")
                rows.append([name, method.upper(), *[format_metric(row[c]) for c in columns]])
        table(f"Baseline {group} results. Dashes indicate undefined metrics.",
              ["Representation", "Method", *headings], rows)
    return "\n".join(tables) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("conventional", "openl3", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    content = result_tables(args.conventional, args.openl3)
    with args.output.open("x") as output:
        output.write(content)


if __name__ == "__main__":
    main()
