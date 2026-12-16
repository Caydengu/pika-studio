"""Measure uninterrupted shots on the edit clock, including moves split across source clips."""

import argparse
import json

from .project import Episode, digest, need, read


def _continuations(ep):
    path = ep.home / "edit/pacing.json"
    if not path.exists() and not path.is_symlink():
        return set()
    need(path.is_file() and path.resolve() == path, "Keep pacing rules inside the edit")
    rules = read(path)
    need(
        isinstance(rules, dict)
        and rules.keys() == {"continuations"}
        and isinstance(rules["continuations"], list),
        "Use a list of continuations in edit/pacing.json",
    )
    adjacent = {(a.id, b.id) for a, b in zip(ep.shots, ep.shots[1:])}
    joins = set()
    for pair in rules["continuations"]:
        need(
            isinstance(pair, list) and len(pair) == 2 and all(isinstance(s, str) for s in pair),
            "Each continuation needs two clip names",
        )
        edge = tuple(pair)
        need(edge in adjacent, f"Expected consecutive clips in edit order, got {pair}")
        need(edge not in joins, f"Duplicate continuation {pair}")
        joins.add(edge)
    return joins


def camera_path(ep):
    """Artist clock shared by all edits. The original edit and movie receipts remain unchanged."""
    return (getattr(ep, "parent", None) or ep).home / "edit/camera_cuts.json"


def inputs(ep):
    """Bind optional annotations to any review that depends on the visible views."""
    paths = {
        "edit/pacing.json": ep.home / "edit/pacing.json",
        ("parent/" if ep.parent else "") + "edit/camera_cuts.json": camera_path(ep),
    }
    result = {}
    for label, path in paths.items():
        if path.exists() or path.is_symlink():
            need(path.is_file() and path.resolve() == path, "Use local timing files")
            result[label] = digest(path)
    return result


def camera_cuts(ep):
    """Map explicitly directed cuts within an original clip to this edit's first new frame."""
    path = camera_path(ep)
    if not path.exists() and not path.is_symlink():
        return {}
    need(path.is_file() and path.resolve() == path, "Keep camera cuts inside the source episode")
    data = read(path)
    need(
        isinstance(data, dict) and data.keys() == {"cuts"} and isinstance(data["cuts"], list),
        "List camera changes as cuts",
    )
    source = ep.parent or ep
    takes = {s.id: s for s in source.shots + source.pickups}
    active = {s.id: s for s in ep.shots}
    seen = set()
    result = {}
    for row in data["cuts"]:
        need(
            isinstance(row, dict) and row.keys() == {"clip", "local_frame", "event"},
            "Check camera fields",
        )
        key, n, event = row["clip"], row["local_frame"], row["event"]
        need(
            isinstance(key, str)
            and key in takes
            and isinstance(event, str)
            and event
            and type(n) is int
            and 1 < n <= takes[key].count,
            "Check camera clip, local frame and event",
        )
        need((key, n) not in seen, "Duplicate camera change in a source clip")
        seen.add((key, n))
        origin = source.data.get("events", {}).get(event)
        need(type(origin) is int and origin == takes[key].start + n - 1, "Source camera mark moved")
        if key not in active:
            continue
        shot = active[key]
        _, skip = ep.take(shot)
        frame = shot.start + n - 1 - skip
        if shot.start < frame < shot.end:
            at = ep.data.get("events", {}).get(event)
            need(
                at is None or (type(at) is int and at == frame),
                "Edit camera mark moved relative to source",
            )
            result[frame] = event
    return dict(sorted(result.items()))


def report(ep):
    """Count visible camera changes, combining only confirmed continuations. Ends are exclusive."""
    joins = _continuations(ep)
    changes = camera_cuts(ep)
    shots = []
    for clip in ep.shots:
        limits = [clip.start, *(n for n in changes if clip.start < n < clip.end), clip.end]
        for start, end in zip(limits, limits[1:]):
            if shots and start == clip.start and (shots[-1]["clips"][-1], clip.id) in joins:
                shots[-1]["clips"].append(clip.id)
                shots[-1]["end"] = end
            else:
                shots.append(dict(clips=[clip.id], start=start, end=end))

    warnings = []
    for shot in shots:
        frames = shot["end"] - shot["start"]
        shot.update(
            frames=frames,
            seconds=round(frames / ep.fps, 6),
            preferred=1.5 * ep.fps <= frames <= 3 * ep.fps,
        )
        if frames < ep.fps:
            warnings.append(
                f"Frame {shot['start']} ({shot['clips'][0]}) lasts under one second. "
                "Check whether a viewer can follow the action."
            )

    shortest = min(shot["frames"] for shot in shots)
    return dict(
        episode=ep.name,
        variant=ep.variant,
        fps=ep.fps,
        summary=dict(
            source_clips=len(ep.shots),
            distinct_shots=len(shots),
            shortest_frames=shortest,
            shortest_seconds=round(shortest / ep.fps, 6),
            preferred_1_5_to_3s=sum(shot["preferred"] for shot in shots),
            under_1s=len(warnings),
        ),
        shots=shots,
        warnings=warnings,
        guidance=(
            "Aim for 1.5–3 seconds on most subject changes. Review shots under one second in context. "
            "Longer shots are welcome for reveals, geography and continuous action."
        ),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--episode", required=True)
    parser.add_argument("--variant")
    args = parser.parse_args()
    print(json.dumps(report(Episode(args.episode, args.variant)), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
