"""Checks for the MIR components: SOM, genre mapping and audio features."""
import numpy as np
import pandas as pd

from timbrelio.integration import smoke
from timbrelio.integration.contract import validate_coordinates
from timbrelio.mir.audio_features import extract
from timbrelio.mir.genres import PARENT, TOP, check_mapping, top_genre
from timbrelio.mir.som import SOM, som_coordinates


def blobs(n=300, seed=0):
    rng = np.random.default_rng(seed)
    centres = np.array([[0, 0, 0, 0], [8, 0, 0, 0], [0, 8, 0, 0]], float)
    labels = rng.integers(0, 3, n)
    return centres[labels] + rng.normal(0, 0.5, (n, 4)), labels


def test_som_separates_clusters_and_preserves_topology():
    X, y = blobs()
    som = SOM(8, 8).fit(X)
    bmu = som.bmu(X)
    purity = sum(np.bincount(y[bmu == u]).max() for u in np.unique(bmu)) / len(y)
    assert purity > 0.98
    assert som.topographic_error(X) < 0.15
    assert som.quantization_error(X) < 1.5
    assert som.u_matrix().shape == (8, 8)


def test_som_is_deterministic_and_coordinates_are_finite():
    X, _ = blobs()
    a, qa = som_coordinates(X, 6, 6, seed=1)
    b, qb = som_coordinates(X, 6, 6, seed=1)
    assert np.array_equal(a, b) and qa == qb
    assert a.shape == (len(X), 2) and np.isfinite(a).all()


def test_genre_mapping_resolves_roots():
    assert top_genre(["Rap", "Hip-Hop"]) == "Hip-Hop"
    assert top_genre(["Dubstep"]) == "Electronic"
    assert top_genre(["Holiday"]) is None             # neutral tag only
    assert top_genre(["Rap", "Punk"]) is None          # conflicting roots
    assert set(PARENT.values()) == set(TOP)
    records = [{"genres": ["Rap", "Hip-Hop"]}, {"genres": ["Punk", "Rock"]}]
    assert check_mapping(records) == {}


def test_audio_features_on_known_signals():
    sr = 22050
    t = np.arange(2 * sr) / sr
    f = extract(np.sin(2 * np.pi * 440 * t), sr)
    assert f["chroma_mean"].argmax() == 9                 # A
    assert abs(f["centroid_mean"][0] - 440) < 25
    assert abs(f["zcr_mean"][0] - 2 * 440 / sr) < 0.002
    assert f["mfcc_mean"].shape == (20,) and f["contrast_mean"].shape == (7,)
    noise = extract(np.random.default_rng(0).standard_normal(44100), 44100)  # resampled
    assert 4500 < noise["centroid_mean"][0] < 6500
    assert abs(noise["zcr_mean"][0] - 0.5) < 0.05


def test_smoke_bundle_includes_a_valid_som_map(tmp_path):
    X, _ = blobs(120)
    ids = [f"{i:06d}" for i in range(1, 121)]
    feats = pd.DataFrame(X, columns=[f"f{i}" for i in range(4)])
    feats.insert(0, "track_id", ids)
    manifest = pd.DataFrame({"track_id": ids, "audio_path": [f"{i[:3]}/{i}.mp3" for i in ids]})
    feats.to_csv(tmp_path / "f.csv", index=False)
    manifest.to_csv(tmp_path / "m.csv", index=False)
    info = smoke.run({"Conventional": tmp_path / "f.csv"}, tmp_path / "m.csv", tmp_path / "bundle", som_size=5)
    assert "SOM" in info["projections"]
    coords = pd.read_csv(tmp_path / "bundle" / "coordinates.csv", dtype={"track_id": str})
    assert set(coords.projection) >= {"PCA", "SOM"}
    assert not [f for f in validate_coordinates(coords) if f.level == "error"]


def test_derived_genres_are_labelled_as_derived():
    from timbrelio.integration.nick_adapter import attach_derived_genres
    manifest = pd.DataFrame({"track_id": ["000002", "000005"], "genre_tags": ["Rap|Hip-Hop", "Holiday"]})
    out = attach_derived_genres(manifest)
    assert out.genre.tolist()[0] == "Hip-Hop" and out.genre.isna().tolist()[1]
    assert out.genre_source.str.startswith("derived").all()


def test_smoothed_data_histogram_votes():
    from timbrelio.mir.som import smoothed_data_histogram
    X, _ = blobs(200)
    som = SOM(6, 6).fit(X)
    for s in (1, 3, 8):
        density = smoothed_data_histogram(som, X, s)
        assert density.shape == (6, 6) and np.isclose(density.sum(), len(X))   # votes sum to 1 per item
    hits = np.bincount(som.bmu(X), minlength=36).reshape(6, 6)
    assert np.allclose(smoothed_data_histogram(som, X, 1), hits)            # s = 1 is the hit histogram


def test_som_random_init_and_sensitivity_summary():
    import numpy as np
    import pytest
    from timbrelio.mir.som import SOM
    from timbrelio.mir.som_sensitivity import neighbourhood_agreement, run

    rng = np.random.default_rng(1)
    X = np.vstack([rng.normal(c * 5, 0.5, (30, 4)) for c in range(3)])
    y = np.repeat(np.array(["a", "b", "c"]), 30)
    a = SOM(4, 4, init="random", seed=3).fit(X)
    b = SOM(4, 4, init="random", seed=3).fit(X)
    assert np.array_equal(a.W, b.W)  # seeded random initialisation is reproducible
    with pytest.raises(ValueError):
        SOM(4, 4, init="kmeans")
    grid = SOM(4, 4).grid[a.bmu(X)]
    kept, chance = neighbourhood_agreement(grid, grid, np.arange(10))
    assert kept == 1.0 and 0 < chance <= 1
    result = run(X, y, size=4, seeds=(0, 1))
    assert [f["init"] for f in result["fits"]] == ["pca", "random", "random"]
    assert result["random_init_summary"]["genre_purity"]["min"] > 0.9  # well-separated clusters
    assert len(result["assignment_ari"]["pairs"]) == 3
