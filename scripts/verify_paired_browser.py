"""Measure an audio_project bundle on real files with Streamlit's server test runner."""
import argparse
import csv
import json
import os
import platform
import subprocess
import tempfile
from pathlib import Path
from time import perf_counter

import pandas as pd
from streamlit.testing.v1 import AppTest

from timbrelio.evaluate import load_features
from timbrelio.hierarchy import partition
from timbrelio.project import EVIDENCE_COLUMNS, fingerprint
from timbrelio.report import load_run, ranked_neighbours


ROOT = Path(__file__).resolve().parents[1]


def prepare_bundle(run, bundle, seed):
    """Add representation-specific drilldown paths without modifying the source run."""
    source = run / "evaluation/browser-baseline"
    maps = pd.read_csv(source / "coordinates.csv", dtype={"track_id": str})
    ranks = pd.read_csv(source / "neighbours.csv", dtype=str)
    trees = []
    scores = {}
    for name in ("Conventional", "OpenL3"):
        folder = run / f"evaluation/seed-{seed}" / name
        summary, labels, scores[name] = load_run(folder, name)
        features = run / "prepared" / f"{name.lower()}.csv"
        if fingerprint(features) != summary["features_sha256"]:
            raise ValueError(f"{name} feature file has changed")
        metadata, values, _ = load_features(features)
        ids = set(metadata.track_id)
        if ids != set(labels.index):
            raise ValueError(f"{name} track IDs differ from the study")
        for projection in ("PCA", "UMAP"):
            rows = maps.loc[(maps.representation == name) & (maps.projection == projection)]
            if set(rows.track_id) != ids or len(rows) != len(ids):
                raise ValueError(f"Incomplete {name} {projection} map")
        expected = ranked_neighbours(folder, name, labels.index)
        keys = ["seed_track_id", "rank", "neighbour_track_id"]
        actual = ranks.loc[ranks.representation == name, keys].astype(str)
        if sorted(actual.itertuples(index=False, name=None)) != sorted(
            expected[keys].astype(str).itertuples(index=False, name=None)
        ):
            raise ValueError(f"{name} browser ranks differ from the study")
        trees.append(partition(metadata.track_id, values, seed=seed).assign(representation=name))
    paired = pd.DataFrame(scores).dropna()
    if paired.empty:
        raise ValueError("No shared eligible seeds")
    maps = maps.merge(pd.concat(trees), on=["representation", "track_id"], how="left",
                      validate="many_to_one")
    if maps.hierarchy_1.isna().any():
        raise ValueError("Missing hierarchy for a mapped track")
    bundle.mkdir()
    maps.to_csv(bundle / "coordinates.csv", index=False)
    (bundle / "neighbours.csv").write_bytes((source / "neighbours.csv").read_bytes())
    (bundle / "configuration.json").write_bytes((source / "configuration.json").read_bytes())
    return maps, ranks, paired


def check(run, audio_root, output, repeats):
    workflow = json.loads((run / "workflow.json").read_text())
    project = json.loads((run / "evaluation/project.json").read_text())
    extraction = json.loads((run / "embeddings/extraction.json").read_text())
    count = project["track_count"]
    if workflow["paired_tracks"] != count or extraction["successful_tracks"] != count:
        raise ValueError("Inconsistent cohort counts")
    bundle = output / "browser"
    maps, ranks, paired = prepare_bundle(run, bundle, project["seeds"][0])
    if maps.track_id.nunique() != count or len(maps) != count * 4 or len(ranks) != count * 10:
        raise ValueError("Expected four maps and two top-five lists per track")
    os.environ.update(TIMBRELIO_COORDINATES_PATH=str(bundle / "coordinates.csv"),
                      TIMBRELIO_NEIGHBOURS_PATH=str(bundle / "neighbours.csv"),
                      TIMBRELIO_AUDIO_ROOT=str(audio_root))
    os.environ.pop("TIMBRELIO_OPENL3_NEIGHBOURS_PATH", None)
    build = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    machine = f"{platform.system()} {platform.machine()}"
    state = f"cache hits {extraction['cache_hits']} of {extraction['requested_tracks']}"
    measurements = [["extraction", extraction["runtime_seconds"], build, machine,
                     extraction["requested_tracks"], state]]
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60)

    def render(operation=None):
        start = perf_counter()
        app.run()
        elapsed = perf_counter() - start
        if app.exception or not app.get("plotly_chart"):
            raise RuntimeError(f"Map render failed: {app.exception}")
        if operation:
            cache = "first AppTest render" if operation == "startup" else "warm AppTest"
            measurements.append([operation, elapsed, build, machine, count, cache])

    render("startup")
    seeds = sorted(paired.index)
    if repeats > len(seeds):
        raise ValueError("More repetitions than eligible seeds")
    for track in seeds[:repeats]:
        genre = next(widget for widget in app.multiselect if widget.label == "Genres")
        genre.set_value(["Rock"])
        render("filter")
        next(button for button in app.button if button.label == "Reset filters").click()
        render()
        app.session_state["selected_track_id"] = track
        render("selection")
        if app.session_state["selected_track_id"] != track or len(app.get("audio")) != 6:
            raise RuntimeError(f"Expected a playable seed and five neighbours for {track}")
    for name in ("Conventional", "OpenL3"):
        app.selectbox(key="map_representation").set_value(name)
        render()
        selected = ranks[(ranks.seed_track_id == track) & (ranks.representation == name)]
        expected = [f"RANK {row.rank} · {row.neighbour_track_id}"
                    for row in selected.sort_values("rank").itertuples()]
        for projection in ("PCA", "UMAP"):
            app.radio(key="map_projection").set_value(projection)
            render()
            observed = [c.value for c in app.caption if c.value.startswith("RANK ")]
            if observed != expected or len(app.get("audio")) != 6:
                raise RuntimeError(f"Unexpected playback rows for {name} / {projection}")
    app.radio(key="neighbour-view").set_value("Compare Conventional / OpenL3")
    render()
    if len(app.get("audio")) != 11:
        raise RuntimeError("Expected comparison playback controls for all eleven clips")
    with (output / "timings.csv").open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(EVIDENCE_COLUMNS["timings.csv"])
        writer.writerows(measurements)
    summary = {"build": build, "tracks": count, "common_seeds": len(paired),
               "precision_at_5": paired.mean().to_dict(), "seeds": project["seeds"],
               "inputs_sha256": project["inputs_sha256"], "cache": state,
               "selection_ids": seeds[:repeats], "cluster_overlay": "baseline k-means",
               "scope": "Streamlit server reruns with injected selection and audio controls"}
    (output / "verification.json").write_text(json.dumps(summary, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("run", "audio_root", "output"):
        parser.add_argument(field, type=Path)
    parser.add_argument("--repeats", type=int, default=5)
    args = parser.parse_args()
    if args.output.exists() or args.repeats < 1:
        parser.error("Use a new output directory and at least one repetition")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.output.parent) as tmp:
        staged = Path(tmp) / "validated"
        staged.mkdir()
        check(args.run.resolve(), args.audio_root.resolve(), staged, args.repeats)
        staged.rename(args.output)
