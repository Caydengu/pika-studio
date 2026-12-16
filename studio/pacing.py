"""Measure uninterrupted shots on the edit clock, including moves split across source clips."""

import argparse
import json

from .project import Episode, need, read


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


def report(ep):
    """Treat only editor-confirmed continuations as a single shot. End frames are exclusive."""
    joins = _continuations(ep)
    shots = []
    for clip in ep.shots:
        if shots and (shots[-1]["clips"][-1], clip.id) in joins:
            shots[-1]["clips"].append(clip.id)
            shots[-1]["end"] = clip.end
        else:
            shots.append(dict(clips=[clip.id], start=clip.start, end=clip.end))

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
