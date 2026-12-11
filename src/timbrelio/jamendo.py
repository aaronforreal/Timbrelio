"""Evaluate official Jamendo descriptors with multilabel, artist-excluded retrieval."""
import argparse
import csv
import hashlib
import json
import tarfile
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.metrics import pairwise_distances
from sklearn.preprocessing import StandardScaler


def metadata(path):
    records = {}
    with Path(path).open() as stream:
        rows = csv.reader(stream, delimiter='\t'); next(rows)
        for row in rows:
            if len(row) < 6 or row[0] in records:
                raise ValueError('Malformed or duplicate Jamendo track')
            records[row[0]] = {'artist': row[1], 'tags': set(row[5:]), 'audio_path': row[3]}
    return records


def descriptors(archive, records):
    rows = []
    with tarfile.open(archive) as source:
        for member in source:
            if not member.isfile() or not member.name.endswith('.json'): continue
            track = f'track_{int(Path(member.name).stem):07d}'
            if track not in records: continue
            data = json.load(source.extractfile(member))
            row = {'track_id': track}
            for name in ('spectral_centroid','spectral_rolloff','spectral_flux','spectral_rms','zerocrossingrate','dissonance'):
                for stat in ('mean','var'):
                    row[f'{name}_{stat}'] = float(data['lowlevel'][name][stat])
            row['bpm'] = float(data['rhythm']['bpm'])
            if not np.isfinite(list(row.values())[1:]).all(): raise ValueError('Nonfinite descriptor')
            rows.append(row)
    frame = pd.DataFrame(rows).sort_values('track_id').reset_index(drop=True)
    if frame.empty or frame.track_id.duplicated().any(): raise ValueError('Empty or duplicate descriptors')
    return frame


def score(neighbours, records, category):
    prefix = category + '---'
    rows = []
    for track, found in neighbours.items():
        tags = {t for t in records[track]['tags'] if t.startswith(prefix)}
        if not tags: continue
        relevant = [bool(tags & records[n]['tags']) for n in found]
        rows.append({'track_id':track, 'precision_at_5':sum(relevant)/5})
    return rows


def run(archive, labels, output, checksum, seed=42):
    if output.exists(): raise FileExistsError(output)
    if hashlib.sha256(archive.read_bytes()).hexdigest() != checksum: raise ValueError('Archive checksum mismatch')
    records = metadata(labels); frame = descriptors(archive, records)
    if len(frame) < 6: raise ValueError('Need at least six tracks')
    ids = frame.track_id.tolist(); x = StandardScaler().fit_transform(frame.iloc[:,1:])
    distance = pairwise_distances(x, metric='cosine'); np.fill_diagonal(distance, np.inf)
    rng = np.random.default_rng(seed); summaries = {}; saved=[]
    for exclude_artist in (False, True):
        neighbours={}; randoms={}
        for i, track in enumerate(ids):
            candidates = [j for j,n in enumerate(ids) if i != j and (not exclude_artist or records[n]['artist'] != records[track]['artist'])]
            if len(candidates)<5: continue
            ranked=sorted(candidates,key=lambda j:(distance[i,j],ids[j]))[:5]
            neighbours[track]=[ids[j] for j in ranked]
            randoms[track]=[ids[j] for j in rng.choice(candidates,5,replace=False)]
            for rank,j in enumerate(ranked,1): saved.append({'seed_track_id':track,'neighbour_track_id':ids[j],'rank':rank,'distance':distance[i,j],'artist_excluded':exclude_artist})
        for category in ('genre','instrument','mood/theme'):
            actual=score(neighbours,records,category); baseline=score(randoms,records,category)
            if not actual: continue
            values=np.array([r['precision_at_5'] for r in actual]); random_values=np.array([r['precision_at_5'] for r in baseline])
            # Artist-block bootstrap accounts for correlated tracks by one artist.
            artists=sorted({records[r['track_id']]['artist'] for r in actual})
            blocks=[np.flatnonzero([records[r['track_id']]['artist']==a for r in actual]) for a in artists]
            deltas=[]
            for _ in range(1000):
                idx=np.concatenate([blocks[j] for j in rng.integers(0,len(blocks),len(blocks))]);deltas.append(float((values[idx]-random_values[idx]).mean()))
            summaries[f'{category}:artist_excluded={exclude_artist}']={'eligible_seeds':len(actual),'precision_at_5':float(values.mean()),'random_precision_at_5':float(random_values.mean()),'difference_artist_bootstrap_95ci':np.quantile(deltas,[.025,.975]).tolist()}
    output.mkdir(parents=True); frame.to_csv(output/'features.csv',index=False);pd.DataFrame(saved).to_csv(output/'neighbours.csv',index=False)
    result={'tracks':len(ids),'features':13,'archive_sha256':checksum,'metadata_sha256':hashlib.sha256(labels.read_bytes()).hexdigest(),'seed':seed,'results':summaries,'limitations':['Single official shard 00, not a random sample of the full dataset.','Official Essentia descriptors differ from FMA librosa features; scores are not a controlled cross-dataset comparison.','Unannotated tags are treated as nonmatches; metadata is incomplete.','Bootstrap intervals are descriptive; this is not an artist-held-out trained model.']}
    (output/'analysis.json').write_text(json.dumps(result,indent=2));return result

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('archive',type=Path);p.add_argument('metadata',type=Path);p.add_argument('output',type=Path);p.add_argument('--sha256',required=True);a=p.parse_args();print(json.dumps(run(a.archive,a.metadata,a.output,a.sha256),indent=2))
