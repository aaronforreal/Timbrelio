"""The evaluation adapter must retain every conventional export value."""
import numpy as np
import pytest

from timbrelio.nick_features import convert


GROUPS = {"mfcc": 20, "centroid": 1, "zcr": 1, "rms": 1,
          "chroma": 12, "contrast": 7, "rolloff": 1, "bandwidth": 1}


def export_record():
    record = {"track id": "000002", "title": "Example", "genres": ["Jazz"]}
    expected = {}
    for group, size in GROUPS.items():
        for stat in ("mean", "std"):
            values = [float(len(expected) + i + 1) for i in range(size)]
            record[f"{group}_{stat}"] = values
            expected.update({f"{group}_{stat}_{i}": value for i, value in enumerate(values)})
    for key in ("tempo", "onset_mean", "onset_std"):
        record[key] = float(len(expected) + 1)
        expected[key] = record[key]
    return record, expected


def test_all_91_values_and_column_names_survive_conversion():
    record, expected = export_record()
    frame = convert([record])
    assert len(expected) == 91
    assert frame.shape == (1, 93)
    assert frame.loc[0, list(expected)].to_dict() == expected
    assert frame.loc[0, "track_id"] == "000002"
    assert frame.loc[0, "title"] == "Example"
    assert "genre" not in frame


@pytest.mark.parametrize("key,value", [
    ("chroma_mean", [1.] * 11), ("contrast_std", [1.] * 8),
    ("rolloff_mean", [np.nan]), ("bandwidth_std", [np.inf]),
    ("tempo", []), ("tempo", [1., 2.]),
    ("onset_mean", np.nan), ("onset_std", np.inf),
])
def test_invalid_added_features_are_rejected(key, value):
    record, _ = export_record()
    record[key] = value
    with pytest.raises(ValueError, match=key):
        convert([record])


def test_single_value_array_tempo_is_supported():
    record, _ = export_record()
    record["tempo"] = [120.]
    assert convert([record]).tempo.iloc[0] == 120.
