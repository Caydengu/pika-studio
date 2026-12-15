import numpy as np
import pytest
from studio.dialogue import breath_gain

W = [dict(word="ice", start=0.1, end=0.4), dict(word="steel", start=1.0, end=1.44)]


def test_human_selected_breath_ranges():
    a = np.ones(1600)
    b = breath_gain(a, 1000, W, [[0.43, 0.93, -14, 0.08]])
    assert (b[:431] == 1).all() and (b[929:] == 1).all()
    assert (a == 1).all()
    assert np.allclose(b[510:850], 10 ** (-0.7))
    assert np.max(np.abs(np.diff(b))) < 0.02


@pytest.mark.parametrize(
    "bad",
    [
        [[0.36, 0.93, -12, 0.055]],
        [[0.97, 1.4, -6, 0.05]],
        [[0.5, 0.6, -9, 0.07]],
        [[0.5, 0.6, 3, 0.02]],
        [[0.5, 0.7, -8, 0.05], [0.64, 0.87, -12, 0.04]],
        [[1.51, 1.7, -12, 0.02]],
    ],
)
def test_reject_rides_on_words_or_invalid_regions(bad):
    with pytest.raises(ValueError):
        breath_gain(np.ones(1600), 1000, W, bad)
