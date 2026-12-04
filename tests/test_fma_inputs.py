import tempfile
import unittest
from pathlib import Path

import pandas as pd

from timbrelio.fma_inputs import prepare


class FmaInputTests(unittest.TestCase):
    def test_metadata_joins_by_padded_id_and_rejects_unpaired_runs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            metadata = root / "tracks.csv"
            metadata.write_text(",set,track,track,artist\n,subset,genre_top,title,name\n"
                                "2,small,Jazz,Second,Artist B\n1,small,Rock,First,Artist A\n")
            left, right = root / "a.csv", root / "b.csv"
            left.write_text("track_id,x1,x2\n000001,1,2\n000002,3,4\n")
            right.write_text("track_id,y1,y2\n000002,4,3\n000001,2,1\n")
            out = root / "prepared"
            prepare(left, right, metadata, out)
            df = pd.read_csv(out / "openl3.csv", dtype={"track_id": str})
            self.assertEqual(list(zip(df.track_id, df.genre, df.y1)), [("000001", "Rock", 2), ("000002", "Jazz", 4)])
            self.assertIn("000/000001.mp3", (out / "manifest.csv").read_text())
            right.write_text("track_id,y1,y2\n000002,4,3\n")
            with self.assertRaisesRegex(ValueError, "must match"):
                prepare(left, right, metadata, root / "mismatch")
            self.assertFalse((root / "mismatch").exists())
