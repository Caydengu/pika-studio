"""Original procedural atmosphere and effects for Patricia Lake.
All events are synthesized, with no recorded archival or third-party sounds.
"""

from studio.surf import render as opening

import numpy as np
from scipy import signal


def roof_wind(lake, dive):
    """Let the roof creak end before the dive, even on the shorter cut."""
    hold = dive - lake
    if hold < 1.06:
        raise ValueError("Leave 1.06 s for the roof creak before the dive")
    length = hold + 0.15
    fade = min(1.6, length - 0.18)
    return length, [(0, 0), (0.3, 0.19), (fade, 0.14), (length, 0)]


def render(sr, n, at):
    """Return the stereo cue. The editor supplies the event times in seconds."""
    crack, pulp, runway, roof = (at[name] for name in ("ice_break", "pulp_reveal", "runway", "roof"))
    ledger, aircraft, lake, dive = (at[name] for name in ("ledger", "aircraft", "lake_return", "dive"))
    plan, chart, turn, sail, touch, cooling, steel = (
        at[name] for name in ("roof_top", "chart", "turn", "sailing", "touch", "cooling", "steel")
    )
    ice, convoy = at["ice"], at["convoy"]
    rng = np.random.default_rng(20643)
    out = np.zeros((n, 2))
    tau = 2 * np.pi

    def clock(length):
        return np.arange(round(sr * length)) / sr

    def shape(t, points):
        positions, gain = zip(*points)
        if any(a >= b for a, b in zip(positions, positions[1:])):
            raise ValueError(f"Reversed Foley envelope at {positions}")
        return np.interp(t, positions, gain)

    def noise(t, lo, hi, order=2):
        sos = signal.butter(order, [lo, min(hi, 0.46 * sr)], btype="bandpass", fs=sr, output="sos")
        y = signal.sosfilt(sos, rng.standard_normal(t.size))
        return y / (np.sqrt(np.mean(y * y)) + 1e-9)

    def gust(t, hz):
        # Small variation of a slow random contour. Each layer moves independently.
        u = np.arange(0, t[-1] + 2 / hz, 1 / hz)
        return np.interp(t, u, rng.random(len(u)))

    def add(start, y, pan=0.0, fade=0.012):
        i = round(start * sr)
        count = min(len(y), n - i)
        if count < 2:
            return
        v = y[:count].copy()
        p = np.clip(pan, -0.995, 0.995)
        if np.ndim(p):
            p = p[:count]
        m = min(count // 2, max(1, round(fade * sr)))
        edge = np.sin(np.linspace(0, np.pi * 0.5, m)) ** 2
        v[:m] *= edge
        v[-m:] *= edge[::-1]
        out[i : i + count, 0] += v * np.sqrt(1 - p)
        out[i : i + count, 1] += v * np.sqrt(1 + p)

    def knock(start, freq, amp, decay, pan, sharp=1.0):
        # Tensioned wood and brittle ice share a short excitation but have
        # different damping and partial spacing.
        t = clock(5 * decay)
        y = np.zeros_like(t)
        for ratio, gain in [(1, 1), (1.64, 0.42), (2.73, 0.32), (4.42, 0.24), (6.04, 0.15)]:
            f = freq * ratio * rng.uniform(0.985, 1.015)
            if f < sr * 0.43:
                y += gain * np.sin(tau * f * t) * np.exp(-(ratio**0.53) * t / decay)
        y += sharp * noise(t, 420, 8200) * np.exp(-t / 0.0023)
        add(start, y * amp, pan, 0.00026)

    def air(start, length, curve, base=1.0):
        t = clock(length)
        env = shape(t, curve) * base
        for pan in [-0.88, 0.88, 0]:
            rumble = noise(t, 57, 234) * (0.36 + 0.7 * gust(t, 2.2))
            breath = noise(t, 186, 942) * (0.23 + 0.5 * gust(t, 1.55))
            high = noise(t, 1100, 4300) * (0.08 + 0.13 * gust(t, 3.7))
            add(start, env * (rumble + breath + high) * (0.41 + 0.45 * gust(t, 0.87)), pan, 0.12)
        # Broad, shifting hollow resonance from wind crossing a distant edge.
        add(start, noise(t, 452, 526, 3) * env * gust(t, 1.3) * 0.22, -0.28, 0.15)

    def spray(start, length, gain, pan, lake=False):
        t = clock(length)
        for offset in (0.0, 0.044):
            field = np.clip(pan + (0.37 if offset else -0.37), -0.98, 0.98)
            surge = shape(
                t / length, [(0, 0), (0.18, 0.63), (0.29, 1), (0.5, 0.54), (0.8, 0.16), (1, 0)]
            )
            rush = shape(t / length, [(0, 0), (0.2, 0.1), (0.31, 1), (0.58, 0.74), (0.79, 0.44), (1, 0)])
            low = noise(t, 99 if lake else 41, 314 if lake else 183)
            wash = noise(t, 275, 1090) * (0.32 + 0.7 * gust(t, 10))
            foam = noise(t, 1220, 5850) * (0.37 + 0.7 * gust(t, 21))
            if lake:
                # The boathouse is close enough for the slap of a single lap.
                wash *= 0.42
                foam *= 0.41
                low *= 0.51
                surge *= 0.42 + 0.9 * gust(t, 8) ** 2
            add(
                start + offset,
                gain * (low * surge * 0.67 + wash * rush * 0.84 + foam * rush * 0.39),
                field,
            )
        # Short-lived bubbles rise in pitch as their radius decreases.
        for _ in range(int(length * (165 if lake else 76))):
            u = rng.triangular(0.19, 0.36, 0.96)
            f = np.exp(rng.uniform(np.log(265 if lake else 470), np.log(3900)))
            d = rng.uniform(0.004, 0.017) * (840 / f) ** 0.6
            if lake:
                d *= 0.52
            b = clock(d * 5)
            y = np.sin(tau * f * b * (1 + 0.037 * b / d)) * np.exp(-b / d)
            add(
                start + length * u,
                y * gain * rng.uniform(0.1, 0.96) * (1 - u) * (1.31 if lake else 1.24),
                pan + rng.uniform(-0.55, 0.55),
                0.0008,
            )

    def flyby(start, duration, gain, speed, direction):
        t = clock(duration)
        u = t / duration
        distance = np.sqrt(1 + ((u - 0.54) * 5) ** 2)
        env = np.sin(np.pi * u) ** 1.12 / distance
        for motor in [-1, 1]:
            # Shared pass with two slightly drifting fundamentals and harmonics.
            hz = speed * (1 + 0.011 * motor + 0.005 * gust(t, 4) - 0.085 * np.tanh((u - 0.54) * 6))
            phase = np.cumsum(tau * hz / sr)
            y = np.zeros_like(t)
            for h, k in [
                (1, 0.33),
                (2, 0.53),
                (3, 0.86),
                (4, 0.34),
                (6, 0.53),
                (8, 0.19),
                (9, 0.27),
                (12, 0.22),
                (15, 0.067),
                (18, 0.039),
            ]:
                y += k * np.sin(phase * h + rng.uniform(-3, 3))
            y += noise(t, 82, 490) * (0.37 + 0.29 * np.sin(phase * 3))
            y += noise(t, 420, 1600) * (0.13 + 0.09 * np.sin(phase * 6))
            add(start, y * env * gain, direction * (1.54 * u - 0.76) + motor * 0.12, 0.17)

    def following(start, duration, gain, speed, arc=0.0, wind=0.0):
        """A pair of imperfectly matched engines, heard from a chase camera."""
        t = clock(duration)
        u = t / duration
        gate = shape(
            u, [(0, 0), (0.13, 0.70), (0.25, 0.97), (0.64, 0.88), (0.78, 0.97), (0.91, 0.49), (1, 0)]
        )
        middle = (gust(t, 2.3) - 0.5) * 0.013 - arc * 0.022 * np.tanh(5 * (u - 0.53))
        for side in (-1, 1):
            hz = speed * (
                1.0
                + middle
                + 0.0068 * side
                + 0.0035 * gust(t, 5)
                + 0.0032 * np.sin(4.1 * t + side * 0.6)
            )
            phase = np.cumsum(tau * hz / sr)
            # The camera sees the same airframe for the whole move. Keep the
            # slight throbbing from the two banks without a crossing Doppler.
            wave = np.zeros_like(t)
            for harm, density in [
                (1, 0.30),
                (2, 0.55),
                (3, 0.72),
                (4, 0.21),
                (6, 0.42),
                (8, 0.15),
                (9, 0.23),
                (12, 0.11),
                (15, 0.034),
                (18, 0.027),
            ]:
                wave += (
                    density
                    * np.sin(phase * harm + rng.uniform(-np.pi, np.pi))
                    * (0.67 + 0.48 * gust(t, 3.6))
                )
            wave += noise(t, 86, 732) * (0.36 + 0.23 * np.sin(phase * 3))
            wave += noise(t, 512, 1898) * (0.069 + 0.046 * np.sin(phase * 6))
            pan = 0.22 * side + arc * (0.46 * u - 0.23)
            add(start, wave * gate * gain, pan, 0.09)
        if wind:
            for side in [-1, 1]:
                add(
                    start,
                    gate * noise(t, 85, 980) * (0.54 + gust(t, 3.4) ** 2) * wind,
                    0.81 * side,
                    0.21,
                )

    # Come down to the busy sea lanes. A low pulse under the foam carries
    # us through the change of scale into the paper chart.
    # A tighter cut still needs the hold before the drop into the chart.
    # Shorten the inside of the envelope, leaving its tail on the cut.
    crossing = min(1.0, (chart - convoy) / 2.25)
    air(
        convoy - 0.19,
        chart - convoy + 1.04,
        [
            (0, 0.22),
            (0.87 * crossing, 0.40),
            (2.2 * crossing, 0.39),
            (chart - convoy + 0.25, 0.22),
            (chart - convoy + 0.97, 0),
        ],
    )
    for args in [
        (convoy - 0.27, 2.13, 0.39, -0.24),
        (convoy + 1.06, 2.26, 0.31, 0.36),
        (chart - 0.55, 1.76, 0.14, -0.31),
    ]:
        spray(*args)
    t = clock(chart - convoy + 0.62)
    chug = 0.25 + 0.64 * gust(t, 0.78) + 0.07 * np.sin(2 * np.pi * 4 * t)
    spin = tau * np.cumsum(26.21 + 0.41 * gust(t, 3.4)) / sr
    add(
        convoy,
        0.14 * chug * (np.sin(2 * spin) + np.sin(4 * spin) * 0.67 + noise(t, 86, 230) * 0.58),
        -0.39,
        0.31,
    )
    knock(chart - 0.095, 128, 0.51, 0.06, 0.08, 0.31)

    # A desk and real, small objects. The ivory tokens have skitter and weight.
    # Let the direction of the planes change while one small hull continues.
    def slide(pos, duration, pan, amp, pace=3.0):
        t = clock(duration)
        v = t / duration
        weight = np.sin(np.pi * v) ** 1.34 * (0.31 + gust(t, pace) ** 1.38)
        hair = noise(t, 505, 2030) * (0.16 + 0.22 * gust(t, 36) ** 2) + noise(t, 123, 485) * 0.54
        add(pos, hair * amp * weight, pan, 0.063)
        for offset in np.arange(0.07, 0.93, 0.035):
            p = pan if np.ndim(pan) == 0 else pan[round(offset * (len(t) - 1))]
            knock(
                pos + duration * offset,
                rng.uniform(155, 355),
                amp * rng.uniform(0.061, 0.37),
                rng.uniform(0.006, 0.017),
                p,
                rng.uniform(0.025, 0.22),
            )

    air(
        chart - 0.3,
        ice - chart + 0.5,
        [(0, 0), (0.4, 0.10), (ice - chart - 0.34, 0.088), (ice - chart + 0.44, 0)],
    )
    slide(chart - 0.03, 2.43, -0.26, 0.33)
    slide(turn - 0.42, 1.64, np.interp(clock(1.64), [0, 0.85, 1.64], [0.32, 0.14, -0.34]), 0.69, 6.7)
    slide(turn - 0.19, 1.83, 0.41, 0.34)
    knock(turn + 0.14, 328, 0.36, 0.032, -0.22, 0.40)
    knock(turn + 0.20, 230, 0.31, 0.041, -0.08, 0.26)
    slide(sail - 0.22, 2.01, 0.09, 0.55, 2.67)
    knock(sail + 0.51, 167, 0.25, 0.033, 0.16, 0.14)
    t = clock(0.77)
    add(
        touch - 0.72,
        noise(t, 51, 327) * 0.41 * shape(t, [(0, 0), (0.36, 0.29), (0.67, 1), (0.77, 0)]),
        -0.12,
    )
    knock(touch, 117, 0.97, 0.075, 0.07, 0.43)
    knock(touch + 0.011, 409, 0.46, 0.027, -0.15, 0.28)
    knock(touch + 0.082, 183, 0.36, 0.042, 0.20, 0.28)

    # Let the sound floor recede to a cold, close hum before the crack.
    freezer = min(1.0, (runway - ice) / 7.0)
    air(
        ice - 0.16,
        runway - ice + 0.38,
        [
            (0, 0),
            (0.37 * freezer, 0.085),
            (1.35 * freezer, 0.055),
            (3.5 * freezer, 0.10),
            (6 * freezer, 0.087),
            (runway - ice + 0.3, 0.01),
        ],
    )
    t = clock(1.12)
    frost = noise(t, 165, 617) * 0.14 + noise(t, 1550, 3100) * 0.018
    add(crack - 1.1, frost * np.sin(t / 1.12 * np.pi) ** 1.5, 0.21)
    # Isolate this take from changes to the other sounds.
    # The crack crosses the centre, forks left and right, then settles.
    rng = np.random.default_rng(7212)
    forks = [
        (0, 0.30, 0.09),
        (28, 0.18, 0.03),
        (49, 1.28, 0.02),
        (68, 0.61, -0.08),
        (91, 0.25, -0.17),
        (126, 0.92, -0.23),
        (131, 0.52, -0.29),
        (172, 0.40, 0.18),
        (228, 0.68, 0.23),
        (235, 0.34, 0.31),
        (308, 0.24, -0.15),
        (329, 0.12, -0.2),
        (418, 0.14, 0.19),
        (477, 0.12, 0.15),
    ]
    for ms, strength, pan in forks:
        t = clock(0.19)
        # A short, hollow stress release followed by a finer surface split.
        hz = rng.uniform(610, 1470)
        v = noise(t, 346, 1970) * 0.64 * np.exp(-t / 0.006)
        v += noise(t, hz * 0.8, hz * 1.22, 3) * 0.33 * np.exp(-t / 0.015)
        v += noise(t, 1770, 8360) * 0.67 * np.exp(-t / 0.0019)
        for f, g in ((673, 0.18), (1907, 0.09), (3114, 0.055)):
            phase = tau * (f * t + (hz - 890) * 0.003 * (1 - np.exp(-t / 0.004)))
            v += g * np.sin(phase) * np.exp(-t / 0.026)
        add(crack + ms / 1000, v * strength, pan, 0.00039)
        # Locally clustered releases excite short-lived, inharmonic modes.
        for j in range(33):
            dt = rng.exponential(0.018)
            hz = rng.uniform(1170, 6230)
            d = rng.uniform(0.0019, 0.0075)
            t = clock(7 * d)
            wave = np.sin(tau * hz * t) + 0.49 * np.sin(tau * hz * 1.482 * t)
            wave += noise(t, 1510, 9060) * 0.77 * np.exp(-t / 0.0011)
            amp = strength * rng.uniform(0.075, 0.49) * np.exp(-dt / 0.063)
            add(
                crack + ms / 1000 + dt,
                wave * amp * np.exp(-t / d),
                pan + rng.uniform(-0.21, 0.21),
                0.00018,
            )
    # One short low split transfers from the ice into the wooden bench.
    for ms, strength, pan in [
        (12, 0.43, -0.02),
        (82, 1.08, 0.01),
        (113, 0.33, -0.19),
        (149, 0.65, 0.10),
        (331, 0.18, -0.06),
    ]:
        t = clock(0.253)
        bend = rng.uniform(0.78, 1.19)
        # A breath of strain, without an impact to set it off.
        v = noise(t, 151, 812, order=2) * 0.93 * np.exp(-t / 0.013)
        v += noise(t, 162, 524) * 0.52 * np.exp(-t / 0.035)
        for f, g in [(207, 0.53), (269, 0.43), (653, 0.15)]:
            phase = tau * f * bend * (t + 0.013 * (1 - np.exp(-t / 0.008)))
            v += g * np.sin(phase) * np.exp(-t / 0.029)
        add(crack + ms / 1000, v * strength, pan, 0.001)
    # A narrow rift travels away after the larger split.
    t = clock(0.23)
    shard = noise(t, 482, 2350) * 0.034 + np.sin(tau * (294 * t + 3.5 * (1 - np.exp(-38 * t)))) * 0.051
    add(crack + 0.166, shard * np.exp(-t / 0.096), 0.07, 0.017)
    rng = np.random.default_rng(195811)

    # Damp fibres: a small shift of water and soft suspended particles.
    # The plank-like scratch sound in the first test confused pulp and paper.
    t = clock(runway - pulp + 0.3)
    for pan in [-0.71, 0.71]:
        drift = shape(t, [(0, 0), (0.82, 0.36), (1.62, 0.25), (2.44, 0.5), (3.58, 0.23), (t[-1], 0)])
        add(pulp, noise(t, 110, 472) * drift * (0.35 + 0.28 * gust(t, 7.2)), pan)
    for a, g in [(pulp + 0.47, 0.12), (at["macro"] - 0.53, 0.18), (at["macro"] + 0.16, 0.06)]:
        for j in range(66):
            b = clock(0.108)
            u = rng.triangular(0, 0.16, 0.81)
            f = rng.uniform(228, 685)
            grain = np.sin(tau * f * b * (1 + 0.86 * b)) * np.exp(-b / 0.018)
            add(a + u, grain * g * rng.random(), rng.uniform(-0.42, 0.42), 0.001)

    # An aircraft clears the top of the frame before the line draws.
    air(
        runway - 0.75,
        plan - runway + 1.25,
        [(0, 0), (0.83, 0.41), (2.03, 0.5), (plan - runway + 0.63, 0.43), (plan - runway + 1.24, 0)],
    )
    spray(runway - 0.60, 2.91, 0.26, -0.32)
    spray(runway + 1.27, 3.25, 0.24, 0.29)
    flyby(runway - 0.65, 2.72, 0.48, 34.25, -1)
    # A soft drag and a single landing, not a synthetic UI chime.
    slide(at["draw"] - 0.03, at["span"] - at["draw"] + 0.06, -0.14, 0.20, 4.6)
    knock(at["span"], 236, 0.21, 0.041, -0.12, 0.18)
    # Let the Atlantic air cross the picture cut, then yield to the skiff.
    # The score already drops into the question on the exact frame.
    a, b = round((plan - 0.102) * sr), round((plan + 0.227) * sr)
    out[a:b] *= np.cos(np.linspace(0, 1.43, b - a))[:, None]
    out[b : round(ledger * sr)] *= np.cos(1.43)

    # Cold lake. First a small motion on the skiff, then discrete close laps.
    air(
        plan - 0.05,
        cooling - plan + 0.25,
        [
            (0, 0.015),
            (0.62, 0.14),
            (2.5, 0.22),
            (cooling - plan - 0.07, 0.13),
            (cooling - plan + 0.23, 0),
        ],
    )
    for item in [
        (plan + 0.26, 1.27, 0.17, -0.2),
        (roof - 0.1, 1.73, 0.32, -0.44),
        (roof + 1.2, 2.4, 0.31, 0.26),
        (roof + 3.12, 1.21, 0.27, -0.28),
        (lake - 0.20, 1.67, 0.36, 0.39),
        (lake + 0.83, 1.3, 0.36, -0.39),
    ]:
        spray(*item, lake=True)

    def creak(start, duration, freq, pan):
        t = clock(duration)
        u = t / duration
        phase = np.cumsum(tau * freq * (1 + 0.19 * np.sin(np.pi * u) + 0.03 * gust(t, 29)) / sr)
        gate = np.sin(np.pi * u) ** 1.6 * (0.16 + gust(t, 41) ** 2)
        tone = 0.42 * np.sin(phase) + 0.24 * np.sin(phase * 2.03) + 0.13 * np.sin(phase * 3)
        add(start, gate * (tone + 0.24 * noise(t, 180, 790)) * 1.63, pan)
        for k in np.arange(0.19, 0.86, 0.036):
            knock(
                start + k * duration,
                freq * rng.uniform(0.8, 1.3),
                rng.uniform(0.06, 0.21),
                0.008,
                pan,
                0.46,
            )

    creak(plan + 0.54, 0.53, 189, -0.34)
    creak(roof + 1.16, 0.96, 216, -0.39)
    creak(roof + 3.55, 0.55, 161, 0.28)

    # Duct air. Keep a steady mechanical pulse well below the reader.
    summer = at["summer"]
    t = clock(summer - cooling + 0.31)
    rotation = tau * np.cumsum(29.97 + 0.078 * gust(t, 4.25)) / sr
    fan = 0.097 * np.sin(2 * rotation) + 0.11 * np.sin(4 * rotation) + 0.056 * np.sin(6 * rotation)
    wind = noise(t, 89, 671) * 0.19 + noise(t, 370, 1780) * 0.063
    ducts = noise(t, 286, 367) * (0.096 + 0.07 * np.sin(2 * rotation))
    add(cooling - 0.105, (fan + wind + ducts) * (0.68 + 0.31 * gust(t, 1.8)), 0.107, 0.14)
    knock(cooling + 1.26, 145, 0.134, 0.086, -0.21, 0.23)
    knock(cooling + 1.33, 312, 0.068, 0.043, -0.16, 0.15)
    # The air rises as the graphic cuts into the duct. Isolate the noise
    # sequence so changing this swell never recasts the remaining effects.
    save = rng
    rng = np.random.default_rng(80254)
    duration = summer - cooling
    t = clock(duration)
    u = t / duration
    envelope = shape(
        u,
        [
            (0, 0),
            (0.235, 0),
            (0.399, 0.157),
            (0.493, 0.772),
            (0.566, 0.65),
            (0.712, 0.847),
            (0.89, 0.446),
            (1, 0),
        ],
    )
    plume = (
        noise(t, 186, 890, 3) * 0.101 + noise(t, 790, 3120, 2) * 0.060 + noise(t, 3220, 8240, 3) * 0.046
    )
    pan = -0.12 + 0.46 * u
    add(cooling, plume * envelope * (0.71 + 0.53 * gust(t, 8.13)), pan, 0.086)
    add(cooling + 0.027, plume * envelope * 0.198, -pan, 0.11)
    rng = save
    # As the camera returns to shore the ventilation gives way to water,
    # air moving through leaves and a few distant, widely spaced calls.
    length = ledger - summer
    air(
        summer - 0.14, length + 0.27, [(0, 0), (0.34, 0.098), (length - 0.21, 0.075), (length + 0.27, 0)]
    )
    spray(summer - 0.18, 1.46, 0.294, 0.14, lake=True)
    spray(summer + 0.93, 1.02, 0.213, -0.42, lake=True)
    for side in [-0.59, 0.68]:
        t = clock(length + 0.18)
        rustle = noise(t, 1700, 8100) * (0.18 + 0.81 * gust(t, 3.6)) * gust(t, 27)
        add(summer - 0.08, rustle * 0.033, side, 0.19)
    for dt, hz, change, duration, strength in [
        (-0.011, 2550, -431, 0.162, 0.058),
        (0.225, 2320, 460, 0.145, 0.038),
        (0.388, 2790, -498, 0.163, 0.032),
        (1.415, 2920, -244, 0.231, 0.027),
        (1.69, 2576, 269, 0.152, 0.022),
    ]:
        t = clock(duration)
        tr = t / duration
        bend = np.sin(np.pi * tr) ** 0.46
        phase = np.cumsum(hz + change * tr + 51 * np.sin(t * 87) + 112 * bend) * tau / sr
        bird = np.sin(phase) + 0.107 * np.sin(phase * 2) + 0.051 * noise(t, 2010, 4370)
        bird *= bend**3 * (0.78 + 0.21 * gust(t, 55)) * strength
        add(summer + dt, bird, -0.33 if dt < 1 else 0.41)
        add(summer + dt + 0.054, bird * 0.286, 0.22)

    knock(ledger - 0.09, 176, 0.17, 0.048, 0.11, 0.21)

    # Shift the paper as we see the estimate. Dry, close room after the fan.
    t = clock(aircraft - ledger + 0.45)
    add(ledger - 0.15, (noise(t, 148, 910) * 0.065) * (0.71 + 0.3 * gust(t, 1.55)), 0.07, 0.28)
    for pos, duration in [(ledger + 0.29, 0.46), (ledger + 0.78, 0.62), (steel - 0.24, 0.21)]:
        t = clock(duration)
        add(
            pos,
            (noise(t, 439, 1430) * 0.34 + noise(t, 1600, 5420) * 0.15)
            * np.sin(np.pi * t / duration) ** 1.5
            * (0.24 + gust(t, 22))
            * 0.53,
            0.23,
        )
    knock(steel - 0.04, 167, 0.63, 0.055, -0.24, 0.25)
    knock(steel + 0.042, 284, 0.24, 0.023, 0.11, 0.24)
    following(aircraft - 0.37, lake - aircraft + 0.58, 0.281, 32.7, arc=-0.34, wind=0.09)
    air(
        aircraft - 0.33,
        lake - aircraft + 0.67,
        [
            (0, 0),
            (0.58, 0.36),
            (2.36, 0.39),
            (lake - aircraft + 0.31, 0.29),
            (lake - aircraft + 0.67, 0),
        ],
    )
    air(lake - 0.08, *roof_wind(lake, dive))
    creak(lake + 0.17, 0.89, 149, 0.16)
    # A dark underwater preview below the fading lap just before the dive.
    t = clock(0.932)
    for pan in (-0.62, 0.62):
        murmur = noise(t, 57, 177, 3) * 0.189 + noise(t, 182, 476, 3) * 0.058
        pressure = shape(t, [(0, 0), (0.39, 0.32), (0.68, 0.71), (0.92, 1.18)])
        add(dive - 0.932, murmur * pressure, pan, 0.024)
    # At the submerged wreck, replace air and slap with distant underwater
    # turbulence, a handful of small bubbles and a low bending timber.
    # The 9 ms fade ends right at the picture cut, without a sample step.
    k = round(dive * sr)
    m = round(0.009 * sr)
    out[k - m : k] *= np.cos(np.linspace(0, np.pi / 2, m))[:, None]
    out[k:] = 0.0
    t = np.arange(n - k) / sr
    if len(t) < sr // 10:
        raise ValueError("The dive cue needs at least 0.1 s before the end.")
    for pan in (-0.71, 0.71):
        pressure = noise(t, 48, 154, 3) * 0.126 + noise(t, 150, 475, 3) * 0.057
        motion = 0.65 + 0.48 * gust(t, 2.6) + 0.85 * np.exp(-t / 0.17)
        add(dive, pressure * motion, pan, 0.012)
    add(dive, noise(t, 119, 1190) * np.exp(-t / 0.115) * 0.27, -0.12, 0.004)
    for delay, count, scale, side in [
        (0.0, 38, 1.0, -0.41),
        (0.69, 12, 0.55, 0.59),
        (2.04, 9, 0.42, -0.24),
    ]:
        for _ in range(count):
            offset = rng.exponential(0.11)
            f = rng.uniform(230, 1080)
            d = rng.uniform(0.006, 0.021) * (620 / f) ** 0.55
            b = clock(d * 6)
            wave = np.sin(tau * f * b * (1 + 0.021 * b / d)) * np.exp(-b / d)
            add(
                dive + delay + offset,
                wave * scale * rng.uniform(0.08, 0.33),
                side + rng.uniform(-0.18, 0.18),
                0.0012,
            )
    # A single strain at the wreck, with two weak irregular stick-slip
    # contacts. Avoid the rhythmic ratchet of the dry boathouse above.
    b = clock(1.68)
    tension = shape(b, [(0, 0), (0.43, 0.6), (0.71, 1), (0.88, 0.55), (1.17, 0.43), (1.68, 0)])
    hz = 96 + 11 * tension - 8 * b + 2.5 * gust(b, 8)
    phase = tau * np.cumsum(hz) / sr
    timber = 0.31 * np.sin(phase) + 0.16 * np.sin(phase * 2.12) + 0.095 * np.sin(phase * 3.23)
    add(dive + 0.96, tension * (timber * (0.74 + 0.28 * gust(b, 11)) + 0.081 * noise(b, 135, 455)), 0.3)
    knock(dive + 1.37, 147, 0.25, 0.071, 0.18, 0.04)
    knock(dive + 1.63, 114, 0.32, 0.095, 0.34, 0.06)
    # A short diffuse return from below the surface. The late energy is dark
    # and spatially decorrelated. Keep the direct bubble attack intelligible.
    mono = out[k:].mean(axis=1)
    room_t = clock(1.17)
    for ch in range(2):
        ir = noise(room_t, 120, 710) * np.exp(-room_t * 4.8) * np.clip((room_t - 0.025) / 0.055, 0, 1)
        ir *= 0.092 / np.linalg.norm(ir)
        out[k:, ch] += signal.oaconvolve(mono, ir)[: len(t)]
    out[k:] = signal.sosfilt(signal.butter(3, 1230, fs=sr, output="sos"), out[k:], axis=0)

    out = signal.sosfilt(signal.butter(2, 39, btype="highpass", fs=sr, output="sos"), out, axis=0)
    # Broad, low-level returns add space without placing the lake in a room.
    for ms, gain in [(77, 0.053), (131, 0.034), (228, 0.022)]:
        d = round(sr * ms * 0.001)
        # The surface echo stops at the dive. Keep the underwater response separate.
        out[d:k] += gain * out[: k - d, ::-1]
    out[k - m : k] *= np.cos(np.linspace(0, np.pi / 2, m))[:, None]
    out[-sr:] *= np.linspace(1, 0, sr)[:, None]
    out *= min(0.043 / np.sqrt(np.mean(out * out)), 0.81 / np.max(abs(out)))
    # The opening is mixed at the long track's post-trim level. Let the
    # convoy fade across both layers without breaking the stereo image.
    head = opening(
        sr,
        deck=at["deck"],
        ice=at["deck"] + 0.90,
        crest=at["crest"],
        convoy=convoy,
        prop=1.26,
        strain=0.776,
        water=1.232,
    )
    k = round(convoy * sr)
    out[:k] = 0
    out[k : len(head)] *= np.sin(np.linspace(0, np.pi / 2, len(head) - k))[:, None]
    out[: len(head)] += head
    return out.astype(np.float32)
