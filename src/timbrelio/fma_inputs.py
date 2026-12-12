"""Attach official FMA Small top-level labels and audio paths to paired features."""
import argparse
import tempfile
from pathlib import Path

import pandas as pd

from timbrelio.evaluate import load_features


def audio_manifest(features, tracks):
    """Join conventional IDs to official FMA labels before OpenL3 extraction."""
    description, _, _ = load_features(features)
    ids = pd.Index(description.track_id.astype(str), name="track_id").sort_values()
    metadata = pd.read_csv(tracks, header=[0, 1], index_col=0, dtype=str)
    needed = {("set", "subset"), ("track", "genre_top"), ("track", "title"), ("artist", "name")}
    if not needed.issubset(metadata.columns):
        raise ValueError("Use the official FMA tracks.csv with two header rows")
    metadata.index = metadata.index.map(str).str.zfill(6)
    if not metadata.index.is_unique:
        raise ValueError("FMA metadata must have unique track IDs")
    small = metadata.loc[metadata["set", "subset"].eq("small")]
    if not ids.str.fullmatch(r"[0-9]{6}").all() or not ids.isin(small.index).all():
        raise ValueError("Use six-digit FMA Small track IDs")
    manifest = pd.DataFrame(index=ids)
    for column, key in (("title", ("track", "title")), ("artist", ("artist", "name")),
                        ("genre", ("track", "genre_top"))):
        manifest[column] = small.loc[ids, key].to_numpy()
    manifest["audio_path"] = [f"{track[:3]}/{track}.mp3" for track in ids]
    return manifest


def prepare(conventional, openl3, tracks, destination):
    if destination.exists():
        raise FileExistsError(destination)
    metadata = pd.read_csv(tracks, header=[0, 1], index_col=0, dtype=str)
    metadata.index = metadata.index.map(str).str.zfill(6)
    if not metadata.index.is_unique:
        raise ValueError("FMA metadata must have unique track IDs")
    small = metadata.loc[metadata["set", "subset"].eq("small")]
    reference_ids = None
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        output = Path(tmp) / "inputs"
        output.mkdir()
        for name, source in (("conventional", conventional), ("openl3", openl3)):
            description, values, features = load_features(source)
            ids = pd.Index(description.track_id.astype(str), name="track_id")
            if not ids.str.fullmatch(r"[0-9]{6}").all() or not ids.isin(small.index).all():
                raise ValueError("Use six-digit FMA Small track IDs for both representations")
            if reference_ids is not None and not ids.sort_values().equals(reference_ids):
                raise ValueError("Conventional and OpenL3 IDs must match")
            reference_ids = ids.sort_values()
            rows = small.loc[ids]
            data = pd.DataFrame(values, columns=features, index=ids)
            data.insert(0, "genre", rows["track", "genre_top"].to_numpy())
            data.insert(0, "title", rows["track", "title"].to_numpy())
            data.loc[reference_ids].to_csv(output / f"{name}.csv")
        manifest = pd.DataFrame(index=reference_ids)
        manifest["title"] = small.loc[reference_ids, ("track", "title")].to_numpy()
        manifest["artist"] = small.loc[reference_ids, ("artist", "name")].to_numpy()
        manifest["audio_path"] = [f"{track[:3]}/{track}.mp3" for track in reference_ids]
        manifest.to_csv(output / "manifest.csv")
        output.rename(destination)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("conventional", "openl3", "tracks", "destination"):
        parser.add_argument(field, type=Path)
    prepare(**vars(parser.parse_args()))


if __name__ == "__main__":
    main()
