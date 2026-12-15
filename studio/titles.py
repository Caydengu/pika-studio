"""Typeset short editorial phrases. No speech recognition or word bouncing at render time."""

from dataclasses import dataclass
from functools import lru_cache
import re

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from .project import ROOT, read, need
from .cuecheck import check_guards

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
    scale = width / 1080
    face = font(round(77 * scale))
    lines = text.splitlines()
    for line in lines:
        need(
            face.getlength(line) <= 0.775 * width,
            f"Rebreak wide text {line!r} instead of shrinking type",
        )
    h = round(310 * scale)
    layer = Image.new("L", (width, h))
    draw = ImageDraw.Draw(layer)
    center = int(width * 0.475)
    last = int(200 * scale)
    for i, line in enumerate(reversed(lines)):
        draw.text(
            (center, last - i * round(83 * scale)),
            line,
            font=face,
            anchor="ms",
            fill=255,
            stroke_width=0,
        )
    shadow = Image.new("L", layer.size)
    shadow.paste(layer, (0, round(4 * scale)))
    soft = np.array(shadow.filter(ImageFilter.GaussianBlur(14 * scale)), np.float32) / 255
    edge = np.array(shadow.filter(ImageFilter.GaussianBlur(4 * scale)), np.float32) / 255
    aura = np.array(layer.filter(ImageFilter.GaussianBlur(31 * scale)), np.float32) / 255
    ink = np.array(layer, np.float32) / 255
    dark = (
        (1 - 0.52 * np.clip(soft * 2.0, 0, 1)) * (1 - 0.68 * edge) * (1 - np.clip(aura * 1.6, 0, 0.42))
    )
    alpha = (dark * (1 - ink))[:, :, None]
    colour = ink[:, :, None] * np.array([239, 248, 251], np.float32) + ((1 - dark) * (1 - ink))[
        :, :, None
    ] * np.array([17, 12, 8], np.float32)
    return round(height * 0.746) - last, alpha, colour


def burn(bgr, text):
    h, w = bgr.shape[:2]
    y, remain, colour = plate(text, w, h)
    region = bgr[y : y + len(remain)]
    region[:] = (region * remain + colour + 0.5).clip(0, 255).astype(np.uint8)
