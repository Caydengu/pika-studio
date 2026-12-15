"""Screen-space editorial strokes attached to points in a photographed 3D scene."""

from dataclasses import dataclass
import math
from functools import lru_cache
from PIL import Image, ImageDraw, ImageFilter, ImageChops
import cv2
import numpy as np

from .project import need, label_schedule as label_schedule
from .renderer import projection
from .titles import plate, font
from .style import LABEL, WIDTH, MEASURE, colour as bgr


@dataclass(frozen=True)
class Span:
    """Start, full extent and exclusive exit are all master frames."""

    shot: str
    a: str
    b: str
    start: int
    full: int
    end: int
    metres: float


def spans(ep):
    """Use registered frame events or explicit integers for the animation."""
    by_id = {s.id: s for s in ep.shots}
    cues = []
    for raw in ep.data.get("measurements", []):
        r = dict(raw)
        for key in ("start", "full", "end"):
            r[key] = ep.data.get("events", {}).get(r[key], r[key])
            need(type(r[key]) is int, "Missing graphic event")
        c = Span(**r)
        s = by_id.get(c.shot)
        need(s is not None, f"Missing measured shot {c.shot}")
        need(
            s.start <= c.start < c.full < c.end <= s.end and c.end - c.full >= round(0.45 * ep.fps),
            f"Give the line a readable hold in {s.id}",
        )
        need(c.a in s.locators and c.b in s.locators, "Both measurement anchors are required")
        length = math.dist(s.locators[c.a], s.locators[c.b])
        need(
            c.metres > 0 and abs(length - c.metres) < 0.001,
            f"Measurement does not agree with {s.id} world coordinates",
        )
        need(
            all(other.end <= c.start or other.start >= c.end for other in cues),
            "Keep one measurement on screen at a time",
        )
        cues.append(c)
    return cues


def track(ep, selected, paths):
    """Resolve the actual take used in this cut. No interpolation between renders."""
    _keep_clear(ep, selected, paths)
    first = selected[0].start
    lookup = {s.id: s for s in selected}
    marks = {}
    for c in spans(ep):
        if c.shot not in lookup:
            continue
        shot = lookup[c.shot]
        last = None
        for frame in range(c.start, c.end):
            pts = projection(paths[frame - first], shot, ep.local(shot, frame))
            need(pts is not None, f"Missing camera projection at {frame}")
            pair = np.array([pts[c.a], pts[c.b]], float)
            need((pair[:, 2] > 0).all(), f"Measurement behind camera at {frame}")
            uv = pair[:, :2]
            need(
                ((uv >= (0.070, 0.094)) & (uv <= (0.832, 0.792))).all(),
                f"Measurement in social controls at {frame}",
            )
            if last is not None:
                need(np.max(np.abs(uv - last)) < 0.033, f"Measurement jumps at {frame}")
            last = uv
            u = min(1.0, (frame + 1 - c.start) / (c.full + 1 - c.start))
            progress = u * u * (3 - 2 * u)
            opacity = min(1.0, (frame - c.start + 1) / 3, (c.end - frame) / 4)
            marks[frame] = (uv, progress, opacity)
    return marks


GOLD = bgr(MEASURE["ink"])


def stroke(bgr, uv, progress, opacity, caption=None, colour=GOLD):
    """One warm hairline and two short square terminals. BGR display values.

    Render an antialiased matte in a small bounding box, retaining fractional
    coordinates even on a phone proof. The caption supplies the only number.
    """
    h, w = bgr.shape[:2]
    a, b = uv * np.array([w, h])
    delta = b - a
    length = float(np.linalg.norm(delta))
    need(length > 0.09 * w, "Measurement too short to read")
    side = np.array([-delta[1], delta[0]]) / length
    tip = a + progress * delta
    margin = int(0.047 * w) + 4
    x0, y0 = np.maximum(np.floor(np.minimum(a, tip)).astype(int) - margin, 0)
    x1, y1 = np.minimum(np.ceil(np.maximum(a, tip)).astype(int) + margin, (w, h))
    width = MEASURE["thickness"] * w / WIDTH
    mag = max(2, math.ceil(5 / max(1, width)))
    matte = np.zeros(((y1 - y0) * mag, (x1 - x0) * mag), np.uint8)

    def line(p, q, size):
        v = (np.array([p, q]) - (x0, y0)) * mag
        start, end = np.rint(v * 256).astype(int)
        cv2.line(matte, tuple(start), tuple(end), 255, max(1, round(size * mag) - 1), cv2.LINE_AA, 8)

    line(a, tip, width)
    for point, k in ((a, 1.0), (tip, max(0.0, (progress - 0.72) / 0.28))):
        if k > 0:
            normal = side * w * (MEASURE["terminal"] / WIDTH) * k
            line(point - normal, point + normal, width * 1.11)
    matte = cv2.resize(matte, (x1 - x0, y1 - y0), interpolation=cv2.INTER_AREA)
    if caption:
        y, _, ink = plate(caption, w, h)
        first, end = max(y, y0), min(y + len(ink), y1)
        if first < end:
            glyphs = (ink[first - y : end - y, x0:x1, 1] > 103).astype(np.uint8)
            pad = max(2, round(0.009 * w))
            occupied = cv2.dilate(glyphs, np.ones((2 * pad + 1, 2 * pad + 1), np.uint8))
            need(
                not np.any(occupied & (matte[first - y0 : end - y0] > 24)),
                f"Measurement runs through caption {caption!r}",
            )
    light = matte.astype(np.float32) / 255
    shadow = cv2.GaussianBlur(light, (0, 0), max(0.85, width * 0.83))
    region = bgr[y0:y1, x0:x1]
    pixels = region * (1 - np.clip(shadow * (1.44 * opacity), 0, 0.52))[:, :, None]
    mix = light[:, :, None] * opacity
    region[:] = np.rint(pixels * (1 - mix) + np.asarray(colour) * mix).clip(0, 255).astype(np.uint8)


