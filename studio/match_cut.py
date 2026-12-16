"""Describe a visual rhyme across two consecutive frames, using the editor’s chosen points."""

import argparse
import json
import math
from pathlib import Path
import re

from . import catalogue, checked_picture, pacing
from .project import Episode, need, fingerprint


def measure(doc):
    required = {"schema", "movie_sha256", "frame", "size", "label", "outgoing", "incoming"}
    need(
        isinstance(doc, dict) and doc.keys() == required and doc["schema"] == "pika-match-v1",
        "Check the match note",
    )
    need(
        isinstance(doc["movie_sha256"], str) and re.fullmatch("[0-9a-f]{64}", doc["movie_sha256"]),
        "Check movie hash",
    )
    f = doc["frame"]
    need(type(f) is int and f > 0, "Name the incoming frame")
    size = doc["size"]
    need(
        isinstance(size, list)
        and len(size) == 2
        and all(type(x) is int and 1 <= x <= 16384 for x in size),
        "Check preview dimensions",
    )
    label = doc["label"]
    need(
        isinstance(label, str)
        and label == label.strip()
        and label.isprintable()
        and 1 <= len(label) <= 180,
        "Describe the two endpoints",
    )

    def axis(points):
        need(isinstance(points, list) and len(points) == 2, "Supply two endpoints in each frame")
        for point in points:
            need(
                isinstance(point, list)
                and len(point) == 2
                and all(type(p) in (float, int) and 0 <= p <= bound for p, bound in zip(point, size)),
                "Place endpoints in the picture",
            )
        a, b = points
        delta = (b[0] - a[0], b[1] - a[1])
        length = math.hypot(*delta)
        need(length >= 1, "Choose distinct endpoints at least a preview pixel apart")
        return length, math.degrees(math.atan2(delta[1], delta[0])), [(x + y) / 2 for x, y in zip(a, b)]

    before, after = doc["outgoing"], doc["incoming"]
    u, alpha, mid_a = axis(before)
    v, beta, mid_b = axis(after)

    def distance(p, q):
        return round(100 * math.dist(p, q) / math.hypot(*size), 4)

    return dict(
        label=label,
        frames=[f - 1, f],
        size=list(size),
        start_diagonal_pct=distance(before[0], after[0]),
        end_diagonal_pct=distance(before[1], after[1]),
        centre_diagonal_pct=distance(mid_a, mid_b),
        length_ratio=round(v / u, 5),
        turn_clockwise_deg=round((beta - alpha + 180) % 360 - 180, 4),
        input_sha256=fingerprint(doc),
    )


def check(ep, movie, doc):
    result = measure(doc)
    f = doc["frame"]
    clips = {s.start for s in ep.shots[1:]}
    cuts = {s["start"] for s in pacing.report(ep)["shots"][1:]}
    need(f in clips | cuts, "Choose a picture cut or clip join in this edit")
    w, h = ep.size(100)
    ratio = min(1, 768 / max(w, h))
    need(doc["size"] == [max(1, round(v * ratio)) for v in (w, h)], "Check sheet preview dimensions")
    receipt = checked_picture.snapshot(Path(movie), ep)
    need(
        receipt["movie_sha256"] == doc["movie_sha256"] and ep.total == receipt["frames"],
        "Match note belongs to another cut",
    )
    names = [next(s.id for s in ep.shots if s.start <= n < s.end) for n in result["frames"]]
    return dict(
        result,
        clips=names,
        kind="join" if f not in cuts else "cut" if f in clips else "internal",
        movie_sha256=doc["movie_sha256"],
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("note", type=Path)
    parser.add_argument("--episode")
    parser.add_argument("--movie", type=Path)
    parser.add_argument("--variant")
    args = parser.parse_args(argv)
    try:
        doc = catalogue._load(args.note)
        need(
            bool(args.movie) == bool(args.episode) and (not args.variant or args.episode),
            "Pair the movie with its episode",
        )
        result = (
            check(Episode(args.episode, variant=args.variant), args.movie, doc)
            if args.movie
            else measure(doc)
        )
        print(json.dumps(dict(result, checked_movie=bool(args.movie)), indent=2, ensure_ascii=False))
    except (OSError, TypeError, KeyError, ValueError, RuntimeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
