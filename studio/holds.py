"""Check the spoken, captioned and photographed sides of a reveal on the final edit clock."""

import argparse
from copy import copy
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from . import dialogue, titles
from .align import spoken
from .project import Episode, need, read, fingerprint
from .scriptcheck import _aliases, _years
from .sound import checked_master


def _clock(ep, rows):
    policy = ep.data.get("transcript", {})
    aliases = _aliases(policy.get("pronunciations", {}))
    years = _years(policy.get("years", []))
    result = []
    for text, start, stop in rows:
        need(isinstance(text, str) and text.strip(), "Specify words to check")
        for token in text.split():
            form = spoken(token)
            norm = years.get(token.strip(".,!?:;()[]“”‘’")) or aliases.get(form, form)
            result.extend((word, start, stop) for word in norm.split())
    return result


def _span(ep, rows, phrase):
    wanted = [w for w, _, _ in _clock(ep, [(phrase, 0, 0)])]
    need(wanted, "No words in hold phrase")
    words = [w for w, _, _ in rows]
    n = len(wanted)
    hits = [i for i in range(len(words) - n + 1) if words[i : i + n] == wanted]
    need(len(hits) == 1, f"Expected one occurrence of {phrase!r}, got {len(hits)}")
    start = hits[0]
    return start, start + n, rows[start][1], rows[start + n - 1][2]


def assess(ep, rules, words, cues):
    """Measure against unrounded speech. Caption and cut endpoints are exclusive."""
    need(isinstance(rules, list) and rules, "Provide a nonempty list of holds")
    voice = _clock(ep, [(w["word"], w["start"] * ep.fps, w["end"] * ep.fps) for w in words])
    text = _clock(ep, [(cue.text, cue.start, cue.end) for cue in cues])
    need([w[0] for w in text] == [w[0] for w in voice], "Caption and performance clocks disagree")
    output = []
    cuts = {s.id: s.start for s in ep.shots}
    last = -1
    for r in rules:
        base = {"before", "min_frames", "max_frames"}
        need(
            isinstance(r, dict) and r.keys() in (base, base | {"shot", "answer", "tolerance_frames"}),
            "Specify a final hold or a reveal with a shot, answer and tolerance",
        )
        end = "shot" not in r
        need(
            all(
                type(r[k]) is int and r[k] >= 0
                for k in ("min_frames", "max_frames") + (("tolerance_frames",) if not end else ())
            ),
            "Use nonnegative whole frames",
        )
        need(r["min_frames"] <= r["max_frames"], "Reversed hold range")
        if not end:
            need(isinstance(r["shot"], str) and r["shot"] in cuts, "Choose a shot in this edit")
        at = ep.total if end else cuts[r["shot"]]
        need(last < at, "Place holds in order, one per cut")
        last = at
        _, stop, _, spoken_end = _span(ep, voice, r["before"])
        _, _, _, card_end = _span(ep, text, r["before"])
        pause = at - spoken_end
        need(
            r["min_frames"] <= pause <= r["max_frames"],
            f"After {r['before']!r} the picture waits {pause:.2f} frames. Review the cut at {at}",
        )
        need(card_end <= at, "Previous caption crosses the reveal")
        item = dict(
            rule=r,
            frame=at,
            voice_end=round(spoken_end, 4),
            caption_end=card_end,
            hold_frames=round(pause, 4),
        )
        if end:
            need(stop == len(voice), "End hold must follow the last spoken word")
        else:
            first, _, sound, _ = _span(ep, voice, r["answer"])
            _, _, print_at, _ = _span(ep, text, r["answer"])
            need(first == stop, "Check the words immediately before and after the pause")
            need(print_at >= at, "The caption gives away the answer")
            budget = r["tolerance_frames"]
            need(
                print_at - at <= budget and abs(sound - at) <= budget,
                f"Answer out of sync at {at}. Caption {print_at}, voice {sound:.2f}",
            )
            item.update(voice_answer=round(sound, 4), caption_answer=print_at)
        output.append(item)
    return output


def report(ep):
    source = ep.home / "edit" / "holds.json"
    if not source.exists() and not source.is_symlink():
        return None
    need(source.is_file() and source.resolve() == source, "Keep hold rules inside the edit")
    need((ep.home / "voice/timings.json").is_file(), "Align the performance before measuring holds")
    checked_master(ep)
    rules = read(source)
    # A stale word export must not determine a fresh timing approval.
    with TemporaryDirectory(dir=ep.build_root, prefix=".speech-") as scratch:
        check = copy(ep)
        check.build_root = Path(scratch)
        path = dialogue.lock(check)
        words = read(path.with_suffix(".words.json"))
    need(
        fingerprint(words) == fingerprint(read(ep.path("audio/voice.words.json"))),
        "Stale word clock. Remix the edit",
    )
    return dict(
        fps=ep.fps, words_sha256=fingerprint(words), holds=assess(ep, rules, words, titles.load(ep))
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--episode", required=True)
    parser.add_argument("--variant")
    parser.add_argument("--build-root", type=Path)
    args = parser.parse_args()
    result = report(Episode(args.episode, args.variant, args.build_root))
    need(result is not None, "Create edit/holds.json in this edit first")
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as exc:
        raise SystemExit(f"Pika · {exc}") from exc
