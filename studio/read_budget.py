"""Compare a historical script with the picture clock and three possible Shorts lengths."""

import argparse
import json
import math
from pathlib import Path
import re
from types import SimpleNamespace

from . import events, holds, pacing, scriptcheck, start
from .align import spoken
from .evidence import _number_marks
from .project import Episode, digest, fingerprint, need, read


SLOW, FAST = 155, 185  # Provisional stress cases in expanded English units per reading minute.
GAP = 0.5


def _aligned(ep, shots):
    """Project reviewed word times through the current source edits, without printing sound."""
    folder = ep.home / "voice"
    need((folder / "transcript.json").is_file(), "Review the take and record the transcript first")
    scriptcheck.check_transcript(ep)
    ticket = read(folder / "transcript.json")
    source = ticket["frames"] / ticket["sample_rate"]
    path = folder / "edits.json"
    identity = digest(path)
    regions = read(path)
    need(isinstance(regions, list) and regions, "Supply pause edits")
    last = end = 0
    for row in regions:
        need(
            isinstance(row, list) and len(row) == 3 and all(map(scriptcheck._number, row)),
            "Check pause edit values",
        )
        a, b, to = [round(t * ep.sr) for t in row]
        need(
            last <= a < b <= math.ceil(source * ep.sr)
            and b - a >= 2 * round(ep.sr * 0.008)
            and end <= to,
            "Check pause edit order, source bounds and fades",
        )
        last, end = b, to + b - a

    # Mirror dialogue.lock's alignment tolerance and four-decimal word export.
    clock = read(folder / "timings.json")
    words = []
    for word in clock:
        a, b = word["start"], word["end"]
        matches = [r for r in regions if r[0] - 0.005 <= a and b <= r[1] + 0.005]
        need(len(matches) == 1, f"Pause edit cuts or repeats word {word['word']}")
        src, _, dst = matches[0]
        start_at, stop_at = round(a - src + dst, 4), round(b - src + dst, 4)
        word.update(start=start_at, end=stop_at)
        if a == b:
            continue  # Keep punctuation in the receipt, outside the speech count.
        need(0 <= start_at < stop_at and (not words or words[-1][1] <= start_at), "Check word order")
        words.append((start_at, stop_at))
    need(words, "No aligned spoken words")
    need(
        identity == digest(path) and digest(folder / "timings.json") == ticket["timings_sha256"],
        "Word times or edits changed during inspection",
    )
    for shot in shots:
        # Use the precision of the word export on both sides of a cut at a recurring decimal.
        left, right = (round(shot[k] / ep.fps, 4) for k in ("start", "end"))
        shot["word_starts"] = sum(left <= onset < right for onset, _ in words)
        crossing = next((w["word"] for w in clock if w["start"] < left < w["end"]), None)
        if crossing:
            shot["continued_word"] = crossing
    gaps = [round(right[0] - left[1], 4) for left, right in zip(words, words[1:])]
    pauses = [gap for gap in gaps if gap >= GAP]
    total = max(ep.seconds, end / ep.sr, words[-1][1])
    lead, tail = words[0][0], total - words[-1][1]
    reserve = lead + tail + sum(pauses)
    timing = dict(
        basis="reviewed alignment and source edits",
        performance_tokens=len(words),
        audio_sha256=ticket["audio_sha256"],
        edits_sha256=identity,
        words_sha256=fingerprint(clock),
        source_seconds=round(source, 2),
        voice_region_end_seconds=round(end / ep.sr, 2),
        after_voice_region_seconds=round(max(0, ep.seconds - end / ep.sr), 2),
        lead_seconds=round(lead, 2),
        tail_seconds=round(tail, 2),
        gap_threshold_seconds=GAP,
        interior_pause_count=len(pauses),
        interior_pause_seconds=round(sum(pauses), 2),
        overrun_seconds=round(total - ep.seconds, 3),
    )
    return total - reserve, reserve, timing, clock


def _estimate(units):
    return [math.floor(units * 60 / FAST), math.ceil(units * 60 / SLOW)]


def _key(ep, term):
    return tuple(w for w, _, _ in holds._clock(ep, [(term, 0, 0)]))


