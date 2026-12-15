"""Make a portable cover editor with local fonts, live crop checks and an optional checked print."""

import argparse
from base64 import b64encode
from hashlib import sha256
from html import escape
import json
import os
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from .print_export import _scan
from .project import ROOT, digest, need, read
from .screening import FONT, OFL, _safe

SCHEMA = "pika-cover-v1"
TEMPLATE = Path(__file__).with_suffix(".html")
SERIF = FONT.parent / "source-serif/SourceSerif4.ttf"
LICENCE = SERIF.with_name("OFL.txt")
DEFAULT = ROOT / "episodes/habakkuk/art/cover.json"


def validate(data):
    need(
        isinstance(data, dict)
        and set(data) == {"schema", "context", "headline", "font", "top", "scale"}
        and data["schema"] == SCHEMA
        and data["font"] in ("Sans", "Serif"),
        "Use a cover layout",
    )
    need(
        type(data["top"]) is int
        and 300 <= data["top"] <= 1380
        and type(data["scale"]) is int
        and 120 <= data["scale"] <= 214,
        "Choose a position and cover type size in range",
    )
    need(isinstance(data["headline"], list) and len(data["headline"]) == 2, "Use two headline lines")
    for txt in [data["context"], *data["headline"]]:
        need(
            isinstance(txt, str) and 0 < len(txt) <= 32 and txt.strip() == txt and txt.isprintable(),
            "Use up to 32 visible characters on each line",
        )
    return data


def print_info(path):
    """Keep captions, provenance and local path information out of embedded pixels."""
    need(
        path.is_file() and path.suffix.lower() == ".png" and not path.is_symlink(),
        "Use the PNG from studio.prints",
    )
    info = read(path.with_suffix(".json"))
    data, dropped = _scan(path)
    w, h = data["size"]
    need(dropped == 0, "Use a print without metadata")
    need(w * 16 == h * 9 and 270 <= w <= 4320, "Use a 9:16 print between 270 and 4320 pixels wide")
    record = info["print"]
    need(
        info["schema"] == "pika-print-v1"
        and list(data["size"]) == record["size"] == info["view"]["size"]
        and data["bits"] == record["bits"] == 16
        and record["idat_sha256"] == data["idat_sha256"]
        and digest(path) == record["sha256"],
        "Print differs from its receipt",
    )
    return dict(width=w, height=h, sha256=record["sha256"])


def page(settings, image):
    sample = TEMPLATE.read_text(encoding="utf-8")
    names = {
        "@@LAYOUT@@": _safe(dict(layout=validate(settings), image=image)),
        "@@SANS@@": b64encode(FONT.read_bytes()).decode("ascii"),
        "@@SERIF@@": b64encode(SERIF.read_bytes()).decode("ascii"),
        "@@OFL@@": escape(OFL.read_text(encoding="utf-8")),
        "@@OFS@@": escape(LICENCE.read_text(encoding="utf-8")),
    }
    marker = "@@MEDIA@@"
    need(all(sample.count(k) == 1 for k in [*names, marker]), "Check the cover template")
    terms = re.compile("|".join(map(re.escape, names)))
    return [terms.sub(lambda m: names[m.group()], q).encode("utf-8") for q in sample.split(marker)]


def export(target, *, layout=DEFAULT, still=None):
    out = Path(target).absolute()
    need(
        out.suffix.lower() == ".html" and not out.exists() and not out.is_symlink(),
        "Choose a new HTML file",
    )
    settings = validate(read(layout))
    if still is not None:
        still = Path(still)
    info = print_info(still) if still else None
    before = {p: digest(p) for p in (TEMPLATE, FONT, OFL, SERIF, LICENCE, Path(layout))}
    start, end = page(settings, info)
    out.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="cover-", dir=out.parent) as tmp:
        dest = Path(tmp) / "index.html"
        with dest.open("xb") as f:
            f.write(start)
            if still:
                check = sha256()
                with still.open("rb") as src:
                    while part := src.read(3 * 1024 * 1024):
                        check.update(part)
                        f.write(b64encode(part))
                need(
                    check.hexdigest() == info["sha256"] and print_info(still) == info,
                    "Artwork changed during export",
                )
            f.write(end)
        need(
            settings == read(layout) and all(digest(p) == h for p, h in before.items()),
            "Type or settings changed during export",
        )
        os.link(dest, out)
    return dict(sha256=digest(out), print=info, layout=settings, bytes=out.stat().st_size)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--layout", type=Path, default=DEFAULT)
    p.add_argument("--still", type=Path, help="A 9:16 PNG from studio.prints with a sibling receipt")
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args(argv)
    try:
        print(json.dumps(export(args.out, layout=args.layout, still=args.still), indent=2))
    except (ValueError, OSError, TypeError, KeyError, RuntimeError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
