"""Build a local review player for two checked movies and their surviving source frames."""

import argparse
import json
from pathlib import Path

from .checked_picture import checked as _checked, recheck
from .project import ROOT, atomic_output, need

PLAYER = ROOT / "review/index.html"
MARKER = "<!-- pika-edition-map -->"


def comparison(first, second):
    a, film_a, left, base_a = _checked(Path(first), allow_captions=True)
    b, film_b, right, base_b = _checked(Path(second), allow_captions=True)
    need(a == b, "Use the same parent episode revision and frame rate")
    need(film_a["sha256"] != film_b["sha256"], "Choose two distinct movies")
    # A complete parent gives an independent upper bound for each retained recipe.
    if base_a or base_b:
        parent, other = (left, right) if base_a else (right, left)
        lengths = {recipe: offset + 1 for _, recipe, offset, _ in parent}
        need(
            all(recipe not in lengths or offset < lengths[recipe] for _, recipe, offset, _ in other),
            "Source range exceeds its parent take",
        )
    # Each row is [frame A, frame B, run length, shot ID, one-based source frame].
    runs = []
    for key, f in left.items():
        if key not in right:
            continue
        g = right[key]
        name, _, offset, _ = key
        if (
            runs
            and runs[-1][3] == name
            and runs[-1][0] + runs[-1][2] == f
            and runs[-1][1] + runs[-1][2] == g
        ):
            runs[-1][2] += 1
        else:
            runs.append([f, g, 1, name, offset + 1])
    need(runs, "No shared source frames")
    # Publish only the movie keys needed by the player, never the private source map.
    for movie, film in ((first, film_a), (second, film_b)):
        if picture := film.pop("picture_receipts", None):
            recheck(movie, picture)
    return dict(fps=a[2], films=[film_a, film_b], runs=runs)


def export(first, second, out):
    out = Path(out)
    need(
        out.suffix.lower() == ".html" and out.resolve() != PLAYER.resolve() and not out.is_symlink(),
        "Choose a separate HTML file",
    )
    template = PLAYER.read_text(encoding="utf-8")
    need(template.count(MARKER) == 1, "Review player missing the comparison marker")
    payload = json.dumps(comparison(first, second), separators=(",", ":")).replace("<", "\\u003c")
    script = f'<script id="editionMap" type="application/json">{payload}</script>'
    with atomic_output(out) as stream:
        stream.write(template.replace(MARKER, script).encode("utf-8"))
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("first", type=Path)
    parser.add_argument("second", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        print(export(args.first, args.second, args.out))
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
