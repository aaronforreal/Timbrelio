import numpy as np
import pytest
from timbrelio.hierarchy import partition


def test_nested_stable_identity_and_small_leaves():
    rng = np.random.default_rng(7)
    x = np.vstack([rng.normal(i * 10, .1, (40, 4)) for i in range(4)])
    ids = [f'{i:06}' for i in range(len(x))]
    a = partition(ids, x, min_leaf=10)
    assert a.equals(partition(ids, x, min_leaf=10))
    assert a.track_id.tolist() == ids
    assert a.hierarchy_1.nunique() == 2
    assert a.hierarchy_2.nunique() == 4
    assert all(b.startswith(c) for b, c in zip(a.hierarchy_2, a.hierarchy_1))
    assert all(len(g) >= 10 for _, g in a.groupby('hierarchy_3'))


def test_degenerate_and_invalid():
    assert partition(['001','002'], [[1],[1]], min_leaf=2).hierarchy_1.tolist() == ['All','All']
    with pytest.raises(ValueError): partition(['x','x'], [[0],[1]])
    with pytest.raises(ValueError): partition(['x'], [[np.nan]])
