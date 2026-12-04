"""Regression checks for paired evaluation, corrupt evidence and browser contracts."""
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd

from timbrelio.handoff import assemble, read_manifest
from timbrelio.paper import paper
from timbrelio.project import evaluate_project, preflight
from timbrelio.report import load_run, result_tables
from test_handoff_paper import fixture


class EvidenceValidationTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        fixture(self.root)
        self.runs = [self.root / name for name in ("Conventional", "OpenL3")]

    def test_report_rejects_missing_duplicate_and_infinite_measurements(self):
        path = self.runs[0] / "projection_metrics.csv"
        original = pd.read_csv(path)
        for corrupted in (original.iloc[1:], pd.concat([original, original.iloc[:1]]),
                          original.assign(runtime_seconds=float("inf"))):
            corrupted.to_csv(path, index=False)
            with self.assertRaises(ValueError):
                result_tables(*self.runs)

    def test_retrieval_scores_cannot_hide_invalid_values(self):
        path = self.runs[0] / "retrieval_by_seed.csv"
        original = pd.read_csv(path, dtype={"track_id": str})
        for value in (float("nan"), float("inf"), -0.2, 1.2):
            original.assign(precision_at_5=value).to_csv(path, index=False)
            with self.assertRaisesRegex(ValueError, "Precision@5"):
                load_run(self.runs[0], "Conventional")

    def test_manifest_rejects_absolute_traversal_and_duplicate_ids(self):
        path = self.root / "manifest.csv"
        original = pd.read_csv(path, dtype=str)
        for value in ("../private.wav", "/tmp/private.wav", "C:\\private.wav", "a\\..\\private.wav"):
            original.assign(audio_path=value).to_csv(path, index=False)
            with self.assertRaisesRegex(ValueError, "relative"):
                read_manifest(path)
        pd.concat([original, original.iloc[:1]]).to_csv(path, index=False)
        with self.assertRaisesRegex(ValueError, "unique"):
            read_manifest(path)

    def test_handoff_rejects_changed_genres_and_cross_method_choices(self):
        path = self.runs[0] / "umap-n30/umap_kmeans.csv"
        original = pd.read_csv(path, dtype={"track_id": str})
        original.assign(genre="unrelated").to_csv(path, index=False)
        with self.assertRaisesRegex(ValueError, "genres"):
            assemble(*self.runs, self.root / "manifest.csv", self.root / "bundle", choices=self.root / "choices.csv")
        original.to_csv(path, index=False)
        choices = pd.read_csv(self.root / "choices.csv")
        choices["umap_run"] = "hdb-size30"
        choices.to_csv(self.root / "choices.csv", index=False)
        with self.assertRaisesRegex(ValueError, "UMAP choices"):
            assemble(*self.runs, self.root / "manifest.csv", self.root / "bundle", choices=self.root / "choices.csv")
        self.assertFalse((self.root / "bundle").exists())

    def test_paper_requires_assistance_observations(self):
        path = self.root / "sessions.csv"
        sessions = pd.read_csv(path)
        sessions["assistance"] = ""
        sessions.to_csv(path, index=False)
        with self.assertRaisesRegex(ValueError, "assistance"):
            paper(*self.runs, self.root)

    def test_paper_and_browser_reject_corrupt_saved_ranks(self):
        path = self.runs[0] / "neighbours.csv"
        neighbours = pd.read_csv(path, dtype={"seed_track_id": str, "neighbour_track_id": str})
        neighbours.loc[0, "rank"] = 99
        neighbours.to_csv(path, index=False)
        with self.assertRaisesRegex(ValueError, "top-five"):
            paper(*self.runs, self.root)
        with self.assertRaisesRegex(ValueError, "top-five"):
            assemble(*self.runs, self.root / "manifest.csv", self.root / "bundle")


class ProjectTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.sources = [self.root / f"{name}.csv" for name in ("conventional", "openl3")]
        self.ids = [f"{i:06d}" for i in range(36)]
        for seed, source in enumerate(self.sources):
            data = pd.DataFrame(np.random.default_rng(seed).normal(size=(36, 4)), columns=list("abcd"))
            data.insert(0, "genre", ["Rock", "Jazz"] * 18)
            data.insert(0, "track_id", self.ids)
            data.to_csv(source, index=False)
        self.manifest = self.root / "manifest.csv"
        pd.DataFrame({"track_id": self.ids, "audio_path": [""] * 36}).to_csv(self.manifest, index=False)

    def test_preflight_rejects_unpaired_data_before_running_studies(self):
        self.assertEqual(preflight(*self.sources, self.manifest), 36)
        data = pd.read_csv(self.sources[1], dtype={"track_id": str})
        data.loc[0, "genre"] = "changed"
        data.to_csv(self.sources[1], index=False)
        with patch("timbrelio.project.study") as run:
            with self.assertRaisesRegex(ValueError, "matching"):
                evaluate_project(*self.sources, self.manifest, self.root / "out")
            run.assert_not_called()

    def test_failed_run_does_not_publish_partial_project(self):
        destination = self.root / "out"
        with patch("timbrelio.project.study", side_effect=RuntimeError("interrupted")):
            with self.assertRaisesRegex(RuntimeError, "interrupted"):
                evaluate_project(*self.sources, self.manifest, destination)
        self.assertFalse(destination.exists())
        self.assertEqual(sorted(p.name for p in self.root.iterdir()),
                         ["conventional.csv", "manifest.csv", "openl3.csv"])

    def test_repeated_seeds_are_not_independent_trials(self):
        with self.assertRaisesRegex(ValueError, "distinct"):
            evaluate_project(*self.sources, self.manifest, self.root / "out", seeds=[42, 42])

    @unittest.skipUnless(importlib.util.find_spec("umap") and importlib.util.find_spec("hdbscan"),
                         "requires analysis extras")
    def test_complete_paired_project_exports_four_maps_and_pending_evidence(self):
        destination = self.root / "out"
        status = evaluate_project(*self.sources, self.manifest, destination)
        self.assertEqual(status["seeds"], [42, 43])
        self.assertEqual(len(pd.read_csv(destination / "sensitivity.csv")), 80)
        self.assertTrue(pd.read_csv(destination / "evidence/sessions.csv").empty)
        maps = pd.read_csv(destination / "browser-baseline/coordinates.csv", dtype={"track_id": str})
        self.assertEqual(len(maps), 4 * 36)
        self.assertEqual(set(maps.track_id), set(self.ids))
        self.assertIn("observe_4_to_6_classmates", status["pending"])
        self.assertEqual(json.loads((destination / "project.json").read_text()), status)
        with self.assertRaises(FileExistsError):
            evaluate_project(*self.sources, self.manifest, destination)
