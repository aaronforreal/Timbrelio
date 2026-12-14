"""Export one conventional study with HDBSCAN, hierarchy, audio metadata and the SOM map.

PCA and UMAP rows come from the saved study. The SOM rows are fitted here, offline,
on the same standardized features (Hanif, Objective 3 PI4), so the browser can show
a third saved map without fitting anything during interaction. The HDBSCAN labels
are fitted on the original features, so every map carries the same label per track.
"""
import argparse
import json
from pathlib import Path

import pandas as pd
from sklearn.preprocessing import StandardScaler

from timbrelio.evaluate import load_features
from timbrelio.hierarchy import partition
from timbrelio.mir.som import som_coordinates


def build(features: Path, study: Path, manifest_path: Path, output: Path,
          som_size: int = 20, seed: int = 42) -> dict:
    if output.exists():
        raise FileExistsError(output)
    meta, values, _ = load_features(features)
    hierarchy = partition(meta.track_id, values).set_index('track_id')
    manifest = pd.read_csv(manifest_path, dtype={'track_id': str}).set_index('track_id')
    if not manifest.index.is_unique:
        raise ValueError('Duplicate manifest IDs')
    maps = []
    for projection in ('pca', 'umap'):
        frame = pd.read_csv(study / 'baseline' / f'{projection}_hdbscan.csv',
                            dtype={'track_id': str}).set_index('track_id')
        if not frame.index.is_unique or set(frame.index) != set(hierarchy.index):
            raise ValueError('Study and feature IDs must match')
        if not frame.index.isin(manifest.index).all():
            raise ValueError('Missing manifest IDs')
        frame['projection'] = projection.upper()
        frame['representation'] = 'Conventional'
        maps.append(frame.join(hierarchy).join(manifest[['artist', 'audio_path']]))
    summary = {'tracks': len(hierarchy), 'projections': ['PCA', 'UMAP']}
    if som_size:
        xy, quality = som_coordinates(StandardScaler().fit_transform(values), som_size, som_size, seed=seed)
        som = maps[0].copy()  # same IDs, labels, hierarchy and audio paths as the PCA rows
        positions = pd.DataFrame(xy, index=pd.Index(meta.track_id, name='track_id'), columns=['x', 'y'])
        som[['x', 'y']] = positions.loc[som.index, ['x', 'y']].to_numpy()
        som['projection'] = 'SOM'
        maps.append(som)
        summary['projections'].append('SOM')
        summary['som'] = {**quality, 'seed': seed}
    neighbours = pd.read_csv(study / 'neighbours.csv',
                             dtype={'seed_track_id': str, 'neighbour_track_id': str})
    output.mkdir(parents=True)
    pd.concat(maps).to_csv(output / 'coordinates.csv')
    neighbours.to_csv(output / 'neighbours.csv', index=False)
    (output / 'bundle.json').write_text(json.dumps(summary, indent=2) + '\n')
    return summary


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('features', type=Path)
    p.add_argument('study', type=Path)
    p.add_argument('manifest', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('--som-size', type=int, default=20, help='SOM grid side; 0 skips the SOM map')
    p.add_argument('--seed', type=int, default=42)
    a = p.parse_args()
    print(json.dumps(build(a.features, a.study, a.manifest, a.output, a.som_size, a.seed), indent=2))
