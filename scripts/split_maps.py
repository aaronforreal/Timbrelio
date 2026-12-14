"""Write one browser coordinate file per saved map (PCA, SOM, ...) for a live demo.

The browser on this branch shows one map per file, so split the end-to-end bundle:

    python scripts/split_maps.py <work>/bundle/coordinates.csv demo
    TIMBRELIO_COORDINATES_PATH=demo/coordinates_SOM.csv streamlit run app.py
"""
import sys
from pathlib import Path

import pandas as pd

source, out = Path(sys.argv[1]), Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
frame = pd.read_csv(source, dtype={"track_id": str})
for projection, rows in frame.groupby("projection"):
    path = out / f"coordinates_{projection}.csv"
    rows.to_csv(path, index=False)
    print(f"{path}: {len(rows)} tracks")
