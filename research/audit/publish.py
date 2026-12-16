"""Build the optional offline reading edition. The production tools need no Markdown dependency."""

from argparse import ArgumentParser
from base64 import b64decode, b64encode
from collections import Counter, defaultdict
from hashlib import sha256
from html import escape as esc
from io import BytesIO
import json
from pathlib import Path
import re
from urllib.parse import quote, unquote, urlparse

from . import inventory

BASE = inventory.BASE
ROOT = BASE.parents[1]
REMOTE = "https://github.com/Caydengu/pika-studio/blob/production/history-stack/"
DOCS = """HISTORY START DIRECTION BOARD CATALOGUE ARCHIVE_DESK ARCHIVE PHOTO_MATCH MATERIAL_CHECK LINEAR
WATER_FIT READ_BUDGET CUT_SHEET CHECKED_PICTURE OTIO RETENTION SCREENING MIXROOM TYPEPROOF GLINTS"""
NOTES = """DIRECTION CRAFT SUTRO WORKFLOWS OPENMONTAGE HUASHU MOTION PEOPLE"""
CHAPTERS = """README POSTS REPOSITORIES CYRIL WORKFLOW REALISM CAMERAS ARCHIVES SOUND MOTION SIGNAL
CHANNELS DISCOVERY ALTERNATIVES TOOLS"""


def read(file):
    return json.loads((BASE / file).read_text(encoding="utf8"))


def documents():
    result = {}
    for group, folder, labels in [
        ("Studies", BASE, CHAPTERS.split()),
        ("Workflow", ROOT / "docs", DOCS.split()),
        ("Pilot notes", ROOT / "research", NOTES.split()),
        (
            "Channels",
            ROOT / "research/channels",
            [p.stem for p in sorted((ROOT / "research/channels").glob("*.md"))],
        ),
    ]:
        for item in labels:
            p = folder / (item + ".md")
            if not p.is_file():
                raise ValueError(f"Missing chapter {item}")
            result[p] = group
    return result


def _id(path):
    return "read-" + path.parent.name.lower() + "-" + path.stem.lower().replace("_", "-")


def slug(text):
    return re.sub(r"[^\w -]", "", text.strip().lower()).replace(" ", "-")


def target(path, href, docs):
    parts = urlparse(href)
    if parts.scheme or parts.netloc:
        if parts.scheme in {"http", "https"} and parts.netloc:
            return href
        return "#library"
    ref = (path.parent / unquote(parts.path)).resolve() if parts.path else path
    if not ref.is_relative_to(ROOT):
        raise ValueError(f"Out of bounds reference in {path.name}")
    if ref in docs:
        return "#" + _id(ref) + ("--" + unquote(parts.fragment) if parts.fragment else "")
    if ref.is_dir():
        root = REMOTE.replace("/blob/", "/tree/")
    else:
        root = REMOTE
    return (
        root
        + quote(ref.relative_to(ROOT).as_posix(), safe="/@")
        + ("#" + parts.fragment if parts.fragment else "")
    )


def chapter(path, source, docs):
    from markdown_it import MarkdownIt

    parser = MarkdownIt("commonmark", {"html": False}).enable(["table", "strikethrough"])
    tokens = parser.parse(source)
    ids = Counter()
    for i, t in enumerate(tokens):
        if t.type == "heading_open":
            words = "".join(
                u.content for u in tokens[i + 1].children if u.type in {"text", "code_inline"}
            )
            base = slug(words)
            suffix = "-" + str(ids[base]) if ids[base] else ""
            ids[base] += 1
            t.attrSet("id", _id(path) + "--" + base + suffix)
        for u in t.children or []:
            if u.type == "link_open":
                href = target(path, u.attrGet("href"), docs)
                u.attrSet("href", href)
                if href.startswith("http"):
                    u.attrSet("rel", "noreferrer noopener")
                    u.attrSet("target", "_blank")
            if u.type == "image":
                u.type = "text"
                u.content = "[Illustration in the source document · " + u.content + "]"
                u.children = []
    text = parser.renderer.render(tokens, parser.options, {})
    text = text.replace("<table>", '<div class="matrix" tabindex="0"><table>').replace(
        "</table>", "</table></div>"
    )
    return text


def library():
    docs = documents()
    links = []
    articles = []
    for path, group in docs.items():
        key = _id(path)
        source = path.read_text(encoding="utf8")
        h = chapter(path, source, docs)
        title = esc(re.sub(r"[#*`]+", "", source.splitlines()[0]).strip())
        remote = REMOTE + path.relative_to(ROOT).as_posix()
        links.append(
            f'<a class="paperlink" data-group="{group}" href="#{key}"><span>{group}</span>{title}</a>'
        )
        articles.append(
            f'<article class="paper" id="{key}" hidden><p class="by">{group} &nbsp; / &nbsp; '
            f'<a target="_blank" rel="noopener noreferrer" href="{remote}">{esc(path.name)} ↗</a></p>'
            f'{h}<p class="end"><a href="#library">Back to all chapters ↑</a></p></article>'
        )
    joined = "\n".join(articles)
    ids = set(re.findall(' id="([^"]+)"', joined))
    broken = set(re.findall(' href="#(read-[^"]+)"', joined)) - ids
    if broken:
        raise ValueError("Fix chapter anchors " + str(sorted(broken)))
    return "".join(links), joined


