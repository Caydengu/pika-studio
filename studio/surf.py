"""Original procedural Foley for the flight deck, ice wall and passing convoy.

Times in seconds. The signal is a short replacement for the start of the
unmastered stereo Foley stem, at that stem's *post* trim level. Crossfade back
to the long track over the last 1.5 s. No samples or project files are read.
"""

import numpy as np
from scipy import signal


def _shape(t, *points):
    """Smooth interpolation with a flat tangent at each anchor."""
    x, y = np.array(points).T
    i = np.clip(np.searchsorted(x, t) - 1, 0, len(x) - 2)
    u = np.clip((t - x[i]) / (x[i + 1] - x[i]), 0, 1)
    return y[i] + (y[i + 1] - y[i]) * u * u * (3 - 2 * u)


class _Field:
    def __init__(self, sr, length, seed):
        self.sr = sr
        self.rng = np.random.default_rng(seed)
        self.out = np.zeros((length, 2))

    def clock(self, duration):
        return np.arange(round(self.sr * duration)) / self.sr

    def noise(self, t, lo, hi, order=2):
        sos = signal.butter(order, (lo, hi), fs=self.sr, btype="bandpass", output="sos")
        x = signal.sosfilt(sos, self.rng.standard_normal(len(t)))
        return x / np.sqrt(np.mean(x * x) + 1e-12)

    def flutter(self, t, rate):
        u = np.arange(0, t[-1] + 2 / rate, 1 / rate)
        return np.interp(t, u, self.rng.random(len(u)))

    def put(self, start, x, pan=0.0):
        i = round(start * self.sr)
        n = min(len(x), len(self.out) - i)
        if n <= 0:
            return
        p = np.clip(pan, -0.98, 0.98)
        if np.ndim(p):
            p = p[:n]
        self.out[i : i + n, 0] += x[:n] * np.sqrt(1 - p)
        self.out[i : i + n, 1] += x[:n] * np.sqrt(1 + p)

    def flex(self, start, freq, level, decay, pan, bite):
        """Short excitation of a damped surface. Modes spread as the load releases."""
        t = self.clock(6 * decay)
        wave = np.zeros_like(t)
        for ratio, amp in [(1, 1), (1.57, 0.61), (2.88, 0.38), (4.11, 0.27), (6.53, 0.16)]:
            hz = freq * ratio * self.rng.uniform(0.97, 1.03)
            if hz < 0.41 * self.sr:
                tail = decay / np.sqrt(ratio)
                phase = 2 * np.pi * hz * (t - 0.09 * tail * np.exp(-t / tail))
                wave += amp * np.sin(phase) * np.exp(-t / tail)
        wave += bite * self.noise(t, 620, 6100) * np.exp(-t / 0.0019)
        self.put(start, level * wave * (-np.expm1(-t / 0.00048)), pan)

    def returns(self, taps):
        # Discrete dark returns from the other side of the deck or the wall.
        # Never delay/phase-invert the direct signal to create stereo width.
        source = signal.sosfilt(signal.butter(2, 1700, fs=self.sr, output="sos"), self.out, axis=0)
        # Off-axis reflections disperse over the uneven surface. Keep this
        # diffuse tail short enough to leave the following words dry.
        t = self.clock(0.34)
        for ch in (0, 1):
            impulse = (
                self.rng.standard_normal(len(t)) * np.exp(-t / 0.073) * np.clip((t - 0.02) / 0.035, 0, 1)
            )
            impulse *= 0.25 / np.linalg.norm(impulse)
            self.out[:, ch] += signal.oaconvolve(source.mean(axis=1), impulse)[: len(source)]
        for ms, amount in taps:
            n = round(self.sr * ms / 1000)
            self.out[n:] += amount * source[:-n, ::-1]


