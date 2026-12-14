"""SOM map in the combined browser bundle (Hanif, Objective 3 PI4)."""
import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from timbrelio.ui.data import read_coordinates
from timbrelio.ui.projection import available_projections, coordinates_for_projection

ROOT = Path(__file__).resolve().parents[2]


def _builder():
    spec = importlib.util.spec_from_file_location("build_real_browser", ROOT / "scripts" / "build_real_browser.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.build


def _study(tmp_path, n=120):
    rng = np.random.default_rng(3)
    ids = [f"{i:06}" for i in range(2, 2 + n)]  # padded IDs, starting at 000002
    values = np.vstack([rng.normal(c * 6, 1, (n // 4, 5)) for c in range(4)])
    features = pd.DataFrame(values, columns=[f"f{j}" for j in range(5)])
    features.insert(0, "track_id", ids)
    features.to_csv(tmp_path / "features.csv", index=False)
    (tmp_path / "study" / "baseline").mkdir(parents=True)
    labels = np.repeat([0, 1, 2, -1], n // 4)
    for name in ("pca", "umap"):
        pd.DataFrame({"track_id": ids, "x": rng.normal(size=n), "y": rng.normal(size=n),
                      "cluster": labels, "genre": "Rock", "title": "t"}).to_csv(
            tmp_path / "study" / "baseline" / f"{name}_hdbscan.csv", index=False)
    pd.DataFrame({"seed_track_id": ids[:2], "rank": 1, "neighbour_track_id": ids[1:3]}).to_csv(
        tmp_path / "study" / "neighbours.csv", index=False)
    pd.DataFrame({"track_id": ids, "artist": "a", "audio_path": [f"000/{i}.mp3" for i in ids]}).to_csv(
        tmp_path / "manifest.csv", index=False)
    return ids, labels


def test_bundle_has_som_map_with_same_ids_and_labels(tmp_path):
    ids, labels = _study(tmp_path)
    summary = _builder()(tmp_path / "features.csv", tmp_path / "study", tmp_path / "manifest.csv",
                         tmp_path / "bundle", som_size=6, seed=42)
    assert summary["projections"] == ["PCA", "UMAP", "SOM"]
    assert 0 <= summary["som"]["topographic_error"] <= 1
    assert json.loads((tmp_path / "bundle" / "bundle.json").read_text()) == summary

    coordinates = read_coordinates(tmp_path / "bundle" / "coordinates.csv")
    assert available_projections(coordinates, representation="Conventional") == ["PCA", "UMAP", "SOM"]
    som = coordinates_for_projection(coordinates, representation="Conventional", projection="SOM")
    pca = coordinates_for_projection(coordinates, representation="Conventional", projection="PCA")
    assert sorted(som.track_id) == ids  # padded IDs survive
    joined = som.set_index("track_id").join(pca.set_index("track_id"), rsuffix="_pca")
    assert (joined.cluster == joined.cluster_pca).all()
    assert (joined.audio_path == joined.audio_path_pca).all()
    assert (joined.hierarchy_1 == joined.hierarchy_1_pca).all()
    # Positions lie on the 6x6 grid (plus the small offset) and differ from PCA.
    assert som.x.between(-0.5, 5.5).all() and som.y.between(-5.5, 0.5).all()
    assert not np.allclose(joined.x, joined.x_pca)


def test_bundle_is_reproducible_and_som_can_be_skipped(tmp_path):
    _study(tmp_path)
    build = _builder()
    args = (tmp_path / "features.csv", tmp_path / "study", tmp_path / "manifest.csv")
    build(*args, tmp_path / "a", som_size=6, seed=7)
    build(*args, tmp_path / "b", som_size=6, seed=7)
    assert (tmp_path / "a" / "coordinates.csv").read_bytes() == (tmp_path / "b" / "coordinates.csv").read_bytes()
    summary = build(*args, tmp_path / "c", som_size=0)
    assert summary["projections"] == ["PCA", "UMAP"]
    assert "SOM" not in set(pd.read_csv(tmp_path / "c" / "coordinates.csv").projection)
    with pytest.raises(FileExistsError):
        build(*args, tmp_path / "a")


def _smoke_bundle(tmp_path):
    """A PCA + SOM bundle written by Hanif's smoke pipeline (the case reported on PR #15)."""
    from timbrelio.integration import smoke

    rng = np.random.default_rng(5)
    ids = [f"{i:06}" for i in range(2, 62)]
    features = pd.DataFrame(rng.normal(size=(len(ids), 6)), columns=[f"f{j}" for j in range(6)])
    features.insert(0, "track_id", ids)
    features.to_csv(tmp_path / "conventional.csv", index=False)
    pd.DataFrame({"track_id": ids, "title": "t", "artist": "a", "genre": "Rock",
                  "audio_path": [f"000/{i}.mp3" for i in ids]}).to_csv(tmp_path / "manifest.csv", index=False)
    smoke.run({"Conventional": tmp_path / "conventional.csv"}, tmp_path / "manifest.csv", tmp_path / "bundle",
              clusters=3, min_cluster_size=5, min_samples=3)
    return tmp_path / "bundle"


def test_smoke_bundle_som_is_listed_by_the_browser(tmp_path):
    pytest.importorskip("sklearn")
    bundle = _smoke_bundle(tmp_path)
    coordinates = read_coordinates(bundle / "coordinates.csv")
    assert "SOM" in set(coordinates.projection)
    assert "SOM" in available_projections(coordinates, representation="Conventional")


def test_som_is_selectable_in_the_streamlit_app(tmp_path, monkeypatch):
    pytest.importorskip("sklearn")
    testing = pytest.importorskip("streamlit.testing.v1")
    bundle = _smoke_bundle(tmp_path)
    monkeypatch.setenv("TIMBRELIO_COORDINATES_PATH", str(bundle / "coordinates.csv"))
    monkeypatch.setenv("TIMBRELIO_NEIGHBOURS_PATH", str(bundle / "neighbours.csv"))
    app = testing.AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
    assert not app.exception
    projection = next(widget for widget in app.radio if widget.label == "Projection")
    assert "SOM" in projection.options
    projection.set_value("SOM").run()
    assert not app.exception
    assert next(widget for widget in app.radio if widget.label == "Projection").value == "SOM"
