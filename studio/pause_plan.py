"""Propose voice edit handles between aligned words. Writes a review copy in build."""

import argparse
import math
from pathlib import Path
import sys

import numpy as np
import soundfile as sf

from .align import spoken
from .dialogue import breath_gain
from .project import Episode, digest, need, read, write
from .scriptcheck import check_transcript


def _number(x):
    return type(x) in (int, float) and math.isfinite(x)


def _quiet(samples, rate, word, sign, minimum, margin):
    """Find a 10 ms quiet spot within the handle. Leave room for final consonants."""

    def cost(d):
        x = round((word + sign * d) * rate)
        r = max(1, round(rate * 0.005))
        # A very mild preference for handles around 110 ms in flat room tone.
        return np.mean(samples[x - r : x + r] ** 2) ** 0.5 + 0.000035 * ((d - 0.11) / 0.03) ** 2

    length = min(max(0.001, margin - minimum), 0.076)
    return float(word + sign * min(np.linspace(minimum, minimum + length, 36), key=cost))


def _tame(samples, rate, left, right, tail):
    head = 0.075 if right["word"].casefold().startswith(("s", "f", "th", "h", "p")) else 0.066
    a, b = left["end"] + tail, right["start"] - head
    if b - a <= 0.070:
        return None
    level = np.max(abs(samples[round(a * rate) : round(b * rate)]))
    db = np.interp(level, [0.001, 0.005, 0.018, 0.048, 0.095, 0.17], [0, -5, -9, -12, -15, -16])
    if db >= -1.6:
        return None
    return [round(a, 5), round(b, 5), float(round(db, 2)), min(0.034, round((b - a) * 0.408, 5))]


def _anchors(words, anchors, duration):
    need(isinstance(words, list) and words, "Need word timings")
    last = 0
    audible = []
    for index, w in enumerate(words, 1):
        need(
            isinstance(w, dict)
            and isinstance(w.get("word"), str)
            and w["word"]
            and _number(w.get("start"))
            and _number(w.get("end"))
            and last <= w["start"] <= w["end"] <= duration
            and (w["start"] < w["end"] if spoken(w["word"]) else w["start"] == w["end"] == last),
            "Check word intervals and order",
        )
        last = w["end"]
        if spoken(w["word"]):
            audible.append(index)
    need(audible, "No spoken words in the take")
    need(isinstance(anchors, list) and anchors, "Give at least one word anchor")
    previous, time = 0, -1
    for row in anchors:
        need(isinstance(row, list) and len(row) == 3, "Use [word number, token, onset] for each anchor")
        i, token, onset = row
        need(type(i) is int and 1 <= i <= len(words), "Check the anchor index, counted from one")
        need(i in audible, "Choose a spoken word as an anchor")
        need(previous or i == audible[0], "Anchor the first word")
        need(token == words[i - 1]["word"], f"Check the token at word {i}")
        need(_number(onset) and onset >= 0, f"Invalid target onset at word {i}")
        need(i > previous and onset > time, f"Check anchor order at word {i}")
        previous, time = i, onset
    return {i: left for left, i in zip(audible, audible[1:])}


