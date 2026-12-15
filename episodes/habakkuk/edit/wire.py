"""Soundings. Original music for the Habakkuk short, entirely synthesized.

The same four notes travel through a struck cable, a low workshop pulse
and the submerged return. No samples, recorded ambiences or external IRs.
"""

import numpy as np
from scipy import signal


def render(sr, n, at):
    rng = np.random.default_rng(81592)
    tau = 2 * np.pi
    dry = np.zeros((n, 2))
    send = np.zeros_like(dry)

    def time(length):
        return np.arange(round(length * sr)) / sr

    def edge(x):
        return 0.5 - 0.5 * np.cos(np.pi * np.clip(x, 0, 1))

    def wander(t, speed):
        steps = np.arange(-1, t[-1] * speed + 2)
        return np.interp(t * speed, steps, rng.normal(size=len(steps)))

    def noise(t, lo, hi):
        f = signal.butter(2, [lo, hi], fs=sr, output="sos", btype="bandpass")
        a = signal.sosfilt(f, rng.standard_normal(len(t)))
        return a / np.sqrt(np.mean(a * a))

    def lay(start, v, level, pan, space):
        i = round(start * sr)
        a, b = max(0, -i), min(len(v), n - i)
        if b <= a:
            return
        pair = level * v[a:b, None] * np.sqrt([1 - pan, 1 + pan])
        dry[i + a : i + b] += pair
        send[i + a : i + b] += pair * space

    def hz(key):
        return 440 * 2 ** ((key + 1 - 69) / 12)

    def body(v, resonances):
        # The body responds with a handful of fixed moving-air resonances.
        y = np.zeros_like(v)
        for freq, q, weight in resonances:
            b, a = signal.iirpeak(freq, q, fs=sr)
            y += weight * signal.lfilter(b, a, v)
        return y

    def wire(start, key, amp, length, pan=0, felt=0.6):
        # A loosely doubled steel string. Slightly stiff partials ring through
        # one another. Felt contact closes down the high end first.
        t = time(length)
        f = hz(key)
        bend = 1 + 0.012 * np.exp(-t / 0.007) + 0.00127 * wander(t, 3)
        ph = tau * f * np.cumsum(bend) / sr
        rate = 0.42 * length
        v = np.zeros_like(t)
        for i, k in enumerate(
            (0.52, 0.39, 0.35, 0.18, 0.21, 0.185, 0.109, 0.103, 0.056, 0.055, 0.054, 0.034), 1
        ):
            a = ph * i * np.sqrt(1 + 0.00018 * (i * i - 1))
            offset = rng.normal(0, 0.83)
            y = np.sin(a + offset) + 0.51 * np.sin(a * 1.0027 + 0.54)
            v += y * k * np.exp(-t * (i ** (0.44 + felt * 0.48)) / rate - felt * 0.13 * (i - 1))
        v *= edge(t / (0.0015 + felt * 0.006))
        t0 = np.maximum(0, t - 0.008)
        scrape = 0.29 * noise(t, 650, 5880) * np.exp(-t0 / 0.021) * edge(t / 0.008)
        scrape += 0.095 * noise(t, 120, 2780) * np.exp(-t / 0.185) * edge(t / 0.006)
        scrape *= 1.34 - 0.63 * felt
        bridge = body(
            v + scrape,
            [
                (284, 4, 0.68),
                (440, 3, 0.33),
                (785, 5, 0.43),
                (1320, 7, 0.8),
                (1730, 8, 0.66),
                (2510, 9, 0.82),
                (3710, 6, 0.6),
            ],
        )
        v = 0.81 * v + 0.63 * scrape + 0.83 * bridge
        v *= edge((t[-1] - t) / min(0.35, 0.25 * length))
        lay(start, v, amp * 1.04, pan, 1.02)

    def keel(start, key, amp, length):
        # Finger laid back against the string at release. Harmonics carry
        # its motion even through a small loudspeaker.
        t = time(length)
        ph = tau * hz(key) * np.cumsum(1 + 0.016 * np.exp(-t / 0.022) + 0.001 * wander(t, 4)) / sr
        v = np.sin(ph) + 0.69 * np.sin(2 * ph + 0.52) + 0.51 * np.sin(3 * ph + 0.41)
        v += (
            0.32 * np.sin(4 * ph) + 0.24 * np.sin(6.007 * ph + 0.64) + 0.17 * np.sin(9.02 * ph)
        ) * np.exp(-t / 0.15)
        v += 0.39 * np.sin(5.003 * ph + 0.31) * np.exp(-t / 0.28)
        v += 0.27 * np.sin(8.009 * ph + 0.47) * np.exp(-t / 0.35)
        v += 0.17 * noise(t, 420, 1750) * np.exp(-t / 0.029)
        v = np.tanh(0.84 * v) * edge(t / 0.009) * edge((t[-1] - t) / min(0.24, length * 0.45))
        v *= np.exp(-t / (0.13 + length * 0.73))
        lay(start, v, amp, 0.015, 0.22)

    def air(start, keys, amp, length, swell=0.37):
        # A slowly breathing bank of reeds. Opposite sides of the stereo
        # image have independent tuning and coherent, unequal swells.
        for j, key in enumerate(keys):
            for sign in [-1, 1]:
                t = time(length * rng.uniform(0.95, 1.02))
                u = t / t[-1]
                drift = 0.0013 * wander(t, 1.9) + 0.00052 * wander(t, 13)
                ph = tau * hz(key) * np.cumsum(1 + drift + sign * 0.002) / sr + rng.uniform(-3, 3)
                env = edge(u / swell) * edge((1 - u) / (1 - swell))
                env = env**0.62 * (1 + 0.094 * wander(t, 2.7))
                v = 0.78 * np.sin(ph) + 0.32 * np.sin(ph * 2 + 0.14)
                v += (
                    0.22 * np.sin(ph * 3 + 0.6)
                    + 0.16 * np.sin(ph * 5 + 0.4)
                    + 0.071 * np.sin(ph * 7 + 0.18)
                ) * env
                v += 0.136 * noise(t, 0.92 * hz(key), 1.08 * hz(key))
                v += 0.073 * noise(t, 4.95 * hz(key), 5.05 * hz(key))
                v += 0.085 * noise(t, 1600, 3600) * (1 + 0.28 * wander(t, 23))
                lay(start + rng.uniform(0, 0.057), v * env, amp * (0.87**j), sign * 0.79, 1.08)

    def skin(start, key, amp, tight=False):
        # A hand on the rim shortens the ring. The changing edge pressure
        # gives the quiet answering strokes a different set of modes.
        t = time(0.47 if tight else 1.17)
        f = hz(key) * rng.uniform(0.983, 1.018)
        ph = tau * f * (t + 0.0038 * (1 - np.exp(-t / 0.02)))
        decay = rng.uniform(0.051, 0.064) if tight else rng.uniform(0.146, 0.193)
        v = np.zeros_like(t)
        for ratio, k in [(1, 1), (1.59, 0.61), (2.13, 0.36), (2.35, 0.21), (2.94, 0.28), (4.88, 0.17)]:
            v += k * np.sin(ph * ratio + rng.uniform(-0.9, 0.9)) * np.exp(-t * ratio**0.43 / decay)
        v += noise(t, 280, 4600 if tight else 1510) * np.exp(-t / 0.033) * (0.76 if tight else 0.42)
        v += 0.31 * noise(t, 640, 2480) * np.exp(-t / 0.074)
        v += body(v, [(243, 7, 0.62), (567, 6, 0.72), (850, 6, 0.51), (1670, 8, 0.59)])
        pan = rng.uniform(0.25, 0.45) if tight else rng.uniform(-0.19, -0.08)
        lay(start, v * edge(t / 0.002) * edge((t[-1] - t) / 0.067), amp * 0.91, pan, 0.68)

    def tread(a, b, root, weight, turn=False):
        # Eight subdivisions. The left hand sustains across the third beat.
        # Let the back half catch up by a few milliseconds.
        u = (b - a) / 8
        keel(a, root, 0.77 * weight, 2.77 * u)
        keel(a + 3.02 * u, root + 7, 0.43 * weight, 1.68 * u)
        keel(a + 5.01 * u, root + 12 if turn else root, 0.57 * weight, 2.38 * u)
        skin(a + 0.006, 37, 0.43 * weight)
        skin(a + 1.96 * u, 48, 0.184 * weight, True)
        skin(a + 4.06 * u, 41, 0.26 * weight)
        if turn:
            skin(a + 6.53 * u, 50, 0.115 * weight, True)
        skin(a + 6.97 * u, 48, 0.22 * weight, True)

    def call(a, b, keys, amp, soft=0.42):
        u = (b - a) / 8
        for key, beat, hold, k, p in zip(
            keys,
            (0, 2.94, 4.05, 6.09),
            (4.5, 1.75, 2.34, 4),
            (1, 0.72, 0.88, 0.8),
            (-0.17, 0.08, 0.19, -0.08),
        ):
            wire(a + beat * u, key, k * amp, hold * u, p, soft)

    theme = (73, 68, 69, 64)  # Sounding D, A, B-flat, F after transposition
    convoy, chart, turn, sail, touch = (at[k] for k in ("convoy", "chart", "turn", "sailing", "touch"))
    pulp, macro, runway, span = (at[k] for k in ("pulp_reveal", "macro", "runway", "span"))
    roof_top, roof, cooling = (at[k] for k in ("roof_top", "roof", "cooling"))
    ledger, steel, flight = (at[k] for k in ("ledger", "steel", "aircraft"))
    lake, dive, pipe = (at[k] for k in ("lake_return", "dive", "pipe"))

    # An immediate attack, an intake of breath after 'carrier'.
    call(0.014, 3.084, theme, 0.586)
    keel(0.017, 30, 0.80, 2.57)
    air(-0.46, [49, 57, 64], 0.171, 4.01, 0.57)
    skin(at["deck"] - 0.012, 37, 0.33)
    air(at["ice_word"] - 0.17, [61, 68], 0.106, 1.74, 0.33)

    # The two aircraft peel away. A low counterline continues in their place.
    tread(convoy, chart, 30, 0.795)
    air(convoy - 0.33, [52, 57, 61], 0.143, 3.99)
    wire(convoy + 0.015, 61, 0.35, 2, 0.19)
    wire(convoy + 1.562, 64, 0.255, 1.72, -0.22)
    tread(chart, turn, 26, 0.93, True)
    air(chart - 0.54, [45, 52, 56], 0.14, 3.8, 0.53)
    call(chart + 0.014, turn, theme, 0.503)
    keel(turn, 33, 0.453, 1.36)
    skin(turn + 0.017, 37, 0.31)
    wire(turn, 64, 0.338, 1.51, -0.32)
    wire(turn + 0.814, 61, 0.22, 1.27, -0.44)
    keel(sail, 28, 0.72, 1.72)
    skin(sail + 0.013, 37, 0.38)
    skin(sail + 0.806, 46, 0.18, True)
    air(sail - 0.36, [47, 54, 56], 0.14, 3.1, 0.51)
    wire(sail + 0.013, 59, 0.32, 2.1, 0.22)
    wire(sail + 0.84, 56, 0.231, 1.2, 0.28)
    air(touch - 0.85, [52, 59, 66], 0.138, 2.68, 0.46)
    wire(touch + 0.013, 61, 0.375, 2.39)
    keel(touch, 33, 0.48, 1.67)
    wire(at["ice"], 66, 0.218, 1.47, 0.28, 0.94)

    # No pulse, no harmonic bed over the fracture. Reassemble the notes
    # in ascending order as the fibres knit together.
    for a, b, base in [(pulp, macro, 30), (macro, runway, 28)]:
        tread(a, b, base, 0.7, True)
    for j, key in enumerate((49, 56, 57, 61, 59, 64, 68, 71)):
        wire(
            pulp + (0, 3, 4, 6, 8, 10, 12, 14)[j] * (runway - pulp) / 16,
            key,
            0.282 + j * 0.014,
            1.09 + 0.085 * j,
            0.28 * (-1) ** j,
            0.62,
        )
    air(macro - 0.83, [52, 59, 66], 0.138, 3.59, 0.67)

    # Full span. Keep the upper voice rising while the bottom falls.
    keel(runway, 26, 0.91, 2.61)
    skin(runway, 37, 0.52)
    call(runway, runway + 3.11, (73, 68, 69, 76), 0.52)
    air(runway - 0.47, [45, 61, 64, 69], 0.164, 3.47, 0.51)
    keel(at["draw"], 33, 0.48, 0.826)
    skin(at["draw"] + 0.023, 46, 0.17, True)
    keel(span, 25, 0.835, 1.98)
    air(span - 0.76, [52, 57, 59, 68], 0.17, roof_top - span + 0.8, 0.49)
    wire(span + 0.36, 73, 0.37, 1.45, 0.12)
    skin(span + 0.011, 37, 0.385)

    # After the match cut let the roof sit in open air. The factory rhythm
    # comes from the two short notes in the middle of the opening call.
    wire(roof + 0.038, 61, 0.389, 2.05, -0.18, 0.97)
    wire(roof + 1.67, 56, 0.218, 0.92, 0.15, 0.99)
    wire(roof + 2.18, 57, 0.253, 1.73, -0.13, 0.91)
    wire(roof + 3.26, 52, 0.282, 1.94, 0.15, 0.98)
    air(roof + 0.15, [49, 54, 64], 0.091, 4.08, 0.55)
    keel(roof, 30, 0.48, 2.25)
    air(cooling - 0.88, [45, 52, 61], 0.114, 4.72, 0.44)
    tread(cooling, cooling + 2.66, 26, 0.47)
    for beat, key in [(0, 61), (2.99, 56), (4.04, 57), (6, 52), (8, 61), (9.49, 56), (10.47, 57)]:
        wire(
            cooling + beat * 0.33,
            key,
            0.321 if beat < 8 else 0.267,
            0.92,
            0.18 if key > 56 else -0.15,
            0.66,
        )
    keel(cooling + 2.66, 33, 0.23, 1.16)
    skin(cooling + 2.66, 41, 0.038)

    # Two increasingly close bass changes. Leave the verdict exposed.
    wire(at["summer"] + 0.135, 64, 0.168, 1.744, 0.128)
    keel(ledger, 35, 0.362, 1.38)
    skin(ledger, 37, 0.087)
    air(ledger - 0.4, [50, 57, 61], 0.128, 2.55, 0.42)
    wire(ledger, 66, 0.213, 1.48, -0.23)
    wire(ledger + 0.85, 61, 0.31, 1.13, 0.084)
    keel(steel, 28, 0.57, 1.66)
    skin(steel + 0.014, 41, 0.16)
    wire(steel, 62, 0.394, 1.84, 0.17)
    wire(steel + 0.738, 59, 0.312, 1.04, -0.13)
    air(steel - 0.34, [47, 56, 62], 0.144, 2.83, 0.49)
    keel(steel + 1.438, 35, 0.44, 0.68)
    air(flight - 0.64, [45, 52, 59, 61], 0.155, 3.64, 0.44)
    keel(flight, 33, 0.54, 2.74)
    skin(flight, 37, 0.20)
    call(flight, flight + 2.485, (73, 68, 69, 71), 0.419, 0.71)

    # The high call leaves the flight unresolved. Pass it down an octave at
    # the lake, then let the four notes sink back into the pipe resonance.
    air(lake - 0.35, [49, 54, 61], 0.089, 2.49, 0.46)
    wire(lake + 0.088, 57, 0.29, 1.88, -0.18, 1.0)
    keel(dive - 0.14, 30, 0.34, 3.24)
    air(dive - 0.56, [49, 57, 64], 0.096, 4.44, 0.52)
    call(dive + 0.09, pipe + 0.73, (61, 56, 57, 52), 0.397, 1.14)
    wire(pipe + 0.668, 54, 0.343, 1.38, 0.02, 1.02)

    # Thin, bowed harmonics swell into the downbeat. Keep these
    # well behind the wire. A little bow noise remains after the hand lifts.
    def drift(end, key, duration, level, pan):
        t = time(duration + 0.34)
        env = edge(t / duration) ** 2 * np.exp(-np.maximum(t - duration, 0) / 0.072)
        f = hz(key)
        a = tau * f * np.cumsum(1 + 0.002 * wander(t, 3) + 0.00045 * wander(t, 88)) / sr
        v = np.sin(a + 1.6) + 0.48 * np.sin(2.012 * a) + 0.3 * np.sin(3.001 * a + 1)
        v += 0.38 * noise(t, f * 0.91, f * 1.09)
        v += 0.13 * noise(t, 1460, 4930) * (1 + 0.29 * wander(t, 73))
        lay(end - duration, v * env * edge((t[-1] - t) / 0.06), level, pan, 1.27)

    for end, key, duration, level, pan in [
        (at["deck"] - 0.1, 76, 1.41, 0.081, 0.46),
        (convoy - 0.022, 73, 1.28, 0.111, -0.44),
        (chart - 0.08, 76, 1.89, 0.081, 0.48),
        (turn - 0.064, 71, 1.07, 0.064, -0.28),
        (touch - 0.06, 66, 1.33, 0.103, 0.43),
        (runway - 0.073, 76, 1.65, 0.113, -0.5),
        (span - 0.05, 81, 1.18, 0.068, 0.49),
        (cooling - 0.08, 73, 1.67, 0.065, -0.52),
        (ledger - 0.033, 68, 1.45, 0.069, 0.41),
        (flight - 0.118, 71, 1.25, 0.079, 0.52),
        (dive - 0.055, 73, 1.93, 0.063, -0.39),
        (pipe + 0.582, 66, 1.53, 0.114, 0.48),
    ]:
        drift(end, key, duration, level, pan)

    # Short dry strokes across the head, in between the louder blows.
    def brush(end, amp, pan):
        t = time(0.207)
        env = edge(t / 0.146) * edge((t[-1] - t) / 0.056)
        v = noise(t, 1450, 6550) * (0.48 + 0.36 * wander(t, 157))
        v += noise(t, 350, 750) * (0.72 + 0.39 * wander(t, 90))
        lay(end - 0.158, v * env, 0.72 * amp, pan, 0.26)

    for start, end in [
        (convoy, chart),
        (chart, turn),
        (pulp, macro),
        (macro, runway),
        (cooling, cooling + 2.66),
    ]:
        u = (end - start) / 8
        for beat, g, pan in [
            (1.92, 0.066, 0.31),
            (3.95, 0.097, -0.28),
            (5.47, 0.037, 0.26),
            (6.9, 0.076, 0.23),
        ]:
            brush(start + beat * u, g, pan)
    brush(sail, 0.077, -0.22)
    brush(sail + 0.815, 0.068, 0.37)
    brush(ledger, 0.092, -0.23)
    brush(steel, 0.107, 0.33)
    brush(flight, 0.083, -0.32)

    # Shared diffuse field, with different decay time for each band.
    # A little asymmetric early reflection keeps the direct hit in focus.
    t = time(3.81)
    x = send.mean(axis=1)
    for c in range(2):
        h = np.zeros_like(t)
        for lo, hi, decay, level in [
            (106, 456, 0.51, 0.151),
            (456, 1680, 0.43, 0.258),
            (1680, 6300, 0.25, 0.19),
        ]:
            ir = noise(t, lo, hi) * edge((t - 0.037) / 0.085) * np.exp(-t / decay)
            h += level * ir / np.linalg.norm(ir)
        for ms, g in [(21, 0.173), (34, -0.129), (47, 0.115), (68, 0.093), (92, -0.076)]:
            h[round(sr * 0.001 * (ms + rng.uniform(-3, 3)))] += g
        dry[:, c] += signal.oaconvolve(0.7 * x + 0.3 * send[:, 1 - c], h)[:n]

    dry = signal.sosfilt(signal.butter(2, 39, fs=sr, btype="highpass", output="sos"), dry, axis=0)
    # The match cut cuts off the room as well. Restrain the underwater highs.
    t = np.arange(n) / sr
    m = edge((t - dive + 0.23) / 0.25)[:, None]
    low = signal.sosfilt(signal.butter(2, 770, fs=sr, output="sos"), dry, axis=0)
    dry += (low - dry) * m
    dry *= (1 - 0.925 * edge((t - roof_top + 0.21) / 0.22) * edge((roof - t) / 0.38))[:, None]
    dry *= (1 - 0.92 * edge((t - flight - 2.15) / 0.63) * edge((lake + 0.08 - t) / 0.56))[:, None]
    dry *= (edge(t / 0.006) * edge((t[-1] - t) / 0.81))[:, None]
    return (0.74 * dry / np.max(abs(dry))).astype(np.float32)