def samples(folder):
    """Read only trusted, checked sample JPEGs already embedded in a local review."""
    if folder is None:
        note = read("plates/source.json")
        if note["master"] != read("pilot.json")["picture"]["movie_sha256"]:
            raise ValueError("Check the master for the saved frames")
        result = {}
        for frame in (486, 487, 699, 700, 1083, 1084):
            data = (BASE / "plates" / f"f{frame}.jpg").read_bytes()
            if sha256(data).hexdigest() != note["frames"][str(frame)]:
                raise ValueError(f"Check saved frame {frame}")
            result[frame] = b64encode(data).decode("ascii")
        return result
    from PIL import Image

    folder = Path(folder)
    expected = {
        "index.html",
        "review.json",
        "Story.html",
        "Type-270.html",
        "Type-360.html",
        "Light.html",
        "Light.json",
        "Retention.html",
        "Cut-Review.html",
    }
    lines = (folder / "SHA256SUMS").read_text(encoding="ascii").splitlines()
    records = dict()
    for line in lines:
        checksum, space, name = line.partition("  ")
        if not (
            space and name in expected and name not in records and re.fullmatch("[0-9a-f]{64}", checksum)
        ):
            raise ValueError("Check the review inventory")
        records[name] = checksum
    if records.keys() != expected:
        raise ValueError("Incomplete review")
    for name, checksum in records.items():
        f = folder / name
        if not f.is_file() or f.is_symlink() or sha256(f.read_bytes()).hexdigest() != checksum:
            raise ValueError(f"Changed review file {name}")
    data = read("pilot.json")
    if json.loads((folder / "review.json").read_text(encoding="utf8")) != data:
        raise ValueError("Use the matching master review")
    sheet = (folder / "Cut-Review.html").read_text(encoding="utf8")
    if data["picture"]["movie_sha256"] not in sheet:
        raise ValueError("Different master")
    captured = {}
    for frame in (486, 487, 699, 700, 1083, 1084):
        hit = re.search(
            rf'data-frame="{frame}">[^<]*<div[^\n]+\n<button[^\n]+\n<img src="data:image/jpeg;base64,([A-Za-z0-9+/=]+)"',
            sheet,
        )
        if not hit:
            raise ValueError(f"Missing frame {frame}")
        with Image.open(BytesIO(b64decode(hit[1], validate=True))) as im:
            if im.size != (432, 768) or im.format != "JPEG":
                raise ValueError("Choose the checked portrait master")
            im.load()
        captured[frame] = hit[1]
    return captured


def payload():
    data = inventory.inputs()
    inventory.validate(**data)
    files = defaultdict(list)
    for f in data["files"]:
        files[f["repo"].lower()].append({k: f[k] for k in ("repo", "commit", "path", "oid", "lines")})
    extra = read("additional.json")["entries"]
    for row in data["entries"] + extra:
        row["files"] = files.pop(row["name"].lower())
    if set(files) != {"caydengu/pika-studio"}:
        raise ValueError("Reconcile additional studies")
    for row in data["entries"] + extra + data["posts"]:
        row["study"] = "#" + _id((BASE / row["detail"]).resolve())
    return dict(
        entries=data["entries"],
        other=extra,
        posts=data["posts"],
        pilot=read("pilot.json"),
        sequence={k: read("signals.json")["sources"][k]["views"] for k in ("final", "sutro")},
        line=read("../../examples/match_cut/runway.json"),
    )


def build(review=None):
    links, articles = library()
    pictures = samples(review)
    data = payload()
    data["pictures"] = pictures
    raw = json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    raw = raw.replace("&", "\\u0026").replace("<", "\\u003c").replace(">", "\\u003e")
    shot = ROOT / "review/plates/atlantic.jpg"
    primary = (BASE / "reader.html.in").read_text(encoding="utf8")
    keys = dict(
        DATA=raw,
        NOTES=articles,
        CHAPTERS=links,
        COVER=b64encode(shot.read_bytes()).decode("ascii"),
        STYLE=(BASE / "reader.css").read_text(encoding="utf8"),
        SCRIPT=(BASE / "reader.js").read_text(encoding="utf8"),
        REPO=REMOTE.replace("/blob/", "/tree/").rstrip("/"),
        REVIEW='<a class="jump" href="Review/index.html">Open pilot review ↗</a>'
        if review is not None
        else "",
    )
    return re.sub(r"@@([A-Z]+)@@", lambda m: keys[m[1]], primary)


def write(path, text):
    if path.suffix.lower() != ".html":
        raise ValueError("Use a new HTML output")
    with path.open("x", encoding="utf8") as stream:
        stream.write(text)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument(
        "--with-review",
        action="store_true",
        help="Read an adjacent Review folder with matching checksums",
    )
    options = parser.parse_args()
    write(options.out, build(options.out.parent / "Review" if options.with_review else None))


if __name__ == "__main__":
    main()
