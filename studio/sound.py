"""Dialogue-first mix. Preserve quiet moments, short attacks and stereo detail."""

from pathlib import Path
from runpy import run_path

import numpy as np
import pyloudnorm as pyln
import soundfile as sf
from scipy import signal, ndimage
from scipy.io import wavfile

from .project import NAME, ROOT, atomic_output, need, read, write, digest


def print_track(path, samples, rate, *, master=False):
    """Use lossless float stems without a time-dependent RIFF PEAK edit stamp."""
    with atomic_output(path) as stream:
        if master:
            sf.write(stream, samples, rate, format="WAV", subtype="PCM_24")
        else:
            wavfile.write(stream, rate, np.asarray(samples, dtype=np.float32))


def music(path, ep):
    # Read this source even after a same-size change within one bytecode timestamp.
    render = run_path(str(path), run_name=path.stem)["render"]
    at = {name: frame / ep.fps for name, frame in ep.data.get("events", {}).items()}
    try:
        wav = np.asarray(render(sr=ep.sr, n=ep.mix_samples, at=at), dtype=np.float64)
    except KeyError as exc:
        raise ValueError(f"Missing key {exc} in {path.name}. Check this edit's cues") from exc
    need(
        wav.shape == (ep.mix_samples, 2) and np.isfinite(wav).all(),
        f"Invalid {path.name} duration, layout or samples",
    )
    return wav


def true_peak(wav):
    return float(20 * np.log10(1e-12 + np.max(np.abs(signal.resample_poly(wav, 4, 1, axis=0)))))


def gain(db):
    return np.power(10.0, np.asarray(db) / 20)


def envelope(voice, sr):
    # A 10 ms clock avoids smoothing a 48 kHz track with a multi-thousand-tap filter.
    step = sr // 100
    unc = np.pad(voice, (0, -len(voice) % step)).reshape(-1, step)
    active = np.sqrt(np.mean(unc**2, axis=1)) > 0.016
    activity = ndimage.maximum_filter1d(active.astype(float), 28, mode="nearest")
    slow = ndimage.gaussian_filter1d(activity, 7, mode="nearest")
    return np.interp(np.arange(len(voice)) / step, np.arange(len(slow)), slow)


def rides_for(ep):
    """Gain curves use [event, signed offset in seconds, dB]. Zero names frame 0."""
    rides = ep.data.get("level_rides", {})
    need(
        isinstance(rides, dict) and set(rides).issubset(set(levels_for(ep)) | {"dialogue"}),
        "Unknown track in level rides",
    )
    result = {}
    for stem, rows in rides.items():
        need(isinstance(rows, list) and rows, f"Missing level rides for {stem}")
        curve = []
        last = -1
        for row in rows:
            need(
                isinstance(row, list) and len(row) == 3,
                f"Each level ride for {stem} needs an event, offset and dB",
            )
            anchor, offset, db = row
            need(
                type(anchor) in (str, int) and (anchor == 0 or anchor in ep.data.get("events", {})),
                f"Unknown sound cue {anchor}",
            )
            name = ep.data.get("events", {}).get(anchor, 0)
            need(
                type(offset) in (int, float)
                and type(db) in (int, float)
                and np.isfinite([offset, db]).all()
                and -120 <= db <= 24,
                f"Invalid mix move {stem}",
            )
            sample = round((name / ep.fps + offset) * ep.sr)
            need(last < sample <= ep.mix_samples, f"Check order and timing of level rides for {stem}")
            last = sample
            curve.append([sample, db])
        result[stem] = curve
    return result


def fader(n, points):
    if not points:
        return 0.0
    return np.interp(np.arange(n), *zip(*points))


def _stem(ep, name):
    owner = ep.parent if ep.parent and name in ep.data.get("parent_stems", []) else ep
    path = owner.home / "edit" / (name + ".py")
    if ep.parent:
        need(
            path.resolve() == path and (not path.exists() or path.stat().st_nlink == 1),
            f"Use an unlinked {name}.py or select it through parent_stems",
        )
    return path


def mix_inputs(ep):
    """Capture the edit clock and only the files that can affect these stems."""
    files = [_stem(ep, stem) for stem in levels_for(ep)]
    folders = [ep.home / "voice", ep.home / "assets/sound"]
    if ep.parent and ep.data.get("parent_stems"):
        folders.append(ep.parent.home / "assets/sound")
    for folder in folders:
        if ep.parent:
            need(folder.resolve() == folder, "Use unlinked voice and sound bank directories")
        for file in folder.rglob("*"):
            if ep.parent:
                need(not file.is_symlink(), "Use unlinked files in voice and sound banks")
            if file.is_file() and file.suffix.lower() in {".flac", ".wav", ".json"}:
                files.append(file)
    # Qualify alternate paths from the source episode so parent and local banks stay distinct.
    root = (ep.parent or ep).home
    return dict(
        fps=ep.fps,
        frames=ep.total,
        sample_rate=ep.sr,
        beats=ep.data.get("events", {}),
        lines=ep.lines,
        transcript=ep.data.get("transcript", {}),
        mix=levels_for(ep),
        level_rides=rides_for(ep),
        source={str(p.relative_to(root)): digest(p) for p in sorted(set(files))},
        engine={
            p: digest(ROOT / "studio" / p)
            for p in ("sound.py", "dialogue.py", "surf.py", "align.py", "scriptcheck.py")
        },
    )


