"""Shared data contract for every Timbrelio hand-off.

Every artifact that moves between components is a UTF-8 CSV (or JSON for run
metadata) keyed by ``track_id``. The rules below are the single place where
the hand-off format is written down in code; ``docs/integration/data-contract.md``
describes the same rules for people.

Validators never raise on bad data. They return a list of :class:`Finding`
objects so that the end-to-end validator can report every problem at once.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path, PurePosixPath, PureWindowsPath

import numpy as np
import pandas as pd

FMA_ID_PATTERN = re.compile(r"^[0-9]{6}$")
FMA_SMALL_TRACKS = 8000
REPRESENTATIONS = ("Conventional", "OpenL3")
PROJECTIONS = ("PCA", "UMAP", "SOM")
NEIGHBOUR_COUNT = 5

# Nick's export: feature group -> number of values per statistic.
NICK_FEATURE_GROUPS = {
    "mfcc": 20,
    "centroid": 1,
    "zcr": 1,
    "rms": 1,
    "chroma": 12,
    "contrast": 7,
    "rolloff": 1,
    "bandwidth": 1,
}
NICK_SCALAR_FEATURES = ("tempo", "onset_mean", "onset_std")
CONVENTIONAL_DIMENSIONS = sum(2 * n for n in NICK_FEATURE_GROUPS.values()) + len(NICK_SCALAR_FEATURES)  # 91

FEATURE_METADATA = ("track_id", "title", "genre")
MANIFEST_COLUMNS = ("track_id", "title", "artist", "album", "genre", "genre_tags", "audio_path", "audio_status")
COORDINATE_COLUMNS = ("track_id", "representation", "projection", "x", "y")
COORDINATE_OPTIONAL = ("title", "artist", "genre", "cluster", "audio_path", "audio_status")
NEIGHBOUR_COLUMNS = ("seed_track_id", "representation", "neighbour_track_id", "rank")
NEIGHBOUR_METRICS = ("distance", "similarity")


@dataclass(frozen=True)
class Finding:
    level: str  # "error" blocks integration, "warning" needs a decision, "info" is evidence
    artifact: str
    message: str

    def as_row(self) -> dict:
        return {"level": self.level, "artifact": self.artifact, "message": self.message}


def read_table(path: Path) -> pd.DataFrame:
    """Read a hand-off CSV with every ID column kept as text (preserves ``000002``)."""
    return pd.read_csv(
        path,
        dtype={"track_id": str, "seed_track_id": str, "neighbour_track_id": str},
        keep_default_na=False,
        na_values=[""],
    )


def is_safe_relative_path(value: str) -> bool:
    if not value or "\x00" in value or "\\" in value:
        return False
    if PurePosixPath(value).is_absolute() or PureWindowsPath(value).anchor:
        return False
    return ".." not in PurePosixPath(value).parts


def to_relative_audio_path(filepath: str, track_id: str) -> str:
    """Normalise ``fma_small\\000\\000002.mp3`` (Windows, root-prefixed) to ``000/000002.mp3``."""
    parts = [p for p in filepath.replace("\\", "/").split("/") if p and p != "."]
    if parts and parts[0].lower().startswith("fma_"):
        parts = parts[1:]
    candidate = "/".join(parts)
    expected = f"{track_id[:3]}/{track_id}.mp3"
    return candidate if candidate == expected else expected


def _id_findings(ids: pd.Series, artifact: str, column: str, fma: bool) -> list[Finding]:
    findings = []
    missing = ids.isna() | ids.astype(str).str.strip().eq("")
    if missing.any():
        findings.append(Finding("error", artifact, f"{int(missing.sum())} empty {column} values"))
    present = ids[~missing].astype(str)
    if fma:
        bad = ~present.str.fullmatch(FMA_ID_PATTERN.pattern)
        if bad.any():
            sample = ", ".join(present[bad].head(3))
            findings.append(Finding("error", artifact,
                                    f"{int(bad.sum())} {column} values are not six-digit FMA IDs (e.g. {sample}); "
                                    "IDs must be read and written as text"))
    return findings


def validate_features(frame: pd.DataFrame, artifact: str = "features", fma: bool = True,
                      expected_dimensions: int | None = None) -> list[Finding]:
    findings = []
    if "track_id" not in frame:
        return [Finding("error", artifact, "missing track_id column")]
    findings += _id_findings(frame.track_id, artifact, "track_id", fma)
    if frame.track_id.duplicated().any():
        findings.append(Finding("error", artifact, f"{int(frame.track_id.duplicated().sum())} duplicate track IDs"))
    names = [c for c in frame.columns if c not in FEATURE_METADATA]
    if expected_dimensions is not None and len(names) != expected_dimensions:
        findings.append(Finding("error", artifact, f"expected {expected_dimensions} feature columns, found {len(names)}"))
    values = frame[names].apply(pd.to_numeric, errors="coerce").to_numpy(dtype=float)
    nonfinite = ~np.isfinite(values)
    if nonfinite.any():
        findings.append(Finding("error", artifact, f"{int(nonfinite.any(axis=1).sum())} tracks have missing or non-finite features"))
    if len(values) > 1:
        constant = [n for n, s in zip(names, np.nanstd(values, axis=0)) if s == 0]
        if constant:
            findings.append(Finding("warning", artifact, f"constant feature columns: {', '.join(constant[:5])}"))
    findings.append(Finding("info", artifact, f"{len(frame)} tracks x {len(names)} features"))
    return findings


def validate_manifest(frame: pd.DataFrame, artifact: str = "manifest") -> list[Finding]:
    findings = []
    absent = [c for c in ("track_id", "audio_path") if c not in frame]
    if absent:
        return [Finding("error", artifact, f"missing columns: {', '.join(absent)}")]
    findings += _id_findings(frame.track_id, artifact, "track_id", fma=True)
    if frame.track_id.duplicated().any():
        findings.append(Finding("error", artifact, "duplicate track IDs"))
    paths = frame.audio_path.fillna("").astype(str)
    unsafe = ~paths.map(is_safe_relative_path)
    if unsafe.any():
        findings.append(Finding("error", artifact,
                                f"{int(unsafe.sum())} audio paths are absolute, Windows-style or escape the audio root "
                                f"(e.g. {paths[unsafe].iloc[0]!r})"))
    if "genre" in frame:
        unknown = frame.genre.isna() | frame.genre.astype(str).str.strip().eq("")
        if unknown.all():
            findings.append(Finding("warning", artifact,
                                    "no top-level genre labels; join the official FMA tracks.csv before evaluation"))
        elif unknown.any():
            findings.append(Finding("warning", artifact, f"{int(unknown.sum())} tracks have no top-level genre"))
    return findings


def validate_coordinates(frame: pd.DataFrame, artifact: str = "coordinates.csv") -> list[Finding]:
    findings = []
    absent = [c for c in COORDINATE_COLUMNS if c not in frame]
    if absent:
        return [Finding("error", artifact, f"missing columns: {', '.join(absent)}")]
    findings += _id_findings(frame.track_id, artifact, "track_id", fma=True)
    bad_rep = ~frame.representation.isin(REPRESENTATIONS)
    if bad_rep.any():
        findings.append(Finding("error", artifact, f"unknown representations: {sorted(set(frame.representation[bad_rep]))}"))
    bad_proj = ~frame.projection.isin(PROJECTIONS)
    if bad_proj.any():
        findings.append(Finding("error", artifact, f"unknown projections: {sorted(set(frame.projection[bad_proj].astype(str)))}"))
    dup = frame.duplicated(["representation", "projection", "track_id"])
    if dup.any():
        findings.append(Finding("error", artifact, f"{int(dup.sum())} duplicate track IDs within a representation/projection"))
    xy = frame[["x", "y"]].apply(pd.to_numeric, errors="coerce").to_numpy(dtype=float)
    if not np.isfinite(xy).all():
        findings.append(Finding("error", artifact, "non-finite x/y coordinates"))
    if "cluster" in frame:
        cluster = pd.to_numeric(frame.cluster, errors="coerce")
        if cluster.isna().any() or not cluster.mod(1).eq(0).all() or cluster.lt(-1).any():
            findings.append(Finding("error", artifact, "cluster labels must be whole numbers >= -1 (-1 = noise)"))
    if "audio_path" in frame:
        paths = frame.audio_path.dropna().astype(str)
        unsafe = ~paths.map(is_safe_relative_path)
        if unsafe.any():
            findings.append(Finding("error", artifact, f"{int(unsafe.sum())} unsafe audio paths"))
    groups = frame.groupby(["representation", "projection"]).track_id.apply(lambda s: frozenset(s))
    if len(set(groups)) > 1:
        findings.append(Finding("error", artifact, "maps do not contain the same track IDs; every map must cover the same tracks"))
    for (rep, proj), ids in groups.items():
        findings.append(Finding("info", artifact, f"{rep}/{proj}: {len(ids)} tracks"))
    return findings


def validate_neighbours(frame: pd.DataFrame, coordinates: pd.DataFrame | None = None,
                        features: dict[str, tuple[list[str], np.ndarray]] | None = None,
                        artifact: str = "neighbours.csv") -> list[Finding]:
    findings = []
    absent = [c for c in NEIGHBOUR_COLUMNS if c not in frame]
    if absent:
        return [Finding("error", artifact, f"missing columns: {', '.join(absent)}")]
    metrics = [c for c in NEIGHBOUR_METRICS if c in frame]
    if len(metrics) != 1:
        findings.append(Finding("error", artifact, "provide exactly one of distance or similarity"))
    findings += _id_findings(frame.seed_track_id, artifact, "seed_track_id", fma=True)
    findings += _id_findings(frame.neighbour_track_id, artifact, "neighbour_track_id", fma=True)
    rank = pd.to_numeric(frame["rank"], errors="coerce")
    if rank.isna().any() or not rank.between(1, NEIGHBOUR_COUNT).all() or not rank.mod(1).eq(0).all():
        findings.append(Finding("error", artifact, "rank must be a whole number from 1 to 5"))
    if frame.seed_track_id.eq(frame.neighbour_track_id).any():
        findings.append(Finding("error", artifact, "a seed is listed as its own neighbour"))
    keys = ["representation", "seed_track_id"]
    if frame.duplicated(keys + ["rank"]).any() or frame.duplicated(keys + ["neighbour_track_id"]).any():
        findings.append(Finding("error", artifact, "duplicate ranks or neighbours for a seed"))
    sizes = frame.groupby(keys).size()
    short = sizes.lt(NEIGHBOUR_COUNT)
    if short.any():
        findings.append(Finding("error", artifact, f"{int(short.sum())} seeds have fewer than five neighbours"))
    if coordinates is not None:
        for rep, part in frame.groupby("representation"):
            on_map = set(coordinates.loc[coordinates.representation.eq(rep), "track_id"])
            if not on_map:
                findings.append(Finding("error", artifact, f"{rep} neighbours have no matching map"))
                continue
            seeds = set(part.seed_track_id)
            missing_seeds = on_map - seeds
            off_map = (set(part.neighbour_track_id) | seeds) - on_map
            if missing_seeds:
                findings.append(Finding("error", artifact, f"{rep}: {len(missing_seeds)} mapped tracks have no neighbour list"))
            if off_map:
                findings.append(Finding("error", artifact, f"{rep}: {len(off_map)} neighbour/seed IDs are not on the map"))
    if features and metrics == ["distance"]:
        findings += _check_original_space(frame, features, artifact)
    checked = set(features or {}) if metrics == ["distance"] else set()
    for rep in sorted(set(frame.representation) - checked):
        reason = ("no feature table was supplied" if metrics == ["distance"]
                  else "saved scores are similarities, so cosine distances were not recomputed")
        findings.append(Finding("warning", artifact,
                                f"{rep}: neighbours not verified in original space ({reason})"))
    return findings


def _check_original_space(frame: pd.DataFrame, features: dict[str, tuple[list[str], np.ndarray]],
                          artifact: str, sample: int = 200) -> list[Finding]:
    """Recompute cosine neighbours in standardized original space for a sample of seeds (R5)."""
    from sklearn.neighbors import NearestNeighbors
    from sklearn.preprocessing import StandardScaler

    findings = []
    for rep, (ids, raw) in features.items():
        part = frame[frame.representation.eq(rep)]
        if part.empty:
            continue
        values = StandardScaler().fit_transform(raw)
        position = {t: i for i, t in enumerate(ids)}
        seeds = sorted(set(part.seed_track_id))
        rng = np.random.default_rng(0)
        chosen = rng.choice(seeds, size=min(sample, len(seeds)), replace=False)
        model = NearestNeighbors(n_neighbors=NEIGHBOUR_COUNT + 1, metric="cosine", algorithm="brute").fit(values)
        rows = [position[s] for s in chosen if s in position]
        if not rows:
            findings.append(Finding("error", artifact,
                                    f"{rep}: no saved seed ID matches a feature-table ID, so neighbours cannot be checked"))
            continue
        _, idx = model.kneighbors(values[rows])
        agree = 0
        for seed_row, found in zip(rows, idx):
            expected = set([ids[j] for j in found if j != seed_row][:NEIGHBOUR_COUNT])
            saved = set(part.loc[part.seed_track_id.eq(ids[seed_row]), "neighbour_track_id"])
            agree += len(expected & saved) / NEIGHBOUR_COUNT
        rate = agree / max(len(rows), 1)
        level = "info" if rate >= 0.99 else "error"
        findings.append(Finding(level, artifact,
                                f"{rep}: saved neighbours match recomputed original-space cosine neighbours for "
                                f"{rate:.1%} of {len(rows)} sampled seeds"))
    return findings


def cross_stage_ids(stages: dict[str, set[str]]) -> list[Finding]:
    """Report how track IDs survive each pipeline stage (Objective 2, PI2)."""
    findings = []
    names = list(stages)
    for before, after in zip(names, names[1:]):
        lost = stages[before] - stages[after]
        gained = stages[after] - stages[before]
        if gained:
            findings.append(Finding("error", f"{before} -> {after}", f"{len(gained)} IDs appear that were not in {before}"))
        if lost:
            sample = ", ".join(sorted(lost)[:6])
            findings.append(Finding("warning", f"{before} -> {after}", f"{len(lost)} IDs dropped ({sample})"))
        if not lost and not gained:
            findings.append(Finding("info", f"{before} -> {after}", f"all {len(stages[after])} IDs preserved"))
    return findings