def _sky(f, deck, ice, crest, convoy):
    t = np.arange(len(f.out)) / f.sr
    # Close wind dies under the lip. Leave a little distant swell there.
    distance = _shape(
        t, (0, 0.88), (0.52 * deck, 0.55), (deck, 0.8), (ice, 0.16), (crest, 0.31), (convoy, 0.61)
    )
    for p in (-0.95, 0.95):
        gust = (0.44 + f.flutter(t, 1.25)) * distance
        air = 0.018 * f.noise(t, 80, 246) + 0.011 * f.noise(t, 284, 755)
        spray = f.noise(t, 1140, 6200) * (0.002 + 0.006 * f.flutter(t, 6.2))
        f.put(0, (air + spray) * gust, p)
    f.put(0, 0.028 * f.noise(t, 41, 108) * (0.24 + f.flutter(t, 2)) * distance)
    # A distant breaker loses its fine spray at altitude.
    swell = _shape(t / deck, (0, 0.36), (0.21, 1), (0.57, 0.17), (0.9, 0.63), (1.15, 0))
    f.put(0, swell * (0.017 * f.noise(t, 126, 435) + 0.009 * f.noise(t, 480, 1650)), -0.41)
    # Thin, fluctuating wind tone in the rigging.
    wail = 0.008 * f.noise(t, 418, 461, 3) + 0.004 * f.noise(t, 534, 619, 3)
    f.put(
        0, wail * _shape(t / deck, (0, 0.09), (0.42, 0.86), (0.56, 0.25), (0.72, 0.48), (0.99, 0)), 0.66
    )
    f.flex(0.08 * deck, 68, 0.041, 0.28, -0.08, 0.012)
    f.returns([(89, 0.12), (138, 0.06)])


def _motors(f, deck, ice):
    # A glimpse of two idling radials. Three blade beats per turn, rougher
    # exhaust pulses and small independent speed variations. The deck masks
    # the blades before the long wavelengths as the listener drops below it.
    span = ice - deck
    start = deck - 0.21
    t = f.clock(span + 0.81)
    u = (t - 0.21) / span
    near = _shape(
        t, (0, 0), (0.19, 0.68), (0.21 + span * 0.54, 1), (0.21 + span, 0.47), (0.21 + span + 0.59, 0)
    )
    edge = _shape(u, (0.71, 1), (1.1, 0.08))
    for side in (-1, 1):
        shaft = (15.9 + 0.13 * side) * (1 + 0.025 * f.flutter(t, 7) - 0.062 * np.tanh(4 * (u - 0.47)))
        phase = 2 * np.pi * np.cumsum(shaft) / f.sr + side * 1.91
        blades = np.exp(2.3 * (np.cos(3 * phase) - 1))
        exhaust = np.exp(3.2 * (np.cos(7 * phase) - 1)) * (0.54 + f.flutter(t, 86))
        pulse = (
            0.75 * np.sin(3 * phase) + 0.44 * np.sin(6 * phase + 0.6) + 0.31 * np.sin(9 * phase - 0.41)
        )
        pulse += 0.24 * np.sin(phase * 4 + 0.2) + 1.76 * (exhaust - 0.23)
        # Blade rush and exhaust resonate differently. Let the pulses change in
        # strength within each revolution; identical beats read as a synth buzz.
        baffle = 0.76 + 0.24 * np.sin(phase) + 0.2 * f.flutter(t, 23)
        buffeting = f.noise(t, 76, 320) * (0.28 + blades * baffle) + f.noise(t, 405, 900) * (
            0.14 + 0.59 * exhaust
        )
        spit = f.noise(t, 1440, 4260) * exhaust * (0.17 + f.flutter(t, 54))
        growl = 0.0
        for harmonic in (11, 12, 15, 18, 21, 24, 27, 30):
            growl += np.sin(harmonic * phase + f.rng.uniform(-3, 3)) * 2.8 / harmonic
        motor = near * (
            0.046 * pulse + edge * (0.035 * buffeting + 0.013 * spit + 0.051 * growl * baffle)
        )
        pan = side * 0.42 + 0.5 * np.tanh(3 * (u - 0.44))
        f.put(start, motor, pan)
        # The first specular return comes off the wet deck very close below.
        f.put(start + 0.0031 + side * 0.0006, 0.24 * motor, 0.6 * pan)
    f.returns([(26, 0.16), (54, 0.1), (96, 0.055)])


