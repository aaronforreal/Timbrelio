"""Exercise pretrained OpenL3 on generated MP3s through paired evaluation.

This is a software integration fixture, not an FMA or participant experiment.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import librosa
import numpy as np
import pandas as pd
import soundfile as sf

from timbrelio.audio_project import run
from timbrelio.embeddings import EmbeddingConfig, OpenL3Backend, extract


def check(root, browser):
    root.mkdir(parents=True)
    audio_root = root / "audio"
    (audio_root / "000").mkdir(parents=True)
    sample_rate = 22050
    seconds = np.arange(int(sample_rate * 1.1)) / sample_rate
    rows = []
    for i in range(1, 40):
        rng = np.random.default_rng(i)
        audio = (.25 * np.sin(2 * np.pi * (100 + i * 37) * seconds)
                 + .03 * rng.normal(size=len(seconds))).astype("float32")
        if i <= 37:
            if i == 37:
                audio[:] = 0
            wav = root / "source.wav"
            # Stereo input at 22.05 kHz exercises mono conversion and resampling.
            sf.write(wav, np.stack([audio, audio * .8], axis=1), sample_rate)
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(wav),
                            "-codec:a", "libmp3lame", str(audio_root / "000" / f"{i:06d}.mp3")], check=True)
        elif i == 38:
            (audio_root / "000" / "000038.mp3").write_bytes(b"invalid mp3 fixture")
        features = librosa.feature.mfcc(y=audio[:sample_rate], sr=sample_rate, n_mfcc=20)
        vector = [*features.mean(axis=1), *features.std(axis=1)]
        for values in (librosa.feature.spectral_centroid(y=audio[:sample_rate], sr=sample_rate),
                       librosa.feature.zero_crossing_rate(audio[:sample_rate]),
                       librosa.feature.rms(y=audio[:sample_rate])):
            vector.extend([float(values.mean()), float(values.std())])
        rows.append([f"{i:06d}", *vector])
    conventional = root / "conventional.csv"
    pd.DataFrame(rows, columns=["track_id", *[f"f{i}" for i in range(46)]]).to_csv(conventional, index=False)
    tracks = root / "tracks.csv"
    tracks.write_text(",set,track,track,artist\n,subset,genre_top,title,name\n" + "".join(
        f"{i},small,{'Rock' if i % 2 else 'Jazz'},Generated {i},Synthetic test artist\n" for i in range(1, 40)))
    config = EmbeddingConfig(duration=1, hop_size=1, batch_size=4)
    engine = OpenL3Backend(config)
    project = root / "project"
    result = run(conventional, tracks, audio_root, project, root / "cache", config=config, backend=engine)
    assert (result["paired_tracks"], result["excluded_tracks"]) == (36, 3), result
    embedding = pd.read_csv(project / "embeddings/features.csv", dtype={"track_id": str})
    assert embedding.shape == (36, 513) and embedding.track_id.iloc[0] == "000001"
    assert np.isfinite(embedding.iloc[:, 1:].to_numpy()).all()
    assert not embedding.iloc[:, 1:].std().eq(0).all()
    again = extract(project / "requested-manifest.csv", audio_root, root / "resumed", root / "cache", config, backend=engine)
    assert again["cache_hits"] == 36, again
    study = json.loads((project / "evaluation/seed-42/OpenL3/study.json").read_text())
    assert study["representation_metadata"]["model"]["backend"] == "openl3"
    assert study["eligible_seeds"] == 36
    bundle = project / "evaluation/browser-baseline"
    environment = {**os.environ, "PYTHONPATH": str(browser / "src"),
                   "TIMBRELIO_COORDINATES_PATH": str(bundle / "coordinates.csv"),
                   "TIMBRELIO_NEIGHBOURS_PATH": str(bundle / "neighbours.csv"),
                   "TIMBRELIO_AUDIO_ROOT": str(audio_root)}
    environment.pop("TIMBRELIO_OPENL3_NEIGHBOURS_PATH", None)
    subprocess.run([sys.executable, "-c", """
from streamlit.testing.v1 import AppTest
app = AppTest.from_file('app.py', default_timeout=30)
app.session_state['selected_track_id'] = '000001'
app.run()
for representation in ('Conventional', 'OpenL3'):
    app.selectbox(key='map_representation').set_value(representation).run()
    for projection in ('PCA', 'UMAP'):
        app.radio(key='map_projection').set_value(projection).run()
        assert not app.exception, app.exception
        assert app.session_state['selected_track_id'] == '000001'
        assert len(app.get('audio')) == 6
app.radio(key='neighbour-view').set_value('Compare Conventional / OpenL3').run()
assert not app.exception and len(app.get('audio')) == 11
"""], cwd=browser, env=environment, check=True)
    print(json.dumps({"fixture": "generated MP3 audio; not FMA findings", "result": result,
                      "model": engine.identity, "resumed_cache_hits": again["cache_hits"]}, indent=2))


if __name__ == "__main__":
    check(*(Path(arg).resolve() for arg in sys.argv[1:]))
