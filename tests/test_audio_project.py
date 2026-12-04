"""Check that extraction and paired evaluation use exactly the same valid IDs."""
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd

from timbrelio.audio_project import run
from timbrelio.embeddings import AudioDataError
from test_embeddings import FakeBackend
from test_handoff_paper import fixture
from timbrelio.paper import paper


class VariedBackend(FakeBackend):
    def frames(self, path, config):
        if path.name == "000036.mp3":
            raise AudioDataError("Test invalid clip")
        self.calls.append(path.name)
        return np.random.default_rng(int(path.stem)).normal(size=(3, config.embedding_size))


class AudioProjectTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.audio = self.root / "audio"
        (self.audio / "000").mkdir(parents=True)
        ids = [f"{i:06d}" for i in range(1, 37)]
        for track in ids:
            (self.audio / "000" / f"{track}.mp3").write_bytes(b"audio test double")
        self.features = self.root / "conventional.csv"
        frame = pd.DataFrame(np.random.default_rng(1).normal(size=(36, 4)), columns=list("abcd"))
        frame.insert(0, "track_id", ids)
        frame.to_csv(self.features, index=False)
        self.tracks = self.root / "tracks.csv"
        self.tracks.write_text(",set,track,track,artist\n,subset,genre_top,title,name\n" + "".join(
            f"{i},small,{'Jazz' if i % 2 else 'Rock'},Track {i},Artist {i}\n" for i in range(1, 37)))

    @unittest.skipUnless(importlib.util.find_spec("umap") and importlib.util.find_spec("hdbscan"), "requires analysis extras")
    def test_audio_to_paired_metrics_excludes_invalid_clip_on_both_sides(self):
        destination = self.root / "out"
        report = run(self.features, self.tracks, self.audio, destination, self.root / "cache", backend=VariedBackend())
        self.assertEqual((report["requested_tracks"], report["paired_tracks"], report["excluded_tracks"]), (36, 35, 1))
        for name in ("conventional", "openl3"):
            prepared = pd.read_csv(destination / f"prepared/{name}.csv", dtype={"track_id": str})
            self.assertEqual(prepared.track_id.iloc[0], "000001")
            self.assertNotIn("000036", set(prepared.track_id))
        study = json.loads((destination / "evaluation/seed-42/OpenL3/study.json").read_text())
        self.assertEqual(study["representation_metadata"]["model"]["backend"], "test-double")
        self.assertEqual(len(pd.read_csv(destination / "evaluation/browser-baseline/coordinates.csv")), 140)

    def test_bad_metadata_or_cache_location_fails_before_extraction(self):
        self.tracks.write_text("bad,metadata\n1,2\n")
        with patch("timbrelio.audio_project.extract") as extract:
            with self.assertRaises(ValueError):
                run(self.features, self.tracks, self.audio, self.root / "out", self.root / "cache")
            extract.assert_not_called()
        with self.assertRaisesRegex(ValueError, "outside"):
            run(self.features, self.tracks, self.audio, self.root / "out", self.root / "out/cache")

    def test_paper_includes_extraction_provenance_and_retained_cohort(self):
        evidence = self.root / "paper"
        evidence.mkdir()
        fixture(evidence)
        path = evidence / "OpenL3/study.json"
        summary = json.loads(path.read_text())
        summary["representation_metadata"] = {
            "config": {"content_type": "music", "input_repr": "mel128", "embedding_size": 512,
                       "duration": 30, "hop_size": .5},
            "model": {"versions": {"openl3": "0.4.2"}, "frontend": "kapre", "sample_rate": 48000,
                      "aggregation": "window mean", "weights_sha256": "test-weight-hash"},
            "requested_tracks": 7, "successful_tracks": 6,
        }
        path.write_text(json.dumps(summary))
        result = paper(evidence / "Conventional", evidence / "OpenL3", evidence)
        self.assertIn("OpenL3 0.4.2", result)
        self.assertIn("retained 6 of 7", result)
        self.assertIn("test-weight-hash", result)
