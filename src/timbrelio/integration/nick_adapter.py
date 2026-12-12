"""Convert Nick's ``tracks.json`` export into the shared feature table and audio manifest.

Why this exists (integration issues I-02, I-03 and I-04 in docs/integration/integration-issues.md):

* Nick's export stores all ten conventional feature groups, but the earlier adapter
  read only MFCC, centroid, ZCR and RMS (46 of 91 values). This adapter keeps all 91.
* ``filepath`` is a Windows path that includes the dataset folder
  (``fma_small\\000\\000002.mp3``). The browser needs ``000/000002.mp3`` relative to
  ``TIMBRELIO_AUDIO_ROOT``.
* ``genres`` holds FMA genre *tags*, not the eight balanced top-level genres used as
  reference labels. Top-level genres are joined from the official FMA ``tracks.csv``
  when it is supplied; otherwise ``genre`` is left blank and the tags are kept in
  ``genre_tags`` for display only.

Usage::

    python -m timbrelio.integration.nick_adapter tracks.json out_dir [--fma-tracks fma_metadata/tracks.csv]

Writes ``out_dir/conventional.csv`` and ``out_dir/manifest.csv``. Existing outputs are
never overwritten.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from timbrelio.integration.contract import (
    CONVENTIONAL_DIMENSIONS,
    FMA_ID_PATTERN,
    NICK_FEATURE_GROUPS,
    NICK_SCALAR_FEATURES,
    to_relative_audio_path,
)


def feature_columns() -> list[str]:
    columns = []
    for group, size in NICK_FEATURE_GROUPS.items():
        for stat in ("mean", "std"):
            columns += [f"{group}_{stat}_{i}" for i in range(size)]
    return columns + list(NICK_SCALAR_FEATURES)


def convert(records: list[dict]) -> tuple[pd.DataFrame, pd.DataFrame, list[dict]]:
    """Return (features, manifest, rejected). Invalid records are logged, not fatal."""
    columns = feature_columns()
    features, manifest, rejected, seen = [], [], [], set()
    for position, record in enumerate(records):
        track = str(record.get("track id", "")).strip()
        try:
            if not FMA_ID_PATTERN.match(track):
                raise ValueError(f"track id {track!r} is not a six-digit FMA ID")
            if track in seen:
                raise ValueError("duplicate track id")
            values = []
            for group, size in NICK_FEATURE_GROUPS.items():
                for stat in ("mean", "std"):
                    array = np.asarray(record[f"{group}_{stat}"], dtype=float).reshape(-1)
                    if array.shape != (size,):
                        raise ValueError(f"{group}_{stat} has {array.size} values, expected {size}")
                    values.extend(array)
            for name in NICK_SCALAR_FEATURES:
                values.append(float(np.asarray(record[name], dtype=float).reshape(-1)[0]))
            values = np.asarray(values)
            if values.shape != (CONVENTIONAL_DIMENSIONS,) or not np.isfinite(values).all():
                raise ValueError("missing or non-finite feature values")
        except (KeyError, TypeError, ValueError) as exc:
            rejected.append({"position": position, "track_id": track, "reason": str(exc)})
            continue
        seen.add(track)
        features.append([track, *values])
        tags = record.get("genres") or []
        manifest.append({
            "track_id": track,
            "title": record.get("title"),
            "artist": record.get("artist"),
            "album": record.get("album"),
            "genre": None,
            "genre_tags": "|".join(str(t) for t in tags),
            "audio_path": to_relative_audio_path(str(record.get("filepath", "")), track),
            "audio_status": "unverified",
        })
    feature_frame = pd.DataFrame(features, columns=["track_id", *columns])
    manifest_frame = pd.DataFrame(manifest)
    return feature_frame, manifest_frame, rejected


def attach_official_genres(manifest: pd.DataFrame, tracks_csv: Path) -> pd.DataFrame:
    """Join FMA ``track.genre_top`` by exact six-digit ID (the reference label for evaluation)."""
    metadata = pd.read_csv(tracks_csv, header=[0, 1], index_col=0, dtype=str)
    metadata.index = metadata.index.map(str).str.zfill(6)
    top = metadata[("track", "genre_top")]
    joined = manifest.copy()
    joined["genre"] = joined.track_id.map(top)
    return joined


def attach_derived_genres(manifest: pd.DataFrame) -> pd.DataFrame:
    """Fill ``genre`` from the FMA tag hierarchy when the official tracks.csv is unavailable.

    Each sub-genre tag maps to its FMA root (``timbrelio.mir.genres``). Tracks whose tags
    name no single root keep a blank genre. ``genre_source`` records where labels came from
    so the validator never reports derived labels as the official ones.
    """
    from timbrelio.mir.genres import top_genre

    derived = manifest.copy()
    tags = derived.genre_tags.fillna("").astype(str).str.split("|")
    derived["genre"] = [top_genre([t for t in row if t]) for row in tags]
    derived["genre_source"] = "derived from FMA tag hierarchy"
    return derived


def write(features: pd.DataFrame, manifest: pd.DataFrame, rejected: list[dict], destination: Path) -> None:
    destination.mkdir(parents=True, exist_ok=True)
    for name in ("conventional.csv", "manifest.csv", "rejected.json"):
        if (destination / name).exists():
            raise FileExistsError(destination / name)
    features.to_csv(destination / "conventional.csv", index=False)
    manifest.to_csv(destination / "manifest.csv", index=False)
    (destination / "rejected.json").write_text(json.dumps(rejected, indent=2))


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("source", type=Path, help="Nick's tracks.json")
    parser.add_argument("destination", type=Path)
    parser.add_argument("--fma-tracks", type=Path, help="official fma_metadata/tracks.csv for top-level genres")
    parser.add_argument("--derive-genres", action="store_true",
                        help="without --fma-tracks, derive top-level genres from the FMA tag hierarchy")
    args = parser.parse_args(argv)
    features, manifest, rejected = convert(json.loads(args.source.read_text(encoding="utf-8")))
    if args.fma_tracks:
        manifest = attach_official_genres(manifest, args.fma_tracks)
        manifest["genre_source"] = "official tracks.csv"
    elif args.derive_genres:
        manifest = attach_derived_genres(manifest)
    write(features, manifest, rejected, args.destination)
    print(f"{len(features)} tracks x {features.shape[1] - 1} features; {len(rejected)} rejected -> {args.destination}")


if __name__ == "__main__":
    main()
