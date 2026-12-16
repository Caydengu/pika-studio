"""Check the local reading paths and file names used by this edition, also in a GitHub source ZIP."""

from collections import Counter
from functools import lru_cache
import re
from urllib.parse import unquote, urlsplit

from studio.collection import validate
from studio.project import ROOT, read


@lru_cache
def _anchors(path):
    """Simple ATX headings used in the guide, including repeated titles."""
    text = path.read_text(encoding="utf-8")
    found = set(re.findall(r'(?:name|id)="([^"]+)"', text))
    seen = Counter()
    for title in re.findall(r"^#+ +(.+?)\s*$", text, re.M):
        title = re.sub(r"\[(.*?)\]\(.*?\)", r"\1", title.lower())
        stem = re.sub(r"[^\w\- ]", "", title).replace(" ", "-")
        found.add(stem if not seen[stem] else f"{stem}-{seen[stem]}")
        seen[stem] += 1
    return found


def _local(page, link):
    u = urlsplit(link)
    where = (page.parent / unquote(u.path) if u.path else page).resolve()
    assert where.is_relative_to(ROOT) and where.exists(), (page, link)
    if where.suffix == ".md" and u.fragment:
        assert unquote(u.fragment) in _anchors(where), (page, link)


def _links(page):
    fence = False
    for line in page.read_text(encoding="utf-8").splitlines():
        if line.startswith(chr(96) * 3):
            fence = not fence
        elif not fence:
            yield from re.findall(r"\]\(([^\s\)]*)\)", line)


def test_reading_paths_and_release_links():
    plan = validate(read(ROOT / "episodes/habakkuk/art/collection.json"))
    names = {name for name, _ in plan["files"]} | {"Pika-Studio.html"}
    prefix = f"https://github.com/{plan['repository']}/releases/download/{plan['tag']}/"
    final = ROOT / "episodes/habakkuk/edits/breath/SHA256SUMS"
    final_names = {row.split("  ", 1)[1] for row in final.read_text().splitlines()}
    final_prefix = f"https://github.com/{plan['repository']}/releases/download/habakkuk-v2/"
    main = ROOT / "README.md"
    for _, link, _ in plan["resources"]:
        _local(main, link)
    pages = [main]
    for folder in [
        "docs",
        "research",
        "review",
        "examples",
        "assets",
        "episodes/greenwich",
        "episodes/habakkuk",
    ]:
        pages.extend((ROOT / folder).rglob("*.md"))
    for page in pages:
        for link in _links(page):
            if link.startswith(prefix):
                assert link.removeprefix(prefix) in names, (page, link)
            elif link.startswith(final_prefix):
                assert link.removeprefix(final_prefix) in final_names, (page, link)
            elif not urlsplit(link).scheme:
                _local(page, link)
