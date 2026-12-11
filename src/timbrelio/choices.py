"""Select measured sensitivity settings for a pair of aligned studies."""
import argparse
import csv
from pathlib import Path

import pandas as pd

from timbrelio.report import load_run, metric_table


def select(folder, method, group, criteria):
    import json
    configurations = json.loads((folder / "study.json").read_text())["configurations"]
    frame = metric_table(folder, group, configurations)
    prefix = "umap-" if method == "umap" else "hdb-"
    frame = frame[(frame.method == method) & (frame.run.eq("baseline") | frame.run.str.startswith(prefix))].copy()
    frame = frame.dropna(subset=criteria)
    if frame.empty:
        raise ValueError(f"No eligible {method} configuration in {folder}; inspect the metrics")
    frame["baseline"] = frame.run.eq("baseline")
    ascending = [column == "noise_rate" for column in criteria]
    frame = frame.sort_values(criteria + ["baseline", "run"], ascending=ascending + [False, True])
    winner = frame.iloc[0]
    stats = ", ".join(f"{k.replace('_', ' ')} {winner[k]:.3f}" for k in criteria)
    reason = (f"Selected among {len(frame)} eligible measured configurations by "
              + ", then ".join(("lowest " if k == "noise_rate" else "highest ") + k.replace("_", " ") for k in criteria)
              + f" ({stats}). Exact ties prefer baseline.")
    return winner.run, reason


def recommend(conventional, openl3):
    left, labels, _ = load_run(conventional, "Conventional")
    right, other_labels, _ = load_run(openl3, "OpenL3")
    if left["configurations"] != right["configurations"] or not labels.equals(other_labels):
        raise ValueError("Studies must use the same configurations, track IDs and genres")
    for name, folder in (("Conventional", conventional), ("OpenL3", openl3)):
        umap, map_reason = select(folder, "umap", "projection", ["neighbor_overlap", "trustworthiness"])
        density, cluster_reason = select(folder, "hdbscan", "cluster", ["silhouette", "noise_rate"])
        yield [name, umap, map_reason, density, cluster_reason]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("conventional", "openl3", "output"):
        parser.add_argument(field, type=Path)
    args = parser.parse_args()
    rows = list(recommend(args.conventional, args.openl3))
    with args.output.open("x", newline="") as target:
        writer = csv.writer(target)
        writer.writerow(["representation", "umap_run", "umap_reason", "hdbscan_run", "hdbscan_reason"])
        writer.writerows(rows)


if __name__ == "__main__":
    main()