def _wall(f, deck, ice, crest):
    # The last brackets go past at head height, then one brittle strain below.
    # A soft contact and two diminishing rebounds, rather than a loud fracture.
    span = ice - deck
    t = f.clock(span * 1.23)
    u = t / span
    wind = 0.019 * f.noise(t, 172, 610) + 0.009 * f.noise(t, 720, 3050)
    f.put(
        deck, wind * _shape(u, (0, 0), (0.48, 0.17), (0.78, 1), (1.23, 0)), 0.8 * np.tanh(7 * (u - 0.79))
    )
    f.flex(deck + 0.77 * span, 306, 0.012, 0.042, -0.48, 0.65)
    f.flex(deck + 0.84 * span, 611, 0.007, 0.023, 0.07, 1.2)
    f.flex(deck + 0.94 * span, 451, 0.006, 0.019, 0.51, 1.6)
    a = ice + 0.024 * (crest - ice)
    t = f.clock(0.41)
    strain = _shape(
        t,
        (0, 0),
        (0.035, 0.34),
        (0.085, 0.27),
        (0.14, 1),
        (0.164, 0.36),
        (0.225, 0.61),
        (0.32, 0.18),
        (0.41, 0),
    )
    # Flexure with rough intermittent slip. The brightest fragments die off
    # well before the lower structural vibration.
    hz = 84 + 12 * strain + 11 * f.flutter(t, 34)
    phase = 2 * np.pi * np.cumsum(hz) / f.sr
    stick = 0.35 + f.flutter(t, 73) ** 2
    grain = f.noise(t, 170, 1150) * 0.019 + f.noise(t, 1730, 4960) * 0.008
    stress = 0.028 * np.sin(phase) + 0.011 * np.sin(phase * 2.47) + 0.004 * np.sin(phase * 3.89)
    f.put(a, (stress + grain) * strain * stick, 0.17 + t)
    f.flex(a + 0.081, 77, 0.049, 0.145, 0.12, 0.071)
    # Stagger slides within the icy surface. Random micro-contacts keep the
    # resonance from sounding like one clean pitched swoop.
    for delay, pan in ((0.014, -0.65), (0.088, 0.56), (0.146, 0.18)):
        t = f.clock(0.27)
        bend = 142 * t + f.rng.uniform(7, 12) * (1 - np.exp(-t / 0.049))
        edge = np.sin(2 * np.pi * bend) * f.noise(t, 35, 145)
        f.put(a + delay, edge * 0.015 * (1 - np.exp(-t / 0.014)) * np.exp(-t / 0.065), pan)
    for dt in f.rng.gamma(1.43, 0.081, 104):
        f.flex(
            a + 0.032 + dt,
            f.rng.uniform(480, 2890),
            0.011 * np.exp(-dt / 0.14),
            0.006,
            f.rng.uniform(-0.71, 0.86),
            1.18,
        )
    f.returns([(14, 0.24), (42, 0.15), (81, 0.11), (127, 0.055)])


def _sea(f, ice, crest, convoy):
    # Low displaced air first. White water breaks in separate folds along the
    # wall, then the thinner sheets of runoff fragment into small entrained bubbles.
    span = convoy - crest
    t = f.clock(convoy + 0.45 - ice)
    u = (t - (crest - ice)) / span
    pressure = _shape(
        u, (-0.86, 0), (-0.19, 0.31), (0, 0.64), (0.045, 1), (0.21, 0.68), (0.57, 0.26), (0.95, 0)
    )
    pressure *= _shape(t, (0, 0), (0.02, 1))
    f.put(ice, pressure * (0.067 * f.noise(t, 42, 116) + 0.028 * f.noise(t, 123, 365)))
    f.flex(crest, 66, 0.051, 0.109, 0.08, 0.034)
    for delay, pan, level in [
        (0, -0.39, 1),
        (0.076, 0.25, 0.79),
        (0.211, 0.76, 0.62),
        (0.285, -0.83, 0.49),
    ]:
        t = f.clock(span * 1.12)
        v = t / span
        slap = _shape(v, (0, 0), (0.027, 1), (0.085, 0.48), (0.127, 0.66), (0.31, 0.17), (0.56, 0))
        froth = _shape(v, (0, 0), (0.13, 0.27), (0.31, 1), (0.51, 0.74), (0.78, 0.32), (1.12, 0))
        flow = (0.38 + f.flutter(t, 17)) * froth
        rush = slap * (0.029 * f.noise(t, 84, 315) + 0.017 * f.noise(t, 350, 910))
        wash = flow * (0.022 * f.noise(t, 238, 980) + 0.012 * f.noise(t, 1090, 4500))
        hiss = 0.010 * f.noise(t, 3420, 8550) * froth * (0.25 + f.flutter(t, 48))
        f.put(crest + delay * span, level * (rush + wash + hiss), pan)
    # Clusters of droplets and bubbles have common position, size and onset.
    for _ in range(round(235 * span)):
        v = f.rng.triangular(0.11, 0.42, 1.06)
        pan = f.rng.uniform(-0.94, 0.94)
        hz = np.exp(f.rng.uniform(np.log(410), np.log(5400)))
        for _ in range(f.rng.integers(3, 12)):
            freq = hz * f.rng.uniform(0.7, 1.31)
            onset = crest + v * span + f.rng.exponential(0.028)
            decay = 0.0053 * (920 / freq) ** 0.64 * f.rng.uniform(0.65, 1.4)
            t = f.clock(6 * decay)
            bubble = np.sin(2 * np.pi * freq * t * (1 + 0.026 * t / decay)) * np.exp(-t / decay)
            gain = 0.017 * f.rng.uniform(0.25, 1.34) * (1.27 - v)
            f.put(onset, gain * bubble, pan + f.rng.uniform(-0.15, 0.15))
    # Runoff comes back down in thin irregular rivulets, outside the
    # densest part of the breaking surf.
    for delay, pan in ((0.49, -0.7), (0.65, 0.45), (0.76, -0.1), (0.81, 0.9)):
        t = f.clock(0.37 * span)
        rivulet = f.noise(t, 420, 1760) * 0.009 + f.noise(t, 2690, 6500) * 0.006
        spray = f.flutter(t, 62) ** 2 * np.sin(np.pi * t / (0.37 * span))
        f.put(crest + delay * span, rivulet * spray, pan)
    f.returns([(11, 0.18), (39, 0.135), (75, 0.082)])


