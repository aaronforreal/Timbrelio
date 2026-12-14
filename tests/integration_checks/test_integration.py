"""Tests for Hanif's integration and validation package (synthetic data only)."""
from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest

pytest.importorskip("sklearn", reason="integration checks need scikit-learn (analysis extra)")

from timbrelio.integration import nick_adapter, smoke, validate
from timbrelio.integration.contract import (
    CONVENTIONAL_DIMENSIONS,
    cross_stage_ids,
    is_safe_relative_path,
    to_relative_audio_path,
    validate_coordinates,
    validate_neighbours,
)


def nick_record(track_id: str, rng: np.random.Generator) -> dict:
    record = {"track id": track_id, "filepath": f"fma_small\\{track_id[:3]}\\{track_id}.mp3",
              "sample rate": 22050, "title": f"Title {track_id}", "artist": "Artist", "album": "Album",
              "genres": ["Hip-Hop", "Rap"]}
    for group, size in {"mfcc": 20, "centroid": 1, "zcr": 1, "rms": 1, "chroma": 12,
                        "contrast": 7, "rolloff": 1, "bandwidth": 1}.items():
        record[f"{group}_mean"] = rng.normal(size=size).tolist()
        record[f"{group}_std"] = rng.random(size).tolist()
    record.update(tempo=float(rng.uniform(60, 180)), onset_mean=float(rng.random()), onset_std=float(rng.random()))
    return record


@pytest.fixture
def records():
    rng = np.random.default_rng(7)
    return [nick_record(f"{i:06d}", rng) for i in (2, 5, 10, *range(140, 197))]


@pytest.fixture
def pipeline(tmp_path, records):
    source = tmp_path / "tracks.json"
    source.write_text(json.dumps(records))
    nick_adapter.main([str(source), str(tmp_path / "inputs")])
    features = {"Conventional": tmp_path / "inputs" / "conventional.csv"}
    manifest = tmp_path / "inputs" / "manifest.csv"
    smoke.run(features, manifest, tmp_path / "bundle", clusters=3, min_cluster_size=5, min_samples=3)
    return tmp_path, source, features, manifest


def test_adapter_keeps_all_feature_groups_and_padded_ids(records):
    features, manifest, rejected = nick_adapter.convert(records)
    assert rejected == []
    assert features.shape == (len(records), 1 + CONVENTIONAL_DIMENSIONS)
    assert {"chroma_mean_0", "contrast_std_6", "tempo", "onset_std"} <= set(features.columns)
    assert features.track_id.iloc[0] == "000002"
    assert manifest.audio_path.iloc[0] == "000/000002.mp3"
    assert manifest.genre.isna().all() and manifest.genre_tags.iloc[0] == "Hip-Hop|Rap"


def test_adapter_logs_bad_records_without_stopping(records):
    records[1]["chroma_mean"] = [1.0, 2.0]
    records[2]["track id"] = "10"
    features, _, rejected = nick_adapter.convert(records)
    assert len(features) == len(records) - 2
    assert {r["track_id"] for r in rejected} == {"000005", "10"}


def test_ids_survive_csv_round_trip(pipeline):
    tmp_path, *_ = pipeline
    raw = pd.read_csv(tmp_path / "bundle" / "coordinates.csv", dtype={"track_id": str})
    assert raw.track_id.str.len().eq(6).all()


def test_audio_paths_are_normalised_and_checked():
    assert to_relative_audio_path("fma_small\\000\\000002.mp3", "000002") == "000/000002.mp3"
    assert to_relative_audio_path("C:/data/whatever.mp3", "000002") == "000/000002.mp3"
    assert is_safe_relative_path("000/000002.mp3")
    for unsafe in ("C:\\fma\\000002.mp3", "/abs/000002.mp3", "../000002.mp3", "000\\000002.mp3"):
        assert not is_safe_relative_path(unsafe)


def test_end_to_end_bundle_validates_cleanly(pipeline):
    tmp_path, source, features, manifest = pipeline
    summary = validate.validate(tmp_path / "bundle", manifest, features, source_json=source)
    assert summary["counts"]["error"] == 0, summary["findings"]
    status = {item["id"]: item["status"] for item in summary["checklist"]}
    assert status["R5"] == "pass" and status["R7"] == "pass"
    run = json.loads((tmp_path / "bundle" / "run.json").read_text())
    assert run["inputs"]["Conventional"]["sha256"] and run["seed"] == 42


def test_smoke_run_is_reproducible(pipeline):
    tmp_path, _, features, manifest = pipeline
    smoke.run(features, manifest, tmp_path / "again", clusters=3, min_cluster_size=5, min_samples=3)
    first = pd.read_csv(tmp_path / "bundle" / "neighbours.csv", dtype=str)
    second = pd.read_csv(tmp_path / "again" / "neighbours.csv", dtype=str)
    pd.testing.assert_frame_equal(first, second)


