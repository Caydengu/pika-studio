"""The rhythm moves from clockwork to a dial and back to clockwork.

All oscillators, resonances, contacts and room sounds start here. There is
no recording of the speaking clock or the surviving watch.
"""

import numpy as np
from scipy import signal


def render(sr, n, at):
    rng = np.random.default_rng(3028)
    mix = np.zeros((n, 2))

    def put(samples, when, volume, position):
        a = round(when * sr)
        start, end = max(0, a), min(n, a + len(samples))
        if end <= start:
            return
        angle = np.pi * (1 + position) / 4
        mix[start:end] += (
            samples[start - a : end - a, None] * np.array([np.cos(angle), np.sin(angle)]) * volume
        )

    def beat(t, tone, decay):
        return np.sin(2 * np.pi * tone * t) * np.exp(-t / decay)

    def hammer(key):
        t = np.arange(round(0.112 * sr)) / sr
        waves = (
            beat(t, key, 0.0032) + 0.6 * beat(t, key * 1.731, 0.0086) + 0.49 * beat(t, key * 2.6, 0.006)
        )
        ring = beat(t, key * 0.61, 0.023)
        return (0.25 * ring + waves + rng.standard_normal(len(t)) * 0.4 * np.exp(-t / 0.002)) * (
            1 - np.exp(-t / 0.000234)
        )

    for pos in (-0.79, 0.79):
        room = signal.sosfilt(
            signal.butter(2, (110, 880), btype="bandpass", fs=sr, output="sos"), rng.standard_normal(n)
        )
        put(room, 0, 0.059, pos)

    # A small double knock alternates between two teeth. The telephone
    # almost drowns it out, then the clock returns to the foreground.
    for step in range(0, round(n / sr * 4)):
        moment = at["noon"] - step / 4
        key = 1731 if step % 2 else 2127
        power = np.interp(
            moment,
            [
                0,
                at["watch"],
                at["phone"] - 0.27,
                at["phone"] + 0.17,
                at["return_to_watch"] - 0.15,
                at["return_to_watch"] + 0.40,
                at["noon"],
            ],
            [0.226, 0.132, 0.131, 0.011, 0.011, 0.132, 0.247],
        )
        pan = np.interp(moment, [0, at["watch"], at["phone"], at["noon"]], [-0.03, -0.16, -0.37, 0.02])
        put(hammer(key), moment, power, pan)
        put(hammer(key * 0.681), moment + 0.008, power * 0.43, pan - 0.09)
    # The remembered sound of letting the dial return. In the picture
    # the dial stays still. Pull back from the number to a complete set.
    call = at["phone"] + 0.032
    for shift, count in ((0.0, 8), (1.271, 4), (2.46, 6)):
        start = call + shift
        for j in range(count):
            when = start + 0.0998 * j
            put(hammer(937 + 33 * j), when, 0.084 + 0.042 * (1 - j / count), 0.19 - 0.064 * j)
            put(hammer(1482), when + 0.054, 0.046, 0.28)
        put(hammer(536), start + 0.0998 * count, 0.114, 0.132)
    # A soft pair of struck resonances at the start and the noon reveal.
    for when, base, gain in (
        (0.085, 220, 0.076),
        (at["watch"], 330, 0.051),
        (at["phone"] - 0.33, 247, 0.064),
        (at["return_to_watch"] + 0.036, 329.63, 0.067),
        (at["noon"], 440, 0.109),
    ):
        t = np.arange(round(3 * sr)) / sr
        for pos in (-0.417, 0.417):
            wave = (
                beat(t, base * (1 + pos * 0.003), 0.593)
                + 0.501 * beat(t, base * 2.007, 0.297)
                + 0.29 * beat(t, base * 3.221, 0.158)
            )
            put(wave * (1 - np.exp(-t / 0.0043)), when, gain, pos)
    for pan in range(2):
        ir = np.zeros(round(sr * 0.4))
        ir[round(sr * 0.013) :] = rng.standard_normal(len(ir) - round(sr * 0.013)) * 0.0083
        ir *= np.exp(-np.arange(len(ir)) / (0.087 * sr))
        mix[:, pan] += signal.fftconvolve(mix[:, pan], ir)[:n]
    fade = min(int(0.39 * sr), n)
    mix[-fade:] *= np.linspace(1, 0, fade)[:, None] ** 1.21
    return mix
