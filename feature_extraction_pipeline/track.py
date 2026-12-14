# imports
import json
class Track:
    def __init__(self, track_id, filepath):
        # General track info
        self.track_id = track_id
        self.filepath = filepath

        # Track audio info
        self.audio = None
        self.sample_rate = None

        # Track metadata (from tracks.csv)
        self.title = None
        self.artist = None
        self.album = None
        self.genres = None

        # Track features
        self.mfcc_mean = None
        self.mfcc_std = None
        self.centroid_mean = None
        self.centroid_std = None
        self.zcr_mean = None
        self.zcr_std = None
        self.rms_mean = None
        self.rms_std = None
        self.chroma_mean = None
        self.chroma_std = None
        self.contrast_mean = None
        self.contrast_std = None
        self.rolloff_mean = None
        self.rolloff_std = None
        self.bandwidth_mean = None
        self.bandwidth_std = None
        self.tempo = None
        self.onset_mean = None
        self.onset_std = None

    def __str__(self):
        return f"id: {self.track_id}\nfilepath: {self.filepath}\nsample rate: {self.sample_rate}\ntitle: {self.title}\nartist: {self.artist}\nalbum: {self.album}\ngenres: {self.genres}"

    def print_stats(self):
        print("mfcc mean: ", self.mfcc_mean)
        print("mfcc std: ", self.mfcc_std)
        print("centroid mean: ", self.centroid_mean)
        print("centroid std: ", self.centroid_std)
        print("zero crossings mean: ", self.zcr_mean)
        print("zero crossings std: ", self.zcr_std)
        print("rms mean: ", self.rms_mean)
        print("rms std: ", self.rms_std)
        print("chroma mean: ", self.chroma_mean)
        print("chroma std: ", self.chroma_std)
        print("contrast mean: ", self.contrast_mean)
        print("contrast std: ", self.contrast_std)
        print("rolloff mean: ", self.rolloff_mean)
        print("rolloff std: ", self.rolloff_std)
        print("bandwidth mean: ", self.bandwidth_mean)
        print("bandwidth std: ", self.bandwidth_std)
        print("tempo: ", self.tempo)
        print("onset mean: ", self.onset_mean)
        print("onset std: ", self.onset_std)

    def save(self):
        data = {
            "track id" : self.track_id,
            "filepath" : self.filepath,
            "sample rate" : self.sample_rate,
            "title" : self.title,
            "artist" : self.artist,
            "album" : self.album,
            "genres" : self.genres,
            "mfcc_mean": self.mfcc_mean.tolist(),
            "mfcc_std": self.mfcc_std.tolist(),
            "centroid_mean": self.centroid_mean.tolist(),
            "centroid_std": self.centroid_std.tolist(),
            "zcr_mean": self.zcr_mean.tolist(),
            "zcr_std": self.zcr_std.tolist(),
            "rms_mean": self.rms_mean.tolist(),
            "rms_std": self.rms_std.tolist(),
            "chroma_mean": self.chroma_mean.tolist(),
            "chroma_std": self.chroma_std.tolist(),
            "contrast_mean": self.contrast_mean.tolist(),
            "contrast_std": self.contrast_std.tolist(),
            "rolloff_mean": self.rolloff_mean.tolist(),
            "rolloff_std": self.rolloff_std.tolist(),
            "bandwidth_mean": self.bandwidth_mean.tolist(),
            "bandwidth_std": self.bandwidth_std.tolist(),
            "tempo": self.tempo,
            "onset_mean": self.onset_mean,
            "onset_std": self.onset_std
        }
        return data