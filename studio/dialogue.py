"""Conform a spoken performance by cutting pauses at sample accuracy."""

import math

import numpy as np
from scipy.signal import resample_poly
import soundfile as sf

from .project import atomic_output, need, read, write
from .scriptcheck import check_transcript


def breath_gain(source, rate, words, moves):
    """A manual gain ride inside a word-free source interval, with cosine fades.

    CTC timing is only a starting point. Listen to both sides for soft
    consonants. Times use the dry performance before any pause edits.
    """
    result = source.copy()
    last = 0
    if moves:
        need(words, "Provide word timings for breath edits")
    for start, end, db, ramp in moves:
        a, b, r = [round(t * rate) for t in (start, end, ramp)]
        need(
            last <= a < b <= len(source) and 0 < 2 * r <= b - a and -30 <= db < 0, "Invalid breath edit"
        )
        for w in words:
            need(
                a >= round(w["end"] * rate) or b <= round(w["start"] * rate),
                f"Breath edit overlaps {w['word']}",
            )
        gain = 10 ** (db / 20.0)
        edge = np.sin(np.linspace(0, np.pi / 2, r, endpoint=False)) ** 2
        result[a : a + r] *= 1.0 + (gain - 1.0) * edge
        result[a + r : b - r] *= gain
        result[b - r : b] *= 1.0 + (gain - 1.0) * edge[::-1]
        last = b
    return result


def lock(ep):
    check_transcript(ep)
    folder = ep.home / "voice"
    audio, rate = sf.read(folder / "take.flac")
    need(audio.ndim == 1, "Use a dry mono voice recording")
    g = math.gcd(ep.sr, rate)
    source = resample_poly(audio, ep.sr // g, rate // g)
    takes = read(folder / "edits.json")
    timings = folder / "timings.json"
    words = read(timings) if timings.exists() else []
    if (folder / "breaths.json").exists():
        source = breath_gain(source, ep.sr, words, read(folder / "breaths.json"))
    result = np.zeros(ep.mix_samples)
    fade = np.sin(np.linspace(0, np.pi / 2, round(ep.sr * 0.008))) ** 2
    cursor = 0
    for start, stop, to in takes:
        a, b, k = (round(t * ep.sr) for t in [start, stop, to])
        need(0 <= a < b <= len(source) and b - a >= 2 * len(fade), "Invalid source region")
        end = k + b - a
        need(cursor <= k and end <= len(result), "Dialogue overlaps or overruns")
        result[k:end] = source[a:b]
        result[k : k + len(fade)] *= fade
        result[end - len(fade) : end] *= fade[::-1]
        cursor = end
    need(np.max(np.abs(result)) < 1, "Voice input clips after resampling")
    aligned = []
    if words:
        for word in words:
            hits = [t for t in takes if word["start"] >= t[0] - 0.005 and word["end"] <= t[1] + 0.005]
            need(len(hits) == 1, f"Dialogue edit bisects or repeats {word['word']}")
            src, _, dst = hits[0]
            aligned.append(
                dict(
                    word,
                    start=round(word["start"] - src + dst, 4),
                    end=round(word["end"] - src + dst, 4),
                )
            )
    need(
        all(a["end"] <= b["start"] for a, b in zip(aligned, aligned[1:])),
        "Dialogue edits change word order",
    )
    dest = ep.path("audio", "voice.flac")
    dest.parent.mkdir(exist_ok=True, parents=True)
    write(dest.with_suffix(".words.json"), aligned)
    with atomic_output(dest) as stream:
        sf.write(stream, result, ep.sr, format="FLAC", subtype="PCM_24")
    return dest
