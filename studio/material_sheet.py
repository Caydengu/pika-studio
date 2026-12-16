"""Package matched Cycles experiments as a stand-alone, lossless comparison."""

import argparse
from base64 import b64encode
from html import escape
from io import BytesIO
import json
from pathlib import Path
import re

from PIL import Image

from .cover import FONT, OFL, LICENCE, SERIF
from .print_export import _scan
from .project import ROOT, digest, read, need
from .renderer import fatal_render_message
from .screening import _safe

SITE = Path(__file__).with_suffix(".html")
STUDY = ROOT / "episodes/habakkuk/art/material_study.py"
COPY = STUDY.with_suffix(".json")
ID = re.compile(r"[a-z][a-z0-9_]{0,38}\Z")


def validate(notes):
    need(isinstance(notes, list) and 1 <= len(notes) <= 20, "Supply one to twenty comparisons")
    expected = set()
    seen = set()
    for entry in notes:
        need(isinstance(entry, list) and len(entry) == 7, "Check note fields")
        view, test, section, title, observe, change, centre = entry
        need(
            all(
                isinstance(x, str) and x.isprintable() and x.strip() == x and 0 < len(x) <= 480
                for x in entry[:6]
            ),
            "Check note copy",
        )
        need(
            ID.fullmatch(view) and ID.fullmatch(test) and test != "finished",
            "Check camera and test names",
        )
        need(
            isinstance(centre, list)
            and len(centre) == 2
            and all(type(n) is int and 0 <= n <= 100 for n in centre),
            "Choose a detail inside the picture",
        )
        pair = (view, test)
        need(pair not in seen, "Duplicate comparison")
        seen.add(pair)
        expected.update([view + "-finished", view + "-" + test])
    return expected


def check_log(path, rows):
    lines = path.read_bytes().splitlines()
    need(not any(fatal_render_message(line) for line in lines), "Recheck the render log for errors")
    found = {}
    for line in lines:
        if line.startswith(b"PIKA STUDY "):
            name, data = line[11:].decode("utf-8").split(" ", 1)
            need(name not in found, "Duplicate rendering")
            found[name] = json.loads(data)
    need(found == rows and found, "Keep the exact Blender log with this study")


def plate(p, record, size):
    need(
        p.is_file() and not p.is_symlink() and digest(p) == record.get("sha256"),
        "Check original plate " + p.name,
    )
    raw = BytesIO()
    meta, _ = _scan(p, raw)
    need(list(meta["size"]) == size and meta["bits"] == 16, "Check dimensions or bit depth")
    raw.seek(0)
    with Image.open(raw) as im:
        im.load()
        need(im.mode == "RGB", "Choose an RGB print")
    need(digest(p) == record["sha256"], "Changed plate")
    return "data:image/png;base64," + b64encode(raw.getvalue()).decode("ascii"), meta["idat_sha256"]


def assemble(src, folder, log, notes):
    expected = validate(notes)
    report = read(folder / "study.json")
    need(src.suffix == ".blend" and digest(src) == report["source_sha256"], "Use matching Blender file")
    need(report["script_sha256"] == digest(STUDY), "Choose the generator used for this study")
    views, rows = report["views"], report["renders"]
    need(set(views) == {item[0] for item in notes} and set(rows) == expected, "Incomplete study")
    check_log(log, rows)
    rendered = {}
    for name in sorted(expected):
        r = rows[name]
        view = r["view"]
        need(view in views and name == view + "-" + r["test"], "Wrong view")
        need(
            isinstance(r["changes"], list) and bool(r["changes"]) == (r["test"] != "finished"),
            "Missing treatment",
        )
        desc = views[view]
        need(
            desc["seed"] == 1943
            and desc["transform"] == "AgX"
            and desc["look"] == "AgX - Medium High Contrast",
            "Changed view settings",
        )
        need(desc["camera"]["matrix"][3:12:4] != [0, 0, 0], "Use the unparented print pose")
        rendered[name], r["portable_idat_sha256"] = plate(folder / (name + ".png"), r, desc["size"])
    for view, test, *_ in notes:
        orig = rows[view + "-finished"]["portable_idat_sha256"]
        need(orig != rows[view + "-" + test]["portable_idat_sha256"], "The same picture appeared twice")
    return report, rendered


def save(out, notes, report, images):
    need(
        out.suffix == ".html" and not out.is_symlink() and not out.exists(), "Choose an unused HTML file"
    )
    manifest = out.with_suffix(".json")
    need(not manifest.exists() and not manifest.is_symlink(), "Choose an unused JSON file")
    tags = {
        "FONT": b64encode(FONT.read_bytes()).decode("ascii"),
        "SERIF": b64encode(SERIF.read_bytes()).decode("ascii"),
        "LICENCE": escape(OFL.read_text() + "\n" + LICENCE.read_text()),
        "NOTES": _safe(notes),
        "RECORD": _safe(report),
        "PICTURES": _safe(images),
    }
    source = SITE.read_text(encoding="utf-8")
    need({t[2:-2] for t in re.findall(r"@@[A-Z]+@@", source)} == set(tags), "Unexpected template")
    page = re.sub(r"@@([A-Z]+)@@", lambda m: tags[m.group(1)], source)
    out.parent.mkdir(parents=True, exist_ok=True)
    with manifest.open("x", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False, allow_nan=False)
        f.write("\n")
    with out.open("x", encoding="utf-8") as f:
        f.write(page)
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("scene", type=Path)
    p.add_argument("folder", type=Path)
    p.add_argument("--log", type=Path, required=True)
    p.add_argument("--copy", type=Path, default=COPY)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    try:
        notes = read(args.copy)
        report, images = assemble(args.scene, args.folder, args.log, notes)
        print(save(args.out, notes, report, images))
    except (KeyError, ValueError, TypeError, OSError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
