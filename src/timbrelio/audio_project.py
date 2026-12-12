"""Run Meet's paired evaluation starting with conventional features and FMA audio."""
from __future__ import annotations

import argparse
import json
import tempfile
from pathlib import Path

import pandas as pd

from timbrelio.embeddings import EmbeddingConfig, extract, sha256
from timbrelio.evaluate import load_features
from timbrelio.fma_inputs import audio_manifest, prepare
from timbrelio.nick_features import convert
from timbrelio.project import evaluate_project


def run(conventional, tracks, audio_root, destination, cache, *, seeds=(42, 43),
        config=EmbeddingConfig(), backend=None):
    """Extract OpenL3, align the valid cohort, then compare both representations."""
    if destination.exists():
        raise FileExistsError(destination)
    config.validate()
    if (len(seeds) < 2 or len(set(seeds)) != len(seeds)
            or any(type(seed) is not int or not 0 <= seed < 2**32 for seed in seeds)):
        raise ValueError("Provide at least two distinct integer seeds between 0 and 2**32 - 1")
    if cache.resolve().is_relative_to(destination.resolve()):
        raise ValueError("Keep the resumable cache outside the output destination")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as temporary:
        staged = Path(temporary) / "audio-project"
        staged.mkdir()
        source = conventional
        if conventional.suffix.lower() == ".json":
            source = staged / "conventional-source.csv"
            convert(json.loads(conventional.read_text())).to_csv(source, index=False)
        metadata, _, _ = load_features(source)
        if len(metadata) < 31:
            raise ValueError("The fixed sensitivity grid requires at least 31 conventional tracks")
        requested = audio_manifest(source, tracks)
        manifest = staged / "requested-manifest.csv"
        requested.to_csv(manifest)
        extraction = extract(manifest, audio_root, staged / "embeddings", cache, config, backend=backend)
        if extraction["successful_tracks"] < 31:
            raise ValueError(f"Only {extraction['successful_tracks']} valid audio tracks remain; need at least 31. "
                             "Cached vectors are retained. Run timbrelio.embeddings separately for the per-track log.")
        learned = staged / "embeddings/features.csv"
        ids = pd.read_csv(learned, usecols=["track_id"], dtype=str).track_id
        conventional_rows = pd.read_csv(source, dtype={"track_id": str})
        conventional_rows["track_id"] = conventional_rows.track_id.str.strip()
        aligned = staged / "conventional-valid.csv"
        conventional_rows[conventional_rows.track_id.isin(ids)].to_csv(aligned, index=False)
        requested.loc[~requested.index.isin(ids)].to_csv(staged / "excluded-tracks.csv")
        prepare(aligned, learned, tracks, staged / "prepared")
        provenance = {"OpenL3": {"config": extraction["config"], "model": extraction["model"],
                                 "requested_tracks": extraction["requested_tracks"],
                                 "successful_tracks": extraction["successful_tracks"],
                                 "skipped_tracks": extraction["skipped_tracks"]}}
        prepared = staged / "prepared"
        status = evaluate_project(prepared / "conventional.csv", prepared / "openl3.csv", prepared / "manifest.csv",
                                  staged / "evaluation", seeds=seeds, representation_metadata=provenance)
        summary = {"schema_version": 1, "requested_tracks": len(requested),
                   "paired_tracks": extraction["successful_tracks"], "excluded_tracks": extraction["skipped_tracks"],
                   "conventional_sha256": sha256(conventional), "fma_metadata_sha256": sha256(tracks),
                   "evaluation": "evaluation", "extraction": "embeddings/extraction.json",
                   "pending": status["pending"]}
        (staged / "workflow.json").write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n")
        staged.rename(destination)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("conventional", "tracks", "audio_root", "destination", "cache"):
        parser.add_argument(field, type=Path)
    parser.add_argument("--seeds", nargs="+", type=int, default=[42, 43])
    parser.add_argument("--batch-size", type=int, default=32)
    args = vars(parser.parse_args())
    args["config"] = EmbeddingConfig(batch_size=args.pop("batch_size"))
    try:
        print(json.dumps(run(**args), indent=2))
    except (OSError, ValueError, RuntimeError) as error:
        parser.exit(2, f"Error: {error}\n")


if __name__ == "__main__":
    main()