def _line_reports(ep, clock, queries):
    """Keep evidence IDs and speech together, without guessing which image illustrates a line."""
    # The performance already contains the phonetic spellings. Apply aliases only to display text.
    voice = [(unit, w["start"], w["end"]) for w in clock for unit in spoken(w["word"]).split()]
    script, index, rows = [], {}, []
    for line in ep.lines:
        first = len(script)
        group = index[line["id"]] = {}
        for term in line["text"].split():
            if form := _key(ep, term):
                # Keep the display magnitude and its sign or units separate from the speech count.
                label = (form, tuple(_number_marks(term)))
                group.setdefault(label, []).append(len(script))
                script.extend(form)
        end = len(script)
        refs = (ref for key in line["claims"] for ref in ep.sources["claims"][key]["sources"])
        row = dict(
            id=line["id"],
            claims=list(line["claims"]),
            references=list(dict.fromkeys(refs)),
            display_words=sum(map(len, group.values())),
            spoken_units=end - first,
        )
        if first == end:
            row.update(mode="no_speech")
        elif not clock:
            row.update(mode="estimate", estimate_seconds=_estimate(end - first))
        else:
            need(script[first:end] == [w[0] for w in voice[first:end]], "Spoken line differs")
            if any(0 < i < len(voice) and voice[i - 1][1] == voice[i][1] for i in (first, end)):
                row.update(mode="shared_token")
            else:
                row.update(mode="aligned", start_seconds=voice[first][1], end_seconds=voice[end - 1][2])
        rows.append(row)
    need(not clock or len(script) == len(voice), "Display and spoken clocks differ")
    return rows, _compare(ep, queries, voice, index) if queries else []


def _compare(ep, queries, voice, lines):
    """Locate complete display tokens on the reviewed clock. No nearest-word fallback."""
    marks = events.marks(ep) if voice else {}
    result = []
    for event, line, query in queries:
        term, sep, index = query.partition("#")
        need(not sep or re.fullmatch("[1-9][0-9]{0,4}", index), "Use an occurrence like #2")
        form = _key(ep, term) if len(term.split()) == 1 else ()
        need(form, "Choose one display word")
        hits = lines.get(line, {}).get((form, tuple(_number_marks(term))), [])
        item = dict(event=event, line=line, word=query, matches=len(hits))
        result.append(item)
        if event in marks:
            item.update(event_frame=marks[event]["frame"], event_sample=marks[event]["sample"])
        if not voice:
            item["status"] = "needs_alignment"
        elif event not in marks:
            item["status"] = "missing_event"
        elif line not in lines:
            item["status"] = "missing_line"
        elif not hits or (sep and int(index) > len(hits)):
            item["status"] = "missing_word"
        elif not sep and len(hits) != 1:
            item["status"] = "ambiguous"
        else:
            i = hits[int(index or 1) - 1]
            when = voice[i][1]
            if i and voice[i - 1][1] == when:
                item["status"] = "shared_token"
                continue
            offset = (when - item["event_frame"] / ep.fps) * 1000
            item.update(status="matched", word_seconds=when, offset_ms=round(offset, 1) or 0.0)
    return result


def _window(seconds, units, pauses, read_seconds):
    if pauses is None:
        pauses = seconds / 5
    budget = seconds - pauses
    available = max(0, budget)
    # Subtract the unrounded read first. Rounding it early can invent a deficit in a short brief.
    if read_seconds is None:
        room = [math.floor(budget - units * 60 / SLOW), math.ceil(budget - units * 60 / FAST)]
    else:
        room = [round(budget - read_seconds, 2) or 0.0] * 2
    return dict(
        seconds=round(seconds, 3),
        pause_seconds=round(pauses, 2),
        available_seconds=round(available, 2),
        room_seconds=room,
        capacity_units=[math.floor(available * rate / 60) for rate in (SLOW, FAST)],
        required_units_per_minute=math.ceil(60 * units / available) if available else None,
        over_one_minute=seconds > 60,
    )


