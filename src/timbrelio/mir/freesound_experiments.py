"""MIR experiments on Freesound sound effects (ESC-50): features, SOM, classification, retrieval.

ESC-50 holds 2,000 five-second clips cut from Freesound.org recordings, in 50 classes
(40 clips each) grouped into 5 major categories, with 5 predefined folds that keep
clips from the same Freesound source file together.

Usage: python -m timbrelio.mir.freesound_experiments <ESC-50 repo dir> out_freesound/
"""
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
from scipy.io import wavfile
from sklearn.decomposition import PCA
from sklearn.manifold import trustworthiness
from sklearn.metrics import accuracy_score, f1_score
from sklearn.neighbors import NearestNeighbors
from sklearn.preprocessing import StandardScaler

from timbrelio.mir.audio_features import extract
from timbrelio.mir.fma_experiments import SOMClassifier, models, unit_purity, INK, INK2
from timbrelio.mir.som import SOM

SEED = 42
MAJOR = ["Animals", "Natural soundscapes & water", "Human, non-speech",
         "Interior / domestic", "Exterior / urban"]
MAJOR_COLORS = dict(zip(MAJOR, ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"]))
FIELDS = ["mfcc", "centroid", "zcr", "rms", "chroma", "contrast", "rolloff", "bandwidth", "onset"]


def build_features(root, cache):
    if cache.exists():
        return pd.read_csv(cache, dtype={"filename": str})
    meta = pd.read_csv(root / "meta" / "esc50.csv")
    rows = []
    t = time.time()
    for i, r in meta.iterrows():
        sr, y = wavfile.read(root / "audio" / r.filename)
        y = y.astype(float) / 32768.0
        f = extract(y, sr)
        row = {"filename": r.filename}
        for k in FIELDS:
            for stat in ("mean", "std"):
                for j, v in enumerate(f[f"{k}_{stat}"]):
                    row[f"{k}_{stat}[{j}]"] = float(v)
        rows.append(row)
        if i % 250 == 0:
            print(i, f"{time.time() - t:.0f}s", flush=True)
    feats = meta.merge(pd.DataFrame(rows), on="filename")
    feats["major"] = [MAJOR[t // 10] for t in feats.target]
    feats.to_csv(cache, index=False)
    return feats


def evaluate(X, y, folds_col, som_size):
    res, preds = {}, {}
    folds = [(np.where(folds_col != k)[0], np.where(folds_col == k)[0]) for k in sorted(set(folds_col))]
    makers = dict(models())
    makers.pop("SOM 20x20 (unit vote)")
    makers[f"SOM {som_size}x{som_size} (unit vote)"] = lambda: SOMClassifier(som_size, som_size)
    for name, make in makers.items():
        accs, f1s, p = [], [], np.empty(len(y), dtype=object)
        for tr, te in folds:
            m = make().fit(X[tr], y[tr])
            p[te] = m.predict(X[te])
            accs.append(accuracy_score(y[te], p[te]))
            f1s.append(f1_score(y[te], p[te], average="macro"))
        res[name] = {"accuracy_mean": float(np.mean(accs)), "accuracy_sd": float(np.std(accs)),
                     "macro_f1_mean": float(np.mean(f1s))}
        preds[name] = p
    return res, preds


def precision_at_5(Z, y, groups):
    idx = NearestNeighbors(n_neighbors=40, metric="cosine").fit(Z).kneighbors(return_distance=False)
    a, b = [], []
    for i, row in enumerate(idx):
        a.append((y[row[:5]] == y[i]).mean())
        other = row[groups[row] != groups[i]][:5]
        b.append((y[other] == y[i]).mean())
    return {"all": float(np.mean(a)), "other_source_files": float(np.mean(b))}


CLASS_TARGET = {}


def fig_map(som, bmu, fine, major, path):
    fig, ax = plt.subplots(figsize=(8.6, 7.4))
    for u in range(som.rows * som.cols):
        r, c = som.grid[u]
        m = bmu == u
        if not m.any():
            ax.add_patch(plt.Rectangle((c + .05, r + .05), .9, .9, facecolor="#f3f3f3", edgecolor="none"))
            continue
        vals, counts = np.unique(fine[m], return_counts=True)
        cls = vals[counts.argmax()]
        maj = MAJOR[CLASS_TARGET[cls] // 10]          # colour = category of the labelled class
        ax.add_patch(plt.Rectangle((c + .05, r + .05), .9, .9, facecolor=MAJOR_COLORS[maj],
                                   edgecolor="none"))
        label = cls.replace("_", "\n") if "_" in cls or len(cls) <= 10 else cls[:7] + "-\n" + cls[7:]
        ax.text(c + .5, r + .5, label, ha="center", va="center",
                fontsize=4.6, color="#ffffff" if maj == "Animals" else INK,
                linespacing=0.9)
    ax.set_xlim(0, som.cols); ax.set_ylim(som.rows, 0); ax.set_aspect("equal")
    ax.set_xticks([]); ax.set_yticks([])
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set_title(f"SOM ({som.rows}×{som.cols}) of 2,000 Freesound clips (ESC-50)",
                 loc="left", color=INK, fontsize=11)
    ax.text(0, som.rows + 0.5, "Label = most common class in the unit; colour = that class's ESC-50 category.", color=INK2, fontsize=8, va="top")
    ax.legend(handles=[Patch(facecolor=MAJOR_COLORS[g], label=g) for g in MAJOR],
              loc="upper left", bbox_to_anchor=(1.01, 1), frameon=False, fontsize=9, labelcolor=INK)
    fig.tight_layout(); fig.savefig(path, dpi=220, bbox_inches="tight"); plt.close(fig)


def main(root, out):
    root, out = Path(root), Path(out)
    out.mkdir(parents=True, exist_ok=True)
    df = build_features(root, out / "esc50_features.csv")
    feat_cols = [c for c in df.columns if "[" in c]
    X = df[feat_cols].to_numpy(float)
    fine, major = df.category.to_numpy(), df.major.to_numpy()
    res = {"clips": len(df), "classes": int(df.category.nunique()), "dimensions": len(feat_cols),
           "source_files": int(df.src_file.nunique())}

    # SOM on all clips (unsupervised).
    Z = StandardScaler().fit_transform(X)
    rng = np.random.default_rng(SEED)
    res["som"] = []
    for size in (10, 15, 20):
        s = SOM(size, size).fit(Z)
        b = s.bmu(Z)
        res["som"].append({
            "grid": f"{size}x{size}", "quantization_error": s.quantization_error(Z),
            "topographic_error": s.topographic_error(Z), "empty_units": int(size * size - len(np.unique(b))),
            "purity_class": unit_purity(b, fine),
            "purity_class_shuffled": float(np.mean([unit_purity(b, rng.permutation(fine)) for _ in range(20)])),
            "purity_major": unit_purity(b, major),
            "purity_major_shuffled": float(np.mean([unit_purity(b, rng.permutation(major)) for _ in range(20)]))})
        if size == 15:
            som15, bmu15 = s, b
    jitter = rng.uniform(-0.3, 0.3, (len(Z), 2))
    res["trustworthiness_k10"] = {
        "SOM 15x15": float(trustworthiness(Z, som15.grid[bmu15] + jitter, n_neighbors=10)),
        "PCA (2 components)": float(trustworthiness(Z, PCA(2, random_state=SEED).fit_transform(Z), n_neighbors=10))}
    CLASS_TARGET.update(dict(zip(df.category, df.target)))
    fig_map(som15, bmu15, fine, major, out / "fig_freesound_som.png")

    # Classification with the official ESC-50 folds.
    res["classification_50"], p50 = evaluate(X, fine, df.fold.to_numpy(), 15)
    res["classification_5_major"], _ = evaluate(X, major, df.fold.to_numpy(), 15)
    best = p50["SVM (RBF)"]
    per_class = {c: float((best[fine == c] == c).mean()) for c in sorted(set(fine))}
    res["svm_per_class_recall"] = dict(sorted(per_class.items(), key=lambda kv: -kv[1]))

    # Retrieval: genre-free query by example; exclude clips cut from the same Freesound file.
    res["retrieval_p_at_5"] = precision_at_5(Z, fine, df.src_file.to_numpy())
    res["retrieval_chance"] = 39 / 1999
    json.dump(res, open(out / "results_freesound.json", "w"), indent=2)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:3])