@lru_cache(maxsize=12)
def context_label(text, w, h):
    """Small editorial rubric, set large enough for a handheld screen."""
    s = w / WIDTH
    a = LABEL
    need(
        50 <= a["size"] <= 70 and 0.075 <= a["left"] <= 0.17 and 0.113 <= a["center_y"] <= 0.19,
        "Check the label size or social margins",
    )
    face = font(round(a["size"] * s), a["weight"])
    length = face.getlength(text)
    need(length <= w * 0.63, "Shorten the label without reducing its type")
    x = round(a["left"] * w)
    y = round(a["center_y"] * h)
    # Work in a small local buffer. A short rule picks up the measurement colour.
    m = round(70 * s)
    extent = (round(length) + m * 2, m * 2 + round(43 * s))
    glyphs = Image.new("L", extent)
    draw = ImageDraw.Draw(glyphs)
    draw.text((m, m + round(24 * s)), text, font=face, anchor="lm", fill=255)
    rule = Image.new("L", extent)
    ImageDraw.Draw(rule).rectangle(
        (
            m,
            m - round(21 * s),
            m + round(a["rule_width"] * s),
            m - round(21 * s) + max(1, round(s * a["rule_height"])) - 1,
        ),
        fill=255,
    )

    def matte(im):
        return np.asarray(im, np.float32)[:, :, None] / 255.0

    combined = ImageChops.lighter(glyphs, rule)
    edge = matte(combined.filter(ImageFilter.GaussianBlur(s * 3.25)))
    veil = matte(combined.filter(ImageFilter.GaussianBlur(s * 13.6)))
    # A short offset reads as a typographic shadow even against open sky.
    density = matte(combined.filter(ImageFilter.GaussianBlur(s * 26)))
    depth = np.clip(edge * 1.13 + veil * 1.35 + density * 0.58, 0, 0.81)
    drop = max(1, round(s * 0.74))
    depth = np.pad(depth[:-drop], ((drop, 0), (0, 0), (0, 0)))
    ink, accent = matte(glyphs), matte(rule)
    bg = 1 - ink - accent
    alpha = bg * (1 - depth)
    tint = (
        bg * depth * np.array(bgr(a["shadow"]), np.float32)
        + ink * np.array(bgr(a["ink"]), np.float32)
        + accent * np.array(bgr(a["rule"]), np.float32)
    )
    return x - m, y - m - round(s * 24), alpha, tint


def labels(ep, frame_number, image):
    h, w = image.shape[:2]
    for first, stop, text in label_schedule(ep):
        if first <= frame_number < stop:
            x, y, alpha, tint = context_label(text, w, h)
            dest = image[y : y + alpha.shape[0], x : x + alpha.shape[1]]
            need(dest.shape == tint.shape, "Context title exceeds picture")
            dest[:] = (dest * alpha + tint + 0.5).clip(0, 255).astype(np.uint8)
            break
    return image


@lru_cache(maxsize=12)
def _label_bounds(text, w, h):
    """The printed rule and letters at the design size, excluding the shadow."""
    x, y, _, tint = context_label(text, w, h)
    yy, xx = np.nonzero(np.max(tint, axis=2) > 96)
    need(len(xx) > 0, "Missing label ink")
    return x + int(xx.min()), y + int(yy.min()), x + int(xx.max()) + 1, y + int(yy.max()) + 1


def _keep_clear(ep, selected, paths):
    """Test landmarks against the label during the entire hold, including before a measurement."""
    checks = ep.data.get("label_clearance", {})
    if not checks:
        return
    first = selected[0].start
    w, h = ep.width, ep.height
    for shot in selected:
        if shot.id not in checks:
            continue
        for a, b, text in label_schedule(ep):
            for f in range(max(a, shot.start), min(b, shot.end)):
                points = projection(paths[f - first], shot, ep.local(shot, f))
                need(points is not None, f"Missing label projection at {f}")
                x0, y0, x1, y1 = _label_bounds(text, w, h)
                for point, pad in checks[shot.id].items():
                    x, y, z = points[point]
                    need(z > 0, f"Landmark {point} behind camera at {f}")
                    dx = max(x0 - w * x, 0, w * x - x1)
                    dy = max(y0 - h * y, 0, h * y - y1)
                    need(
                        math.hypot(dx, dy) >= pad * w,
                        f"Label too close to {shot.id}.{point} at frame {f}",
                    )
