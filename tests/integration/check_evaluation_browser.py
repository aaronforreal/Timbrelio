"""Exercise the paired export in a checkout of the combined Streamlit browser."""
import os
import sys
import wave
from pathlib import Path

import pandas as pd
from streamlit.testing.v1 import AppTest


def check(bundle, audio_root):
    os.environ.update(TIMBRELIO_COORDINATES_PATH=str(bundle / "coordinates.csv"),
                      TIMBRELIO_NEIGHBOURS_PATH=str(bundle / "neighbours.csv"),
                      TIMBRELIO_AUDIO_ROOT=str(audio_root))
    os.environ.pop("TIMBRELIO_OPENL3_NEIGHBOURS_PATH", None)
    ranks = pd.read_csv(bundle / "neighbours.csv", dtype={"seed_track_id": str, "neighbour_track_id": str})
    tracks = pd.read_csv(bundle / "coordinates.csv", dtype={"track_id": str})
    for i, entry in enumerate(tracks.drop_duplicates("track_id").itertuples()):
        (audio_root / entry.audio_path).parent.mkdir(parents=True, exist_ok=True)
        with wave.open(str(audio_root / entry.audio_path), "wb") as clip:
            clip.setparams((1, 2, 8000, 0, "NONE", "PCM"))
            clip.writeframes(bytes([i, 0]) * 800)
    seed = str(tracks.iloc[0].track_id)
    app = AppTest.from_file("app.py", default_timeout=20)
    app.session_state["selected_track_id"] = seed
    app.run()
    for representation in ("Conventional", "OpenL3"):
        app.selectbox(key="map_representation").set_value(representation).run()
        neighbours = ranks[(ranks.seed_track_id == seed) & (ranks.representation == representation)]
        expected = [f"RANK {r.rank} · {r.neighbour_track_id}" for r in neighbours.sort_values("rank").itertuples()]
        for projection in ("PCA", "UMAP"):
            app.radio(key="map_projection").set_value(projection).run()
            assert not app.exception, app.exception
            assert app.session_state["selected_track_id"] == seed
            assert [c.value for c in app.caption if c.value.startswith("RANK ")] == expected
            assert len({player.proto.url for player in app.get("audio")}) == 6
    app.radio(key="neighbour-view").set_value("Compare Conventional / OpenL3").run()
    assert not app.exception and len(app.get("audio")) == 11
    target = neighbours.iloc[0].neighbour_track_id
    app.button(key=f"representations-OpenL3-locate-{target}").click().run()
    assert not app.exception
    assert app.session_state["selected_track_id"] == seed
    assert app.session_state["highlighted_neighbour_id"] == target
    app.multiselect[0].set_value([]).run()
    assert not app.exception
    assert not app.get("plotly_chart")
    assert app.session_state["selected_track_id"] is None
    next(button for button in app.button if button.label == "Reset filters").click().run()
    assert not app.exception
    assert len(app.get("plotly_chart")) == 1


if __name__ == "__main__":
    check(*(Path(arg).resolve() for arg in sys.argv[1:]))
