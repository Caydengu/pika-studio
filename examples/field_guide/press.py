"""Typesetting and image I/O for the Project Habakkuk field guide."""

from hashlib import file_digest
from io import BytesIO
import json
import os
from pathlib import Path
from zipfile import ZipFile

import cv2
from fontTools import subset
from fontTools.ttLib import TTFont as VariableFace
from fontTools.varLib.instancer import instantiateVariableFont
import numpy as np
from PIL import Image, ImageOps
from reportlab.lib import colors
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
import soundfile as sf

ROOT = Path(__file__).resolve().parents[2]
REPO = "https://github.com/Caydengu/pika-studio"
BASE = REPO + "/blob/main/"
RELEASE = REPO + "/releases/tag/habakkuk-v1"
W, H, M, CW = 720, 900, 48, 624
INK = "#10282C"
SLATE = "#435C60"
OCEAN = "#07373D"
BLACK = "#0C2025"
PAPER = "#F6F3EA"
EGG = "#FFFCF3"
MILK = "#CFDEDA"
RUST = "#A34019"
GOLD = "#F6C17E"
HAIR = "#AEB9B2"
SALT = "#87A4A0"


def fonts():
    for tag, path, options in [
        ("Text", "SourceSans3.ttf", dict(wght=440)),
        ("Bold", "SourceSans3.ttf", dict(wght=684)),
        ("Display", "source-serif/SourceSerif4.ttf", dict(wght=490, opsz=60)),
        ("Book", "source-serif/SourceSerif4.ttf", dict(wght=480, opsz=27)),
    ]:
        face = VariableFace(ROOT / "assets/fonts" / path, recalcTimestamp=False)
        keep = subset.Subsetter()
        keep.populate(
            unicodes=[*range(32, 127), *range(160, 256), 0x2018, 0x2019, 0x201C, 0x201D, 0x2026, 0x2192]
        )
        keep.subset(face)
        instantiateVariableFont(face, options, inplace=True, updateFontNames=False)
        # The font descriptor needs a unique PostScript name for each PDF subset.
        face["name"].setName("PikaField" + tag, 6, 3, 1, 0x409)
        stream = BytesIO()
        face.save(stream)
        stream.seek(0)
        pdfmetrics.registerFont(TTFont(tag, stream))


def content_id(path):
    with path.open("rb") as src:
        return file_digest(src, "sha256").hexdigest()


def film(path, count, wanted):
    cap = cv2.VideoCapture(str(path), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 2])
    result = {}
    try:
        if (
            not cap.isOpened()
            or cap.get(cv2.CAP_PROP_FPS) != 24
            or cap.get(cv2.CAP_PROP_FRAME_COUNT) != count
        ):
            raise ValueError(f"Wrong cut or rate in {path}")
        for n in range(max(wanted) + 1):
            if not cap.grab():
                raise ValueError(f"Missing frame {n}")
            if n in wanted:
                ok, frame = cap.retrieve()
                if not ok or frame.shape[1] * 16 != frame.shape[0] * 9:
                    raise ValueError(f"Bad frame {n}")
                result[n] = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
    finally:
        cap.release()
    return result


def reference_images(folder, keys, proof=False):
    pictures = {
        f: folder / f"Habakkuk-{f}.png" for f in ("North", "Atlantic", "Alongside", "Handover", "Ripple")
    }
    pictures["Print"] = ROOT / "episodes/habakkuk/assets/atlantic/G2411_troopship_convoy_1942.jpg"
    credits = json.loads((ROOT / "episodes/habakkuk/source/claims.json").read_text(encoding="utf8"))
    record = credits["archives"]["brooklyn"]
    if content_id(pictures["Print"]) != record["sha256"]:
        raise ValueError("Check the historical scan")
    movie = folder / "Habakkuk.mp4"
    sound = folder / "Habakkuk-feature-sound.zip"
    all_inputs = [*pictures.values(), movie, sound]
    receipts = {p.name: content_id(p) for p in all_inputs}
    if not proof:
        approved = Path(__file__).with_name("edition.json")
        if not approved.is_file() or receipts != json.loads(approved.read_text(encoding="utf8")):
            raise ValueError("Use the released pictures and sound, or pass --proof for an audition")
    images = {**pictures, **film(movie, 1393, keys)}
    with ZipFile(sound) as z:
        if z.getinfo("dialogue.wav").file_size > 30_000_000:
            raise ValueError("Check dialogue size")
        voice, rate = sf.read(BytesIO(z.read("dialogue.wav")), dtype="float32")
    if voice.shape != (1393 * 2000, 2) or rate != 48000 or not np.isfinite(voice).all():
        raise ValueError("Wrong master")
    return images, voice, receipts, all_inputs


def extent(body, face, size, tracking=0):
    return pdfmetrics.stringWidth(body, face, size) + max(len(body) - 1, 0) * tracking


def rows(body, face, size, width):
    for line in body.splitlines():
        current = ""
        for word in line.split(" "):
            proposed = current + (" " if current else "") + word
            if current and extent(proposed, face, size) > width:
                yield current
                current = word
            else:
                current = proposed
        yield current