def levels_for(ep):
    config = ep.data.get("mix", {"score": [-22.5, 6.5], "foley": [-25, 5]})
    need(isinstance(config, dict), "Mix levels must be a map of stem to level and duck amount")
    for key, levels in config.items():
        need(
            NAME.fullmatch(key) and key not in {"master", "voice", "dialogue"},
            f"Invalid stem name {key}",
        )
        need(
            isinstance(levels, (tuple, list))
            and len(levels) == 2
            and all(type(x) in (float, int) and np.isfinite(x) for x in levels)
            and levels[1] >= 0,
            f"Invalid levels for {key}",
        )
    return config


def checked_master(ep, external=None):
    """Prevent reuse of a track mixed to yesterday's voice or picture cues."""
    path = Path(external) if external is not None else ep.path("audio", "master.wav")
    need(path.is_file(), f"Missing {path.name}. Run mix before conforming sound")
    meta = sf.info(path)
    need(
        (meta.samplerate, meta.channels, meta.frames) == (ep.sr, 2, ep.mix_samples),
        f"Expected full-length {ep.sr} Hz stereo mix, {ep.mix_samples} sample frames",
    )
    if external is None:
        receipt = path.with_suffix(".json")
        need(receipt.is_file(), "Missing master receipt. Run mix again")
        info = read(receipt)
        need(info.get("inputs") == mix_inputs(ep), "Edit, source or mix engine changed. Run mix again")
        need(
            info.get("hashes", {}).get("master.wav") == digest(path),
            "Master bytes changed. Run mix again",
        )
    return path


def master_bus(stems, sr, target=-15.4):
    """Share a gain curve across all stems. They sum to the mastered programme."""
    meter = pyln.Meter(sr)
    master = sum(stems.values())
    loudness = meter.integrated_loudness(master)
    need(np.isfinite(loudness), "Silent or invalid programme")
    boost = gain(target - loudness)
    peaks = ndimage.maximum_filter1d(np.max(np.abs(master * boost), axis=1), int(0.024 * sr))
    control = np.minimum(1.0, gain(-1.95) / np.maximum(peaks, 1e-9))
    window = np.hanning(2 * round(sr * 0.009875) + 1)
    control = signal.fftconvolve(1 - control, window / window.sum(), mode="same")
    curve = boost * (1 - control[:, None])
    # One common make-up gain keeps isolated float stems usable at unity in
    # a new session. Limit their peak only if summation hid a cancellation.
    for a in stems.values():
        a *= curve
    master = sum(stems.values())
    trim = min(
        1.0,
        float(gain(-1.70 - true_peak(master))),
        float(gain(-0.35 - max(true_peak(v) for v in stems.values()))),
    )
    for a in stems.values():
        a *= trim
    master *= trim
    need(np.isfinite(master).all(), "Non-finite mix")
    return master


def mix(ep):
    from .dialogue import lock

    before = mix_inputs(ep)
    voice, rate = sf.read(lock(ep))
    need(
        voice.shape == (ep.mix_samples,) and rate == ep.sr, "Lock mono narration to the edit clock first"
    )
    sr = ep.sr
    meter = pyln.Meter(sr)
    dry = signal.sosfilt(signal.butter(2, 68, fs=sr, btype="highpass", output="sos"), voice)
    level = meter.integrated_loudness(dry)
    need(np.isfinite(level), "No measurable dialogue")
    dry *= gain(-18.5 - level)
    # Ride the spoken stem after levelling, before keying the other stems.
    dry *= gain(fader(ep.mix_samples, before["level_rides"].get("dialogue")))
    bus = np.column_stack((dry, dry))
    duck = envelope(dry, sr)
    levels = levels_for(ep)
    stems = {"dialogue": bus}
    for name, (level, reduction) in levels.items():
        s = music(_stem(ep, name), ep)
        raw = meter.integrated_loudness(s)
        need(np.isfinite(raw), f"No measurable energy in {name}")
        s *= gain(
            level - raw - reduction * duck + fader(ep.mix_samples, before["level_rides"].get(name))
        )[:, None]
        stems[name] = s
    master = master_bus(stems, sr)
    directory = ep.path("audio")
    directory.mkdir(exist_ok=True, parents=True)
    report = {}
    hashes = {}
    for k, x in dict(stems, master=master).items():
        report[k] = {
            "LUFS": round(float(meter.integrated_loudness(x)), 2),
            "dBTP_4x": round(true_peak(x), 2),
        }
        path = ep.path("audio", k + ".wav")
        print_track(path, x, sr, master=k == "master")
        hashes[path.name] = digest(path)
    need(before == mix_inputs(ep), "Mix inputs changed during the run. Run mix again")
    write(directory / "master.json", {"inputs": before, "hashes": hashes})
    write(directory / "mix.json", report)
    print(report)
    return directory / "master.wav"
