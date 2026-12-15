"""Patricia Lake • original chamber cue for the lake and ocean reconstruction.
See ../assets/sound/CREDITS.md for the individual CC0 instrument samples.
"""

from pathlib import Path
import numpy as np
import soundfile as sf
from scipy import signal

_BANK = Path(__file__).resolve().parents[1] / "assets/sound"
# Sounding MIDI pitch and measured tuning, in cents relative to equal temperament.
_INSTRUMENTS = {
    "piano": {49: 1, 61: 3, 73: 4},
    "harp": {52: -6, 62: -12, 69: -12, 72: -11},
    "cello": {40: -2, 47: -2, 50: 0, 57: -3},
    "viola": {59: -2, 62: -2, 69: 1},
    "violin": {69: -4, 72: 3, 76: 0},
}


def _hall(x, sr, rng):
    """A shared early chamber with diffuse, faster-decaying high frequencies."""
    t = np.arange(round(sr * 3.7)) / sr
    mid = x.mean(axis=1)
    for ch in range(2):
        source = 0.66 * mid + 0.34 * x[:, ch]
        h = rng.normal(size=t.size)
        warm = signal.sosfilt(signal.butter(2, min(2500, sr * 0.4), fs=sr, output="sos"), h)
        tail = (0.45 * h * np.exp(-5.2 * t) + warm * np.exp(-2.1 * t)) * np.clip(
            (t - 0.029) / 0.07, 0, 1
        )
        tail *= 0.27 / np.linalg.norm(tail)
        for ms, k in [(20, 0.16), (35, -0.12), (43, 0.11), (55, 0.07), (72, -0.075)]:
            tail[round(sr * 0.001 * (ms + rng.uniform(-3, 3)))] += k
        x[:, ch] += signal.oaconvolve(source, tail)[: len(x)]


