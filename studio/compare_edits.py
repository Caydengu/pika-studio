"""Build a local review player for two release-checked movies and their surviving source frames."""

import argparse
from hashlib import sha256
import json
from pathlib import Path

from .project import NAME, ROOT, atomic_output, digest, fingerprint, need
from .provenance import RELEASES, SCHEMA, _sha

PLAYER = ROOT / "review/index.html"
MARKER = "<!-- pika-edition-map -->"
RATES = {24, 25, 30, 48, 50, 60}


def _timeline(data, hashes):
    """Index unambiguous original positions. Repeated PNG contents can occur anywhere."""
    episode, sep, edit = data["episode"].partition("@")
    need(NAME.fullmatch(episode) and (not sep or NAME.fullmatch(edit)), "Invalid episode ID")
    source = data["episode_file_sha256"]
    need(_sha(source), "Missing edit digest")
    if sep:
        need(data["source_episode"] == episode and data["variant"] is None, "Invalid parent edit")
        source = data["source_episode_file_sha256"]
        need(_sha(source), "Missing source episode digest")
    else:
        need(
            "source_episode" not in data and "source_episode_file_sha256" not in data,
            "Unexpected parent metadata",
        )
    index, seen = {}, set()
    for shot in data["shots"]:
        name, start, end = shot["id"], shot["start"], shot["end"]
        recipe = shot["recipe_sha256"]
        need(NAME.fullmatch(name) and name not in seen and _sha(recipe), "Invalid or repeated shot")
        seen.add(name)
        need(
            type(start) is int and type(end) is int and len(index) == start < end <= len(hashes),
            "Invalid cut boundaries",
        )
        if sep:
            first, stop = shot["source_in"], shot["source_out"]
            need(
                type(first) is int
                and type(stop) is int
                and 0 <= first < stop < 2**53
                and stop - first == end - start,
                "Invalid source range",
            )
        else:
            need("source_in" not in shot and "source_out" not in shot, "Unexpected source range")
            first = 0
        for frame in range(start, end):
            index[name, recipe, first + frame - start, hashes[frame]] = frame
    need(len(index) == len(hashes), "Incomplete timeline")
    return (episode, source, data["fps"]), index


def _checked(movie):
    """Validate a release snapshot without requiring the checkout that assembled it."""
    need(movie.suffix.lower() == ".mp4" and movie.is_file() and movie.stat().st_size, "Choose an MP4")
    raw = movie.with_suffix(".cut.json").read_bytes()
    report = json.loads(movie.with_suffix(".checks.json").read_bytes())
    record = json.loads(raw)
    need(
        record["schema"] == SCHEMA and record.pop("receipt_sha256") == fingerprint(record),
        "Damaged cut receipt",
    )
    data = record["inputs"]
    need(
        report["scope"] == "release"
        and report["delivery_verified"] is True
        and report["kind"] == "master"
        and report["release"] == data["mode"] in RELEASES
        and data["audio"]["kind"] == "house"
        and type(data["scale"]) is int
        and 100 <= data["scale"] <= 200,
        "Run verify --release on both complete movies",
    )
    need(
        report["cut_receipt_sha256"] == sha256(raw).hexdigest(),
        "Release report refers to a different cut receipt",
    )
    fps, count = data["fps"], data["frames"]
    need(
        type(fps) is int
        and type(count) is int
        and fps in RATES
        and count > 0
        and type(report["fps"]) is int
        and report["fps"] == fps
        and type(report["decoded_frames"]) is int
        and report["decoded_frames"] == count
        and report["duration"] == count / fps
        and [report["width"], report["height"]] == data["size"],
        "Inconsistent release clock or dimensions",
    )
    hashes, approved = record["png_sha256"], record["source_frames"]
    need(
        isinstance(hashes, list)
        and isinstance(approved, list)
        and len(hashes) == len(approved) == count
        and all(
            _sha(png)
            and isinstance(row, list)
            and len(row) == 3
            and row[0] == png
            and (row[1] is None or _sha(row[1]))
            and row[2] in ("approved", "rendered")
            for png, row in zip(hashes, approved, strict=True)
        ),
        "Missing or invalid source approvals",
    )
    signature, index = _timeline(data, hashes)
    need(
        movie.stat().st_size == report["bytes"]
        and digest(movie) == report["sha256"] == record["movie_sha256"],
        "Movie differs from release or cut receipt",
    )
    base = data["variant"] is None and "source_episode" not in data
    return signature, dict(sha256=record["movie_sha256"], frames=count), index, base


def comparison(first, second):
    try:
        a, film_a, left, base_a = _checked(Path(first))
        b, film_b, right, base_b = _checked(Path(second))
    except (AttributeError, KeyError, TypeError, IndexError) as exc:
        raise ValueError("Malformed release report or cut receipt") from exc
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
