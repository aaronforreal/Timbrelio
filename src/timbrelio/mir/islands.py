"""Islands of Music views: Smoothed Data Histograms of a SOM, labelled at their peaks.

Following Pampalk, Rauber & Merkl (2002): each item votes for its s closest SOM units
(s = 3, the value used for their music map), the vote grid is interpolated with a
spline and drawn as filled contours, and dense regions appear as islands.

Usage:
    python -m timbrelio.mir.islands fma tracks.json out/
    python -m timbrelio.mir.islands freesound out_freesound/esc50_features.csv out/
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patheffects as pe
from scipy.ndimage import maximum_filter, zoom
from sklearn.preprocessing import StandardScaler

from timbrelio.mir.som import SOM, smoothed_data_histogram

INK, INK2 = "#191919", "#666666"
SEA_TO_LAND = matplotlib.colors.LinearSegmentedColormap.from_list(
    "islands", ["#f4f9ff", "#cce3fd", "#84b9f3", "#338ced", "#1757ac", "#0e3d7e"])


def peaks(density, labels, bmu, rows, cols, max_labels=12):
    """Local maxima of the density (8-neighbourhood), each named by the majority label
    of the items whose best unit lies in its 3x3 neighbourhood."""
    is_peak = (density == maximum_filter(density, size=3, mode="constant")) & (density > np.median(density))
    r_bmu, c_bmu = np.divmod(bmu, cols)
    found = []
    for r, c in zip(*np.where(is_peak)):
        near = (np.abs(r_bmu - r) <= 1) & (np.abs(c_bmu - c) <= 1)
        if not near.any():
            continue
        vals, counts = np.unique(labels[near], return_counts=True)
        found.append((density[r, c], r, c, vals[counts.argmax()], counts.max() / counts.sum()))
    found.sort(reverse=True)
    kept = []
    for f in found:  # one label per island: drop weaker peaks with the same label nearby
        if all(not (k[3] == f[3] and abs(k[1] - f[1]) + abs(k[2] - f[2]) <= 4) for k in kept):
            kept.append(f)
    return kept[:max_labels]


def draw(ax, density, found, title, upsample=8):
    rows, cols = density.shape
    smooth = zoom(density, upsample, order=3)
    smooth = np.clip(smooth, density.min(), None)
    extent = (-0.5, cols - 0.5, rows - 0.5, -0.5)
    ax.contourf(smooth, levels=7, cmap=SEA_TO_LAND, extent=extent, origin="upper")
    ax.contour(smooth, levels=7, colors="white", linewidths=0.4, extent=extent, origin="upper")
    for _, r, c, name, purity in found:
        r, c = min(max(r, 0.6), rows - 1.6), min(max(c, 1.2), cols - 2.2)   # keep labels inside
        ax.text(c, r, f"{name.replace('_', ' ')}\n{purity:.0%}", ha="center", va="center", fontsize=7,
                color=INK, path_effects=[pe.withStroke(linewidth=2.5, foreground="white")])
    ax.set_xlim(-0.5, cols - 0.5); ax.set_ylim(rows - 0.5, -0.5); ax.set_aspect("equal")
    ax.set_xticks([]); ax.set_yticks([])
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set_title(title, loc="left", color=INK, fontsize=10)


def islands(X, labels, size, out_png, title, s_values=(1, 8), main_s=3):
    Z = StandardScaler().fit_transform(X)
    som = SOM(size, size).fit(Z)
    bmu = som.bmu(Z)
    result = {"grid": f"{size}x{size}", "s_main": main_s, "peaks": {}}
    fig = plt.figure(figsize=(10, 6.6))
    grid = fig.add_gridspec(2, 2, width_ratios=[2.1, 1], hspace=0.22, wspace=0.06)
    main = fig.add_subplot(grid[:, 0])
    density = smoothed_data_histogram(som, Z, main_s)
    found = peaks(density, labels, bmu, size, size)
    draw(main, density, found, f"{title}\nSmoothed Data Histogram, s = {main_s}")
    result["peaks"][main_s] = [{"row": int(r), "col": int(c), "label": n, "purity": float(p)}
                               for _, r, c, n, p in found]
    for i, s in enumerate(s_values):
        ax = fig.add_subplot(grid[i, 1])
        d = smoothed_data_histogram(som, Z, s)
        draw(ax, d, [], f"s = {s}" + (" (plain hit histogram)" if s == 1 else " (smoother)"))
    fig.text(0.125, 0.04, "Darker = more items vote for that area (islands). Labels: majority label "
             "around each peak and its share. Right: smoothing s = 1 (plain hits) and s = 8.",
             color=INK2, fontsize=8.5)
    fig.savefig(out_png, dpi=200, bbox_inches="tight"); plt.close(fig)
    return result


def main(kind, src, out):
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    if kind == "fma":
        from timbrelio.mir.fma_experiments import load
        X, y, *_ = load(src)
        res = islands(X, y, 20, out / "fig_fma_islands.png", "Islands of Music: FMA Small (20×20 SOM)")
    else:
        df = pd.read_csv(src)
        X = df[[c for c in df.columns if "[" in c]].to_numpy(float)
        res = islands(X, df.category.to_numpy(), 15, out / "fig_freesound_islands.png",
                      "Islands of Sound: ESC-50 Freesound clips (15×15 SOM)")
    json.dump(res, open(out / f"islands_{kind}.json", "w"), indent=2)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:4])
