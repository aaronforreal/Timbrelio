import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from timbrelio.choices import recommend
from timbrelio.handoff import assemble
from timbrelio.paper import paper
from timbrelio.study import retrieval


def fixture(root):
    ids = [f"{i:06d}" for i in range(6)]
    meta = pd.DataFrame({"track_id": ids, "genre": ["A"] * 6})
    manifest = root / "manifest.csv"
    meta.assign(audio_path=[f"{i}.wav" for i in ids]).to_csv(manifest, index=False)
    choices, listening = [], []
    for name in ("Conventional", "OpenL3"):
        folder = root / name
        config = {"baseline": {"seed": 42}, "umap-n30": {"seed": 42, "umap_neighbors": 30}}
        for index, run in enumerate(config):
            (folder / run).mkdir(parents=True)
            for projection in ("pca", "umap"):
                meta.assign(x=index, y=1, cluster=0).to_csv(folder / run / f"{projection}_kmeans.csv", index=False)
        (folder / "study.json").write_text(json.dumps({"representation": name, "configurations": config}))
        nn, scores = retrieval(meta, np.random.default_rng(5).normal(size=(6, 3)), name)
        nn.to_csv(folder / "neighbours.csv", index=False)
        scores.to_csv(folder / "retrieval_by_seed.csv", index=False)
        for group, method, metrics in [("projection", "umap", {"trustworthiness": .9, "neighbor_overlap": .8}),
                                       ("cluster", "hdbscan", {"silhouette": .8, "adjusted_rand_index": .5, "noise_rate": 0})]:
            pd.DataFrame([dict(run=r, method=m, runtime_seconds=.1, **metrics) for r in config
                          for m in (("pca", "umap") if group == "projection" else ("kmeans", "hdbscan"))]).to_csv(folder / f"{group}_metrics.csv", index=False)
        choices.append(dict(representation=name, umap_run="umap-n30", umap_reason="Higher overlap",
                            hdbscan_run="baseline", hdbscan_reason="Higher coverage"))
        listening.append(dict(representation=name, seed_track_id=ids[0], neighbour_track_id=nn.iloc[0].neighbour_track_id,
                              assessment="useful" if name == "OpenL3" else "misleading", observation="Test & example"))
    pd.DataFrame(choices).to_csv(root / "choices.csv", index=False)
    pd.DataFrame(listening).to_csv(root / "listening.csv", index=False)
    pd.DataFrame([dict(participant=i, task=t, completed="yes", seconds=1, comment="test", assistance="none")
                  for i in range(4) for t in ("filter", "listen", "projection")]).to_csv(root / "sessions.csv", index=False)
    pd.DataFrame([dict(operation=o, seconds=1, build="test", machine="test", track_count=6, state="warm")
                  for o in ("extraction", "startup", "filter", "selection")]).to_csv(root / "timings.csv", index=False)


class HandoffTests(unittest.TestCase):
    def test_paired_export_and_observed_paper(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fixture(root)
            runs = [root / name for name in ("Conventional", "OpenL3")]
            choices = list(recommend(*runs))
            self.assertEqual([(r[1], r[3]) for r in choices], [("baseline", "baseline")] * 2)
            bundle = root / "bundle"
            assemble(*runs, root / "manifest.csv", bundle, choices=root / "choices.csv")
            maps = pd.read_csv(bundle / "coordinates.csv", dtype={"track_id": str})
            self.assertEqual(len(maps), 24)
            self.assertEqual(set(maps[maps.projection == "UMAP"].x), {1})
            self.assertEqual(maps.iloc[0].audio_path, "000000.wav")
            self.assertEqual(maps.iloc[0].track_id, "000000")
            output = paper(*runs, root)
            self.assertIn(r"Test \& example", output)
            self.assertIn("4 of 4", output)
            bad = pd.read_csv(root / "listening.csv", dtype=str)
            bad.loc[0, "neighbour_track_id"] = "missing"
            bad.to_csv(root / "listening.csv", index=False)
            with self.assertRaisesRegex(ValueError, "unique saved neighbour"):
                paper(*runs, root)

    @unittest.skipUnless(importlib.util.find_spec("umap")
                         and importlib.util.find_spec("hdbscan"), "requires analysis extras")
    def test_two_complete_studies_feed_bundle(self):
        from timbrelio.study import study

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ids = [f"{i:06d}" for i in range(36)]
            for seed, name in enumerate(("Conventional", "OpenL3")):
                data = pd.DataFrame(np.random.default_rng(seed).normal(size=(36, 5)))
                data["track_id"] = ids
                data["genre"] = ["A", "B"] * 18
                source = root / f"{name}.csv"
                data.to_csv(source, index=False)
                study(source, root / name, name, 42)
            manifest = root / "manifest.csv"
            pd.DataFrame({"track_id": ids, "audio_path": [""] * 36}).to_csv(manifest, index=False)
            bundle = root / "bundle"
            assemble(root / "Conventional", root / "OpenL3", manifest, bundle)
            maps = pd.read_csv(bundle / "coordinates.csv", dtype={"track_id": str})
            self.assertEqual(len(maps), 4 * len(ids))
            self.assertEqual(set(maps.track_id), set(ids))
            self.assertEqual(len(pd.read_csv(bundle / "neighbours.csv")), 10 * len(ids))
