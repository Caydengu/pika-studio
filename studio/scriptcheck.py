"""Compare English narration, the performance prompt and its dry word clock.

A receipt pins reviewed inputs. Never generate one as a side effect of mixing.
"""

import math
import re
from itertools import zip_longest

import soundfile as sf

from .align import number, spoken
from .project import check_transcript_policy, digest, fingerprint, need, read, write


def _aliases(raw):
    need(isinstance(raw, dict), "pronunciations must be an object")
    aliases = {}
    for key, value in raw.items():
        for name in (key, value):
            need(
                isinstance(name, str) and re.fullmatch(r"[A-Za-z]+(?:['’\-][A-Za-z]+)*", name),
                "Use one alphabetic name or phonetic spelling per pronunciation",
            )
        source = spoken(key)
        need(source not in aliases, f"Duplicate pronunciation for {key}")
        aliases[source] = spoken(value)
    return aliases


def _years(values):
    """Specify year readings per episode. A quantity can still be read in full."""
    need(isinstance(values, list), "years must be an array")
    result = {}
    for year in values:
        need(type(year) is int and 1000 <= year <= 9999, "Use four-digit years")
        high, low = divmod(year, 100)
        suffix = ("OH " if low < 10 else "") + number(low) if low else "HUNDRED"
        result[str(year)] = number(high) + " " + suffix
    return result


def _number(value):
    return type(value) in (int, float) and math.isfinite(value)


def _compare(expected, actual, label):
    for index, (a, b) in enumerate(zip_longest(expected, actual), 1):
        need(a == b, f"{label} mismatch at word {index}: expected {a!r}, got {b!r}")


def _inputs(ep, reviewing=False):
    check_transcript_policy(ep)
    folder = ep.home / "voice"
    if getattr(ep, "parent", None):
        need(folder.resolve() == folder, "Use this edit's own voice folder")
    profile = ep.data.get("transcript", {})
    need(
        isinstance(profile, dict) and profile.keys() <= {"required", "pronunciations", "years"},
        "Invalid transcript configuration",
    )
    required = profile.get("required", False)
    need(type(required) is bool, "transcript.required must be boolean")
    strict = required or reviewing or (folder / "transcript.json").exists()
    aliases = _aliases(profile.get("pronunciations", {}))
    years = _years(profile.get("years", []))
    meta, timing = folder / "take.json", folder / "timings.json"
    if not strict and not (meta.is_file() and timing.is_file()):
        return None
    need(meta.is_file(), "Missing voice/take.json")
    take = read(meta)
    need(isinstance(take, dict), "Expected an object in take.json")
    language = take.get("language", "")
    need(isinstance(language, str), "Invalid take language")
    english = language.strip().lower().split("-")[0] in {"en", "english"}
    if not strict and not english:
        return None
    need(english, "Expected an English take")
    need(isinstance(take.get("text"), str) and take["text"].strip(), "Missing take text")
    display = []
    for line in ep.lines:
        need(isinstance(line.get("text"), str) and line["text"].strip(), "Missing display text")
        for token in line["text"].split():
            year = years.get(token.strip(".,!?:;()[]“”‘’"))
            form = spoken(token)
            display.extend((year or aliases.get(form, form)).split())
    need(display, "Empty English script")
    prompt = [spoken(token) for token in take["text"].split()]
    _compare(display, " ".join(prompt).split(), "Display vs take")

    need(timing.is_file(), "Missing voice/timings.json")
    rows = read(timing)
    need(isinstance(rows, list) and rows, "Expected a nonempty timings list")
    audio = folder / "take.flac"
    need(audio.is_file(), "Missing voice/take.flac")
    info = sf.info(audio)
    if strict or "sample_rate" in take:
        rate = take.get("sample_rate")
        need(type(rate) is int and rate == info.samplerate, "Wrong take sample_rate")
    if strict or "seconds" in take:
        seconds = take.get("seconds")
        need(_number(seconds) and round(seconds * info.samplerate) == info.frames, "Wrong take seconds")
    timed = []
    cursor = 0
    for index, row in enumerate(rows, 1):
        need(isinstance(row, dict), f"Invalid timing row {index}")
        word = row.get("word")
        need(isinstance(word, str) and word.split() == [word], f"Invalid timed word {index}")
        form = spoken(word)
        timed.append(form)
        a, b = row.get("start"), row.get("end")
        need(
            _number(a)
            and _number(b)
            and cursor <= a <= b <= info.duration
            and (a < b if form else a == b),
            f"Invalid timing for word {index} ({word})",
        )
        cursor = b
    # align emits one row per whitespace token, including punctuation-only rows.
    _compare(prompt, timed, "Take vs timings")
    if not strict:
        return None
    return {
        "version": 1,
        "narration_sha256": fingerprint(ep.lines),
        "profile_sha256": fingerprint(profile),
        "metadata_sha256": digest(meta),
        "audio_sha256": digest(audio),
        "timings_sha256": digest(timing),
        "sample_rate": info.samplerate,
        "frames": info.frames,
        "tokens": len(rows),
    }


def record_transcript(ep):
    """Run explicitly after listening to and reviewing the dry take and alignment."""
    write(ep.home / "voice/transcript.json", _inputs(ep, reviewing=True))


def check_transcript(ep):
    """Validate the source before dialogue.lock writes any mix artifacts."""
    expected = _inputs(ep)
    if expected is None:
        return
    path = ep.home / "voice/transcript.json"
    need(path.is_file(), "Missing reviewed voice/transcript.json")
    receipt = read(path)
    need(isinstance(receipt, dict) and receipt.keys() == expected.keys(), "Invalid transcript receipt")
    for key, value in expected.items():
        need(
            type(receipt[key]) is type(value) and receipt[key] == value,
            f"Stale transcript receipt ({key}). Review the take and alignment.",
        )
