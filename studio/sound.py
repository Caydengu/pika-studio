"""Dialogue-first mix. Preserve quiet moments, short attacks and stereo detail."""

from importlib.util import spec_from_file_location, module_from_spec

import numpy as np
import pyloudnorm as pyln
import soundfile as sf
from scipy import signal, ndimage

from .project import need, write


def music(path, sr, length):
    spec = spec_from_file_location(path.stem, path)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    wav = np.asarray(module.render(sr), dtype=np.float64)
    need(
        wav.shape == (length, 2) and np.isfinite(wav).all(),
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


def mix(ep):
    from .dialogue import lock

    voice, rate = sf.read(lock(ep))
    need(
        voice.shape == (ep.mix_samples,) and rate == ep.sr, "Lock mono narration to the edit clock first"
    )
    sr = ep.sr
    meter = pyln.Meter(sr)
    dry = signal.sosfilt(signal.butter(2, 68, fs=sr, btype="highpass", output="sos"), voice)
    dry *= gain(-18.5 - meter.integrated_loudness(dry))
    bus = np.column_stack((dry, dry))
    duck = envelope(dry, sr)
    levels = ep.data.get("mix", {"score": [-22.5, 6.5], "foley": [-25, 5]})
    stems = {"dialogue": bus}
    for name, (level, reduction) in levels.items():
        s = music(ep.home / "edit" / (name + ".py"), sr, ep.mix_samples)
        s *= gain(level - meter.integrated_loudness(s) - reduction * duck)[:, None]
        stems[name] = s
    master = sum(stems.values())
    # Gain on the whole programme, then catch only isolated peaks with a smooth
    # lookahead limiter. Do not add energy to pauses in the narration.
    master *= gain(-15.4 - meter.integrated_loudness(master))
    peaks = ndimage.maximum_filter1d(np.max(np.abs(master), axis=1), int(0.024 * sr))
    control = np.minimum(1.0, gain(-1.95) / np.maximum(peaks, 1e-9))
    control = signal.fftconvolve(1 - control, np.hanning(949) / 474, mode="same")
    master *= 1 - control[:, None]
    master *= min(1.0, float(gain(-1.7 - true_peak(master))))
    need(np.isfinite(master).all(), "Non-finite mix")
    directory = ep.path("audio")
    directory.mkdir(exist_ok=True, parents=True)
    report = {}
    for k, x in dict(stems, master=master).items():
        report[k] = {"LUFS": round(meter.integrated_loudness(x), 2), "dBTP_4x": round(true_peak(x), 2)}
        sf.write(directory / (k + ".wav"), x, sr, subtype="PCM_24" if k == "master" else "FLOAT")
    write(directory / "mix.json", report)
    print(report)
    return directory / "master.wav"
