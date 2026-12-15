"""Record source frames after rendering, or explicitly accept a reviewed legacy stage."""

import argparse
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from PIL import Image

from . import renderer
from .project import Episode, digest, fingerprint, need, read

NAME = "frames.manifest.json"


def load(stage, recipe_hash):
    path = stage / NAME
    need(not path.is_symlink(), "Unexpected source manifest alias")
    if not path.exists():
        return {}
    data = read(path)
    need(
        isinstance(data, dict)
        and data.get("sha256") == fingerprint([recipe_hash, data.get("frames")])
        and isinstance(data.get("frames"), dict)
        and data.get("recipe_sha256") == recipe_hash
        and data.get("schema") == "pika-frames-v1",
        f"Invalid source frame manifest in {stage}",
    )
    return data["frames"]


def record(stage, shot, spec, numbers, *, approve=False):
    """Keep previous entries on a partial render. Approval never replaces a differing entry."""
    recipe_hash = fingerprint(spec)
    target = stage / NAME
    need(stage.resolve() == stage and not target.is_symlink(), "Use a dedicated render stage")
    need(stage.name == recipe_hash[:16] and read(stage / "recipe.json") == spec, "Stage recipe mismatch")
    rows = load(stage, recipe_hash)
    initial = fingerprint(rows)
    for n in numbers:
        path = stage / f"{n:04d}.png"
        sidecar = path.with_suffix(".projection.json")
        need(
            1 <= n <= shot.count and renderer.frame_ok(stage, shot, n, tuple(spec["size"])),
            f"Missing or damaged {shot.id} frame {n}",
        )
        if approve:
            need(
                not path.is_symlink() and not sidecar.is_symlink(), "Approve original render files only"
            )
            with Image.open(path) as image:
                image.load()
        row = [digest(path), digest(sidecar) if shot.locators else None]
        key = str(n)
        if key in rows:
            need(isinstance(rows[key], list) and len(rows[key]) == 3, "Invalid source frame entry")
        if key in rows and rows[key][:2] == row:
            continue
        need(not approve or key not in rows, f"Changed approved frame {shot.id} {n}")
        rows[key] = [*row, "approved" if approve else "rendered"]
    if initial == fingerprint(rows):
        return target
    data = dict(
        schema="pika-frames-v1",
        recipe_sha256=recipe_hash,
        frames=rows,
        sha256=fingerprint([recipe_hash, rows]),
    )
    with NamedTemporaryFile(dir=stage, mode="w", delete=False) as temp:
        tmp = Path(temp.name)
        json.dump(data, temp, sort_keys=True, indent=2)
    try:
        need(
            read(stage / "recipe.json") == spec and fingerprint(load(stage, recipe_hash)) == initial,
            "Stage changed during frame indexing",
        )
        if approve and not target.exists():
            os.link(tmp, target)
        else:
            tmp.replace(target)
    finally:
        tmp.unlink(missing_ok=True)
    return target


def approve_existing(ep, shot, scale=100, samples=None):
    ep.require_source()
    spec = renderer.recipe(ep, shot, scale, samples)
    stage = renderer.folder(ep, shot, scale, samples)
    return record(stage, shot, spec, shot.frames("all"), approve=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--episode", required=True)
    parser.add_argument("--variant")
    parser.add_argument("--build-root", type=Path)
    parser.add_argument("--shots", default="all")
    parser.add_argument("--scale", type=int, default=100)
    parser.add_argument("--samples", type=int)
    parser.add_argument("--approve-existing", action="store_true", required=True)
    args = parser.parse_args()
    try:
        need(args.samples is None or args.samples > 0, "Samples must be positive")
        ep = Episode(args.episode, args.variant, args.build_root)
        for shot in ep.select(args.shots, include_pickups=True):
            path = approve_existing(ep, shot, args.scale, args.samples)
            print(digest(path), path)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
