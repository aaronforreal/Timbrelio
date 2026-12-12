"""A batch Self-Organizing Map (Kohonen) in NumPy, with standard quality measures."""
import numpy as np


class SOM:
    def __init__(self, rows, cols, n_iter=40, sigma_start=None, sigma_end=0.7, seed=0, init="pca"):
        if init not in ("pca", "random"):
            raise ValueError("init must be 'pca' or 'random'")
        self.rows, self.cols, self.n_iter, self.init = rows, cols, n_iter, init
        self.sigma_start = sigma_start or max(rows, cols) / 2
        self.sigma_end, self.seed = sigma_end, seed
        r, c = np.meshgrid(np.arange(rows), np.arange(cols), indexing="ij")
        self.grid = np.column_stack([r.ravel(), c.ravel()]).astype(float)  # unit -> (row, col)
        self.grid_d2 = ((self.grid[:, None] - self.grid[None]) ** 2).sum(-1)

    def _init_pca(self, X):
        # Linear initialisation on the plane of the first two principal components.
        mean = X.mean(0)
        _, s, vt = np.linalg.svd(X - mean, full_matrices=False)
        scale = s[:2] / np.sqrt(len(X))
        r = np.linspace(-1, 1, self.rows)[self.grid[:, 0].astype(int)]
        c = np.linspace(-1, 1, self.cols)[self.grid[:, 1].astype(int)]
        return mean + 2 * (r[:, None] * scale[0] * vt[0] + c[:, None] * scale[1] * vt[1])

    def _dist2(self, X):
        return (X ** 2).sum(1)[:, None] - 2 * X @ self.W.T + (self.W ** 2).sum(1)[None]

    def _init_random(self, X):
        # Each unit starts at a different randomly chosen sample (seeded).
        rng = np.random.default_rng(self.seed)
        return X[rng.choice(len(X), self.rows * self.cols, replace=len(X) < self.rows * self.cols)].copy()

    def fit(self, X):
        self.W = self._init_pca(X) if self.init == "pca" else self._init_random(X)
        sigmas = self.sigma_start * (self.sigma_end / self.sigma_start) ** (
            np.arange(self.n_iter) / max(self.n_iter - 1, 1))
        for sigma in sigmas:
            bmu = self._dist2(X).argmin(1)
            h = np.exp(-self.grid_d2 / (2 * sigma ** 2))       # unit x unit neighbourhood
            hb = h[:, bmu]                                       # unit x sample
            self.W = (hb @ X) / hb.sum(1, keepdims=True)
        return self

    def bmu(self, X):
        return self._dist2(X).argmin(1)

    def quantization_error(self, X):
        return float(np.sqrt(np.maximum(self._dist2(X).min(1), 0)).mean())

    def topographic_error(self, X):
        """Share of samples whose two best-matching units are not grid neighbours."""
        best2 = np.argsort(self._dist2(X), axis=1)[:, :2]
        d = np.abs(self.grid[best2[:, 0]] - self.grid[best2[:, 1]]).max(1)
        return float((d > 1).mean())

    def u_matrix(self):
        """Mean distance from each unit's weights to its 4-connected grid neighbours."""
        W = self.W.reshape(self.rows, self.cols, -1)
        U = np.zeros((self.rows, self.cols))
        for i in range(self.rows):
            for j in range(self.cols):
                nb = [(i + a, j + b) for a, b in ((-1, 0), (1, 0), (0, -1), (0, 1))
                      if 0 <= i + a < self.rows and 0 <= j + b < self.cols]
                U[i, j] = np.mean([np.linalg.norm(W[i, j] - W[p]) for p in nb])
        return U


def som_coordinates(values, rows=20, cols=20, seed=42, spread=0.35):
    """2-D browser coordinates from a SOM: each track's best-matching unit (col, row),
    plus a small seeded offset so tracks that share a unit do not hide each other.
    The y axis is flipped so that row 0 is drawn at the top, as in the SOM figures."""
    som = SOM(rows, cols).fit(values)
    bmu = som.bmu(values)
    offset = np.random.default_rng(seed).uniform(-spread, spread, (len(values), 2))
    xy = np.column_stack([som.grid[bmu, 1], -som.grid[bmu, 0]]) + offset
    quality = {"grid": f"{rows}x{cols}", "quantization_error": som.quantization_error(values),
               "topographic_error": som.topographic_error(values),
               "empty_units": int(rows * cols - len(np.unique(bmu)))}
    return xy, quality


def smoothed_data_histogram(som, X, s=3):
    """Smoothed Data Histogram (Pampalk, Rauber & Merkl 2002), the "Islands of Music" view.

    Each item votes for its ``s`` closest units: the closest gets s, the next s-1, ...,
    the s-th gets 1, normalised so that each item's votes sum to 1. ``s = 1`` is the plain
    hit histogram. Returns a (rows, cols) density grid.
    """
    order = np.argsort(som._dist2(X), axis=1)[:, :s]
    weights = np.arange(s, 0, -1) / (s * (s + 1) / 2)
    density = np.zeros(som.rows * som.cols)
    np.add.at(density, order.ravel(), np.tile(weights, len(X)))
    return density.reshape(som.rows, som.cols)
