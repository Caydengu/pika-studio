"""A drop on the runway. A ten-second study for six cameras, water and strings."""

import argparse
from pathlib import Path
import numpy as np
import soundfile as sf
import pyloudnorm as pyln
from scipy import signal

from episodes.habakkuk.edit import score
from studio import sound, surf
from studio.project import digest, need, read, write

HOME = Path(__file__).resolve().parent
SR = 48000


def drop_frames(source=None):
    """Read only the numeric impact table, without importing Blender in the audio process."""
    import ast

    table = source or HOME / "wet_deck.py"
    tree = ast.parse(table.read_text(encoding="utf8"))
    rows = [
        row.value
        for row in tree.body
        if isinstance(row, ast.Assign)
        and len(row.targets) == 1
        and getattr(row.targets[0], "id", None) == "DROPS"
    ]
    need(len(rows) == 1, "Use one declared impact table")
    points = ast.literal_eval(rows[0])
    need(
        isinstance(points, (tuple, list))
        and len(points) == 4
        and all(
            isinstance(row, (tuple, list))
            and len(row) == 4
            and all(type(v) in (int, float) and np.isfinite(v) for v in row)
            and 1 <= row[0] < 55
            and row[3] > 0
            for row in points
        ),
        "Review the four drop positions",
    )
    frames = [row[0] for row in points]
    need(frames == sorted(set(frames)), "List the four impacts in time order")
    return frames


def heel_frames():
    # The worker with the bag has a 28-frame stride and starts the
    # recorded loop on 55. These are alternating heel plants, not toe-off.
    period, phase, start = 28, 0.552, 55
    first = start - period * (1 + phase)
    return [round(first + i * period / 2, 3) for i in range(4)]


