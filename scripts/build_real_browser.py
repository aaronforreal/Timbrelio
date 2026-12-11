"""Export one conventional study with HDBSCAN, hierarchy and audio metadata."""
import argparse
from pathlib import Path
import pandas as pd
from timbrelio.evaluate import load_features
from timbrelio.hierarchy import partition

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('features', type=Path)
p.add_argument('study', type=Path)
p.add_argument('manifest', type=Path)
p.add_argument('output', type=Path)
a = p.parse_args()
if a.output.exists(): raise FileExistsError(a.output)
meta, values, _ = load_features(a.features)
hierarchy = partition(meta.track_id, values).set_index('track_id')
manifest = pd.read_csv(a.manifest, dtype={'track_id': str}).set_index('track_id')
if not manifest.index.is_unique: raise ValueError('Duplicate manifest IDs')
maps = []
for projection in ('pca', 'umap'):
    frame = pd.read_csv(a.study / 'baseline' / f'{projection}_hdbscan.csv', dtype={'track_id': str}).set_index('track_id')
    if not frame.index.is_unique or set(frame.index) != set(hierarchy.index):
        raise ValueError('Study and feature IDs must match')
    if not frame.index.isin(manifest.index).all(): raise ValueError('Missing manifest IDs')
    frame['projection'] = projection.upper()
    frame['representation'] = 'Conventional'
    maps.append(frame.join(hierarchy).join(manifest[['artist', 'audio_path']]))
neighbours = pd.read_csv(a.study / 'neighbours.csv', dtype={'seed_track_id': str, 'neighbour_track_id': str})
a.output.mkdir(parents=True)
pd.concat(maps).to_csv(a.output / 'coordinates.csv')
neighbours.to_csv(a.output / 'neighbours.csv', index=False)
