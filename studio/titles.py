"""Typeset short editorial phrases. No speech recognition or word bouncing at render time."""

from dataclasses import dataclass
from functools import lru_cache
import re

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from .project import ROOT, read, need
from .cuecheck import check_guards
from .style import WIDTH, CAPTION, colour as bgr

FACE = ROOT / "assets/fonts/SourceSans3.ttf"


def normalized(text):
    return re.sub(r"[^a-z0-9]", "", text.casefold())


@dataclass(frozen=True)
class Cue:
    start: int
    end: int
    text: str


def load(ep):
    cues = [Cue(*row) for row in read(ep.home / "edit" / "captions.json")]
    previous = 0
    for cue in cues:
        need(
            type(cue.start) is int
            and type(cue.end) is int
            and previous <= cue.start < cue.end <= ep.total,
            f"Invalid caption boundary at {cue}",
        )
        need(cue.end - cue.start >= round(ep.fps * 0.50), f"Flashing caption at {cue}")
        need(
            1 <= len(cue.text.splitlines()) <= 2 and all(x.strip() for x in cue.text.splitlines()),
            f"Invalid line break {cue}",
        )
        need(
            len(cue.text.replace("\n", " ")) * ep.fps / (cue.end - cue.start) <= 28,
            f"Caption over 28 characters per second {cue}",
        )
        plate(cue.text, ep.width, ep.height)
        previous = cue.end
    spoken = " ".join(x["text"] for x in ep.lines)
    need(
        normalized(" ".join(c.text for c in cues)) == normalized(spoken),
        "Caption words differ from the approved display script",
    )
    check_guards(ep, cues)
    return cues


def timestamp(frame, fps):
    seconds, ms = divmod(round(frame * 1000 / fps), 1000)
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours:02}:{minutes:02}:{seconds:02},{ms:03}"


def export(ep):
    path = ep.path(f"{ep.name}.srt")
    path.parent.mkdir(exist_ok=True, parents=True)
    path.write_text(
        "".join(
            f"{i}\n{timestamp(c.start, ep.fps)} --> {timestamp(c.end, ep.fps)}\n{c.text}\n\n"
            for i, c in enumerate(load(ep), 1)
        ),
        encoding="utf-8",
    )
    return path


@lru_cache(maxsize=16)
def font(px, weight=655):
    face = ImageFont.truetype(str(FACE), px)
    face.set_variation_by_axes([weight])
    return face


@lru_cache(maxsize=8)
def plate(text, width, height):
    """Reusable straight-alpha overlay in the lower-middle of the frame."""
    scale = width / WIDTH
    face = font(round(CAPTION["size"] * scale), CAPTION["weight"])
    need(
        67 <= CAPTION["size"] <= CAPTION["line_step"] <= 94 and 0.68 <= CAPTION["baseline"] <= 0.768,
        "Check subtitle scale, baseline and leading",
    )
    lines = text.splitlines()
    for line in lines:
        need(
            face.getlength(line) <= CAPTION["line_limit"] * width,
            f"Rebreak wide text {line!r} instead of shrinking type",
        )
    h = round(310 * scale)
    layer = Image.new("L", (width, h))
    draw = ImageDraw.Draw(layer)
    center = int(width * CAPTION["center"])
    last = int(200 * scale)
    for i, line in enumerate(reversed(lines)):
        draw.text(
            (center, last - i * round(CAPTION["line_step"] * scale)),
            line,
            font=face,
            anchor="ms",
            fill=255,
            stroke_width=0,
        )
    shadow = Image.new("L", layer.size)
    shadow.paste(layer, (0, round(4 * scale)))
    soft = (
        np.array(shadow.filter(ImageFilter.GaussianBlur(CAPTION["soft_blur"] * scale)), np.float32) / 255
    )
    edge = (
        np.array(shadow.filter(ImageFilter.GaussianBlur(CAPTION["edge_blur"] * scale)), np.float32) / 255
    )
    aura = (
        np.array(layer.filter(ImageFilter.GaussianBlur(CAPTION["local_blur"] * scale)), np.float32) / 255
    )
    ink = np.array(layer, np.float32) / 255
    dark = (
        (1 - 0.60 * np.clip(soft * 2.12, 0, 1))
        * (1 - 0.79 * edge)
        * (1 - np.clip(aura * 1.87, 0, 0.455))
    )
    alpha = (dark * (1 - ink))[:, :, None]
    colour = ink[:, :, None] * np.array(bgr(CAPTION["ink"]), np.float32) + ((1 - dark) * (1 - ink))[
        :, :, None
    ] * np.array(bgr(CAPTION["shadow"]), np.float32)
    return round(height * CAPTION["baseline"]) - last, alpha, colour


def burn(bgr, text):
    h, w = bgr.shape[:2]
    y, remain, colour = plate(text, w, h)
    region = bgr[y : y + len(remain)]
    region[:] = (region * remain + colour + 0.5).clip(0, 255).astype(np.uint8)
