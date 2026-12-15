"""Opening Foley is a reproducible insert, including at alternate cut points."""

import numpy as np
import pytest
from scipy import signal

from studio.surf import render


def _rms(x):
    return np.sqrt(np.mean(x**2))


def test_opening_has_headroom_and_survives_mono():
    sr = 48000
    x = render(sr)
    assert x.dtype == np.float32
    assert x.shape == (round(6.75 * sr), 2)
    assert not x[[0, -1]].any()
    assert np.isfinite(x).all()
    assert np.max(abs(x)) < 0.6
    assert _rms(x[:, 0] - x[:, 1]) > 0.01
    for a, b in [(0, 2.25), (2.25, 3.15), (3.15, 4.125), (4.125, 5.25), (5.25, 6.75)]:
        scene = x[round(a * sr) : round(b * sr)]
        assert _rms(scene.mean(axis=1)) > 0.82 * _rms(scene) > 0.01


def test_retime_impact_precedes_foam_and_runoff():
    sr = 24000
    x = render(sr, deck=1.8, ice=2.6, crest=3.5, convoy=4.6, wind=0, prop=0, strain=0, ship=0)
    assert x.shape == (round(6.1 * sr), 2)
    assert np.max(abs(x[: round(2.6 * sr)])) < 1e-10
    high = signal.sosfilt(signal.butter(3, 1500, fs=sr, btype="highpass", output="sos"), x, axis=0)
    attack = _rms(x[round(3.5 * sr) : round(3.7 * sr)])
    assert attack > 2 * _rms(x[round(3.1 * sr) : round(3.4 * sr)])
    foam = _rms(high[round(3.85 * sr) : round(4.15 * sr)])
    assert foam > 2 * _rms(high[round(3.5 * sr) : round(3.59 * sr)])
    assert foam > 2 * _rms(high[round(4.55 * sr) : round(4.8 * sr)])


def test_isolated_sources_sum_and_reproduce_with_stereo_controls():
    def pair(width, intensity=1, prop=1, strain=1):
        return render(
            22050, wind=0, water=0, ship=0, width=width, intensity=intensity, prop=prop, strain=strain
        )

    both = pair(1)
    np.testing.assert_allclose(pair(-1), both[:, ::-1], atol=1e-7)
    np.testing.assert_allclose(pair(1, prop=0) + pair(1, strain=0), both, atol=1e-7)
    mono = pair(0, intensity=0.5)
    np.testing.assert_array_equal(mono[:, 0], mono[:, 1])
    np.testing.assert_allclose(mono[:, 0], 0.5 * both.mean(axis=1), atol=1e-7)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"ice": 2.25},
        {"convoy": 4},
        {"crest": np.nan},
        {"width": 1.1},
        {"intensity": -1},
        {"prop": np.inf},
        {"sr": 16000},
    ],
)
def test_bad_cues_or_controls(kwargs):
    with pytest.raises(ValueError):
        render(**kwargs)
