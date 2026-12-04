"""Extraction contracts, invalid audio handling and resumable cache correctness."""
import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd

from timbrelio.embeddings import AudioDataError, EmbeddingConfig, extract, pooled_embedding


class FakeBackend:
    """Deterministic test double; these vectors are never claimed as OpenL3."""
    identity = {"backend": "test-double", "weights_sha256": "test-weights"}

    def __init__(self):
        self.calls = []

    def frames(self, path, config):
        self.calls.append(path.name)
        if path.read_bytes() == b"bad":
            raise AudioDataError("Audio could not be decoded")
        return np.full((3, config.embedding_size), path.read_bytes()[0], dtype=float)


class EmbeddingTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.audio = self.root / "audio"
        self.audio.mkdir()
        (self.audio / "one.wav").write_bytes(b"a")
        (self.audio / "two.wav").write_bytes(b"b")
        self.manifest = self.root / "manifest.csv"
        self.manifest.write_text("track_id,audio_path\n000001,one.wav\n000002,two.wav\n")
        self.cache = self.root / "cache"
        self.backend = FakeBackend()

    def extract(self, destination, **kwargs):
        return extract(self.manifest, self.audio, self.root / destination, self.cache,
                       backend=self.backend, **kwargs)

    def test_pooling_averages_every_window_and_rejects_bad_output(self):
        np.testing.assert_array_equal(pooled_embedding([[1, 3], [3, 5]], 2), [2, 4])
        for bad in ([], [[1, 2, 3]], [[np.nan, 2]], [[np.inf, 2]]):
            with self.assertRaises(AudioDataError):
                pooled_embedding(bad, 2)

    def test_resume_preserves_ids_and_invalidates_content_model_and_settings(self):
        first = self.extract("first")
        self.assertEqual(first["successful_tracks"], 2)
        data = pd.read_csv(self.root / "first/features.csv", dtype={"track_id": str})
        self.assertEqual(data.track_id.tolist(), ["000001", "000002"])
        self.assertEqual(data.shape, (2, 513))
        self.assertEqual(self.extract("second")["cache_hits"], 2)
        self.assertEqual(len(self.backend.calls), 2)
        (self.audio / "one.wav").write_bytes(b"c")
        self.assertEqual(self.extract("changed-audio")["cache_hits"], 1)
        self.backend.identity = {**self.backend.identity, "weights_sha256": "changed"}
        self.assertEqual(self.extract("changed-model")["cache_hits"], 0)
        self.assertEqual(self.extract("changed-settings", config=replace(EmbeddingConfig(), hop_size=1))["cache_hits"], 0)
        entry = next(self.cache.glob("*.npz"))
        entry.write_bytes(b"broken cache")
        self.assertEqual(self.extract("repaired", config=replace(EmbeddingConfig(), hop_size=1))["cache_hits"], 1)
        with self.assertRaises(FileExistsError):
            self.extract("first")

    def test_bad_missing_and_out_of_root_audio_are_logged(self):
        (self.audio / "two.wav").write_bytes(b"bad")
        (self.root / "outside.wav").write_bytes(b"a")
        (self.audio / "link.wav").symlink_to(self.root / "outside.wav")
        self.manifest.write_text("track_id,audio_path\n000001,one.wav\n000002,two.wav\n000003,missing.wav\n000004,link.wav\n")
        report = self.extract("bad-tracks")
        self.assertEqual((report["successful_tracks"], report["skipped_tracks"]), (1, 3))
        log = pd.read_csv(self.root / "bad-tracks/tracks.csv")
        self.assertEqual(log.status.tolist(), ["ok", "skipped", "skipped", "skipped"])

    def test_model_failure_is_fatal_and_cache_write_failure_is_not_a_bad_clip(self):
        with patch.object(self.backend, "frames", side_effect=RuntimeError("model failure")):
            with self.assertRaisesRegex(RuntimeError, "model failure"):
                self.extract("failed")
        self.assertFalse((self.root / "failed").exists())
        with patch("timbrelio.embeddings.cache_write", side_effect=OSError("disk full")):
            with self.assertRaisesRegex(OSError, "disk full"):
                self.extract("failed-write")
        self.assertFalse((self.root / "failed-write").exists())

    def test_all_missing_audio_has_diagnostics_without_loading_model(self):
        self.manifest.write_text("track_id,audio_path\n000001,missing.wav\n")
        with patch("timbrelio.embeddings.OpenL3Backend", side_effect=AssertionError("should not load")):
            report = extract(self.manifest, self.audio, self.root / "missing", self.cache)
        self.assertEqual(report["successful_tracks"], 0)
        self.assertIsNone(report["model"])
        self.assertEqual(json.loads((self.root / "missing/extraction.json").read_text()), report)

    def test_invalid_settings_fail_before_model_load(self):
        for config in (replace(EmbeddingConfig(), hop_size=0), replace(EmbeddingConfig(), duration=np.inf),
                       replace(EmbeddingConfig(), batch_size=0), replace(EmbeddingConfig(), embedding_size=1024)):
            with self.assertRaises(ValueError):
                self.extract("invalid", config=config)
        with self.assertRaisesRegex(ValueError, "outside"):
            extract(self.manifest, self.audio, self.root / "invalid", self.root / "invalid/cache")