def _plan(ep, shots, aligned, read_seconds, pause_seconds, compare):
    if read_seconds is not None:
        need(scriptcheck._number(read_seconds) and read_seconds > 0, "Use positive read seconds")
    if pause_seconds is not None:
        need(scriptcheck._number(pause_seconds) and pause_seconds >= 0, "Use nonnegative pause seconds")
    if aligned:
        need(read_seconds is None and pause_seconds is None, "Use estimates only before a take")
        read_seconds, pause_seconds, timing, clock = _aligned(ep, shots)
    else:
        clock = []
        timing = dict(
            basis="script" if read_seconds is None else "editor estimate",
            reserve="20% of each slot" if pause_seconds is None else "editor estimate",
        )
    lines, comparisons = _line_reports(ep, clock, compare)
    units = sum(row["spoken_units"] for row in lines)
    need(units, "Supply spoken English text")
    timing["stress_rates"] = [SLOW, FAST]
    timing["rate_note"] = "Provisional stress cases in expanded English units per reading minute."
    pauses = ep.seconds / 5 if pause_seconds is None else pause_seconds
    reading = _estimate(units) if read_seconds is None else [round(read_seconds, 2)] * 2
    warnings = []
    if (read_seconds or units * 60 / FAST) + pauses > ep.seconds + 1e-8:
        warnings.append(
            "The read and protected pauses run over the picture clock. Recut or shorten copy."
        )
    elif read_seconds is None and units * 60 / SLOW + pauses > ep.seconds + 1e-8:
        warnings.append("Only the faster part of the range fits. Time a full read with the pauses.")
    if read_seconds is not None and read_seconds * FAST < 60 * units:
        warnings.append("This read is faster than the quick stress case. Check dense passages by ear.")
    if re.search(r"\d[.:/–-]\d|[£€$+−-]\d|\d[A-Za-z]", start.reading(ep)):
        warnings.append("Spell out ambiguous numbers, signs, amounts or dates for a reliable count.")
    return dict(
        episode=ep.name,
        title=ep.data["title"],
        variant=ep.variant,
        mode="aligned" if aligned else "estimate",
        fps=ep.fps,
        frames=ep.total,
        seconds=round(ep.seconds, 3),
        display_words=sum(row["display_words"] for row in lines),
        spoken_units=units,
        reading_seconds=reading,
        pause_seconds=round(pauses, 2),
        timing=timing,
        lines=lines,
        comparisons=comparisons,
        current=_window(ep.seconds, units, pause_seconds, read_seconds),
        shots=shots,
        candidates=[_window(n, units, pause_seconds, read_seconds) for n in (60, 75, 90)],
        rights=dict(
            claims_checked=False,
            over_one_minute=ep.total > 60 * ep.fps,
            action=(
                "Review all audio rights and check YouTube for active copyright claims. "
                "Any active claim, including a manual one, globally blocks Shorts over one minute."
            ),
            source="https://support.google.com/youtube/answer/15424877?hl=en",
        ),
        warnings=warnings,
    )


def report(ep, *, read_seconds=None, pause_seconds=None, compare=()):
    """Estimate a draft or project a reviewed performance. Ignore all generated build files."""
    folder = ep.home / "voice"
    if folder.exists() or folder.is_symlink():
        need(folder.is_dir(), "Repair the voice folder before estimating the read")
    names = ("take.flac", "take.json", "edits.json", "timings.json", "transcript.json")
    aligned = any((folder / key).exists() or (folder / key).is_symlink() for key in names)
    return _plan(ep, pacing.report(ep)["shots"], aligned, read_seconds, pause_seconds, compare)


def brief(doc, *, read_seconds=None, pause_seconds=None, compare=()):
    """Estimate a studio.start brief dictionary without creating an episode or opening any take."""
    data, sources = start.outline(doc)
    fps = data["fps"]
    draft = SimpleNamespace(
        name=None,
        variant=None,
        data=data,
        sources=sources,
        lines=data["narration"],
        fps=fps,
        total=data["frames"],
        seconds=data["frames"] / fps,
    )
    shots = [
        dict(
            clips=[s["id"]],
            start=s["start"],
            end=s["end"],
            frames=s["end"] - s["start"],
            seconds=round((s["end"] - s["start"]) / fps, 3),
        )
        for s in data["shots"]
    ]
    return _plan(draft, shots, False, read_seconds, pause_seconds, compare)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--episode")
    source.add_argument(
        "--brief", type=Path, help="Read a studio.start brief without creating an episode"
    )
    parser.add_argument("--variant")
    parser.add_argument("--read-seconds", type=float, help="Draft read excluding protected pauses")
    parser.add_argument("--pause-seconds", type=float, help="Total protected draft pauses")
    parser.add_argument(
        "--compare",
        nargs=3,
        action="append",
        metavar=("EVENT", "LINE", "WORD"),
        help="Report signed onset offset for a display word in a narration line. Append #2 for a repeat.",
    )
    args = parser.parse_args(argv)
    try:
        options = dict(
            read_seconds=args.read_seconds, pause_seconds=args.pause_seconds, compare=args.compare
        )
        if args.brief:
            need(args.variant is None, "Choose a variant only with --episode")
            result = brief(read(args.brief), **options)
        else:
            result = report(Episode(args.episode, args.variant), **options)
        print(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False))
    except (OSError, ValueError, TypeError, KeyError, OverflowError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
