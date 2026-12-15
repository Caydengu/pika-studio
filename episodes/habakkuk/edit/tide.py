"""One swell returning from the dive into the next aerial view."""

import numpy as np
from scipy import signal


def render(sr, n, at):
    """Keep both file edges at rest in a standalone play."""
    head, tail = round(0.48 * sr), round(0.69 * sr)
    if sr < 22050 or n < head + tail or at["deck"] < 0.6 or n / sr - at["dive"] < 0.9:
        raise ValueError("Allow the opening and dive space for the water sound")
    rng = np.random.default_rng(194302)
    # Synthesize the uninterrupted front once. At negative time the listener
    # is still submerged. Roll the spray in as we approach the surface.
    t = np.arange(-tail, head) / sr

    def band(lo, hi):
        filt = signal.butter(3, (lo, hi), fs=sr, btype="bandpass", output="sos")
        wave = signal.sosfilt(filt, rng.normal(size=len(t)))
        return wave / np.sqrt(np.mean(wave * wave))

    def rise(a, b):
        v = np.clip((t - a) / (b - a), 0, 1)
        return (3 - 2 * v) * v * v

    def crest(a, b, c):
        return rise(a, b) * (1 - rise(b, c))

    deep = crest(-0.69, -0.18, 0.35)
    surge = crest(-0.56, -0.067, 0.48)
    foam = crest(-0.31, 0.049, 0.35)
    near = crest(-0.148, 0.004, 0.225)
    mid = (0.70 * band(61, 144) + 0.4 * band(154, 278)) * deep
    mid += band(230, 663) * surge * 0.58 + band(691, 1643) * foam * 0.26
    out = np.zeros((n, 2))
    for side in (0, 1):
        sidewind = band(118, 291) * deep * 0.47 + band(343, 955) * surge * 0.39
        sidewind += band(1150, 3220) * foam * 0.19 + band(3250, 6300) * near * 0.065
        # A different, slow modulation on each side avoids phase tricks
        # which tend to weaken noisy sounds when a phone sums the channels.
        gust = np.interp(t, np.linspace(t[0], t[-1], 16), rng.uniform(0.71, 1.18, 16))
        wave = mid + sidewind * gust
        # The cut is not guaranteed to repeat. Permit either side to end
        # alone, with a very short smooth taper on each exposed edge.
        gap = np.minimum(np.abs(t), np.abs(t + 1 / sr))
        wave *= np.sin(np.pi / 2 * np.clip(gap / 0.008, 0, 1)) ** 2
        out[-tail:, side] = wave[:tail]
        out[:head, side] = wave[tail:]
    return (out * 0.06).astype(np.float32)
