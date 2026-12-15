"""Check the printed guide's text, navigation and local link targets."""

from pathlib import Path
import re
import sys

from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[2]
BASE = "https://github.com/Caydengu/pika-studio/blob/main/"


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def check(file):
    reader = PdfReader(file, strict=True)
    pages = reader.pages
    require(len(pages) == len(reader.outline) == 16, "Check page count")
    keys = {p.indirect_reference.idnum for p in pages}
    local = links = art = 0
    targets = set()
    bodies = []
    for i, page in enumerate(pages):
        require(reader.get_destination_page_number(reader.outline[i]) == i, f"Outline {i + 1}")
        require(tuple(page.mediabox) == (0, 0, 720, 900), f"Paper size on page {i + 1}")
        body = page.extract_text()
        require(len(body) > 100 and "\ufffd" not in body and "\x00" not in body, f"Text on page {i + 1}")
        bodies.append(body)
        art += len(page["/Resources"].get("/XObject", {}))
        for r in page["/Annots"]:
            item = r.get_object()
            require(item["/Subtype"] == "/Link", "Only link annotations expected")
            a, b, c, d = item["/Rect"]
            require(0 <= a < c <= 720 and 0 <= b < d <= 900, f"Link box on page {i + 1}")
            if "/Dest" in item:
                require(item["/Dest"][0].idnum in keys, f"Page jump on {i + 1}")
                local += 1
                continue
            action = item["/A"]
            require(action["/S"] == "/URI" and action["/URI"].startswith("https://"), "Expected HTTPS")
            href = action["/URI"]
            links += 1
            targets.add(href)
            if href.startswith(BASE):
                name, _, anchor = href[len(BASE) :].partition("#")
                source = (ROOT / name).resolve()
                require(source.is_relative_to(ROOT) and source.is_file(), name)
                if anchor:
                    headers = re.findall(r"^#+ (.*)$", source.read_text(encoding="utf8"), re.M)
                    require(
                        any(
                            re.sub(r"[^a-z0-9 -]", "", h.lower()).replace(" ", "-") == anchor
                            for h in headers
                        ),
                        href,
                    )
    for page, phrase in [
        (4, "80-G-2411"),
        (6, "15.83 s"),
        (8, "27.83 s"),
        (12, "0.44 s"),
        (15, "examples/hatteras/brief.json"),
    ]:
        require(phrase in bodies[page - 1], f"Missing text on {page}")
    require((local, links, art) == (37, 40, 21), "Check the illustration and link counts")
    print(
        f"{len(pages)} pages, {art} pictures, {local} page jumps and {links} HTTPS links to {len(targets)} URLs"
    )


if __name__ == "__main__":
    check(Path(sys.argv[1]))
