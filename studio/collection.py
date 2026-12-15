"""Build a small, offline illustrated index for a folder of finished films and assets."""

import argparse
from base64 import b64encode
from hashlib import sha256
from html import escape
from io import BytesIO
import json
import math
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

from PIL import Image

from .cover import FONT, LICENCE, OFL, SERIF
from .parts import SIZE
from .project import digest, executable, need, read
from .screening import _safe

TEMPLATE = Path(__file__).with_suffix(".html")
# Allow only literal, portable file names in relative links and release links.
FILENAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,167}\.[A-Za-z0-9]{1,8}\Z")
IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,75}\Z")


def _plain(s):
    return isinstance(s, str) and 0 < len(s) <= 600 and s == s.strip() and s.isprintable()


def validate(plan):
    keys = {
        "title",
        "kicker",
        "intro",
        "hero",
        "repository",
        "tag",
        "films",
        "stills",
        "links",
        "resources",
        "files",
    }
    need(isinstance(plan, dict) and set(plan) == keys, "Check collection fields")
    need(
        all(_plain(plan[k]) for k in ("title", "kicker", "intro", "repository", "tag")),
        "Check collection copy",
    )
    path = plan["repository"].split("/")
    need(
        len(path) == 2 and all(IDENTIFIER.fullmatch(x) for x in [*path, plan["tag"]]),
        "Check repository and tag",
    )
    for key in ("films", "stills", "links", "resources", "files"):
        need(isinstance(plan[key], list) and plan[key], "Need " + key)
    files = {}
    for item in plan["files"]:
        need(
            isinstance(item, list) and len(item) == 2 and all(_plain(x) for x in item), "Check file list"
        )
        name, group = item
        need(
            FILENAME.fullmatch(name) and not name.endswith(".") and ".." not in name,
            "Use a plain file name",
        )
        need(name.lower() not in files, "Duplicate file name")
        files[name.lower()] = name

    def file(name, extensions):
        need(
            _plain(name) and files.get(name.lower()) == name and name.endswith(extensions),
            "Missing or incompatible file",
        )

    file(plan["hero"], (".png", ".jpg"))
    for kind in ("films", "stills", "links", "resources"):
        for row in plan[kind]:
            need(
                isinstance(row, list)
                and len(row) == {"films": 5, "stills": 2, "links": 2, "resources": 3}[kind],
                "Check " + kind,
            )
            title, target, *extra = row
            need(all(_plain(s) for s in (title, target)), "Check caption or target")
            if kind == "films":
                file(target, ".mp4")
                note, at, focus = extra
                need(type(focus) is int and 0 <= focus <= 100, "Set poster focus from zero through 100")
                need(
                    _plain(note) and type(at) in (float, int) and 0 <= at < 86400,
                    "Check film and poster time",
                )
            elif kind == "stills":
                file(target, (".jpg", ".png"))
            elif kind == "links":
                file(target, "")
            else:
                need(
                    _plain(extra[0])
                    and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9./_-]*(?:#[a-z0-9_-]+)?", target)
                    and ".." not in target,
                    "Check reading link",
                )
    for kind in ("films", "stills"):
        need(len({r[1] for r in plan[kind]}) == len(plan[kind]), "Duplicate picture or film")
    return plan


def _state(p):
    stat = p.stat()
    return (stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns)


def inspect(p, *, part_size=SIZE):
    """Hash a file once, retaining the hashes for any release-sized pieces."""
    need(p.is_file() and not p.is_symlink(), f"Expected regular file {p.name}")
    before = _state(p)
    size = before[2]
    need(0 < size <= 999 * part_size, "Check file size")
    count = math.ceil(size / part_size)
    need(count == 1 or p.suffix == ".zip", "Use a ZIP for large assets")
    parts = []
    h = sha256()
    with p.open("rb") as f:
        for i in range(count):
            amount = min(size - i * part_size, part_size)
            left = amount
            piece = sha256() if count > 1 else None
            while left:
                block = f.read(min(4 * 1024**2, left))
                need(block, "Early end of input")
                h.update(block)
                if piece is not None:
                    piece.update(block)
                left -= len(block)
            if piece is not None:
                parts.append(dict(name=f"{p.name}.{i + 1:03d}", size=amount, sha256=piece.hexdigest()))
        need(not f.read(1) and _state(p) == before, "Asset changed while hashing")
    return dict(name=p.name, sha256=h.hexdigest(), size=size, parts=parts)


