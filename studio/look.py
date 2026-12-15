"""An optional display-referred finishing pass before text and graphic overlays.

Keep one response per shot. A glint or a hand entering the frame cannot
change the exposure of the next picture. Absolute frame numbers seed the grain.
"""

import math
from .project import need
from functools import lru_cache
import cv2
import numpy as np

# The middle value is the neutral setting. Bounds suit display-referred
# material and keep mistakes such as a percentage in a fraction field visible.
PARAMETERS = {
    "strength": (0.0, 0.0, 1.5),
    "lift": (-10.0, 0.0, 10.0),
    "falloff": (0.0, 0.0, 0.34),
    "crisp": (0.0, 0.0, 0.18),
    "grain": (0.0, 0.0, 3.25),
    "chroma": (0.0, 1.0, 1.35),
    "bloom": (0.0, 0.0, 1.0),
    "balance": (-1.5, 0.0, 1.5),
}


def for_timeline(ep):
    """Validate shot overrides, including alternate openings."""
    if getattr(ep, "parent", None):
        source = for_timeline(ep.parent)
        return {s.id: source[s.id] for s in ep.shots}
    takes = list(ep.shots) + list(getattr(ep, "pickups", []))
    if "look" not in ep.data:
        return {s.id: None for s in takes}
    cfg = ep.data["look"]
    need(
        isinstance(cfg, dict) and {"base"} <= cfg.keys() <= {"base", "shots"},
        "Expected look.base and optional look.shots",
    )
    base = cfg["base"]
    changes = cfg.get("shots", {})
    ids = {s.id for s in takes}
    ids.update(s["id"] for s in ep.data.get("shots", []))
    for rows in ep.data.get("variants", {}).values():
        ids.update(s["id"] for s in rows.values() if "id" in s)
    need(isinstance(changes, dict) and changes.keys() <= ids, "Unknown shot in look settings")
    for row in [base, *changes.values()]:
        need(isinstance(row, dict) and row.keys() <= PARAMETERS.keys(), "Unknown look settings")
        for key, value in row.items():
            lo, _, hi = PARAMETERS[key]
            need(
                type(value) in (float, int) and math.isfinite(value) and lo <= value <= hi,
                f"Invalid look value {key}",
            )
    neutral = {k: v[1] for k, v in PARAMETERS.items()}
    return {s.id: neutral | base | changes.get(s.id, {}) for s in takes}


# Three additive channels in OpenCV order. AgX is already baked into these plates.
@lru_cache(maxsize=6)
def _shade(h, w, weight):
    x = (np.arange(w, dtype=np.float32) - (w - 1) / 2) / w
    y = (np.arange(h, dtype=np.float32) - (h - 1) / 2) / h
    return 1.0 - weight * (1.35 * x[None, :] ** 2 + 2.65 * y[:, None] ** 2) ** 1.356


RESPONSE = [0, 12, 28, 48, 72, 100, 130, 160, 191, 211, 226, 241, 255]


@lru_cache(maxsize=24)
def _curves(gamma, exposure, bias):
    x = np.arange(256)
    # Roll off sky and metal above middle gray. Hold nearby dark tones apart.
    soft = np.array(
        [4.6, 11.7, 25.5, 44.2, 70.1, 101.6, 134.4, 165.4, 196.2, 215.6, 227.3, 238.1, 247.1]
    )
    aim = np.interp(x, RESPONSE, soft)
    offset = (aim - x) * gamma + exposure * np.sin(np.pi * x / 255)
    b = np.interp(x, [0, 25, 85, 140, 195, 255], [0.6, 1.5, 1.4, 0.19, -2.1, -3.4])
    g = np.interp(x, [0, 25, 85, 140, 195, 255], [0.0, 0.61, 0.32, -0.22, -0.25, -0.41])
    r = np.interp(x, [0, 25, 85, 140, 195, 255], [-0.67, -1.38, -1.09, 0.7, 1.11, 1.3])
    return tuple((offset + bias * tint).astype("f") for tint in [b, g, r])


def process(frame, n, k):
    """Take BGR bytes and a master frame index. Keep overlays out of the lens pass."""
    if k is None:
        return frame
    need(
        type(n) is int
        and n >= 0
        and frame.dtype == np.uint8
        and frame.ndim == 3
        and frame.shape[2] == 3,
        "Use a BGR plate and nonnegative frame number",
    )
    h, w = frame.shape[:2]
    y = cv2.transform(frame, np.float32([[0.0722, 0.7152, 0.2126]]))
    # Resample the low-frequency light field once. The veiling component
    # stays in the immediate vicinity of in-frame highlights.
    scale = (240, round(240 * h / w))
    small = cv2.resize(y, scale, interpolation=cv2.INTER_AREA).astype(np.float32)
    spread = cv2.GaussianBlur(np.maximum(small - 202, 0), (0, 0), 3.56)
    flare = cv2.resize(spread, (w, h), interpolation=cv2.INTER_LINEAR)
    surround = cv2.resize(cv2.GaussianBlur(small, (0, 0), 4.83), (w, h), interpolation=cv2.INTER_LINEAR)
    energy = cv2.subtract(y, surround, dtype=cv2.CV_32F)
    detail = np.clip(energy, -34, 34) * k["crisp"]
    mono = detail
    if k["grain"]:
        noise = np.random.Generator(np.random.PCG64(570101 + n)).standard_normal(
            (h, w), dtype=np.float32
        )
        grain = cv2.GaussianBlur(noise, (0, 0), max(0.41, w * 0.000317))
        gain = k["grain"] * (w / 1080) ** 0.41
        weight = cv2.LUT(
            y,
            np.interp(
                np.arange(256), [0, 25, 79, 135, 211, 255], [0.15, 0.55, 0.91, 1.0, 0.73, 0.29]
            ).astype("f"),
        )
        mono = cv2.addWeighted(detail, 1.0, weight * grain, gain, 0)
    falloff = _shade(h, w, k["falloff"])
    curves = _curves(k["strength"], k["lift"], k["balance"])
    outputs = []
    for i in range(3):
        # Chroma is independent of the response and the hue of highlights.
        soft = cv2.addWeighted(frame[:, :, i], k["chroma"], y, 1.0 - k["chroma"], 0, dtype=cv2.CV_32F)
        adjusted = soft + cv2.LUT(y, curves[i]) + mono
        optical = cv2.addWeighted(adjusted, 1.0, flare, k["bloom"] * [0.079, 0.134, 0.296][i], 0.0)
        optical -= np.maximum(optical - 240.0, 0.0) * (0.112 * k["strength"] + 0.264 * k["bloom"])
        outputs.append(cv2.multiply(optical, falloff, dtype=cv2.CV_8U))
    return cv2.merge(outputs)