def plan(samples, rate, words, anchors, duration):
    """Place selected words near given times without time-stretching or dropping speech."""
    need(
        samples.ndim == 1 and len(samples) and np.isfinite(samples).all(), "Provide finite mono samples"
    )
    need(
        type(rate) is int and rate >= 1000 and _number(duration) and duration > 0,
        "Check rate and duration",
    )
    source = len(samples) / rate
    before = _anchors(words, anchors, source)
    samples = samples.astype(float, copy=False)
    edits, breaths, markers = [], [], []
    start = 0.0
    put = anchors[0][2] - words[anchors[0][0] - 1]["start"]
    need(put >= 0, "Target would trim the leading sound")
    for i, word, goal in anchors:
        right = words[i - 1]
        b = right["start"]
        if i in before:
            left = words[before[i] - 1]
            a = left["end"]
            room = b - a
            gap = goal - (put + a - start)
            ending = left["word"].casefold().rstrip(".,!?").endswith(("s", "k", "sh", "ed", "f", "t"))
            move = _tame(samples, rate, left, right, 0.08 if ending else 0.054)
            if move:
                breaths.append(move)
            # Preserve an unedited join when the cue is within 12 ms.
            if abs(gap - room) >= 0.012:
                need(
                    gap >= 0.225,
                    f"Target pause before word {i} is too short. Adjust the read or target.",
                )
                need(room >= 0.065, f"No safe handles before word {i}. Move the anchor.")
                if room < 0.205:
                    stop = resume = (a + b) * 0.5
                else:
                    budget = min(room, gap) - 0.007
                    stop = _quiet(samples, rate, a, 1, 0.092 if ending else 0.077, budget * 0.505)
                    resume = _quiet(samples, rate, b, -1, 0.086, budget * 0.495)
                need(a <= stop <= resume <= b, f"Unable to isolate pause at word {i}")
                edits.append([start, stop, put])
                start = resume
                put = goal - (b - resume)
        actual = put + b - start
        markers.append(
            dict(
                index=i,
                word=word,
                dry=b,
                target=goal,
                realized=round(actual, 7),
                error_ms=round((actual - goal) * 1000, 3),
            )
        )
    edits.append([start, source, put])
    tail = round(put + source - start, 7)
    need(tail <= duration, "Last syllable or tail would overrun the film")
    return dict(edits=np.round(edits, 7).tolist(), breaths=breaths, anchors=markers, end=tail)


def touchups(samples, rate, words, automatic, instructions):
    """Replace a proposed breath or target a short pause that has no timing anchor."""
    need(isinstance(instructions, list), "Breath choices must be a list")
    moves = list(automatic)
    seen = set()
    for row in instructions:
        need(isinstance(row, list) and len(row) == 7, "Give the word pair, dry times, dB and fade")
        index, first, second, start, end, gain, ramp = row
        need(
            type(index) is int and 1 <= index < len(words) and index not in seen,
            "Use a single edit per adjacent pair",
        )
        seen.add(index)
        left, right = words[index - 1 : index + 1]
        need(
            left["word"] == first and right["word"] == second and spoken(first) and spoken(second),
            "Edited word pair changed",
        )
        need(
            all(_number(x) for x in row[3:]) and left["end"] <= start < end <= right["start"],
            "Keep the gain inside the selected dry pause",
        )
        moves = [x for x in moves if x[1] <= left["end"] or x[0] >= right["start"]]
        moves.append([start, end, gain, ramp])
    moves.sort()
    breath_gain(samples, rate, words, moves)
    return moves


def export(ep):
    check_transcript(ep)
    folder = ep.home / "voice"

    def inputs():
        files = ["take.flac", "timings.json", "anchors.json"]
        if (folder / "touchups.json").exists():
            files.append("touchups.json")
        return {k: digest(folder / k) for k in files}

    before = inputs()
    samples, rate = sf.read(folder / "take.flac")
    result = plan(
        samples, rate, read(folder / "timings.json"), read(folder / "anchors.json"), ep.seconds
    )
    if "touchups.json" in before:
        result["breaths"] = touchups(
            samples,
            rate,
            read(folder / "timings.json"),
            result["breaths"],
            read(folder / "touchups.json"),
        )
    need(inputs() == before, "Voice inputs changed while planning")
    output = ep.path("pause-plan")
    need(not output.resolve().is_relative_to(ep.home.resolve()), "Keep review files outside the episode")
    for key in ("edits", "breaths"):
        write(output / (key + ".json"), result.pop(key))
    write(output / "report.json", dict(source=before, **result))
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--episode", default="habakkuk")
    parser.add_argument("--build-root", type=Path)
    args = parser.parse_args()
    output = export(Episode(args.episode, build_root=args.build_root))
    print(f"Review candidate voice cuts and breath levels in {output}")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as exc:
        sys.exit(f"Pika · {exc}")
