"""Bind a director's visual instructions to an exact sourced edit before rendering."""

import argparse
import json
from pathlib import Path
import sys

from . import evidence, pacing
from .project import Episode, need

SCHEMA = "pika-direction-v1"
FIELDS = ("anchor", "cue", "camera", "light", "risk", "check")


def _unique(pairs):
    keys = dict(pairs)
    need(len(keys) == len(pairs), "Duplicate field in direction file")
    return keys


def _header(ep, index):
    return dict(
        schema=SCHEMA, episode=ep.name, variant=ep.variant, inputs=index["inputs"] | pacing.inputs(ep)
    )


def template(ep):
    index = evidence.build(ep, story=True)
    return dict(**_header(ep, index), shots={s.id: dict.fromkeys(FIELDS, "") for s in ep.shots})


def _read(ep, path, index):
    path = Path(path)
    need(path.is_file() and path.stat().st_size <= 4_000_000, "Use a small JSON direction file")
    data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_unique)
    need(isinstance(data, dict), "Expected a direction document")
    notes = data.pop("shots", None)
    need(
        data == _header(ep, index),
        "The edit or evidence changed. Update the shot directions against a new template",
    )
    need(isinstance(notes, dict) and notes, "Supply directions for at least one shot")
    unknown = notes.keys() - index["shots"].keys()
    need(not unknown, f"Unknown shots {sorted(unknown)}")
    for name, row in notes.items():
        need(isinstance(row, dict) and row.keys() == set(FIELDS), f"Check direction fields for {name}")
        for key, value in row.items():
            need(
                isinstance(value, str)
                and 0 < len(value.strip()) <= 500
                and value == value.strip()
                and value.isprintable(),
                f"Write a short, single-line {key} for {name}",
            )
    return notes


def load(ep, path, *, complete=False):
    index = evidence.build(ep, story=True)
    notes = _read(ep, path, index)
    if complete:
        missing = [key for key in index["shots"] if key not in notes]
        need(not missing, f"Direction missing for {', '.join(missing)}")
    return notes


def packet(ep, path, shot, *, timed=False):
    """Keep the director's invention separate from sources and from actual timed words."""
    index = evidence.build(ep, story=True)
    timing = pacing.inputs(ep)
    notes = _read(ep, path, index)
    need(shot in notes, f"Direction missing for {shot}")
    view = index["shots"][shot]
    order = list(index["shots"])
    n = order.index(shot)
    s = ep.shots[n]
    points = {s.start, (s.start + s.end - 1) // 2, s.end - 1}
    for cut in pacing.camera_cuts(ep):
        if s.start < cut < s.end:
            points.update((cut - 1, cut))
    points = sorted(points)
    picture = view["picture"]
    claims = {k: index["claims"][k] for k in picture["claims"]}
    references = {k: index["references"][k] for claim in claims.values() for k in claim["sources"]}
    result = dict(
        episode=ep.name,
        variant=ep.variant,
        shot=shot,
        fps=ep.fps,
        size=[ep.width, ep.height],
        frames=[s.start, s.end],
        inspect=points,
        source_frames=[ep.local(s, i) for i in points],
        representation=s.kind,
        purpose=s.purpose,
        cut_from=order[n - 1] if n else None,
        cut_to=order[n + 1] if n + 1 < len(order) else None,
        claims=claims,
        references=references,
        interpretation=picture["interpretation"],
        direction=notes[shot],
        inputs=dict(index["inputs"]),
    )
    if "archive" in view:
        result["archive"] = view["archive"]
    if timed:
        cues = evidence.build(ep)
        need(
            all(cues["inputs"][k] == v for k, v in index["inputs"].items()),
            "Source changed during direction lookup",
        )
        result["captions"] = [
            dict(number=int(i), **row) for i, row in cues["cards"].items() if shot in row["shots"]
        ]
        result["inputs"] = cues["inputs"]
    need(pacing.inputs(ep) == timing, "Camera or timing changed during direction lookup")
    result["inputs"].update(timing)
    return result


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--episode", required=True)
    p.add_argument("--variant")
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--template", action="store_true", help="Print a blank direction sheet")
    mode.add_argument("--plan", type=Path)
    p.add_argument("--shot", help="Print one shot with its picture evidence and neighbouring cuts")
    p.add_argument("--timed", action="store_true", help="Include existing overlapping caption cards")
    p.add_argument("--complete", action="store_true", help="Require a direction for every shot")
    a = p.parse_args(argv)
    need(not a.timed or a.shot, "Select --shot for timed cards")
    need(not (a.template and (a.shot or a.complete)), "Choose --plan for checks")
    ep = Episode(a.episode, a.variant)
    if a.template:
        result = template(ep)
    else:
        notes = load(ep, a.plan, complete=a.complete)
        result = (
            packet(ep, a.plan, a.shot, timed=a.timed)
            if a.shot
            else dict(
                episode=ep.name,
                variant=ep.variant,
                covered=len(notes),
                total=len(ep.shots),
                missing=[s.id for s in ep.shots if s.id not in notes],
            )
        )
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError) as exc:
        sys.exit(f"Pika · {exc}")