def _steamer(f, convoy):
    # The next hull comes in slightly ahead of picture. Slow, uneven machinery
    # through plating and one loose link settling, with the high end far away.
    t = f.clock(1.7)
    phase = 2 * np.pi * np.cumsum(2.29 + 0.09 * f.flutter(t, 4)) / f.sr
    load = 0.52 + 0.41 * np.sin(phase) + 0.13 * np.sin(2 * phase + 1.14)
    drive = 0.03 * f.noise(t, 48, 134) + 0.014 * f.noise(t, 156, 475)
    drive += 0.023 * np.sin(phase * 33) + 0.017 * np.sin(phase * 66 + 0.46)
    f.put(convoy - 0.2, drive * load * _shape(t, (0, 0), (0.29, 1)), -0.21)
    chuff = f.noise(t, 140, 350) * 0.016 + f.noise(t, 370, 1230) * 0.008
    f.put(convoy - 0.2, chuff * load**2 * _shape(t, (0, 0), (0.25, 1)), 0.45)
    f.flex(convoy + 0.026, 129, 0.018, 0.072, -0.26, 0.37)
    f.flex(convoy + 0.078, 367, 0.008, 0.023, -0.17, 0.35)
    f.returns([(35, 0.16), (76, 0.09)])


def render(
    sr=48000,
    *,
    deck=2.25,
    ice=3.15,
    crest=4.125,
    convoy=5.25,
    intensity=1.0,
    width=1.0,
    wind=1.0,
    prop=1.0,
    strain=1.0,
    water=1.0,
    ship=1.0,
):
    """Return float32 stereo through convoy + 1.5 seconds, with a cosine tail.

    deck = approach, ice = below rail, crest = wave impact (foam follows),
    convoy = next cut. All times are absolute seconds. Gains are linear.
    width 0 folds to mono, 1 is natural, -1 reverses the channels.
    """
    if not isinstance(sr, (int, np.integer)) or sr < 22050:
        raise ValueError("Need an integer sample rate of at least 22050 Hz")
    if (
        not np.isfinite([deck, ice, crest, convoy]).all()
        or np.min(np.diff([0, deck, ice, crest, convoy])) < 0.25
    ):
        raise ValueError("Leave at least 0.25 s between successive cues, starting at zero")
    if not -1 <= width <= 1:
        raise ValueError("Stereo width must be between -1 and 1")
    gains = (intensity, wind, prop, strain, water, ship)
    if not np.isfinite(gains).all() or min(gains) < 0:
        raise ValueError("Gains must be finite and nonnegative")
    n = round((convoy + 1.5) * sr)
    out = np.zeros((n, 2))
    for seed, (source, gain, args) in enumerate(
        [
            (_sky, wind, (deck, ice, crest, convoy)),
            (_motors, prop, (deck, ice)),
            (_wall, strain, (deck, ice, crest)),
            (_sea, water, (ice, crest, convoy)),
            (_steamer, ship, (convoy,)),
        ],
        start=1942,
    ):
        if gain:
            field = _Field(sr, n, seed)
            source(field, *args)
            out += gain * field.out
    out = signal.sosfilt(signal.butter(3, 38, btype="highpass", fs=sr, output="sos"), out, axis=0)
    mid = out.mean(axis=1, keepdims=True)
    out = mid + width * (out - mid)
    out[: round(0.02 * sr)] *= np.sin(np.linspace(0, np.pi / 2, round(0.02 * sr)))[:, None] ** 2
    k = round(convoy * sr)
    out[k:] *= np.cos(np.linspace(0, np.pi / 2, n - k))[:, None]
    out[-1] = 0
    return (out * intensity).astype(np.float32)
