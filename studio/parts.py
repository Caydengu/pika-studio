"""Transfer a large scene ZIP in byte ranges. Verify the whole file before use."""

import argparse
import hashlib
from contextlib import contextmanager
import os
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
from zipfile import BadZipFile

from .archive import inspect_archive
from .project import digest, need

BUFFER = 2**22
SIZE = 1875 * 2**20


def _file(path):
    need(
        path.is_file() and not path.is_symlink() and path.stat().st_size > 0,
        f"Need a regular file: {path}",
    )


def _new(path):
    need(not path.exists() and not path.is_symlink(), f"{path} already exists")


def _ranges(directory, name):
    pattern = re.compile(re.escape(name) + r"\.\d{3}$", re.ASCII)
    return sorted(p for p in directory.iterdir() if pattern.fullmatch(p.name))


def _copy(src, dst, h, amount=None):
    total = 0
    while amount is None or total < amount:
        buf = src.read(BUFFER if amount is None else min(BUFFER, amount - total))
        if not buf:
            break
        dst.write(buf)
        h.update(buf)
        total += len(buf)
    return total


def split(path, directory, size=SIZE):
    """Split an already verified ZIP. The resulting parts can be concatenated anywhere."""
    path, directory = Path(path), Path(directory)
    _file(path)
    need(path.suffix == ".zip", "Choose a .zip archive")
    need(type(size) is int and 0 < size < 2**31, "Use a part size below 2 GiB")
    length = path.stat().st_size
    n = (length + size - 1) // size
    need(2 <= n <= 999, "Use from two through 999 parts")
    directory.mkdir(parents=True, exist_ok=True)
    need(not _ranges(directory, path.name), "Parts already exist for this archive")
    before = digest(path)
    inspect_archive(path)
    h = hashlib.sha256()
    results = []
    with TemporaryDirectory(dir=directory) as tmp, path.open("rb") as src:
        with _publish_group() as group:
            for i in range(n):
                target = directory / f"{path.name}.{i + 1:03d}"
                stage = Path(tmp) / target.name
                with stage.open("xb") as dst:
                    need(
                        _copy(src, dst, h, size) == min(size, length - size * i), "Truncated source ZIP"
                    )
                results.append((stage, target))
            need(not src.read(1) and h.hexdigest() == before == digest(path), "Source ZIP changed")
            for stage, target in results:
                group(stage, target)
    return [x[1] for x in results]


@contextmanager
def _publish_group():
    linked = []

    def expose(stage, target):
        os.link(stage, target)
        linked.append((stage, target))

    try:
        yield expose
    except BaseException:
        for stage, target in linked:
            if not target.is_symlink() and target.exists() and os.path.samefile(stage, target):
                target.unlink()
        raise


def join(first, expected):
    """Reassemble in the download folder. Use the full digest of the original ZIP."""
    first = Path(first)
    need(bool(re.fullmatch("[a-fA-F0-9]{64}", expected)), "Provide the full ZIP SHA-256")
    need(first.name.endswith(".zip.001"), "Choose the first part ending in .zip.001")
    target = first.with_suffix("")
    _new(target)
    parts = _ranges(target.parent, target.name)
    need(len(parts) >= 2, "Place the other parts beside the first one")
    h = hashlib.sha256()
    with TemporaryDirectory(dir=target.parent) as tmp:
        stage = Path(tmp) / target.name
        with stage.open("xb") as dst:
            for i, path in enumerate(parts, 1):
                need(path.name == f"{target.name}.{i:03d}", f"Missing part {i:03d}")
                _file(path)
                with path.open("rb") as src:
                    _copy(src, dst, h)
        need(h.hexdigest() == expected.lower(), "ZIP digest mismatch. Verify the parts in order.")
        inspect_archive(stage)
        os.link(stage, target)
    return target


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(required=True, dest="mode")
    make = sub.add_parser("split")
    make.add_argument("archive", type=Path)
    make.add_argument("directory", type=Path)
    copy = sub.add_parser("join")
    copy.add_argument("first", type=Path)
    copy.add_argument("sha256", help="Full digest of the complete ZIP from the release")
    args = parser.parse_args()
    if args.mode == "split":
        files = split(args.archive, args.directory)
        print(f"Full ZIP: {digest(args.archive)}  {args.archive.name}")
    else:
        files = [join(args.first, args.sha256)]
    for path in files:
        print(f"{digest(path)}  {path.name}")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, BadZipFile) as exc:
        sys.exit(f"Pika · {exc}")