def action_sync(plan):
    actions = []
    edit = 0
    for shot in plan["shots"]:
        camera = shot["camera"]
        frames = (
            drop_frames() if camera == "rain" else heel_frames() if camera in ("wing", "ground") else []
        )
        for f in frames:
            if shot["first"] <= f < shot["last"] + 1:
                sample = round((edit + f - shot["first"]) * (SR // 24))
                actions.append(dict(camera=camera, frame=f, sample=sample))
        edit += shot["last"] - shot["first"] + 1
    return dict(writers={"wet_deck.py": digest(HOME / "wet_deck.py")}, actions=actions)


def cues(plan):
    """Camera cut frames, droplet impacts and contact instants on a shared sample clock."""
    need(
        plan["fps"] == 24
        and [s["camera"] for s in plan["shots"]]
        == ["rain", "wing", "ground", "waterline", "wash", "at_sea"],
        "This cue is written for the six island cameras in order",
    )
    t = 0
    at = {"step": [], "drips": []}
    for action in action_sync(plan)["actions"]:
        group = "drips" if action["camera"] == "rain" else "step"
        at[group].append(action["sample"] / SR)
    for s in plan["shots"]:
        need(1 <= s["first"] <= s["last"] <= 54, "Shot outside the recording")
        at[s["camera"]] = t / 24
        t += s["last"] - s["first"] + 1
    need(
        plan["shots"][1]["last"] + 1 == plan["shots"][2]["first"],
        "Keep the carry continuous across cameras",
    )
    need(len(at["drips"]) == 4 and len(at["step"]) == 4, "Recheck the audible actions after trimming")
    at["end"] = t / 24
    need(
        at["wash"] - at["waterline"] >= 1.25
        and at["at_sea"] - at["wash"] >= 0.75
        and at["end"] - at["at_sea"] >= 1.4,
        "Leave time for the bow of the swell and the release",
    )
    return at, t * (SR // 24)


def chamber(n, at):
    """Two notes in the falling water come back at a longer scale after the reveal."""
    rng = np.random.default_rng(8046)
    out = np.zeros((n, 2))

    def play(family, pitch, when, level, length, rise, fall):
        notes = score._INSTRUMENTS[family]
        src = min(notes, key=lambda key: abs(key - pitch))
        audio, rate = sf.read(score._BANK / f"{family}{src}.flac", always_2d=True)
        cents = rng.normal(0, 0.53) - notes[src]
        step = rate / SR * 2 ** ((pitch - src + cents * 0.01) / 12)
        bow = family in ("violin", "viola", "cello")
        start = round(when * SR)
        read = rng.uniform(0.017, 0.097) * rate if bow else 0
        count = min(int((len(audio) - read - 1) / step), round(length * SR), n - start)
        if count < 2 or start < 0:
            return
        t = np.arange(count) / SR
        where = read + np.arange(count) * step
        layer = np.stack([np.interp(where, np.arange(len(y)), y) for y in audio.T], axis=1)
        cutoff = {"harp": 3900, "viola": 2750, "piano": 1880, "violin": 3220, "cello": 2160}[family]
        layer = signal.sosfilt(signal.butter(2, cutoff, fs=SR, output="sos"), layer, axis=0)
        layer /= np.sqrt(np.mean(layer[: count if bow else SR // 3] ** 2) + 1e-10)
        envelope = np.sin(np.minimum(t / rise, 1) * np.pi / 2) ** 2
        envelope *= np.sin(np.minimum((t[-1] - t) / fall, 1) * np.pi / 2) ** 2
        pan = {"violin": -0.33, "cello": 0.23, "viola": -0.13, "harp": 0.29, "piano": -0.025}[family]
        layer = layer * 0.7 + layer.mean(axis=1, keepdims=True) * 0.3
        out[start : start + count] += layer * (level * envelope)[:, None] * np.sqrt([1 - pan, 1 + pan])

    drip = at["drips"]
    wing, hand, sea, wall, wide = (at[k] for k in ("wing", "ground", "waterline", "wash", "at_sea"))
    play("harp", 74, drip[0] + 0.038, 0.176, 2.3, 0.016, 0.58)
    play("harp", 69, drip[2] + 0.051, 0.123, 1.9, 0.017, 0.52)
    play("cello", 50, 0.31, 0.284, sea - 0.18, 1.15, 1.26)
    play("viola", 57, wing - 0.48, 0.155, 2.58, 0.97, 0.6)
    play("piano", 50, wing - 0.012, 0.21, 2.6, 0.013, 0.7)
    play("harp", 62, at["step"][1] + 0.036, 0.136, 2.18, 0.011, 0.48)
    play("cello", 53, hand - 0.12, 0.181, 2.17, 0.58, 0.84)
    play("viola", 64, hand - 0.08, 0.124, 1.38, 0.49, 0.44)
    # The interval opens as the camera drops below the runway.
    play("piano", 45, sea - 0.033, 0.275, 3.3, 0.006, 0.89)
    play("piano", 64, sea + 0.025, 0.16, 2.85, 0.022, 0.91)
    play("cello", 45, sea - 0.26, 0.289, wide - sea + 0.56, 0.92, 1.15)
    play("viola", 60, sea - 0.31, 0.163, 2.48, 0.83, 0.81)
    play("violin", 69, sea + 0.12, 0.113, 2.19, 1.31, 0.76)
    play("viola", 59, wall - 0.44, 0.172, 2.73, 0.69, 0.73)
    play("violin", 67, wall - 0.23, 0.137, 2.28, 0.93, 0.63)
    play("harp", 59, wall + 0.009, 0.176, 2.34, 0.008, 0.76)
    play("harp", 62, wall + 0.41, 0.133, 2.1, 0.012, 0.77)
    play("harp", 64, wall + 0.79, 0.108, 2.21, 0.015, 0.68)
    play("cello", 43, wall - 0.28, 0.249, 1.98, 0.87, 0.7)
    play("piano", 38, wide - 0.023, 0.29, 2.37, 0.009, 0.89)
    play("cello", 50, wide - 0.56, 0.306, 2.96, 0.79, 1.25)
    play("viola", 57, wide - 0.29, 0.162, 2.71, 0.89, 1.24)
    play("violin", 64, wide - 0.34, 0.096, 2.32, 0.92, 0.95)
    play("harp", 74, wide + 0.07, 0.165, 2.56, 0.019, 0.64)
    play("harp", 69, wide + 1.14, 0.091, 1.57, 0.019, 0.61)
    score._hall(out, SR, rng)
    return out


def deck(n, at):
    """A thin puddle on wood, four steps, a bag clasp and two distant engine notes."""
    f = surf._Field(SR, n, 18072)
    wing, ground, sea = at["wing"], at["ground"], at["waterline"]
    for when, size, pan in zip(
        at["drips"], (1, 0.53, 1.14, 0.69), (0.24, 0.25, 0.03, -0.11), strict=True
    ):
        t = f.clock(0.107)
        # Brief contact followed by the ring of a trapped air pocket.
        hz = 1698 / size**0.64
        wobble = np.sin(2 * np.pi * hz * t * (1 + 0.019 * t / 0.003))
        skin = f.noise(t, 630, 7800) * np.exp(-t / 0.0024)
        edge = -np.expm1(-t / 0.00023)
        f.put(when, size * edge * (0.118 * skin + 0.088 * wobble * np.exp(-t / 0.0054)), pan)
        f.flex(when, 297 / size**0.42, 0.044 * size, 0.025, pan, 0.08)
        for delay in (0.014, 0.027, 0.064):
            value = f.rng.uniform(1560, 5110)
            grain = np.sin(2 * np.pi * value * t * (1 + 0.014 * t / 0.003)) * np.exp(-t / 0.0044)
            f.put(
                when + delay + 0.002 * f.rng.random(),
                0.022 * size * edge * grain,
                pan + 0.09 * f.rng.normal(),
            )
    for k, when in enumerate(at["step"]):
        t = f.clock(0.198)
        # First contact approaches offscreen left. The last boot rolls
        # onto the toe just as the picture drops to the waterline.
        stride = (0.161, 0.435, 0.58, 0.39)[k]
        trail = 0.38 if k == 3 else 1.0
        pan = (-0.42, -0.015, 0.03, 0.11)[k]
        toe = 0.083 + 0.006 * f.rng.normal()
        f.flex(when, 128 + 14 * k, 0.139 * stride, 0.034, pan, 0.134)
        f.flex(when + toe, 241 - 18 * k, 0.045 * stride * trail, 0.024, pan, 0.17)
        water = 0.38 * f.noise(t, 1140, 6400) + 0.74 * f.noise(t, 320, 1050)
        f.put(
            when - 0.021,
            water
            * stride
            * 0.036
            * (
                np.exp(-(((t - 0.03) / 0.017) ** 2))
                + 0.76 * trail * np.exp(-(((t - 0.107) / 0.044) ** 2))
            ),
            pan,
        )
    f.flex(ground + 0.17, 2100, 0.0071, 0.034, 0.19, 0.186)
    f.flex(ground + 0.224, 1470, 0.0047, 0.042, 0.21, 0.211)
    f.returns([(8, 0.079), (36, 0.112), (78, 0.047)])
    machine = surf._Field(SR, n, 19347)
    surf._motors(machine, wing + 0.014, sea - 0.084)
    return f.out, machine.out


def spray(n, at):
    """Shift perspective from the exposed handrail to white water and out to sea."""
    f = surf._Field(SR, n, 761)
    t = np.arange(n) / SR
    sea, wall, wide, end = at["waterline"], at["wash"], at["at_sea"], at["end"]
    for p in (-0.69, 0.69):
        cloth = 1 + 0.48 * (f.flutter(t, 3.1) - 0.43)
        air = f.noise(t, 89, 382) + 0.24 * f.noise(t, 570, 2360)
        envelope = surf._shape(
            t,
            (0, 0.19),
            (at["wing"], 0.53),
            (sea - 0.3, 0.62),
            (sea + 0.1, 1.0),
            (wide - 0.23, 0.64),
            (wide + 0.63, 0.49),
            (end, 0.22),
        )
        f.put(0, air * 0.021 * envelope * cloth, p)
    surface = surf._Field(SR, n, 76177)
    surf._sea(surface, sea - 0.23, sea + 0.37, wall + 0.58)
    tide = surf._Field(SR, n, 8741)
    surf._sea(tide, sea + 0.97, wall - 0.17, wide + 0.31)
    f.flex(sea - 0.036, 93, 0.047, 0.145, -0.32, 0.017)
    f.flex(sea + 0.086, 206, 0.024, 0.167, -0.42, 0.034)
    # The wide shot retains a little rolling energy from the wall.
    slow = 0.72 + 0.22 * np.cos(3.42 * t - 0.4) + 0.16 * f.flutter(t, 2)
    horizon = 0.016 * f.noise(t, 67, 169) + 0.007 * f.noise(t, 197, 812)
    f.put(
        0,
        slow
        * horizon
        * surf._shape(
            t,
            (sea - 0.39, 0),
            (sea + 0.537, 0.84),
            (wall, 1),
            (wide - 0.12, 0.83),
            (wide + 0.81, 0.6),
            (end, 0.2),
        ),
        0.1,
    )
    return f.out, surface.out + 0.53 * tide.out


def case_detail(tracks, at, depth_db):
    """Give the handover a little room before the wide ocean entrance."""
    need(type(depth_db) in (float, int) and 0 <= depth_db <= 6, "Use a handover depth of 0 to 6 dB")
    if not depth_db:
        return
    t = np.arange(len(tracks["music"])) / SR
    hand = at["ground"]
    # The first heel after the cut is a guide to our distance. End the
    # small pocket well before the chord which belongs to the ocean.
    open_up = surf._shape(
        t,
        (hand - 0.244, 0),
        (hand - 0.012, 1),
        (hand + 0.275, 0.89),
        (hand + 0.635, 0.57),
        (hand + 0.941, 0),
    )
    clasp = surf._shape(t, (hand + 0.117, 0), (hand + 0.159, 1), (hand + 0.249, 0.85), (hand + 0.344, 0))
    tracks["music"] *= sound.gain(-depth_db * open_up[:, None])
    tracks["engines"] *= sound.gain(-0.30 * depth_db * open_up[:, None])
    tracks["droplets_and_steps"] *= sound.gain(depth_db * (0.23 * open_up + 1.13 * clasp)[:, None])


def render(plan, score_level=-18.65, far_level=-22.3, *, detail_db=0):
    at, n = cues(plan)
    details, motors = deck(n, at)
    air, foam = spray(n, at)
    tracks = {
        "droplets_and_steps": (details, -31.4),
        "engines": (motors, -24.84),
        "wind": (air, -26.1),
        "water": (foam, far_level),
        "music": (chamber(n, at), score_level),
    }
    meter = pyln.Meter(SR)
    result = {}
    t = np.arange(n) / SR
    for key, (audio, target) in tracks.items():
        filtered = signal.sosfilt(
            signal.butter(2, 35, btype="highpass", fs=SR, output="sos"), audio, axis=0
        )
        edge = surf._shape(
            t, (0, 0), (0.044, 1), (at["end"] - (0.57 if key == "music" else 0.27), 1), (t[-1], 0)
        )
        filtered *= edge[:, None]
        level = meter.integrated_loudness(filtered)
        need(np.isfinite(level), "Empty " + key + " stem")
        result[key] = filtered * sound.gain(target - level)
    case_detail(result, at, detail_db)
    master = sound.master_bus(result, SR, target=-16.0)
    return at, result, master


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, default=HOME / "reel.json")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--score-lufs", type=float, default=-18.65)
    parser.add_argument("--water-lufs", type=float, default=-22.3)
    parser.add_argument(
        "--detail-db", type=float, default=0, help="Space for the boot and bag clasp in dB, from 0 to 6"
    )
    args = parser.parse_args()
    need(not args.out.exists(), "Use a new folder for a new mix")
    before = digest(args.plan)
    plan = read(args.plan)
    sync = action_sync(plan)
    at, tracks, master = render(plan, args.score_lufs, args.water_lufs, detail_db=args.detail_db)
    meter = pyln.Meter(SR)
    need(sync == action_sync(plan) and digest(args.plan) == before, "Cues changed during mix")
    args.out.mkdir(parents=True)
    report = dict(
        cues=at,
        frames=len(master) * 24 // SR,
        sample_rate=SR,
        samples=len(master),
        plan=before,
        sync=sync,
        music_level=args.score_lufs,
        water_level=args.water_lufs,
        tracks={},
    )
    if args.detail_db:
        report["detail_db"] = args.detail_db
    for k, x in {**tracks, "master": master}.items():
        path = args.out / (k + ".wav")
        sound.print_track(path, x, SR, master=k == "master")
        report["tracks"][k] = dict(
            sha256=digest(path),
            lufs=round(meter.integrated_loudness(x), 3),
            dbtp=round(sound.true_peak(x), 3),
        )
    write(args.out / "mix.json", report)
    print(report["tracks"]["master"])


if __name__ == "__main__":
    main()
