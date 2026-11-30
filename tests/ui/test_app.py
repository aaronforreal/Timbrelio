import json
import wave

from streamlit.testing.v1 import AppTest
import pytest


def write_wav(path):
    with wave.open(str(path), "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(8_000)
        audio.writeframes(b"\x00\x00" * 80)


def test_app_starts_with_bundled_coordinates(monkeypatch):
    monkeypatch.delenv("TIMBRELIO_COORDINATES_PATH", raising=False)

    app = AppTest.from_file("app.py", default_timeout=15).run()

    assert not app.exception
    assert app.radio[0].label == "Colour points by"
    assert app.radio[0].value == "Genre"
    assert app.selectbox[0].label == "Representation"
    assert app.selectbox[0].value == "Conventional"
    assert [widget.label for widget in app.multiselect] == ["Genres", "Clusters"]
    assert len(app.get("plotly_chart")) == 1


def test_app_switches_map_colour_mode(monkeypatch):
    monkeypatch.delenv("TIMBRELIO_COORDINATES_PATH", raising=False)
    app = AppTest.from_file("app.py", default_timeout=15).run()

    app.radio[0].set_value("Cluster").run()

    assert not app.exception
    assert app.radio[0].value == "Cluster"
    assert len(app.get("plotly_chart")) == 1


def test_app_switches_between_saved_projections(monkeypatch):
    monkeypatch.delenv("TIMBRELIO_COORDINATES_PATH", raising=False)
    app = AppTest.from_file("app.py", default_timeout=15).run()

    app.radio(key="map_projection").set_value("PCA").run()

    assert not app.exception
    assert app.radio(key="map_projection").value == "PCA"
    assert app.session_state["map_projection"] == "PCA"
    assert len(app.get("plotly_chart")) == 1


def test_app_reports_invalid_artifact(monkeypatch, tmp_path):
    invalid_artifact = tmp_path / "invalid.csv"
    invalid_artifact.write_text("track_id,x\nTRK-1,1\n", encoding="utf-8")
    monkeypatch.setenv("TIMBRELIO_COORDINATES_PATH", str(invalid_artifact))

    app = AppTest.from_file("app.py", default_timeout=15).run()

    assert not app.exception
    assert app.error[0].value == "The coordinate map could not be loaded."


def test_app_explains_empty_artifact(monkeypatch, tmp_path):
    empty_artifact = tmp_path / "empty.csv"
    empty_artifact.write_text("track_id,x,y\n", encoding="utf-8")
    monkeypatch.setenv("TIMBRELIO_COORDINATES_PATH", str(empty_artifact))

    app = AppTest.from_file("app.py", default_timeout=15).run()

    assert not app.exception
    assert "contains no tracks yet" in app.info[-1].value
    assert len(app.get("plotly_chart")) == 0


def test_selected_track_details_survive_colour_change(monkeypatch):
    monkeypatch.delenv("TIMBRELIO_COORDINATES_PATH", raising=False)
    monkeypatch.delenv("TIMBRELIO_AUDIO_ROOT", raising=False)
    app = AppTest.from_file("app.py", default_timeout=15)
    app.session_state["selected_track_id"] = "TRK-0001"
    app.run()

    assert not app.exception
    assert app.subheader[0].value == "Velvet Morning"
    assert next(b for b in app.button if b.label == "Audio unavailable").label == "Audio unavailable"
    assert next(b for b in app.button if b.label == "Audio unavailable").disabled

    app.radio[0].set_value("Cluster").run()

    assert not app.exception
    assert app.session_state["selected_track_id"] == "TRK-0001"
    assert app.subheader[0].value == "Velvet Morning"
    figure = json.loads(app.get("plotly_chart")[0].proto.spec)
    selected_ids = [
        trace["customdata"][index][0]
        for trace in figure["data"]
        for index in trace.get("selectedpoints", [])
    ]
    assert selected_ids == ["TRK-0001"]


def test_plot_selection_uses_embedded_track_id(monkeypatch):
    monkeypatch.delenv("TIMBRELIO_COORDINATES_PATH", raising=False)
    app = AppTest.from_file("app.py", default_timeout=15)
    app.session_state["coordinate-map"] = {
        "selection": {
            "points": [
                {
                    "point_index": 0,
                    "customdata": ["TRK-0001", "Velvet Morning", "Jazz", "0"],
                }
            ],
            "point_indices": [0],
            "box": [],
            "lasso": [],
        }
    }
    app.run()

    assert not app.exception
    assert app.session_state["selected_track_id"] == "TRK-0001"
    assert app.subheader[0].value == "Velvet Morning"


def test_selected_track_with_valid_audio_renders_player(monkeypatch, tmp_path):
    audio_root = tmp_path / "audio"
    audio_root.mkdir()
    write_wav(audio_root / "clip.wav")
    artifact = tmp_path / "coordinates.csv"
    artifact.write_text(
        "track_id,x,y,title,artist,genre,cluster,representation,audio_path\n"
        "TRK-1,0,1,First Light,Example Artist,Jazz,0,Conventional,clip.wav\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("TIMBRELIO_COORDINATES_PATH", str(artifact))
    monkeypatch.setenv("TIMBRELIO_AUDIO_ROOT", str(audio_root))
    app = AppTest.from_file("app.py", default_timeout=15)
    app.session_state["selected_track_id"] = "TRK-1"
    app.run()

    assert not app.exception
    assert app.subheader[0].value == "First Light"
    assert len(app.get("audio")) == 1
    assert any("Example Artist" in block.value for block in app.markdown)
    assert any("Jazz" in block.value for block in app.markdown)
    assert any("Cluster" in block.value for block in app.markdown)
    assert any(
        "Track ID: TRK-1 · Representation: Conventional" in caption.value
        for caption in app.caption
    )


def test_unsafe_audio_path_is_not_rendered(monkeypatch, tmp_path):
    audio_root = tmp_path / "audio"
    audio_root.mkdir()
    private_clip = tmp_path / "private.wav"
    write_wav(private_clip)
    artifact = tmp_path / "coordinates.csv"
    artifact.write_text(
        "track_id,x,y,title,genre,cluster,audio_path\n"
        f"TRK-1,0,1,First Light,Jazz,0,{private_clip}\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("TIMBRELIO_COORDINATES_PATH", str(artifact))
    monkeypatch.setenv("TIMBRELIO_AUDIO_ROOT", str(audio_root))
    app = AppTest.from_file("app.py", default_timeout=15)
    app.session_state["selected_track_id"] = "TRK-1"
    app.run()

    assert not app.exception
    assert next(b for b in app.button if b.label == "Audio unavailable").label == "Audio unavailable"
    assert str(private_clip) not in str(app)


def test_stale_selected_track_is_cleared_without_crashing(monkeypatch):
    monkeypatch.delenv("TIMBRELIO_COORDINATES_PATH", raising=False)
    app = AppTest.from_file("app.py", default_timeout=15)
    app.session_state["selected_track_id"] = "TRK-missing"
    app.run()

    assert not app.exception
    assert app.session_state["selected_track_id"] is None
    assert any("selected track was cleared" in item.value for item in app.info)


def test_selected_track_shows_five_saved_neighbours(monkeypatch):
    monkeypatch.delenv("TIMBRELIO_COORDINATES_PATH", raising=False)
    monkeypatch.delenv("TIMBRELIO_NEIGHBOURS_PATH", raising=False)
    app = AppTest.from_file("app.py", default_timeout=15)
    app.session_state["selected_track_id"] = "TRK-0001"
    app.run()

    assert not app.exception
    rank_captions = [
        caption.value for caption in app.caption if caption.value.startswith("RANK ")
    ]
    assert rank_captions == [
        "RANK 1 · TRK-0006",
        "RANK 2 · TRK-0009",
        "RANK 3 · TRK-0014",
        "RANK 4 · TRK-0020",
        "RANK 5 · TRK-0003",
    ]
    assert any(
        "original standardized feature space" in caption.value
        for caption in app.caption
    )


def test_custom_coordinates_without_neighbours_do_not_get_demo_rankings(monkeypatch, tmp_path):
    artifact = tmp_path / "custom.csv"
    artifact.write_text("track_id,x,y,title\nTRK-0001,0,0,Custom seed\n", encoding="utf-8")
    monkeypatch.setenv("TIMBRELIO_COORDINATES_PATH", str(artifact))
    monkeypatch.delenv("TIMBRELIO_NEIGHBOURS_PATH", raising=False)
    app = AppTest.from_file("app.py", default_timeout=15)
    app.session_state["selected_track_id"] = "TRK-0001"
    app.run()
    assert not app.exception
    assert app.subheader[0].value == "Custom seed"
    assert any("Saved neighbours are not configured" in i.value for i in app.info)
    assert not any(c.value.startswith("RANK ") for c in app.caption)


def test_absolute_bundled_map_still_gets_sample_neighbours(monkeypatch):
    from pathlib import Path
    monkeypatch.setenv("TIMBRELIO_COORDINATES_PATH", str(Path("data/sample_coordinates.csv").resolve()))
    monkeypatch.delenv("TIMBRELIO_NEIGHBOURS_PATH", raising=False)
    app = AppTest.from_file("app.py", default_timeout=15)
    app.session_state["selected_track_id"] = "TRK-0001"
    app.run()
    assert not app.exception
    assert sum(c.value.startswith("RANK ") for c in app.caption) == 5


def test_missing_neighbour_artifact_is_recoverable(monkeypatch, tmp_path):
    monkeypatch.delenv("TIMBRELIO_COORDINATES_PATH", raising=False)
    monkeypatch.setenv(
        "TIMBRELIO_NEIGHBOURS_PATH", str(tmp_path / "missing-neighbours.csv")
    )
    app = AppTest.from_file("app.py", default_timeout=15)
    app.session_state["selected_track_id"] = "TRK-0001"
    app.run()

    assert not app.exception
    assert any(
        warning.value == "Saved neighbours could not be loaded."
        for warning in app.warning
    )
    assert app.subheader[0].value == "Velvet Morning"


def test_short_neighbour_list_keeps_partial_results(monkeypatch, tmp_path):
    artifact = tmp_path / "neighbours.csv"
    artifact.write_text(
        "seed_track_id,representation,neighbour_track_id,rank,distance\n"
        "TRK-0001,Conventional,TRK-0006,1,0.082\n"
        "TRK-0001,Conventional,TRK-0009,2,0.117\n",
        encoding="utf-8",
    )
    monkeypatch.delenv("TIMBRELIO_COORDINATES_PATH", raising=False)
    monkeypatch.setenv("TIMBRELIO_NEIGHBOURS_PATH", str(artifact))
    app = AppTest.from_file("app.py", default_timeout=15)
    app.session_state["selected_track_id"] = "TRK-0001"
    app.run()

    assert not app.exception
    assert any(
        warning.value == "Only 2 of 5 saved neighbours are available."
        for warning in app.warning
    )
    assert sum(caption.value.startswith("RANK ") for caption in app.caption) == 2


def test_locating_neighbour_does_not_replace_selected_seed(monkeypatch):
    monkeypatch.delenv("TIMBRELIO_COORDINATES_PATH", raising=False)
    monkeypatch.delenv("TIMBRELIO_NEIGHBOURS_PATH", raising=False)
    app = AppTest.from_file("app.py", default_timeout=15)
    app.session_state["selected_track_id"] = "TRK-0001"
    app.run()

    locate_button = next(
        button
        for button in app.button
        if button.key == "locate-neighbour-TRK-0006"
    )
    locate_button.click().run()

    assert not app.exception
    assert app.session_state["selected_track_id"] == "TRK-0001"
    assert app.session_state["highlighted_neighbour_id"] == "TRK-0006"
    figure = json.loads(app.get("plotly_chart")[0].proto.spec)
    assert figure["data"][-1]["name"] == "Located neighbour"


def test_seed_and_neighbours_share_one_ordered_playback_region(monkeypatch, tmp_path):
    audio_root = tmp_path / "audio"
    audio_root.mkdir()
    write_wav(audio_root / "seed.wav")
    write_wav(audio_root / "second.wav")
    coordinates = tmp_path / "coordinates.csv"
    coordinates.write_text(
        "track_id,x,y,title,artist,genre,cluster,representation,audio_path\n"
        "SEED,0,0,Seed,Artist S,Jazz,0,Conventional,seed.wav\n"
        "N-1,1,1,First,Artist 1,Rock,1,Conventional,missing.wav\n"
        "N-2,2,2,Second,Artist 2,Pop,2,Conventional,second.wav\n",
        encoding="utf-8",
    )
    neighbours = tmp_path / "neighbours.csv"
    neighbours.write_text(
        "seed_track_id,representation,neighbour_track_id,rank,distance\n"
        "SEED,Conventional,N-1,1,0.1\n"
        "SEED,Conventional,N-2,2,0.2\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("TIMBRELIO_COORDINATES_PATH", str(coordinates))
    monkeypatch.setenv("TIMBRELIO_NEIGHBOURS_PATH", str(neighbours))
    monkeypatch.setenv("TIMBRELIO_AUDIO_ROOT", str(audio_root))
    app = AppTest.from_file("app.py", default_timeout=15)
    app.session_state["selected_track_id"] = "SEED"

    app.run()

    assert not app.exception
    assert any(block.value == "### Listen and compare" for block in app.markdown)
    comparison_labels = [
        caption.value
        for caption in app.caption
        if caption.value.startswith(("SEED ·", "RANK "))
    ]
    assert comparison_labels == ["SEED · SEED", "RANK 1 · N-1", "RANK 2 · N-2"]
    assert len(app.get("audio")) == 2
    unavailable = [
        button for button in app.button if button.label == "Audio unavailable"
    ]
    assert len(unavailable) == 1
    assert unavailable[0].key == "comparison-playback-rank-1-N-1-unavailable"


def test_app_filters_genres_and_resets_to_complete_view(monkeypatch):
    monkeypatch.delenv("TIMBRELIO_COORDINATES_PATH", raising=False)
    app = AppTest.from_file("app.py", default_timeout=15).run()

    app.multiselect[0].set_value(["Jazz"]).run()

    assert not app.exception
    assert app.multiselect[0].value == ["Jazz"]
    assert any("5 of 20 tracks" in block.value for block in app.markdown)
    assert len(app.get("plotly_chart")) == 1

    next(b for b in app.button if b.label == "Reset filters").click().run()

    assert not app.exception
    assert set(app.multiselect[0].value) == {
        "Electronic",
        "Folk",
        "Jazz",
        "Rock",
        "Unassigned",
    }
    assert len(app.get("plotly_chart")) == 1


def test_app_handles_zero_filter_results(monkeypatch):
    monkeypatch.delenv("TIMBRELIO_COORDINATES_PATH", raising=False)
    app = AppTest.from_file("app.py", default_timeout=15).run()

    app.multiselect[0].set_value([]).run()

    assert not app.exception
    assert len(app.get("plotly_chart")) == 0
    assert any("No tracks match" in message.value for message in app.info)


def test_app_switches_saved_representations(monkeypatch, tmp_path):
    artifact = tmp_path / "representations.csv"
    artifact.write_text(
        "track_id,x,y,title,genre,cluster,representation\n"
        "TRK-1,0,1,First,Jazz,0,Conventional\n"
        "TRK-1,4,5,First,Jazz,2,OpenL3\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("TIMBRELIO_COORDINATES_PATH", str(artifact))
    app = AppTest.from_file("app.py", default_timeout=15).run()

    app.selectbox[0].set_value("OpenL3").run()

    assert not app.exception
    assert app.selectbox[0].value == "OpenL3"
    assert len(app.get("plotly_chart")) == 1

    next(b for b in app.button if b.label == "Reset filters").click().run()

    assert not app.exception
    assert app.selectbox[0].value == "Conventional"


def test_app_reports_artifact_without_supported_projection(monkeypatch, tmp_path):
    artifact = tmp_path / "coordinates.csv"
    artifact.write_text(
        "track_id,projection,x,y\nTRK-1,t-SNE,1,2\n", encoding="utf-8"
    )
    monkeypatch.setenv("TIMBRELIO_COORDINATES_PATH", str(artifact))

    app = AppTest.from_file("app.py", default_timeout=15).run()

    assert not app.exception
    assert "no supported PCA or UMAP" in app.warning[0].value
    assert len(app.get("plotly_chart")) == 0


@pytest.mark.parametrize("unsupported", ["", "t-SNE"])
def test_app_reaches_supported_map_in_another_representation(monkeypatch, tmp_path, unsupported):
    artifact = tmp_path / "mixed.csv"
    artifact.write_text(
        "track_id,representation,projection,x,y\n"
        f"CONV,Conventional,{unsupported},0,0\n"
        "OPEN,OpenL3,PCA,1,2\n", encoding="utf-8"
    )
    monkeypatch.setenv("TIMBRELIO_COORDINATES_PATH", str(artifact))
    app = AppTest.from_file("app.py", default_timeout=15).run()
    assert not app.exception
    assert app.radio(key="map_projection").value == "PCA"
    assert len(app.get("plotly_chart")) == 1
    assert any("OpenL3" in c.value for c in app.caption)
    assert not app.warning

