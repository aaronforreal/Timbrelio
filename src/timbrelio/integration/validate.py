"""End-to-end validation of an integrated Timbrelio bundle (Objective 2).

Checks, in one run:

1. every hand-off artifact against the shared data contract;
2. that track IDs and metadata survive each stage (source export -> feature table ->
   manifest -> maps -> neighbours);
3. that saved neighbours really are original-space cosine neighbours (R5);
4. that the browser's own loaders (``timbrelio.ui`` on the browser branch) accept the
   bundle, switch projections and return five neighbours for sampled seeds (R6);
5. that audio paths resolve beneath an audio root when one is given;
6. the R1-R7 requirement checklist, marking each item pass / partial / fail / manual.

Usage::

    python -m timbrelio.integration.validate BUNDLE_DIR \
        --manifest inputs/manifest.csv \
        --features Conventional=inputs/conventional.csv \
        [--source-json tracks.json] [--browser-src ../browser/src] \
        [--audio-root /path/to/fma_small] [--output validation]

Writes ``validation.json`` and ``validation.md`` into ``--output`` (default: BUNDLE_DIR).
Exit code is 1 when any error-level finding exists.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import textwrap
from pathlib import Path

import pandas as pd

from timbrelio.integration.contract import (
    FMA_SMALL_TRACKS,
    NEIGHBOUR_COUNT,
    Finding,
    cross_stage_ids,
    read_table,
    validate_coordinates,
    validate_features,
    validate_manifest,
    validate_neighbours,
)
from timbrelio.integration.smoke import load_feature_table

BROWSER_PROBE = textwrap.dedent(
    """
    import json, sys, time
    from pathlib import Path
    from timbrelio.ui.data import read_coordinates
    from timbrelio.ui.neighbours import read_neighbours, index_neighbours, neighbours_for_seed
    from timbrelio.ui.projection import active_representation, available_projections, coordinates_for_projection

    bundle = Path(sys.argv[1]); seeds = int(sys.argv[2])
    out = {"errors": []}
    start = time.perf_counter()
    coords = read_coordinates(bundle / "coordinates.csv")
    out["coordinates_load_seconds"] = time.perf_counter() - start
    start = time.perf_counter()
    neigh = index_neighbours(read_neighbours(bundle / "neighbours.csv"))
    out["neighbours_load_seconds"] = time.perf_counter() - start
    out["representations"] = {}
    rep = active_representation(coords)
    out["default_representation"] = rep
    for representation in sorted(set(coords["representation"])):
        projections = available_projections(coords, representation=representation)
        info = {"projections": projections, "tracks": {}}
        for projection in projections:
            view = coordinates_for_projection(coords, representation=representation, projection=projection)
            info["tracks"][projection] = int(len(view))
        view = coordinates_for_projection(coords, representation=representation, projection=projections[0])
        ids = sorted(view["track_id"].astype(str))
        step = max(1, len(ids) // seeds)
        sample = ids[::step][:seeds]
        counts, padded, worst = [], True, 0.0
        for seed in sample:
            t = time.perf_counter()
            results = neighbours_for_seed(neigh, view, seed_track_id=seed, representation=representation)
            worst = max(worst, time.perf_counter() - t)
            counts.append(len(results))
            padded &= all(len(r.track_id) == 6 for r in results) and all(r.on_map for r in results)
        info["sampled_seeds"] = len(sample)
        info["seeds_with_five"] = sum(c == 5 for c in counts)
        info["ids_padded_and_on_map"] = bool(padded)
        info["max_lookup_seconds"] = worst
        info["seed_example"] = sample[0] if sample else None
        out["representations"][representation] = info
    print(json.dumps(out))
    """
)


def browser_probe(bundle: Path, browser_src: Path, seeds: int = 50) -> tuple[dict | None, list[Finding]]:
    """Run the real browser loaders in a separate interpreter so their package does not clash with ours."""
    env = dict(os.environ, PYTHONPATH=str(browser_src.resolve()))
    result = subprocess.run([sys.executable, "-c", BROWSER_PROBE, str(bundle.resolve()), str(seeds)],
                            capture_output=True, text=True, env=env, timeout=600)
    if result.returncode != 0:
        tail = result.stderr.strip().splitlines()[-1:] or ["unknown error"]
        return None, [Finding("error", "browser loaders", f"browser could not load the bundle: {tail[0]}")]
    data = json.loads(result.stdout.strip().splitlines()[-1])
    findings = [Finding("info", "browser loaders",
                        f"coordinates loaded in {data['coordinates_load_seconds']:.2f}s, "
                        f"neighbours in {data['neighbours_load_seconds']:.2f}s")]
    for rep, info in data["representations"].items():
        ok = info["seeds_with_five"] == info["sampled_seeds"] and info["ids_padded_and_on_map"]
        findings.append(Finding("info" if ok else "error", "browser loaders",
                                f"{rep}: projections {info['projections']}; {info['seeds_with_five']}/"
                                f"{info['sampled_seeds']} sampled seeds return five on-map neighbours with "
                                f"padded IDs; slowest lookup {info['max_lookup_seconds'] * 1000:.0f} ms"))
    return data, findings


def audio_findings(coordinates: pd.DataFrame, audio_root: Path | None) -> list[Finding]:
    if "audio_path" not in coordinates:
        return [Finding("warning", "audio", "coordinates carry no audio_path; playback will be disabled")]
    paths = coordinates.drop_duplicates("track_id").audio_path.dropna().astype(str)
    if audio_root is None:
        return [Finding("warning", "audio", f"{len(paths)} relative audio paths not checked; pass --audio-root")]
    missing = [p for p in paths if not (audio_root / p).is_file()]
    level = "info" if not missing else "warning"
    return [Finding(level, "audio", f"{len(paths) - len(missing)}/{len(paths)} audio files found under the audio root"
                    + (f"; missing e.g. {missing[0]}" if missing else ""))]


def retrieval_status(findings: list[Finding], neighbours: pd.DataFrame,
                     coordinates: pd.DataFrame) -> tuple[str, str]:
    """R5 status and evidence that state only the checks that actually ran.

    pass    every mapped track has exactly five ranked neighbours per representation, and
            every representation was verified against recomputed original-space neighbours
    partial lists are complete, but at least one representation was not verified
    fail    any neighbour error, an incomplete list, or a failed original-space check
    """
    neighbour_errors = [f for f in findings if f.level == "error" and "neighbours" in f.artifact]
    reps = sorted(set(neighbours.representation)) if "representation" in neighbours else []
    if not reps:
        return "fail", "no neighbour lists were saved"
    sizes = neighbours.groupby(["representation", "seed_track_id"]).size()
    complete = []
    for rep in reps:
        mapped = set(coordinates.loc[coordinates.representation.eq(rep), "track_id"])
        counts = sizes.loc[rep] if rep in sizes.index.get_level_values(0) else pd.Series(dtype=int)
        if mapped and set(counts.index) >= mapped and counts.reindex(sorted(mapped)).eq(NEIGHBOUR_COUNT).all():
            complete.append(rep)
    incomplete = [rep for rep in reps if rep not in complete]
    verified = {}
    for f in findings:
        if f.artifact.startswith("neighbours") and "match recomputed original-space" in f.message:
            verified[f.message.split(":", 1)[0]] = (f.level, f.message.split(": ", 1)[1])
    parts = []
    if complete:
        parts.append(f"{NEIGHBOUR_COUNT} ranked neighbours for every mapped track in {', '.join(complete)}")
    if incomplete:
        parts.append(f"incomplete neighbour lists in {', '.join(incomplete)}")
    for rep in reps:
        if rep in verified:
            parts.append(f"{rep}: {verified[rep][1]}")
        else:
            parts.append(f"{rep}: not verified in original space")
    evidence = "; ".join(parts)
    failed_check = any(level == "error" for level, _ in verified.values())
    if neighbour_errors or incomplete or failed_check:
        return "fail", evidence
    if set(verified) != set(reps):
        return "partial", evidence
    return "pass", evidence


def checklist(findings: list[Finding], coordinates: pd.DataFrame, run_info: dict, probe: dict | None,
              manifest: pd.DataFrame, track_count: int, neighbours: pd.DataFrame | None = None) -> list[dict]:
    def errors(*artifacts):
        return any(f.level == "error" and any(a in f.artifact for a in artifacts) for f in findings)

    reps = sorted(set(coordinates.representation))
    projections = sorted(set(coordinates.projection))
    has_genre = "genre" in manifest and manifest.genre.notna().any()
    derived = has_genre and "genre_source" in manifest and manifest.genre_source.astype(str).str.startswith("derived").any()
    items = []

    def add(rid, status, evidence):
        items.append({"id": rid, "status": status, "evidence": evidence})

    add("R1", "fail" if errors("features", "manifest") else ("pass" if has_genre and not derived and track_count >= FMA_SMALL_TRACKS * 0.99 else "partial"),
        f"{track_count} of {FMA_SMALL_TRACKS} FMA Small tracks with aligned IDs"
        + ("" if has_genre and not derived else
           "; top-level genres derived from the FMA tag hierarchy, official tracks.csv not yet joined" if derived else
           "; official top-level genres not yet joined"))
    add("R2", "pass" if {"Conventional", "OpenL3"} <= set(reps) else "partial",
        f"representations present: {', '.join(reps)}")
    add("R3", "pass" if {"PCA", "UMAP"} <= set(projections) and len(reps) == 2 and not errors("coordinates") else "partial",
        f"projections saved: {', '.join(projections)} for {', '.join(reps)}; seed {run_info.get('seed', 'unknown')}")
    add("R4", "partial", "k-means and HDBSCAN fitted in the run; evaluation metrics are recorded by Meet's evaluate/project runs")
    if neighbours is None:
        add("R5", "fail" if errors("neighbours") else "partial",
            "neighbour lists not supplied to the checklist; completeness and original-space checks not reported")
    else:
        add("R5", *retrieval_status(findings, neighbours, coordinates))
    if probe is None:
        add("R6", "manual", "browser loaders not run (pass --browser-src); zoom/playback need a manual session")
    else:
        add("R6", "fail" if errors("browser") else "partial",
            "browser loaders accept the bundle, switch projections and return neighbours; "
            "zoom, filtering and audio playback still need a manual session")
    add("R7", "pass" if run_info.get("versions") and run_info.get("inputs") else "partial",
        "run.json records seed, configuration, package versions and input SHA-256")
    return items


def to_markdown(summary: dict) -> str:
    lines = ["# Integration validation result", "",
             f"Bundle: `{summary['bundle']}`", "", f"Errors: **{summary['counts']['error']}**, "
             f"warnings: **{summary['counts']['warning']}**", "", "## Requirement checklist", "",
             "| ID | Status | Evidence |", "|---|---|---|"]
    lines += [f"| {i['id']} | {i['status']} | {i['evidence']} |" for i in summary["checklist"]]
    lines += ["", "## Findings", "", "| Level | Artifact | Finding |", "|---|---|---|"]
    order = {"error": 0, "warning": 1, "info": 2}
    for f in sorted(summary["findings"], key=lambda f: order[f["level"]]):
        lines.append(f"| {f['level']} | {f['artifact']} | {f['message']} |")
    return "\n".join(lines) + "\n"


def validate(bundle: Path, manifest_path: Path, features: dict[str, Path], source_json: Path | None = None,
             browser_src: Path | None = None, audio_root: Path | None = None) -> dict:
    findings: list[Finding] = []
    coordinates = read_table(bundle / "coordinates.csv")
    neighbours = read_table(bundle / "neighbours.csv")
    manifest = read_table(manifest_path)
    run_info = json.loads((bundle / "run.json").read_text()) if (bundle / "run.json").exists() else {}

    stages: dict[str, set[str]] = {}
    if source_json is not None:
        stages["source export"] = {str(r.get("track id", "")).strip() for r in json.loads(source_json.read_text(encoding="utf-8"))}
    loaded = {}
    for name, path in features.items():
        frame = read_table(path)
        findings += validate_features(frame, artifact=f"features/{name}")
        loaded[name] = load_feature_table(path)
        stages[f"{name} features"] = set(loaded[name][0])
    findings += validate_manifest(manifest)
    stages["manifest"] = set(manifest.track_id)
    findings += validate_coordinates(coordinates)
    for (rep, proj), part in coordinates.groupby(["representation", "projection"]):
        stages[f"{rep}/{proj} map"] = set(part.track_id)
    findings += validate_neighbours(neighbours, coordinates, features=loaded)
    for rep, part in neighbours.groupby("representation"):
        stages[f"{rep} neighbours"] = set(part.seed_track_id)
    findings += cross_stage_ids(stages)

    if {"title", "track_id"} <= set(coordinates.columns) and "title" in manifest:
        joined = coordinates.drop_duplicates("track_id").set_index("track_id").title
        expected = manifest.set_index("track_id").title.reindex(joined.index)
        mismatch = (joined.fillna("") != expected.fillna("")).sum()
        findings.append(Finding("error" if mismatch else "info", "metadata",
                                f"{mismatch} titles differ between map and manifest" if mismatch
                                else "titles match the manifest for every mapped track"))

    probe = None
    if browser_src is not None:
        probe, extra = browser_probe(bundle, browser_src)
        findings += extra
    findings += audio_findings(coordinates, audio_root)

    track_count = len(set(coordinates.track_id))
    summary = {
        "bundle": str(bundle),
        "counts": {level: sum(f.level == level for f in findings) for level in ("error", "warning", "info")},
        "checklist": checklist(findings, coordinates, run_info, probe, manifest, track_count, neighbours),
        "findings": [f.as_row() for f in findings],
        "browser_probe": probe,
        "run": {k: run_info.get(k) for k in ("seed", "projections", "umap_skipped", "track_count", "versions")},
    }
    return summary


def _pair(text: str) -> tuple[str, Path]:
    name, _, path = text.partition("=")
    if not path:
        raise argparse.ArgumentTypeError("use NAME=path")
    return name, Path(path)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--features", type=_pair, action="append", default=[])
    parser.add_argument("--source-json", type=Path)
    parser.add_argument("--browser-src", type=Path)
    parser.add_argument("--audio-root", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    summary = validate(args.bundle, args.manifest, dict(args.features), args.source_json, args.browser_src,
                       args.audio_root)
    output = args.output or args.bundle
    output.mkdir(parents=True, exist_ok=True)
    (output / "validation.json").write_text(json.dumps(summary, indent=2))
    (output / "validation.md").write_text(to_markdown(summary))
    print(to_markdown(summary))
    return 1 if summary["counts"]["error"] else 0


if __name__ == "__main__":
    sys.exit(main())
