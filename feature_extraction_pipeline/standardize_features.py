import json
import pandas as pd
import numpy as np
from sklearn.preprocessing import StandardScaler

# load the saved track data
with open("tracks.json", "r") as file:
    tracks = json.load(file)

# turn the list of tracks into a dataframe
df = pd.DataFrame(tracks)

# make the features with multiple values into seperate columns
df = pd.concat([
    df.drop(columns=[
        "mfcc_mean", "mfcc_std",
        "chroma_mean", "chroma_std",
        "contrast_mean", "contrast_std"
    ]),
    pd.DataFrame(df["mfcc_mean"].tolist()).add_prefix("mfcc_"),
    pd.DataFrame(df["mfcc_std"].tolist()).add_prefix("mfcc_std_"),
    pd.DataFrame(df["chroma_mean"].tolist()).add_prefix("chroma_"),
    pd.DataFrame(df["chroma_std"].tolist()).add_prefix("chroma_std_"),
    pd.DataFrame(df["contrast_mean"].tolist()).add_prefix("contrast_"),
    pd.DataFrame(df["contrast_std"].tolist()).add_prefix("contrast_std_")
], axis=1)

# get rid of the columns that don't need to be standardized
df = df.drop(columns=[
    "track id",
    "filepath",
    "sample rate",
    "title",
    "artist",
    "album",
    "genres"
])

# convert one-element lists into single numerical values
list_columns = [
    "centroid_mean", "centroid_std",
    "zcr_mean", "zcr_std",
    "rms_mean", "rms_std",
    "rolloff_mean", "rolloff_std",
    "bandwidth_mean", "bandwidth_std"
]

for column in list_columns:
    df[column] = df[column].apply(lambda x: x[0])

# check for missing values
missing_values = df.isnull().sum()

print("Missing values per feature:\n", missing_values)
print("Total missing values:", missing_values.sum())

# standardize all features
scaler = StandardScaler()

df_standardized = pd.DataFrame(
    scaler.fit_transform(df),
    columns=df.columns
)

#print(df_standardized.describe().T)

# calculate correlations between features
correlation_matrix = df_standardized.corr()

# get absolute correlation values
correlations = correlation_matrix.abs()

# remove the diagonal and duplicate pairs
correlations = correlations.where(
    np.tril(np.ones(correlations.shape), k=-1).astype(bool)
)

# find the 20 strongest correlations
strongest_correlations = correlations.stack().sort_values(ascending=False)

print("Strongest feature correlations:")
print(strongest_correlations.head(20))

# add the original metadata back to the standardized features
metadata_columns = [
    "track id",
    "filepath",
    "sample rate",
    "title",
    "artist",
    "album",
    "genres"
]

metadata = pd.DataFrame(tracks)[metadata_columns]

standardized_with_metadata = pd.concat(
    [
        metadata.reset_index(drop=True),
        df_standardized.reset_index(drop=True)
    ],
    axis=1
)

# save standardized features and metadata
standardized_with_metadata.to_json(
    "standardized.json",
    orient="records",
    indent=4
)
