"""Run the paired evaluation and prepare a browser bundle plus evidence forms."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler

from timbrelio.choices import recommend
from timbrelio.evaluate import load_features
from timbrelio.handoff import assemble, read_manifest
from timbrelio.report import result_tables
from timbrelio.study import study


EVIDENCE_COLUMNS = {
    "listening.csv": ["representation", "seed_track_id", "neighbour_track_id", "assessment", "observation"],
    "sessions.csv": ["participant", "task", "completed", "seconds", "assistance", "comment"],
    "timings.csv": ["operation", "seconds", "build", "machine", "track_count", "state"],
}
CHOICE_COLUMNS = ["representation", "umap_run", "umap_reason", "hdbscan_run", "hdbscan_reason"]


def fingerprint(path):
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def preflight(conventional, openl3, manifest):
    """Reject unpaired or unusable inputs before any expensive experiment starts."""
    reference = None
    for path in (conventional, openl3):
        metadata, raw, _ = load_features(path)
        if len(raw) < 31:
            raise ValueError("The fixed sensitivity grid requires at least 31 tracks")
        if "genre" not in metadata:
            raise ValueError("Paired evaluation needs a genre column with verified top-level labels")
        labels = metadata.set_index("track_id")[["genre"]].fillna("").sort_index()
        if not labels.genre.ne("").any():
            raise ValueError("At least one verified genre label is needed")
        if reference is not None and not labels.equals(reference):
            raise ValueError("Paired features must have matching track IDs and genres")
        if np.any(np.linalg.norm(StandardScaler().fit_transform(raw), axis=1) == 0):
            raise ValueError("Cosine distance is undefined for a zero standardized track")
        reference = labels
    tracks = read_manifest(manifest)
    if not reference.index.isin(tracks.index).all():
        raise ValueError("Missing manifest rows for one or more study tracks")
    return len(reference)


def evaluate_project(conventional, openl3, manifest, destination, seeds=(42, 43), *, representation_metadata=None):
    """Publish all paired runs atomically; leave observed evidence explicitly pending."""
    if destination.exists():
        raise FileExistsError(destination)
    if (len(seeds) < 2 or len(set(seeds)) != len(seeds)
            or any(type(seed) is not int or not 0 <= seed < 2**32 for seed in seeds)):
        raise ValueError("Provide at least two distinct integer seeds between 0 and 2**32 - 1")
    count = preflight(conventional, openl3, manifest)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as temporary:
        staged = Path(temporary) / "project"
        staged.mkdir()
        suggestions, metric_rows = [], []
        recommendation_errors = {}
        for seed in seeds:
            pair = staged / f"seed-{seed}"
            for name, features in (("Conventional", conventional), ("OpenL3", openl3)):
                study(features, pair / name, name, seed,
                      representation_metadata=(representation_metadata or {}).get(name))
                for group in ("projection", "cluster"):
                    frame = pd.read_csv(pair / name / f"{group}_metrics.csv")
                    frame.insert(0, "representation", name)
                    frame.insert(0, "seed", seed)
                    frame.insert(2, "component", group)
                    metric_rows.append(frame)
            (pair / "evaluation-tables.tex").write_text(result_tables(pair / "Conventional", pair / "OpenL3"))
            # An all-noise density result is a valid experimental outcome. Keep it
            # visible rather than inventing a usable HDBSCAN configuration.
            try:
                decisions = list(recommend(pair / "Conventional", pair / "OpenL3"))
            except ValueError as error:
                if not str(error).startswith("No eligible hdbscan configuration"):
                    raise
                recommendation_errors[str(seed)] = str(error).replace(str(staged), ".")
            else:
                suggestions.extend([[seed, *decision] for decision in decisions])
        pd.concat(metric_rows, ignore_index=True).to_csv(staged / "sensitivity.csv", index=False)
        with (staged / "suggested-choices.csv").open("w", newline="") as target:
            writer = csv.writer(target)
            writer.writerow(["seed", *CHOICE_COLUMNS])
            writer.writerows(suggestions)
        # Baseline k-means is an explicit preview, not an unreviewed final choice.
        primary = staged / f"seed-{seeds[0]}"
        assemble(primary / "Conventional", primary / "OpenL3", manifest, staged / "browser-baseline")
        evidence = staged / "evidence"
        evidence.mkdir()
        for filename, columns in EVIDENCE_COLUMNS.items():
            with (evidence / filename).open("w", newline="") as target:
                csv.writer(target).writerow(columns)
        with (evidence / "choices.csv").open("w", newline="") as target:
            csv.writer(target).writerow(CHOICE_COLUMNS)
        (evidence / "README.md").write_text(
            "# Observed evaluation evidence\n\n"
            "These CSVs contain headers only. They are not completed observations.\n"
            "Review sensitivity.csv and suggested-choices.csv across both seeds; record justified final choices.\n"
            "Use the listening candidates in the selected study and audition each saved pair.\n"
            "Record three tasks for each of 4–6 voluntary classmates, including assistance.\n"
            "Record extraction, startup, filter and selection timings with build, machine and cache state.\n"
            "The browser-baseline bundle is a preview with baseline maps and k-means.\n"
            "Export a final bundle with handoff --choices and the chosen clustering before the study.\n"
            "Keep participant identities and audio out of Git. See docs/evaluation/README.md.\n"
        )
        status = {
            "schema_version": 1, "track_count": count, "seeds": list(seeds),
            "inputs_sha256": {name: fingerprint(path) for name, path in
                              (("conventional", conventional), ("openl3", openl3), ("manifest", manifest))},
            "completed": ["paired_projection_clustering_retrieval_runs", "sensitivity_tables", "baseline_browser_export"],
            "pending": ["review_configuration_choices_across_seeds", "audition_listening_examples",
                        "observe_4_to_6_classmates", "measure_integrated_timings", "finish_and_compile_paper"],
            "recommendation_errors": recommendation_errors,
            "browser_bundle": "browser-baseline", "browser_configuration": "baseline / kmeans (preview)",
        }
        if representation_metadata is not None:
            status["representation_metadata"] = representation_metadata
        (staged / "project.json").write_text(json.dumps(status, indent=2, allow_nan=False) + "\n")
        staged.rename(destination)
    return status


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("conventional", "openl3", "manifest", "destination"):
        parser.add_argument(field, type=Path)
    parser.add_argument("--seeds", nargs="+", type=int, default=[42, 43])
    try:
        status = evaluate_project(**vars(parser.parse_args()))
    except (ValueError, OSError, RuntimeError) as error:
        parser.exit(2, f"Error: {error}\n")
    print(json.dumps(status, indent=2))


if __name__ == "__main__":
    main()
