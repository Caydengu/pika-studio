"""Make a portable RGB(A) Blender print without changing any compressed picture bytes."""

import argparse
from binascii import crc32
from hashlib import sha256
import json
import os
from pathlib import Path
from struct import unpack
from tempfile import NamedTemporaryFile

from PIL import Image

from .project import digest, need

HEADER = b"\x89PNG\r\n\x1a\n"
KEEP = {
    b"IHDR",
    b"IDAT",
    b"IEND",
    b"pHYs",
    b"sRGB",
    b"gAMA",
    b"cHRM",
    b"sBIT",
    b"tRNS",
    b"bKGD",
    b"oFFs",
}
SKIP = {b"tEXt", b"zTXt", b"iTXt", b"eXIf", b"tIME"}


def _scan(source, output=None):
    """Validate the input framing. Keep color and channel semantics intact."""
    pixels = sha256()
    dropped = 0
    size = None
    with source.open("rb") as f:
        need(f.read(8) == HEADER, "Missing PNG header")
        if output is not None:
            output.write(HEADER)
        while True:
            head = f.read(8)
            need(len(head) == 8, "Truncated PNG")
            n, chunk = unpack(">I4s", head)
            need(chunk in KEEP | SKIP, f"Unexpected {chunk!r}. Check the color profile and export type.")
            need(n <= 64 * 1024 * 1024, "Unexpectedly large print chunk")
            raw = f.read(n)
            tail = f.read(4)
            need(
                len(raw) == n
                and len(tail) == 4
                and crc32(raw, crc32(chunk)) == int.from_bytes(tail, "big"),
                "Check PNG integrity",
            )
            if size is None:
                need(
                    chunk == b"IHDR" and n == 13 and raw[8] in (8, 16) and raw[9] in (2, 6),
                    "Use an RGB or RGBA print",
                )
                size = unpack(">II", raw[:8])
                depth = raw[8]
            else:
                need(chunk != b"IHDR", "Duplicate PNG header")
            if chunk == b"IDAT":
                pixels.update(raw)
            if chunk in SKIP:
                dropped += 1
            elif output is not None:
                output.write(head)
                output.write(raw)
                output.write(tail)
            if chunk == b"IEND":
                need(n == 0 and not f.read(1), "Trailing data after print")
                break
    return dict(size=size, bits=depth, idat_sha256=pixels.hexdigest()), dropped


def export(source, destination):
    src, dst = map(Path, (source, destination))
    need(
        src.is_file() and not src.is_symlink() and dst.suffix.lower() == ".png",
        "Choose a regular print and PNG destination",
    )
    need(not dst.exists() and not dst.is_symlink(), "Choose an unused print name")
    dst.parent.mkdir(parents=True, exist_ok=True)
    before = digest(src)
    with NamedTemporaryFile(dir=dst.parent, suffix=".png") as f:
        data, dropped = _scan(src, f)
        f.flush()
        tmp = Path(f.name)
        need(_scan(tmp) == (data, 0) and digest(src) == before, "Print changed during export")
        with Image.open(tmp) as im:
            im.load()
            need(im.size == data["size"], "Print dimensions changed")
        os.link(tmp, dst)
    return dict(file=dst.name, sha256=digest(dst), source_sha256=before, removed=dropped, **data)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("source", type=Path)
    cli.add_argument("output", type=Path)
    a = cli.parse_args()
    try:
        print(json.dumps(export(a.source, a.output), indent=2))
    except (OSError, ValueError) as exc:
        cli.error(str(exc))


if __name__ == "__main__":
    main()
