"""MIR experiments on Nick's FMA Small features: SOM, genre classification, similarity retrieval.

Usage: python -m timbrelio.mir.fma_experiments tracks.json out/
"""
import json
import sys
import time
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
from sklearn.decomposition import PCA
from sklearn.linear_model import LogisticRegression
from sklearn.manifold import trustworthiness
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.neighbors import KNeighborsClassifier, NearestNeighbors
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

from timbrelio.mir.genres import TOP, top_genre
from timbrelio.mir.som import SOM

SEED = 42
# Validated categorical order (dataviz reference palette), one fixed slot per genre.
COLORS = dict(zip(TOP, ["#257de0", "#f47230", "#00b894", "#f2a600",
                        "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]))
INK, INK2, GRID = "#191919", "#666666", "#e7e7e7"

GROUPS = {
    "MFCC": ["mfcc_mean", "mfcc_std"],
    "Spectral shape": ["centroid_mean", "centroid_std", "rolloff_mean", "rolloff_std",
                       "bandwidth_mean", "bandwidth_std", "contrast_mean", "contrast_std",
                       "zcr_mean", "zcr_std"],
    "Chroma": ["chroma_mean", "chroma_std"],
    "Energy & rhythm": ["rms_mean", "rms_std", "tempo", "onset_mean", "onset_std"],
}


def load(path):
    records = json.load(open(path))
    keep = [(r, top_genre(r["genres"])) for r in records]
    dropped = sum(g is None for _, g in keep)
    keep = [(r, g) for r, g in keep if g is not None]
    cols, names = [], []
    for group, fields in GROUPS.items():
        for f in fields:
            arr = np.array([np.atleast_1d(r[f]) for r, _ in keep], dtype=float)
            cols.append(arr)
            names += [(group, f"{f}[{i}]") for i in range(arr.shape[1])]
    X = np.hstack(cols)
    ok = np.isfinite(X).all(1)
    meta = {"loaded": len(records), "unresolved_genre": dropped,
            "non_finite": int((~ok).sum()), "dimensions": X.shape[1]}
    y = np.array([g for _, g in keep])[ok]
    artists = np.array([r["artist"] for r, _ in keep])[ok]
    ids = np.array([r["track id"] for r, _ in keep])[ok]
    meta["used"] = int(ok.sum())
    return X[ok], y, artists, ids, names, meta


def group_mask(names, groups):
    return np.array([g in groups for g, _ in names])


class SOMClassifier:
    """Label each SOM unit with the majority training genre; predict by best-matching unit."""
    def __init__(self, rows=20, cols=20):
        self.rows, self.cols = rows, cols

    def fit(self, X, y):
        self.scaler = StandardScaler().fit(X)
        Z = self.scaler.transform(X)
        self.som = SOM(self.rows, self.cols).fit(Z)
        bmu = self.som.bmu(Z)
        labels = np.empty(self.rows * self.cols, dtype=object)
        hit = np.zeros(self.rows * self.cols, bool)
        for u in np.unique(bmu):
            vals, counts = np.unique(y[bmu == u], return_counts=True)
            labels[u], hit[u] = vals[counts.argmax()], True
        # Empty units take the label of the nearest labelled unit in weight space.
        for u in np.where(~hit)[0]:
            d = ((self.som.W[hit] - self.som.W[u]) ** 2).sum(1)
            labels[u] = labels[hit][d.argmin()]
        self.labels = labels
        return self

    def predict(self, X):
        return self.labels[self.som.bmu(self.scaler.transform(X))]


def models():
    return {
        "k-NN (k=15, cosine)": lambda: make_pipeline(
            StandardScaler(), KNeighborsClassifier(15, metric="cosine", weights="distance")),
        "Logistic regression": lambda: make_pipeline(
            StandardScaler(), LogisticRegression(C=1.0, max_iter=3000)),
        "SVM (RBF)": lambda: make_pipeline(StandardScaler(), SVC(C=10, gamma="scale")),
        "SOM 20x20 (unit vote)": lambda: SOMClassifier(20, 20),
    }


def cross_validate(make, X, y, folds):
    accs, f1s, preds = [], [], np.empty(len(y), dtype=object)
    for tr, te in folds:
        m = make().fit(X[tr], y[tr])
        p = m.predict(X[te])
        preds[te] = p
        accs.append(accuracy_score(y[te], p))
        f1s.append(f1_score(y[te], p, average="macro"))
    return {"accuracy_mean": float(np.mean(accs)), "accuracy_sd": float(np.std(accs)),
            "macro_f1_mean": float(np.mean(f1s)), "macro_f1_sd": float(np.std(f1s))}, preds


def precision_at_k(Z, y, artists, k=5):
    """Genre precision@k of cosine nearest neighbours, with and without same-artist neighbours."""
    nn = NearestNeighbors(n_neighbors=60, metric="cosine").fit(Z)
    idx = nn.kneighbors(return_distance=False)
    any_hits, cross_hits, cross_ok = [], [], []
    for i, row in enumerate(idx):
        any_hits.append((y[row[:k]] == y[i]).mean())
        other = row[artists[row] != artists[i]][:k]
        if len(other) == k:
            cross_hits.append((y[other] == y[i]).mean())
            cross_ok.append(i)
    any_hits, cross_hits = np.array(any_hits), np.array(cross_hits)
    per_genre = {g: {"all": float(any_hits[y == g].mean()),
                     "other_artists": float(cross_hits[y[cross_ok] == g].mean())} for g in TOP}
    return {"all": float(any_hits.mean()), "other_artists": float(cross_hits.mean()),
            "other_artists_n": len(cross_ok), "per_genre": per_genre}


def unit_purity(bmu, y):
    total = 0
    for u in np.unique(bmu):
        _, c = np.unique(y[bmu == u], return_counts=True)
        total += c.max()
    return total / len(y)


def style(ax):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color("#c2c2c2")
    ax.tick_params(colors=INK2, labelsize=9)


def fig_genre_map(som, bmu, y, path):
    fig, ax = plt.subplots(figsize=(7.2, 6.4))
    for u in range(som.rows * som.cols):
        r, c = som.grid[u]
        members = y[bmu == u]
        if len(members) == 0:
            ax.add_patch(plt.Rectangle((c, r), 1, 1, facecolor="#f3f3f3", edgecolor="white", lw=2))
            continue
        vals, counts = np.unique(members, return_counts=True)
        g, purity = vals[counts.argmax()], counts.max() / counts.sum()
        side = 0.3 + 0.7 * purity          # square size encodes purity; colour stays exact
        off = (1 - side) / 2
        ax.add_patch(plt.Rectangle((c + off, r + off), side, side, facecolor=COLORS[g],
                                   edgecolor="white", lw=1))
    ax.set_xlim(0, som.cols); ax.set_ylim(som.rows, 0); ax.set_aspect("equal")
    ax.set_xticks([]); ax.set_yticks([])
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set_title("SOM (20×20) of 7,9xx FMA Small tracks — majority genre per unit".replace(
        "7,9xx", f"{len(y):,}"), loc="left", color=INK, fontsize=11)
    ax.text(0, som.rows + 0.9, "Square size = share of the unit's tracks in its majority genre (larger = purer).",
            color=INK2, fontsize=8.5, va="top")
    ax.legend(handles=[Patch(facecolor=COLORS[g], label=g) for g in TOP], loc="upper left",
              bbox_to_anchor=(1.01, 1), frameon=False, fontsize=9, labelcolor=INK)
    fig.tight_layout(); fig.savefig(path, dpi=200, bbox_inches="tight"); plt.close(fig)


def fig_u_matrix(U, path):
    fig, ax = plt.subplots(figsize=(6.4, 5.6))
    cmap = matplotlib.colors.LinearSegmentedColormap.from_list(
        "blue", ["#f4f9ff", "#9dc8f7", "#338ced", "#1757ac", "#0e3d7e"])
    im = ax.imshow(U, cmap=cmap, interpolation="nearest")
    ax.set_xticks([]); ax.set_yticks([])
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set_title("SOM U-matrix — dark ridges mark cluster boundaries", loc="left", color=INK, fontsize=11)
    cb = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.03)
    cb.set_label("Mean distance to neighbouring units", color=INK2, fontsize=9)
    cb.outline.set_visible(False); cb.ax.tick_params(colors=INK2, labelsize=8)
    fig.tight_layout(); fig.savefig(path, dpi=200, bbox_inches="tight"); plt.close(fig)


def fig_confusion(y, pred, path, title):
    cm = confusion_matrix(y, pred, labels=TOP, normalize="true")
    fig, ax = plt.subplots(figsize=(7, 6))
    cmap = matplotlib.colors.LinearSegmentedColormap.from_list(
        "blue", ["#ffffff", "#cce3fd", "#84b9f3", "#338ced", "#1757ac", "#0e3d7e"])
    ax.imshow(cm, cmap=cmap, vmin=0, vmax=1)
    for i in range(len(TOP)):
        for j in range(len(TOP)):
            ax.text(j, i, f"{cm[i, j]:.2f}", ha="center", va="center", fontsize=8.5,
                    color="white" if cm[i, j] > 0.5 else INK)
    ax.set_xticks(range(len(TOP)), TOP, rotation=40, ha="right")
    ax.set_yticks(range(len(TOP)), TOP)
    ax.set_xlabel("Predicted genre", color=INK2); ax.set_ylabel("True genre", color=INK2)
    ax.tick_params(colors=INK2, labelsize=9, length=0)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set_title(title, loc="left", color=INK, fontsize=11)
    fig.tight_layout(); fig.savefig(path, dpi=200, bbox_inches="tight"); plt.close(fig)


def fig_ablation(rows, path):
    fig, ax = plt.subplots(figsize=(7, 3.6))
    labels = [r[0] for r in rows][::-1]
    vals = [r[1] for r in rows][::-1]
    sds = [r[2] for r in rows][::-1]
    ax.barh(labels, vals, height=0.55, color="#257de0", xerr=sds,
            error_kw={"ecolor": INK2, "elinewidth": 1, "capsize": 3})
    for i, v in enumerate(vals):
        ax.text(v + sds[i] + 0.012, i, f"{v:.1%}", va="center", fontsize=9, color=INK)
    ax.axvline(1 / len(TOP), color=INK2, lw=1, ls="--")
    ax.text(1 / len(TOP) + 0.005, len(vals) - 1.5, "chance 12.5%", fontsize=8, color=INK2, va="center")
    ax.set_xlim(0, max(vals) + 0.12)
    ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    ax.grid(axis="x", color=GRID, lw=0.8); ax.set_axisbelow(True)
    style(ax)
    ax.set_title("SVM genre accuracy by feature group (artist-grouped 5-fold CV, ±1 SD)",
                 loc="left", color=INK, fontsize=11)
    fig.tight_layout(); fig.savefig(path, dpi=200, bbox_inches="tight"); plt.close(fig)


def main(src, out):
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    X, y, artists, ids, names, meta = load(src)
    print(meta)
    res = {"data": meta, "genre_counts": {g: int((y == g).sum()) for g in TOP},
           "artists": int(len(set(artists)))}
    folds = list(StratifiedGroupKFold(5, shuffle=True, random_state=SEED).split(X, y, artists))
    for tr, te in folds:
        assert not set(artists[tr]) & set(artists[te])

    # 1. Self-organizing map on all tracks (unsupervised; genre used only for evaluation).
    Z = StandardScaler().fit_transform(X)
    rng = np.random.default_rng(SEED)
    som_rows = []
    for size in (10, 15, 20, 30):
        t = time.time()
        s = SOM(size, size).fit(Z)
        b = s.bmu(Z)
        perm = np.mean([unit_purity(b, rng.permutation(y)) for _ in range(20)])
        som_rows.append({"grid": f"{size}x{size}", "units": size * size,
                         "quantization_error": s.quantization_error(Z),
                         "topographic_error": s.topographic_error(Z),
                         "empty_units": int(size * size - len(np.unique(b))),
                         "genre_purity": unit_purity(b, y), "purity_shuffled_labels": float(perm),
                         "fit_seconds": time.time() - t})
        if size == 20:
            som20, bmu20 = s, b
    res["som"] = som_rows
    pca2 = PCA(2, random_state=SEED).fit_transform(Z)
    jitter = rng.uniform(-0.3, 0.3, (len(Z), 2))
    res["trustworthiness_k10"] = {
        "SOM 20x20 (unit position)": float(trustworthiness(Z, som20.grid[bmu20] + jitter, n_neighbors=10)),
        "PCA (2 components)": float(trustworthiness(Z, pca2, n_neighbors=10)),
    }
    fig_genre_map(som20, bmu20, y, out / "fig_som_genre_map.png")
    fig_u_matrix(som20.u_matrix(), out / "fig_som_u_matrix.png")
    np.savetxt(out / "som20_assignments.csv",
               np.column_stack([ids, y, som20.grid[bmu20].astype(int)]),
               fmt="%s", delimiter=",", header="track_id,genre,som_row,som_col", comments="")

    # 2. Genre classification, artist-grouped cross-validation.
    res["classification"] = {"chance": 1 / len(TOP)}
    preds = {}
    for name, make in models().items():
        t = time.time()
        res["classification"][name], preds[name] = cross_validate(make, X, y, folds)
        res["classification"][name]["seconds"] = time.time() - t
        print(name, res["classification"][name])
    fig_confusion(y, preds["SVM (RBF)"], out / "fig_confusion_svm.png",
                  "SVM genre confusion (row-normalised, artist-grouped 5-fold CV)")
    res["per_genre_recall_svm"] = {g: float((preds["SVM (RBF)"][y == g] == g).mean()) for g in TOP}

    # 3. Feature-group ablation with the SVM.
    ablation = []
    for label, groups in [("All features (91-d)", list(GROUPS))] + [(g, [g]) for g in GROUPS]:
        m = group_mask(names, groups)
        r, _ = cross_validate(models()["SVM (RBF)"], X[:, m], y, folds)
        ablation.append((f"{label} [{m.sum()}-d]" if label in GROUPS else label,
                         r["accuracy_mean"], r["accuracy_sd"]))
        print(ablation[-1])
    res["ablation_svm"] = [{"features": a, "accuracy_mean": b, "accuracy_sd": c} for a, b, c in ablation]
    fig_ablation(ablation, out / "fig_feature_ablation.png")

    # 4. Content-based similarity retrieval.
    res["retrieval_p_at_5"] = precision_at_k(Z, y, artists, k=5)
    res["retrieval_p_at_5_mfcc_only"] = precision_at_k(
        StandardScaler().fit_transform(X[:, group_mask(names, ["MFCC"])]), y, artists, k=5)
    res["retrieval_chance"] = float(np.mean([(y == g).mean() for g in y]))

    json.dump(res, open(out / "results_fma.json", "w"), indent=2)
    print(json.dumps({k: v for k, v in res.items() if k not in ("som",)}, indent=1)[:3000])
    print(json.dumps(res["som"], indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:3])
