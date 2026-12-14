#imports
import librosa
import pandas as pd
import numpy as np
import json
import os
import time
from track import Track
from pathlib import Path

start_time = time.time()

# calculate mfcc's on a track and then get 20 means and 20 stds for that track
def get_mfcc(track):
    mfcc = librosa.feature.mfcc(y = track.audio, sr = track.sample_rate)

    mfcc_mean = np.mean(mfcc, axis=1)
    mfcc_std = np.std(mfcc, axis=1)

    track.mfcc_mean = mfcc_mean
    track.mfcc_std = mfcc_std

# calculate centroid and get the mean and std for that track
def get_spectral_centroid(track):
    centroid = librosa.feature.spectral_centroid(y = track.audio, sr = track.sample_rate)

    centroid_mean = np.mean(centroid, axis=1)
    centroid_std = np.std(centroid, axis=1)

    track.centroid_mean = centroid_mean
    track.centroid_std = centroid_std

# calculate zero crossing rate mean and std
def get_zero_crossings(track):
    zcr = librosa.feature.zero_crossing_rate(track.audio)

    zcr_mean = np.mean(zcr, axis=1)
    zcr_std = np.std(zcr, axis=1)

    track.zcr_mean = zcr_mean
    track.zcr_std = zcr_std

# calculate rms mean and std
def get_rms(track):
    rms = librosa.feature.rms(y=track.audio)

    rms_mean = np.mean(rms, axis=1)
    rms_std = np.std(rms, axis=1)

    track.rms_mean = rms_mean
    track.rms_std = rms_std

# get the chroma stats
def get_chroma(track):
    chroma = librosa.feature.chroma_stft(y=track.audio, sr=track.sample_rate)

    chroma_mean = np.mean(chroma, axis=1)
    chroma_std = np.std(chroma, axis=1)

    track.chroma_mean = chroma_mean
    track.chroma_std = chroma_std

# get spectral contrast stats
def get_spectral_contrast(track):
    contrast = librosa.feature.spectral_contrast(y=track.audio, sr=track.sample_rate)

    contrast_mean = np.mean(contrast, axis=1)
    contrast_std = np.std(contrast, axis=1)

    track.contrast_mean = contrast_mean
    track.contrast_std = contrast_std

# get those dang fine roll-off stats you know what I mean
def get_rolloff(track):
    rolloff = librosa.feature.spectral_rolloff(y=track.audio, sr=track.sample_rate)

    rolloff_mean = np.mean(rolloff, axis=1)
    rolloff_std = np.std(rolloff, axis=1)

    track.rolloff_mean = rolloff_mean
    track.rolloff_std = rolloff_std

# I mean like come on you know what this does at this point
def get_bandwidth(track):
    bandwidth = librosa.feature.spectral_bandwidth(y=track.audio, sr=track.sample_rate)

    bandwidth_mean = np.mean(bandwidth, axis=1)
    bandwidth_std = np.std(bandwidth, axis=1)

    track.bandwidth_mean = bandwidth_mean
    track.bandwidth_std = bandwidth_std

# Tempo time, I'm making this a float so it goes into json better
def get_tempo(track):
    tempo, _ = librosa.beat.beat_track(y=track.audio, sr=track.sample_rate)

    track.tempo = float(np.asarray(tempo).squeeze())

# same thing as above but for onset stats
def get_onset(track):
    onset = librosa.onset.onset_strength(y=track.audio, sr=track.sample_rate)

    onset_mean = np.mean(onset)
    onset_std = np.std(onset)

    track.onset_mean = float(onset_mean)
    track.onset_std = float(onset_std)

# setup for the major loop
path_og = Path("fma_small")
invalid_files = []
invalid_file_count = 0

# check if songs have already been run and load them if they have been
try:
    with open("tracks.json", "r") as file:
        tracks = json.load(file)
except FileNotFoundError:
    tracks = []

# get the genres that have already been counted
try:
    with open("genre_count.json", "r") as file:
        genre_count = json.load(file)
except FileNotFoundError:
    genre_count = {}

# get the ids of all tracks already proccessed
processed_tracks = {track["track id"] for track in tracks}

### Loop over all songs
for file in path_og.rglob("*.mp3"):
    if file.is_file():
        # Skip tracks already processed
        track_id = file.stem
        if track_id in processed_tracks:
            print(f"Skipping {track_id} - already processed")
            continue

        # get path to song
        #path = Path("fma_small/000/000002.mp3")
        path_name = str(file)

        # create the track and load the audio
        track = Track(file.stem, path_name)
        try:
            track.audio, track.sample_rate = librosa.load(file, sr=22050, mono=True)
        except:
            invalid_files.append(file.stem)
            invalid_file_count += 1
            # save to a temp file to avoid half written files if it crashes
            temp_file_inv = "invalid_temp.json"
    
            with open(temp_file_inv, "w") as file:
                json.dump(invalid_files, file, indent=4)
    
            # Replace the old json with the new one.
            os.replace(temp_file_inv, "invalid_tracks.json")
            continue

        # get metadata
        df = pd.read_csv("fma_metadata/tracks.csv", low_memory=False)

        row = df[df.iloc[:, 0] == str(int(file.stem))]
        title_column = "track.19"
        artist_column = "artist.12"
        album_column = "album.10"
        genres_column = "track.8"
        track.title = row[title_column].iloc[0]
        track.artist = row[artist_column].iloc[0]
        track.album = row[album_column].iloc[0]

        # get genres
        genre_titles = []
        genres = row[genres_column].iloc[0]
        genres_list = genres.strip("[]").split(",")
        genres_list = [int(x) for x in genres_list]
        df_genres = pd.read_csv("fma_metadata/genres.csv")
        # Add all genres listed to track object
        genre_column = "title"
        for genre in genres_list:
            genre_row = df_genres[df_genres.iloc[:, 0] == genre]
            genre_titles.append(genre_row[genre_column].iloc[0])
        track.genres = genre_titles

        # calculate feature stats
        get_mfcc(track)
        get_spectral_centroid(track)
        get_zero_crossings(track)
        get_rms(track)
        get_chroma(track)
        get_spectral_contrast(track)
        get_rolloff(track)
        get_bandwidth(track)
        get_tempo(track)
        get_onset(track)

        data = track.save()
        print(data)

        tracks.append(data)

        # save to a temp file to avoid half written files if it crashes
        temp_file = "tracks_temp.json"

        with open(temp_file, "w") as file:
            json.dump(tracks, file, indent=4)

        # Replace the old json with the new one.
        os.replace(temp_file, "tracks.json")

        # add genres to genre count
        for genre in track.genres:
            if genre in genre_count:
                genre_count[genre] += 1
            else:
                genre_count[genre] = 1
        print(genre_count)

            # save to a temp file to avoid half written files if it crashes
        temp_file_genre = "genre_temp.json"

        with open(temp_file_genre, "w") as file:
            json.dump(genre_count, file, indent=4)

        # Replace the old json with the new one.
        os.replace(temp_file_genre, "genre_count.json")

end_time = time.time()

print(f"Total runtime: {end_time - start_time:.2f} seconds")
print("You are all done!")
# df["genre_id"] # get column
# df.iloc[11] # get row
# df.iloc[11]["title"] # get cell