"""One command from Nick's export to a validated, browser-loadable bundle.

    python -m timbrelio.integration.end_to_end tracks.json WORK_DIR \
        [--fma-tracks fma_metadata/tracks.csv | --derive-genres] [--openl3 openl3.csv] \
        [--browser-src path/to/browser/src] [--audio-root path/to/fma_small] [--seed 42]

Steps (each writes into WORK_DIR and refuses to overwrite earlier output):

1. ``inputs/``     Nick's export -> conventional.csv + manifest.csv (+ rejected.json)
2. ``bundle/``     coordinates.csv + neighbours.csv + run.json (integration smoke run)
3. ``bundle/validation.{json,md}``  end-to-end validation and R1-R7 checklist

Then start the browser on the bundle::

    TIMBRELIO_COORDINATES_PATH=WORK_DIR/bundle/coordinates.csv \
    TIMBRELIO_NEIGHBOURS_PATH=WORK_DIR/bundle/neighbours.csv \
    TIMBRELIO_AUDIO_ROOT=path/to/fma_small streamlit run app.py
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from timbrelio.integration import nick_adapter, smoke, validate


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("source", type=Path)
    parser.add_argument("work", type=Path)
    parser.add_argument("--fma-tracks", type=Path)
    parser.add_argument("--derive-genres", action="store_true",
                        help="without --fma-tracks, derive top-level genres from the FMA tag hierarchy")
    parser.add_argument("--openl3", type=Path, help="OpenL3 feature CSV (track_id + embedding columns)")
    parser.add_argument("--browser-src", type=Path)
    parser.add_argument("--audio-root", type=Path)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args(argv)

    inputs, bundle = args.work / "inputs", args.work / "bundle"
    adapter_args = [str(args.source), str(inputs)]
    if args.fma_tracks:
        adapter_args += ["--fma-tracks", str(args.fma_tracks)]
    elif args.derive_genres:
        adapter_args += ["--derive-genres"]
    nick_adapter.main(adapter_args)

    features = {"Conventional": inputs / "conventional.csv"}
    if args.openl3:
        features["OpenL3"] = args.openl3
    smoke.run(features, inputs / "manifest.csv", bundle, seed=args.seed)

    validate_args = [str(bundle), "--manifest", str(inputs / "manifest.csv"), "--source-json", str(args.source)]
    for name, path in features.items():
        validate_args += ["--features", f"{name}={path}"]
    if args.browser_src:
        validate_args += ["--browser-src", str(args.browser_src)]
    if args.audio_root:
        validate_args += ["--audio-root", str(args.audio_root)]
    return validate.main(validate_args)


if __name__ == "__main__":
    sys.exit(main())
