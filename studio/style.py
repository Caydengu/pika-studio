"""House typography at a reference picture width. Roles travel with the cut."""

import re

from .project import ROOT, read, need, fingerprint

PATH = ROOT / "assets/styles/documentary.json"
STYLE = read(PATH)
WIDTH = STYLE["reference_width"]
CAPTION = STYLE["caption"]
LABEL = STYLE["label"]
MEASURE = STYLE["measurement"]


def colour(value):
    """Hex is authored in RGB. OpenCV buffers are BGR."""
    need(
        isinstance(value, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", value),
        "Use a six-digit RGB colour",
    )
    return tuple(bytes.fromhex(value[1:])[::-1])


def role_hashes(captions, graphics):
    names = (["caption"] if captions else []) + (["label", "measurement"] if graphics else [])
    if not names:
        return {}
    current = read(PATH)
    need(
        WIDTH == current["reference_width"] == 1080,
        "Edit the role values at a 1080 pixel reference width",
    )
    need(
        all(current.get(name) == STYLE[name] for name in names), "House style changed. Restart this cut."
    )
    return {k: fingerprint([WIDTH, STYLE[k]]) for k in names}