def render(sr, n, at):
    """Return the stereo cue. The editor supplies the event times in seconds."""
    crack, pulp, runway, roof = (at[name] for name in ("ice_break", "pulp_reveal", "runway", "roof"))
    ledger, aircraft, lake, dive = (at[name] for name in ("ledger", "aircraft", "lake_return", "dive"))
    plan, chart, turn, sail, touch, cooling, steel = (
        at[name] for name in ("roof_top", "chart", "turn", "sailing", "touch", "cooling", "steel")
    )
    rng = np.random.default_rng(194308)
    out = np.zeros((n, 2))
    cache = {}

    def note(family, start, pitch, gain, length=3.6, attack=0.012, release=0.58):
        tuning = _INSTRUMENTS[family]
        root = min(tuning, key=lambda p: abs(p - pitch))
        if (family, root) not in cache:
            cache[family, root] = sf.read(_BANK / f"{family}{root}.flac", always_2d=True)
        audio, rate = cache[family, root]
        step = rate / sr * 2 ** ((pitch - root + (rng.normal(0, 1.2) - tuning[root]) * 0.01) / 12)
        bowed = family in ("cello", "viola", "violin")
        offset = rng.uniform(0.025, 0.115) * rate if bowed else 0
        i = round(start * sr)
        count = min(n - i, round(length * sr), int((len(audio) - offset - 1) / step))
        if count <= 0:
            return
        t = np.arange(count) / sr
        read = offset + t * (step * sr)
        a = np.column_stack([np.interp(read, np.arange(len(channel)), channel) for channel in audio.T])
        a = signal.sosfilt(
            signal.butter(
                2,
                min(
                    0.43 * sr,
                    {"piano": 1580, "harp": 3400, "cello": 2100, "viola": 2400, "violin": 3000}[family],
                ),
                fs=sr,
                output="sos",
            ),
            a,
            axis=0,
        )
        reference = a if bowed else a[: round(sr * 0.42)]
        a /= np.sqrt(np.mean(reference**2) + 1e-10)
        env = np.sin(np.minimum(t / attack, 1) * np.pi / 2) ** 2
        env *= np.sin(np.minimum((t[-1] - t) / release, 1) * np.pi / 2) ** 2
        if bowed:
            env *= 0.8 + 0.2 * np.sin(np.pi * t / t[-1])
        pan = {
            "piano": 0.015 * (pitch - 60),
            "harp": 0.27,
            "cello": 0.22,
            "viola": -0.09,
            "violin": -0.31,
        }[family]
        a = 0.55 * a + 0.45 * a.mean(axis=1, keepdims=True)
        out[i : i + count] += a * (env * gain)[:, None] * np.sqrt([1 - pan, 1 + pan])

    # D minor with open ninths. Enter quietly before the pulse, leaving room
    # for the breaking ice. Hand-timed releases allow one bow to overlap another.
    def strings(start, duration, levels, swell=0.9, fall=0.8):
        for family, pitch, level in levels:
            note(
                family,
                start + rng.uniform(0, 0.085),
                pitch,
                level,
                duration,
                swell * rng.uniform(0.86, 1.08),
                fall,
            )

    strings(0, 4.9, [("cello", 38, 0.67), ("cello", 57, 0.39), ("viola", 64, 0.35)], 0.36, 1.3)
    strings(1.45, 5.1, [("violin", 69, 0.29), ("viola", 65, 0.29)], 1.15, 1.3)
    strings(3.85, 4.45, [("cello", 46, 0.63), ("viola", 62, 0.35), ("violin", 72, 0.28)], 1.0, 1.2)
    strings(7.35, 4.8, [("cello", 43, 0.55), ("viola", 58, 0.4), ("violin", 69, 0.25)], 1.05, 1.35)
    strings(chart + 1.15, 3.52, [("viola", 64, 0.28), ("cello", 45, 0.39)], 0.94, 1.15)
    # The return of the aircraft pulls the upper voices off the chart.
    # Below it the lower line keeps going, leaning on the suspended second.
    strings(turn - 0.29, 3.05, [("cello", 46, 0.41), ("viola", 60, 0.27)], 0.94, 0.8)
    strings(sail - 0.23, touch - sail + 1.8, [("cello", 43, 0.38), ("viola", 57, 0.27)], 0.68, 1.25)
    strings(
        touch - 0.66,
        crack - touch + 0.2,
        [("cello", 45, 0.49), ("viola", 64, 0.23), ("violin", 70, 0.22)],
        0.98,
        1.22,
    )

    # A narrow window of acoustic detail. The scene gets larger as the
    # voicing opens out into F major and a suspended fourth over C.
    strings(pulp - 0.55, 5.2, [("cello", 50, 0.36), ("viola", 57, 0.21)], 1.8, 1.0)
    strings(pulp + 1.52, 5.55, [("viola", 65, 0.39), ("violin", 72, 0.32)], 1.87, 1.15)
    strings(
        runway - 1,
        4.7,
        [("cello", 41, 0.7), ("cello", 48, 0.36), ("viola", 69, 0.32), ("violin", 76, 0.26)],
        1.42,
        1.14,
    )
    strings(
        at["draw"] - 0.44,
        plan - at["draw"] + 0.8,
        [("cello", 46, 0.65), ("viola", 62, 0.45), ("violin", 77, 0.36)],
        1.2,
        1.22,
    )
    strings(
        at["span"] - 0.14,
        plan - at["span"] + 0.46,
        [("cello", 48, 0.36), ("viola", 67, 0.28), ("violin", 74, 0.17)],
        0.82,
        0.92,
    )
    strings(roof - 0.33, 5.35, [("cello", 50, 0.22), ("viola", 58, 0.16)], 1.83, 1.56)
    strings(
        cooling - 0.64, 5.12, [("cello", 43, 0.33), ("viola", 57, 0.24), ("viola", 62, 0.18)], 1.25, 1.17
    )
    # A high, open fourth connects summer light to the cue under the model.
    strings(at["summer"] - 0.18, 2.64, [("viola", 62, 0.13), ("violin", 67, 0.124)], 0.63, 0.98)
    strings(ledger - 0.44, 2.14, [("cello", 45, 0.36), ("viola", 61, 0.19)], 0.67, 0.89)
    strings(
        aircraft - 0.9, 4.0, [("cello", 46, 0.52), ("viola", 62, 0.36), ("violin", 69, 0.33)], 1.05, 0.95
    )
    strings(
        aircraft + 1.86,
        4.25,
        [("cello", 48, 0.51), ("viola", 64, 0.29), ("violin", 67, 0.27)],
        1.15,
        1.15,
    )
    strings(
        lake + 0.33, 5.05, [("cello", 38, 0.39), ("cello", 57, 0.23), ("viola", 64, 0.18)], 0.82, 2.36
    )

    # The opening fifth returns in fragments, changing its harmony each time.
    piano = [
        (0.085, 50, 0.84),
        (0.142, 69, 0.9),
        (0.91, 74, 0.7),
        (2.38, 72, 0.55),
        (3.21, 64, 0.46),
        (4.36, 58, 0.6),
        (4.45, 65, 0.47),
        (5.78, 69, 0.51),
        (6.14, 72, 0.4),
        (7.89, 55, 0.47),
        (chart + 0.14, 62, 0.42),
        (turn - 1.45, 64, 0.4),
        (turn - 0.72, 57, 0.36),
        (turn + 0.13, 58, 0.44),
        (turn + 0.89, 60, 0.33),
        (sail + 0.025, 55, 0.44),
        (sail + 0.76, 62, 0.41),
        (sail + 1.61, 57, 0.41),
        (touch + 0.09, 64, 0.41),
        (touch + 0.84, 70, 0.32),
        (pulp + 0.25, 50, 0.52),
        (pulp + 1.9, 57, 0.47),
        (pulp + 2.78, 62, 0.48),
        (runway - 0.34, 65, 0.56),
        (runway + 0.04, 53, 0.68),
        (runway + 0.1, 69, 0.85),
        (runway + 1.02, 76, 0.62),
        (runway + 2.52, 74, 0.55),
        (runway + 3.2, 58, 0.61),
        (runway + 3.27, 65, 0.47),
        (at["span"] + 0.74, 67, 0.4),
        (plan + 0.27, 62, 0.44),
        (roof + 0.26, 62, 0.49),
        (roof + 1.15, 69, 0.46),
        (roof + 2.45, 70, 0.53),
        (cooling + 0.12, 65, 0.32),
        (cooling + 2.42, 64, 0.29),
        (ledger - 0.05, 55, 0.51),
        (ledger + 0.86, 62, 0.34),
        (steel + 0.01, 45, 0.29),
        (aircraft + 0.08, 58, 0.62),
        (aircraft + 0.16, 69, 0.65),
        (aircraft + 0.98, 74, 0.5),
        (aircraft + 2.43, 72, 0.48),
        (aircraft + 3.34, 64, 0.46),
        (aircraft + 4.03, 67, 0.32),
        (lake + 0.74, 50, 0.67),
        (lake + 0.82, 62, 0.53),
        (lake + 1.51, 69, 0.49),
    ]
    for start, pitch, gain in piano:
        note("piano", start, pitch, gain, attack=0.0045)
    harp = [
        (0.21, 57, 0.41),
        (1.78, 65, 0.33),
        (4.98, 62, 0.42),
        (7.08, 69, 0.31),
        (8.92, 58, 0.29),
        (turn + 0.45, 69, 0.25),
        (sail + 1.18, 64, 0.23),
        (touch - 0.51, 57, 0.22),
        (crack + 0.97, 69, 0.21),
        (pulp + 1.15, 64, 0.42),
        (pulp + 2.31, 65, 0.33),
        (runway - 0.78, 69, 0.41),
        (runway - 0.33, 72, 0.4),
        (runway + 0.08, 77, 0.51),
        (runway + 1.98, 69, 0.37),
        (runway + 2.88, 62, 0.41),
        (plan - 0.44, 72, 0.26),
        (roof + 3.22, 62, 0.33),
        (cooling + 1.37, 58, 0.25),
        (ledger + 0.46, 58, 0.33),
        (ledger + 1.38, 64, 0.28),
        (aircraft - 0.46, 64, 0.31),
        (aircraft + 0.61, 65, 0.35),
        (aircraft + 1.78, 72, 0.3),
        (aircraft + 2.94, 67, 0.36),
        (lake + 0.93, 57, 0.31),
    ]
    for start, pitch, gain in harp:
        note("harp", start, pitch, gain, attack=0.01)
    _hall(out, sr, rng)
    out = signal.sosfilt(signal.butter(2, 44, btype="highpass", fs=sr, output="sos"), out, axis=0)
    # Let the open chord lose its scale over the roof cut. The next solitary
    # piano attack arrives in the gap. At the dive the chord recedes into a
    # dark, increasingly distant reflection with no new pitched attacks.
    # Make the lake feel small on exactly the frame when the runway turns
    # into a roof. Leave air for the first crack, the estimate and the crest.
    # Dip midway between arriving at deck level and seeing the wave.
    deck_start, impact = at["deck"] + 0.05, at["crest"] + 0.075
    shape = [
        (0, -2),
        (at["deck"] * 2 / 3, -2),
        (deck_start, -7),
        ((deck_start + impact) / 2, -8),
        (impact, -6),
        (at["convoy"] + 0.05, -6),
        (at["convoy"] + 0.77, -1),
        (chart, 0),
        (touch, 0),
        (at["ice"], -2),
        (crack - 0.31, -10),
        (crack + 0.53, -11),
        (pulp + 0.72, 0),
        (plan - 0.19, 0),
        (plan + 0.01, -10),
        (plan + 0.26, -6),
        (roof + 0.25, -1),
        (cooling - 0.16, 0),
        (steel - 0.32, -2),
        (steel, -7),
        (steel + 1.26, -7),
        (aircraft - 0.22, 0),
        (lake, 0),
        (dive - 0.12, -2),
    ]
    for a, b in zip(shape, shape[1:]):
        if a[0] >= b[0]:
            raise ValueError(f"Score envelope doubles back at {a[0]:.3f} s and {b[0]:.3f} s")
    level = np.interp(np.arange(n) / sr, *zip(*shape))
    out *= np.power(10.0, level / 20)[:, None]
    k = round(dive * sr)
    tail = out[k:]
    t = np.arange(len(tail)) / sr
    low = signal.sosfilt(signal.butter(2, 230, fs=sr, output="sos"), tail, axis=0)
    wet = np.sin(np.minimum(t / 0.039, 1) * np.pi / 2) ** 2
    tail[:] = tail * (1 - wet[:, None]) + low * (wet * 0.21 * np.exp(-t / 0.85))[:, None]
    out[-sr:] *= np.linspace(1, 0, sr)[:, None] ** 1.4
    out *= min(0.062 / np.sqrt(np.mean(out**2)), 0.77 / np.max(abs(out)))
    return out.astype(np.float32)