def test_smoke_refuses_to_overwrite(pipeline):
    tmp_path, _, features, manifest = pipeline
    with pytest.raises(FileExistsError):
        smoke.run(features, manifest, tmp_path / "bundle")


def test_validator_catches_corrupted_neighbours(pipeline):
    tmp_path, source, features, manifest = pipeline
    path = tmp_path / "bundle" / "neighbours.csv"
    neighbours = pd.read_csv(path, dtype=str)
    shuffled = neighbours.neighbour_track_id.sample(frac=1, random_state=1).to_numpy()
    neighbours["neighbour_track_id"] = shuffled
    neighbours.to_csv(path, index=False)
    summary = validate.validate(tmp_path / "bundle", manifest, features, source_json=source)
    assert summary["counts"]["error"] > 0
    assert {i["id"]: i["status"] for i in summary["checklist"]}["R5"] == "fail"


def test_coordinate_validator_flags_lost_padding_and_mismatched_maps():
    frame = pd.DataFrame({"track_id": ["2", "000005", "000010"], "representation": "Conventional",
                          "projection": ["PCA", "PCA", "UMAP"], "x": 0.0, "y": 0.0})
    messages = " ".join(f.message for f in validate_coordinates(frame) if f.level == "error")
    assert "six-digit" in messages and "same track IDs" in messages


def test_neighbour_validator_flags_self_and_bad_rank():
    frame = pd.DataFrame({"seed_track_id": ["000002", "000002"], "representation": "Conventional",
                          "neighbour_track_id": ["000002", "000005"], "rank": [1, 6], "distance": [0.0, 0.1]})
    messages = " ".join(f.message for f in validate_neighbours(frame) if f.level == "error")
    assert "own neighbour" in messages and "rank" in messages


def test_cross_stage_report_names_dropped_ids():
    findings = cross_stage_ids({"source": {"000002", "000005"}, "features": {"000002"}})
    assert findings[0].level == "warning" and "000005" in findings[0].message


def test_validator_reports_ids_that_lost_padding(pipeline):
    tmp_path, source, features, manifest = pipeline
    path = tmp_path / "bundle" / "neighbours.csv"
    pd.read_csv(path).to_csv(path, index=False)  # no dtype=str: 000002 becomes 2
    summary = validate.validate(tmp_path / "bundle", manifest, features, source_json=source)
    assert any("six-digit" in f["message"] for f in summary["findings"] if f["level"] == "error")


def _r5(summary):
    return next(item for item in summary["checklist"] if item["id"] == "R5")


def test_r5_fails_when_neighbour_lists_are_incomplete(pipeline):
    # Review on PR #15: one neighbour per seed and no feature check must not pass R5.
    tmp_path, source, _, manifest = pipeline
    path = tmp_path / "bundle" / "neighbours.csv"
    neighbours = pd.read_csv(path, dtype=str)
    neighbours[neighbours["rank"].eq("1")].to_csv(path, index=False)
    summary = validate.validate(tmp_path / "bundle", manifest, {}, source_json=source)
    r5 = _r5(summary)
    assert r5["status"] == "fail"
    assert "incomplete neighbour lists" in r5["evidence"]
    assert "recomputed" not in r5["evidence"]
    assert any("fewer than five neighbours" in f["message"] and f["level"] == "error"
               for f in summary["findings"])


def test_r5_without_feature_verification_is_partial_not_pass(pipeline):
    tmp_path, source, _, manifest = pipeline
    summary = validate.validate(tmp_path / "bundle", manifest, {}, source_json=source)
    r5 = _r5(summary)
    assert r5["status"] == "partial"
    assert "not verified in original space" in r5["evidence"]
    assert "recomputed" not in r5["evidence"]
    assert any("not verified in original space" in f["message"] for f in summary["findings"])


def test_r5_passes_only_with_complete_lists_and_original_space_check(pipeline):
    tmp_path, source, features, manifest = pipeline
    r5 = _r5(validate.validate(tmp_path / "bundle", manifest, features, source_json=source))
    assert r5["status"] == "pass"
    assert "5 ranked neighbours for every mapped track in Conventional" in r5["evidence"]
    assert "match recomputed original-space cosine neighbours for 100.0%" in r5["evidence"]


def test_neighbour_validator_marks_short_lists_as_errors():
    frame = pd.DataFrame({"seed_track_id": ["000002"], "representation": ["Conventional"],
                          "neighbour_track_id": ["000005"], "rank": [1], "distance": [0.1]})
    errors = [f.message for f in validate_neighbours(frame) if f.level == "error"]
    assert any("fewer than five neighbours" in m for m in errors)