def _image(path, width, at=None):
    if at is None:
        with Image.open(path) as src:
            need(src.format in {"PNG", "JPEG"}, "Choose a PNG or JPEG still")
            im = src.convert("RGB")
    else:
        # Restrict inputs to local MP4 files, with a single decoded preview frame.
        job = subprocess.run(
            [
                executable("ffmpeg"),
                "-v",
                "error",
                "-nostdin",
                "-protocol_whitelist",
                "file",
                "-ss",
                str(at),
                "-f",
                "mov",
                "-i",
                str(path.resolve()),
                "-frames:v",
                "1",
                "-vf",
                f"scale={width}:-2:flags=lanczos",
                "-f",
                "image2pipe",
                "-vcodec",
                "png",
                "-",
            ],
            capture_output=True,
            timeout=60,
        )
        need(job.returncode == 0 and job.stdout, f"No frame at {at} in {path.name}")
        with Image.open(BytesIO(job.stdout)) as src:
            im = src.convert("RGB")
    im.thumbnail((width, width * 2), Image.Resampling.LANCZOS)
    out = BytesIO()
    im.save(out, format="JPEG", quality=91, subsampling=0, optimize=True)
    return "data:image/jpeg;base64," + b64encode(out.getvalue()).decode("ascii")


def compare(records, remote):
    """Compare only this collection's selected files with recorded release receipts."""
    seen = set()
    for row in records:
        for piece in row["parts"] or [row]:
            name = piece["name"]
            need(name not in seen, "Conflicting part name")
            seen.add(name)
            if remote is not None:
                need(
                    isinstance(remote, dict) and remote.get(name) == piece["sha256"],
                    "No matching digest for " + name,
                )
    return seen


def render(data):
    values = {
        "@@SANS@@": b64encode(FONT.read_bytes()).decode("ascii"),
        "@@SERIF@@": b64encode(SERIF.read_bytes()).decode("ascii"),
        "@@OFL@@": escape(OFL.read_text(encoding="utf-8")),
        "@@OFS@@": escape(LICENCE.read_text(encoding="utf-8")),
        "@@TITLE@@": escape(data["title"]),
        "@@PAYLOAD@@": _safe(data),
    }
    raw = TEMPLATE.read_text(encoding="utf-8")
    need(all(raw.count(k) == 1 for k in values), "Check collection template")
    return re.sub("|".join(map(re.escape, values)), lambda m: values[m.group()], raw)


def export(plan, directory, out, remote=None):
    plan = validate(plan)
    root = Path(directory).absolute()
    out = Path(out).absolute()
    need(root.is_dir(), "Choose a delivery folder")
    need(
        out.suffix == ".html" and not out.exists() and not out.is_symlink(),
        "Choose a fresh HTML destination",
    )
    assets = [root / name for name, _ in plan["files"]]
    sources = [*assets, TEMPLATE, FONT, OFL, SERIF, LICENCE]
    start = {f: _state(f) for f in sources}
    records = [
        inspect(path) | {"group": group} for path, (_, group) in zip(assets, plan["files"], strict=True)
    ]
    names = compare(records, remote)
    need(all(k in names for _, k in plan["links"]), "Link to split files from the file list")
    images = {plan["hero"]: _image(root / plan["hero"], 2080)}
    for _, name in plan["stills"]:
        if name not in images:
            images[name] = _image(root / name, 780)
    for _, name, _, at, _ in plan["films"][1:]:
        images[name] = _image(root / name, 720, at)
    content = render(plan | dict(files=records, images=images, matched=remote is not None))
    out.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out.parent) as tmp:
        dest = Path(tmp) / "collection.html"
        dest.write_text(content, encoding="utf-8", newline="\n")
        result = dict(
            sha256=digest(dest),
            files=len(records),
            release_files=len(names),
            bytes=dest.stat().st_size,
            matched=remote is not None,
        )
        need(all(_state(path) == s for path, s in start.items()), "Source changed during export")
        os.link(dest, out)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument(
        "--receipts", type=Path, help="JSON object of release file names and hexadecimal SHA-256 digests"
    )
    args = parser.parse_args(argv)
    try:
        receipts = read(args.receipts) if args.receipts is not None else None
        if args.receipts is not None:
            need(isinstance(receipts, dict), "Supply a receipt object")
        result = export(read(args.plan), args.directory, args.out, receipts)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
