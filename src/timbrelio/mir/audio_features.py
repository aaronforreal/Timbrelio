"""NumPy/SciPy audio feature extraction matching the conventional Timbrelio feature set.

librosa is not available in every environment, so the frame-level descriptors are
implemented directly (22,050 Hz, 2,048-sample Hann frames, hop 512, as librosa's
defaults). Each descriptor is summarised by its mean and standard deviation over
frames that are not digital silence.
"""
import numpy as np
from scipy.fft import dct, rfft, rfftfreq
from scipy.signal import resample_poly

SR, N_FFT, HOP, N_MELS, N_MFCC = 22050, 2048, 512, 128, 20


def _hz_to_mel(f):
    # Slaney mel scale (librosa default).
    f = np.asarray(f, float)
    lin, logstep = f / (200.0 / 3), np.log(6.4) / 27.0
    return np.where(f >= 1000, 15 + np.log(np.maximum(f, 1e-10) / 1000) / logstep, lin)


def _mel_to_hz(m):
    m = np.asarray(m, float)
    logstep = np.log(6.4) / 27.0
    return np.where(m >= 15, 1000 * np.exp(logstep * (m - 15)), m * 200.0 / 3)


def mel_filterbank(sr=SR, n_fft=N_FFT, n_mels=N_MELS):
    freqs = rfftfreq(n_fft, 1 / sr)
    pts = _mel_to_hz(np.linspace(_hz_to_mel(0), _hz_to_mel(sr / 2), n_mels + 2))
    fb = np.zeros((n_mels, len(freqs)))
    for i in range(n_mels):
        lo, c, hi = pts[i], pts[i + 1], pts[i + 2]
        fb[i] = np.maximum(0, np.minimum((freqs - lo) / (c - lo), (hi - freqs) / (hi - c)))
        fb[i] *= 2.0 / (hi - lo)  # Slaney area normalisation
    return fb


_FB = mel_filterbank()
_FREQS = rfftfreq(N_FFT, 1 / SR)
# Chroma: map each bin >= 55 Hz to its nearest pitch class (A = 0 -> shift so C = 0).
_VALID = _FREQS >= 55
_PC = np.full(len(_FREQS), -1)
_PC[_VALID] = (np.round(12 * np.log2(_FREQS[_VALID] / 440.0)).astype(int) + 9) % 12
# Spectral contrast: 6 octave bands from 200 Hz plus the residual band above.
_EDGES = np.concatenate([[0], 200 * 2.0 ** np.arange(6), [SR / 2 + 1]])


def frames(y):
    y = np.pad(y, N_FFT // 2, mode="reflect")
    n = 1 + (len(y) - N_FFT) // HOP
    idx = np.arange(N_FFT)[None] + HOP * np.arange(n)[:, None]
    return y[idx]


def extract(y, sr):
    """Return a dict of mean/std descriptors for one mono signal."""
    y = np.asarray(y, float)
    if sr != SR:
        g = np.gcd(int(sr), SR)
        y = resample_poly(y, SR // g, int(sr) // g)
    fr = frames(y)
    mag = np.abs(rfft(fr * np.hanning(N_FFT + 1)[:-1], axis=1))   # frames x bins
    power = mag ** 2
    rms = np.sqrt((fr ** 2).mean(1))
    keep = rms > 1e-6 * max(np.abs(y).max(), 1e-12)              # drop digital silence
    if keep.sum() < 2:
        keep[:] = True
    mel = power @ _FB.T
    logmel = 10 * np.log10(np.maximum(mel, 1e-10))
    logmel = np.maximum(logmel, logmel.max() - 80)                  # top_db = 80
    mfcc = dct(logmel, type=2, norm="ortho", axis=1)[:, :N_MFCC]
    msum = mag.sum(1) + 1e-12
    centroid = (mag * _FREQS).sum(1) / msum
    bandwidth = np.sqrt((mag * (_FREQS - centroid[:, None]) ** 2).sum(1) / msum)
    cum = np.cumsum(mag, 1)
    rolloff = _FREQS[np.argmax(cum >= 0.85 * cum[:, -1:], axis=1)]
    zcr = (np.abs(np.diff(np.signbit(fr).astype(int), axis=1)) > 0).mean(1)
    chroma = np.zeros((len(fr), 12))
    for p in range(12):
        chroma[:, p] = power[:, _PC == p].sum(1)
    chroma /= chroma.max(1, keepdims=True) + 1e-12
    contrast = np.zeros((len(fr), 7))
    for b in range(7):
        band = mag[:, (_FREQS >= _EDGES[b]) & (_FREQS < _EDGES[b + 1])]
        s = np.sort(band, 1)
        q = max(1, int(round(0.02 * band.shape[1])))
        peak, valley = s[:, -q:].mean(1), s[:, :q].mean(1)
        contrast[:, b] = 10 * np.log10(peak + 1e-10) - 10 * np.log10(valley + 1e-10)
    onset = np.concatenate([[0], np.maximum(0, np.diff(logmel, axis=0)).mean(1)])

    out = {}
    for name, v in [("mfcc", mfcc), ("centroid", centroid), ("zcr", zcr), ("rms", rms),
                    ("chroma", chroma), ("contrast", contrast), ("rolloff", rolloff),
                    ("bandwidth", bandwidth), ("onset", onset)]:
        v = v[keep]
        out[f"{name}_mean"] = np.atleast_1d(v.mean(0))
        out[f"{name}_std"] = np.atleast_1d(v.std(0))
    return out