class Book:
    def __init__(self, images, voice):
        fonts()
        self.out = BytesIO()
        # Use the series issue date for reproducible copies.
        epoch = os.environ.get("SOURCE_DATE_EPOCH")
        os.environ["SOURCE_DATE_EPOCH"] = "1797292800"  # 2026-12-15 UTC
        try:
            self.c = Canvas(
                self.out, pagesize=(W, H), pageCompression=1, invariant=1, initialFontName="Text"
            )
        finally:
            if epoch is None:
                os.environ.pop("SOURCE_DATE_EPOCH")
            else:
                os.environ["SOURCE_DATE_EPOCH"] = epoch
        self.c.setAuthor("Pika Studio")
        self.c.setTitle("What actually floated? Directing Project Habakkuk")
        self.c.setSubject("Field notes on directing, recording and editing a historical short.")
        self.c.setCreator("Pika Studio")
        self.c.setViewerPreference("DisplayDocTitle", "true")
        self.c.showOutline()
        self.images = images
        self.voice = voice
        self.n = 0
        self.failures = []
        self.stats = []
        self.titles = []

    def issue(self, reason):
        self.failures.append(f"Page {self.n} / {reason}")

    def rect(self, x, y, w, h, colour):
        self.c.setFillColor(colors.HexColor(colour))
        self.c.rect(x, H - y - h, w, h, stroke=0, fill=1)

    def line(self, x1, y1, x2, y2, colour, width=0.8):
        self.c.setStrokeColor(colors.HexColor(colour))
        self.c.setLineWidth(width)
        self.c.line(x1, H - y1, x2, H - y2)

    def art(self, name, x, y, w, h, focus=(0.5, 0.5)):
        obj = self.images[name]
        im = Image.open(obj) if isinstance(obj, Path) else obj
        if name == "Print":
            im = im.crop((0, 21, im.width, im.height))
        ratio = min(2.8, im.width / w, im.height / h)
        box = (round(w * ratio), round(h * ratio))
        px = ImageOps.fit(im.convert("RGB"), box, Image.Resampling.LANCZOS, centering=focus)
        img = BytesIO()
        px.save(img, format="JPEG", quality=94, subsampling=0, optimize=True)
        img.seek(0)
        self.c.drawImage(ImageReader(img), x, H - y - h, width=w, height=h)
        self.stats.append((self.n, name, box))

    def link(self, href, box):
        if isinstance(href, int):
            self.c.linkRect("", f"p{href}", Rect=box, relative=0, thickness=0)
        else:
            self.c.linkURL(
                href if href.startswith("https://") else BASE + href, box, relative=0, thickness=0
            )

    def text(
        self,
        body,
        x,
        y,
        face="Text",
        size=19,
        colour=None,
        *,
        width=None,
        track=0,
        align="left",
        href=None,
        under=False,
    ):
        # y denotes the baseline, measured from the top.
        colour = colour or self.ink
        tw = extent(body, face, size, track)
        start = x - {"left": 0, "right": tw, "center": tw / 2}[align]
        if start < -0.1 or start + tw > W + 0.1 or y > H or (width is not None and tw > width + 0.04):
            self.issue(f"Long line {body!r}, width {tw:.2f}, space {width}")
        t = self.c.beginText(start, H - y)
        t.setFillColor(colors.HexColor(colour))
        t.setFont(face, size)
        t.setCharSpace(track)
        t.textOut(body)
        if track:
            t.setCharSpace(0)
        self.c.drawText(t)
        if under:
            self.line(start, y + 3.3, start + tw, y + 3.3, colour, 0.55)
        if href:
            self.link(href, (start, H - y - size * 0.35, start + tw, H - y + size * 0.95))
        return tw

    def par(self, body, x, y, w, *, size=19, leading=24.7, face="Text", colour=None, last=H - 67):
        a = y
        for row in rows(body, face, size, w):
            self.text(row, x, a, face, size, colour, width=w)
            a += leading
        if a - leading > last + 0.1:
            self.issue(f"Block over by {a - leading - last:.1f} at {body[:35]}")
        return a - leading

    def cap(self, body, x, y, col=None, **kwargs):
        self.text(body.upper(), x, y, "Bold", 13.3, col or self.accent, track=1.56, **kwargs)

    def heading(self, body, y=123, size=53):
        self.text(body, M, y, "Display", size, width=CW)

    def start(self, subject, section=None, dark=False, colour=None):
        if self.n:
            self.c.showPage()
        self.n += 1
        self.titles.append(subject)
        self.ink = EGG if dark else INK
        self.sub = MILK if dark else SLATE
        self.accent = GOLD if dark else RUST
        self.fade = SALT if dark else HAIR
        self.c.bookmarkPage(f"p{self.n}")
        self.c.addOutlineEntry(f"{self.n:02}    {subject}", f"p{self.n}")
        self.rect(0, 0, W, H, colour or (BLACK if dark else PAPER))
        if section:
            self.cap("Pika Studio", M, 39, self.ink, href=2)
            self.cap(section, W - M, 39, self.sub, align="right")
            self.line(M, 54, W - M, 54, self.fade, 0.6)

    def foot(self, left="", url=None, right="", target=None):
        self.line(M, 843, W - M, 843, self.fade, 0.6)
        a = self.text(left, M, 869, "Bold", 14.7, self.sub, href=url, under=bool(url))
        if right:
            self.text(
                right,
                M + a + 25,
                869,
                "Bold",
                14.7,
                self.sub,
                href=target,
                under=bool(target),
                width=530 - a,
            )
        self.cap(f"{self.n:02}", W - M, 869, self.ink, align="right", href=2)

    def save(self, path):
        self.c.save()
        if self.failures:
            raise ValueError("\n".join(self.failures))
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as f:
            f.write(self.out.getvalue())
