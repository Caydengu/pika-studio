"""Verify an edit where only the wording of one picture disclosure may change."""

import argparse
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import subprocess

import numpy as np

from .compare_edits import _checked
from .graphics import _label_bounds
from .project import ROOT, SHOT_KINDS, digest, fingerprint, need, read, write
from .sizes import _audio, _picture, reduced


def _document(path, expected):
    raw = path.read_bytes()
    need(sha256(raw).hexdigest() == expected, "The episode file does not belong to this movie")
    return json.loads(raw)


def _snapshot(movie, episodes):
    cut = movie.with_suffix(".cut.json")
    checks = movie.with_suffix(".checks.json")
    mark = (digest(cut), digest(checks))
    _, film, _, _ = _checked(movie)
    receipt = read(cut)
    need(read(checks)["frames_rechecked"] is True, "Recheck the source pictures for both movies")
    need(mark == (digest(cut), digest(checks)), "The release changed while reading")
    data = receipt["inputs"]
    base, _, edit = data["episode"].partition("@")
    home = episodes / base
    parent = None
    if edit:
        parent = _document(home / "episode.json", data["source_episode_file_sha256"])
        home = home / "edits" / edit
    plan = _document(home / "episode.json", data["episode_file_sha256"])
    need(fingerprint(plan) == data["edit_sha256"], "The edit list differs from the cut")
    return film, receipt, mark, plan, parent


def _only_label(before, after, kind, expected=None):
    """Change one rule and its repeated cues, keeping the entire clock intact."""
    a, b = [plan["context_rules"][kind] for plan in (before, after)]
    need(a != b and all(isinstance(s, str) and s.strip() for s in (a, b)), "Name a changed disclosure")
    need(expected is None or (a, b) == expected, "Different label change in the source episode")
    revised = deepcopy(before)
    revised["context_rules"][kind] = b
    found = []
    events = before.get("events", {})
    for cue in revised["editorial_labels"]:
        if cue["text"] != a:
            continue
        cue["text"] = b
        start, end = [events.get(cue[k], cue[k]) for k in ("first", "stop")]
        need(type(start) is int and type(end) is int and start < end, "Invalid cue range")
        found.append([start, end])
    need(found and fingerprint(revised) == fingerprint(after), "Another part of the edit changed")
    return (a, b), found


def _inputs(left, right):
    first, second = [d["inputs"].copy() for d in (left, right)]
    for key in ("edit_sha256", "source_episode_file_sha256", "episode_file_sha256"):
        first.pop(key, None)
        second.pop(key, None)
    need(
        fingerprint(first) == fingerprint(second),
        "Source selection, captions, audio or finishing changed",
    )
    need(left["source_frames"] == right["source_frames"], "Source frame or approval changed")
    need(left["projections_sha256"] == right["projections_sha256"], "A measurement changed")
    return first


def _pictures(movies, settings, texts, windows):
    """Compare the decoded label band with the rest of each phone frame."""
    w = 270
    h = round(w * settings["size"][1] / settings["size"][0])
    # Get type bounds at the design resolution. Anti-aliasing and shadows
    # extend beyond them. Leave the same breathing room on both editions.
    height = round(1080 * settings["size"][1] / settings["size"][0])
    boxes = [_label_bounds(t, 1080, height) for t in texts]
    x0 = max(min(b[0] for b in boxes) // 4 - 5, 0)
    y0 = max(min(b[1] for b in boxes) // 4 - 5, 0)
    x1 = min(max(b[2] for b in boxes) // 4 + 6, w)
    y1 = min(max(b[3] for b in boxes) // 4 + 6, h)
    need(0 < x1 - x0 < w and 0 < y1 - y0 < h, "Label falls outside phone view")
    expected = sum(end - start for start, end in windows)
    minimum, maximum, rest = (256, None), (-1, None), (-1, None)
    with reduced(movies[0], w, h) as first, reduced(movies[1], w, h) as second:
        for n in range(settings["frames"]):
            a, b = _picture(first, w, h), _picture(second, w, h)
            diff = np.abs(a.astype(np.int16) - b)
            label = diff[y0:y1, x0:x1]
            mean = float(label.mean())
            if any(a <= n < z for a, z in windows):
                if mean < minimum[0]:
                    minimum = mean, n
            elif mean > maximum[0]:
                maximum = mean, n
            label[:] = 0
            away = float(diff.sum() / (diff.size - label.size))
            if away > rest[0]:
                rest = away, n

    def row(pair):
        return None if pair[1] is None else dict(frame=pair[1], mean_abs_delta=round(pair[0], 5))

    return dict(
        size=[w, h],
        bounds=[x0, y0, x1, y1],
        label_frames=expected,
        minimum_during=row(minimum),
        maximum_outside=row(maximum),
        maximum_rest_of_frame=row(rest),
        units="Mean absolute change per RGB channel from 0 to 255. Lossy encoding can change neighbouring pixels and frames. Review these values in context.",
    )


def check(before, after, prior, current, kind, pictures=False):
    """Check two release snapshots, without altering the current assembly."""
    movies = Path(before), Path(after)
    folders = Path(prior), Path(current)
    shots = [_snapshot(*item) for item in zip(movies, folders, strict=True)]
    a, b = shots
    settings = _inputs(a[1], b[1])
    need(kind in SHOT_KINDS, "Unknown kind of picture")
    texts, windows = _only_label(a[3], b[3], kind)
    if a[4] is not None:
        _only_label(a[4], b[4], kind, texts)
    last = 0
    for start, end in windows:
        need(last <= start < end <= settings["frames"], "Check label positions")
        last = end
    graphics = settings["graphics"]
    need(
        (a[0] != b[0]) == graphics,
        "Expected a visible change on labelled movies and identical clean movies",
    )
    one, two = [_audio(p) for p in movies]
    target = settings["frames"] * settings["sample_rate"] // settings["fps"]
    need(one == two and 0 <= one["samples_per_channel"] - target < 1024, "Decoded stereo changed")
    result = dict(
        schema="pika-disclosure-v1",
        episode=settings["episode"],
        mode=settings["mode"],
        fps=settings["fps"],
        size=settings["size"],
        frames=settings["frames"],
        movies=[a[0], b[0]],
        kind=kind,
        labels=list(texts),
        windows=windows,
        source_frames_sha256=fingerprint(a[1]["source_frames"]),
        stereo_f32le=one,
        timeline_samples_per_channel=target,
    )
    if pictures and graphics:
        result["phone"] = _pictures(movies, settings, texts, windows)
    for x, y, z in zip(movies, folders, shots, strict=True):
        need(_snapshot(x, y) == z, "Inputs changed during review")
    return result


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("before", type=Path)
    p.add_argument("after", type=Path)
    p.add_argument("--prior", type=Path, required=True, help="Previous episodes folder")
    p.add_argument("--current", type=Path, default=ROOT / "episodes", help="New episodes folder")
    p.add_argument("--kind", choices=sorted(SHOT_KINDS), required=True)
    p.add_argument("--pictures", action="store_true", help="Compare decoded phone frames too")
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args(argv)
    try:
        result = check(a.before, a.after, a.prior, a.current, a.kind, a.pictures)
        need(
            a.out.suffix == ".json" and not a.out.exists() and not a.out.is_symlink(),
            "Choose a new JSON file",
        )
        write(a.out, result)
        print(
            f"Checked {result['frames']} frames and decoded stereo. {result['labels'][0]} → {result['labels'][1]}"
        )
    except (OSError, ValueError, KeyError, TypeError, IndexError, subprocess.CalledProcessError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
