"""Copy a named edit to audition one parent sound layer without altering the approved mix."""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
from math import isfinite
import shutil

from .project import NAME, Episode, digest, need, read, write


def _snapshot(root):
    """Include edit-local assets, narration and caption settings. Drop interpreter caches."""
    files = {}
    for src in root.rglob("*"):
        part = src.relative_to(root)
        if "__pycache__" in part.parts or src.suffix == ".pyc":
            continue
        need(not src.is_symlink(), "Use an edit without linked source files")
        if src.is_dir():
            continue
        need(src.is_file(), "Use ordinary files in the edit directory")
        files[part] = digest(src)
    return files


def create(episode, name, stem, level, duck):
    need(episode.parent is not None, "Select an existing edit with episode@edit")
    need(NAME.fullmatch(name), "Choose a new edit slug")
    need(NAME.fullmatch(stem) and stem not in {"master", "voice", "dialogue"}, "Choose a layer name")
    need(
        all(type(x) in (int, float) and isfinite(x) for x in (level, duck)) and duck >= 0,
        "Use finite levels and nonnegative ducking",
    )
    home = episode.home
    target = home.parent / name

    def unused():
        need(not target.is_symlink() and not target.exists(), "Choose a new edit name")

    unused()
    layer = episode.parent.home / "edit" / (stem + ".py")
    need(
        layer.resolve() == layer and layer.is_file() and layer.stat().st_nlink == 1,
        "Missing or linked parent sound layer",
    )
    sources = _snapshot(home)
    body = read(home / "episode.json")
    need(episode.data == body, "Reload the changed edit")
    need(
        stem not in body["mix"] and Path("edit", stem + ".py") not in sources,
        "Layer already exists in this edit",
    )
    body["mix"][stem] = [level, duck]
    body.setdefault("parent_stems", []).append(stem)
    with TemporaryDirectory(dir=home.parent, prefix=".listening-") as tmp:
        copy = Path(tmp) / name
        copy.mkdir()
        for part, expected in sources.items():
            if part == Path("episode.json"):
                continue
            dest = copy / part
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(home / part, dest, follow_symlinks=False)
            need(
                not dest.is_symlink() and digest(dest) == expected,
                "A source file changed during the copy",
            )
        write(copy / "episode.json", body)
        need(_snapshot(home) == sources, "The original edit changed while copying")
        unused()
        copy.rename(target)
    return episode.parent.name + "@" + name


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--episode", required=True, help="Source named edit, e.g. habakkuk@short")
    p.add_argument("--name", required=True, help="New edit name")
    p.add_argument("--layer", required=True, help="Parent stem module name")
    p.add_argument("--level", required=True, type=float, help="Target LUFS before ducking")
    p.add_argument("--duck", required=True, type=float, help="Maximum voice ducking in dB")
    args = p.parse_args(argv)
    try:
        name = create(Episode(args.episode), args.name, args.layer, args.level, args.duck)
    except (ValueError, OSError, TypeError, KeyError) as exc:
        p.error(str(exc))
    print("Copied the edit. To audition the new layer, run")
    print(f"python -m studio --episode {name} mix")


if __name__ == "__main__":
    main()
