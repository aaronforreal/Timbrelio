"""Extract cached, track-aligned OpenL3 audio embeddings from a manifest."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import tempfile
import time
import zipfile
from dataclasses import asdict, dataclass
from importlib.metadata import version
from pathlib import Path

import numpy as np
import pandas as pd

from timbrelio.handoff import read_manifest


class AudioDataError(ValueError):
    """An individual clip cannot provide a valid audio embedding."""


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


@dataclass(frozen=True)
class EmbeddingConfig:
    input_repr: str = "mel128"
    content_type: str = "music"
    embedding_size: int = 512
    hop_size: float = 0.5
    batch_size: int = 32
    duration: float = 30.0
    seed: int = 42

    def validate(self):
        if self.input_repr not in {"mel128", "mel256", "linear"} or self.content_type not in {"music", "env"}:
            raise ValueError("Unsupported OpenL3 model configuration")
        if self.embedding_size not in {512, 6144}:
            raise ValueError("OpenL3 audio embeddings must have 512 or 6144 dimensions")
        if type(self.batch_size) is not int or self.batch_size < 1:
            raise ValueError("Batch size must be a positive integer")
        if not np.isfinite(self.hop_size) or not 0 < self.hop_size <= 1:
            raise ValueError("Hop size must be greater than zero and at most one second")
        if not np.isfinite(self.duration) or not 1 <= self.duration <= 30:
            raise ValueError("Use between one and thirty seconds of each excerpt")
        if type(self.seed) is not int or not 0 <= self.seed < 2**32:
            raise ValueError("Seed must be an integer between 0 and 2**32 - 1")


class OpenL3Backend:
    """Load the pretrained music model once and average its window embeddings."""

    def __init__(self, config):
        if sys.version_info[:2] != (3, 11):
            raise RuntimeError("OpenL3 extraction needs Python 3.11; see requirements-openl3.txt")
        try:
            import librosa
            import soundfile
            import openl3
            import tensorflow as tf
        except ImportError as error:
            raise RuntimeError("Install requirements-openl3.txt in a Python 3.11 environment") from error
        self.librosa, self.soundfile, self.openl3 = librosa, soundfile, openl3
        tf.keras.utils.set_random_seed(config.seed)
        tf.config.experimental.enable_op_determinism()
        self.model = openl3.models.load_audio_embedding_model(
            config.input_repr, config.content_type, config.embedding_size, frontend="kapre")
        weights = Path(openl3.models.get_audio_embedding_model_path(config.input_repr, config.content_type))
        self.identity = {
            "backend": "openl3", "weights_sha256": sha256(weights), "frontend": "kapre",
            "aggregation": "arithmetic mean over all window embeddings (float64 accumulation)",
            "sample_rate": 48000, "mono": "arithmetic channel mean", "center": True,
            "resampling": "librosa / soxr_hq", "deterministic_ops": True,
            "versions": {name: version(name) for name in
                         ("openl3", "tensorflow", "kapre", "librosa", "soundfile", "soxr", "numpy")},
        }

    def frames(self, path, config):
        try:
            with self.soundfile.SoundFile(path) as source:
                rate = source.samplerate
                audio = source.read(frames=int(config.duration * rate), dtype="float32", always_2d=True)
        except (OSError, RuntimeError) as error:
            raise AudioDataError("Audio could not be decoded") from error
        if not audio.size or not np.isfinite(audio).all():
            raise AudioDataError("Audio is empty or contains non-finite samples")
        audio = audio.mean(axis=1)
        if np.max(np.abs(audio)) <= 1e-8:
            raise AudioDataError("Audio is silent after mono conversion")
        if rate != 48000:
            audio = self.librosa.resample(audio, orig_sr=rate, target_sr=48000, res_type="soxr_hq")
        embedding, timestamps = self.openl3.get_audio_embedding(
            audio, 48000, model=self.model, input_repr=config.input_repr,
            frontend="kapre", center=True, hop_size=config.hop_size,
            batch_size=config.batch_size, verbose=False)
        if len(embedding) != len(timestamps) or not np.isfinite(timestamps).all():
            raise AudioDataError("OpenL3 returned invalid window timestamps")
        return embedding


def pooled_embedding(frames, dimensions):
    values = np.asarray(frames, dtype=np.float64)
    if values.ndim != 2 or values.shape[0] < 1 or values.shape[1] != dimensions or not np.isfinite(values).all():
        raise AudioDataError("OpenL3 returned invalid window embeddings")
    pooled = values.mean(axis=0)
    if not np.isfinite(pooled).all():
        raise AudioDataError("Mean embedding contains non-finite values")
    return pooled


def cache_read(path, identity, dimensions):
    try:
        with np.load(path, allow_pickle=False) as saved:
            if json.loads(str(saved["identity"].item())) != identity:
                return None
            vector = np.asarray(saved["embedding"], dtype=float)
            if vector.shape == (dimensions,) and np.isfinite(vector).all():
                return vector
    except (OSError, ValueError, KeyError, EOFError, zipfile.BadZipFile):
        pass  # Missing, obsolete and damaged entries are recomputed.
    return None


def cache_write(path, identity, vector):
    with tempfile.NamedTemporaryFile(dir=path.parent, suffix=".npz", delete=False) as temporary:
        name = Path(temporary.name)
    try:
        with name.open("wb") as output:
            np.savez_compressed(output, identity=json.dumps(identity, sort_keys=True), embedding=vector)
            output.flush()
            os.fsync(output.fileno())
        os.replace(name, path)
    finally:
        name.unlink(missing_ok=True)


def extract(manifest, audio_root, destination, cache, config=EmbeddingConfig(), *, backend=None):
    """Log bad clips, preserve string IDs, and publish one vector per valid track."""
    config.validate()
    if destination.exists():
        raise FileExistsError(destination)
    if cache.resolve().is_relative_to(destination.resolve()):
        raise ValueError("Keep the resumable cache outside the output destination")
    root = audio_root.resolve(strict=True)
    if not root.is_dir():
        raise ValueError("Audio root must be a directory")
    tracks = read_manifest(manifest).sort_index()
    if tracks.empty:
        raise ValueError("Manifest must contain at least one track")
    cache.mkdir(parents=True, exist_ok=True)
    rows, observations, engine = [], [], backend
    started = time.perf_counter()
    for track, row in tracks.iterrows():
        item_started = time.perf_counter()
        cache_hit = False
        try:
            if not row.audio_path:
                raise AudioDataError("No audio path supplied")
            path = (root / row.audio_path).resolve()
            if not path.is_relative_to(root):
                raise AudioDataError("Audio path escapes the configured root")
            if not path.is_file():
                raise AudioDataError("Audio file is missing")
            try:
                stat_before = path.stat()
                audio_hash = sha256(path)
            except OSError as error:
                raise AudioDataError("Audio could not be read") from error
            if engine is None:
                engine = OpenL3Backend(config)
            identity = {"schema_version": 1, "track_id": track, "audio_sha256": audio_hash,
                        "config": asdict(config), "model": engine.identity}
            cache_path = cache / (hashlib.sha256(track.encode()).hexdigest() + ".npz")
            vector = cache_read(cache_path, identity, config.embedding_size)
            cache_hit = vector is not None
            if vector is None:
                vector = pooled_embedding(engine.frames(path, config), config.embedding_size)
            try:
                stat_after = path.stat()
            except OSError as error:
                raise AudioDataError("Audio disappeared during extraction") from error
            if (stat_before.st_mtime_ns, stat_before.st_ctime_ns, stat_before.st_size) != (
                    stat_after.st_mtime_ns, stat_after.st_ctime_ns, stat_after.st_size):
                raise AudioDataError("Audio changed during extraction; retry this track")
            if not cache_hit:
                cache_write(cache_path, identity, vector)
            rows.append([track, *vector])
            observations.append([track, "ok", "", cache_hit, audio_hash, time.perf_counter() - item_started])
        except AudioDataError as error:
            # Model/dependency/inference failures propagate; they must never turn
            # an entire dataset into silently skipped tracks.
            observations.append([track, "skipped", str(error), False, "", time.perf_counter() - item_started])
    log = pd.DataFrame(observations, columns=["track_id", "status", "reason", "cache_hit", "audio_sha256", "seconds"])
    report = {
        "schema_version": 1, "representation": "OpenL3", "config": asdict(config),
        "model": engine.identity if engine is not None else None,
        "manifest_sha256": sha256(manifest), "requested_tracks": len(tracks),
        "successful_tracks": len(rows), "skipped_tracks": len(tracks) - len(rows),
        "cache_hits": int(log.cache_hit.sum()), "runtime_seconds": time.perf_counter() - started,
    }
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as temporary:
        staged = Path(temporary) / "extraction"
        staged.mkdir()
        pd.DataFrame(rows, columns=["track_id", *[f"openl3_{i:04d}" for i in range(config.embedding_size)]]).to_csv(
            staged / "features.csv", index=False)
        log.to_csv(staged / "tracks.csv", index=False)
        (staged / "extraction.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
        staged.rename(destination)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("manifest", "audio_root", "destination", "cache"):
        parser.add_argument(field, type=Path)
    parser.add_argument("--embedding-size", type=int, choices=[512, 6144], default=512)
    parser.add_argument("--hop-size", type=float, default=0.5)
    parser.add_argument("--batch-size", type=int, default=32)
    args = parser.parse_args()
    try:
        report = extract(args.manifest, args.audio_root, args.destination, args.cache,
                         EmbeddingConfig(embedding_size=args.embedding_size, hop_size=args.hop_size, batch_size=args.batch_size))
    except (OSError, ValueError, RuntimeError) as error:
        parser.exit(2, f"Error: {error}\n")
    print(json.dumps(report, indent=2))
    if report["successful_tracks"] == 0:
        parser.exit(2, "No usable audio; see the extraction tracks.csv for per-track reasons.\n")


if __name__ == "__main__":
    main()
