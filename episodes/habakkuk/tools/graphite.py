"""Draw the two original paper textures used in the cost insert.

Usage from checkout: python episodes/habakkuk/tools/graphite.py build/paper
"""

import argparse
import numpy as np
import random
import math
from PIL import Image, ImageDraw
from math import sin
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("out", type=Path)
out = parser.parse_args().out
out.mkdir(parents=True, exist_ok=True)
r = random.Random(75)
u = r.uniform
N = np.random.default_rng(921)
W, H = 3000, 2100


def noise(w, h):
    return np.array(
        Image.fromarray(N.standard_normal((h, w)).astype("f")).resize((W, H), Image.Resampling.BICUBIC)
    )


def page():
    Y, X = np.indices((H, W), dtype=np.float32)
    grad = np.minimum(np.minimum(X, W - X), np.minimum(Y, H - Y))
    S = (
        220
        + noise(6, 4) * 4
        + noise(23, 15) * 4
        + noise(180, 125) * 2
        + noise(750, 530) * 3
        + noise(W, H) * 5
        - 28 * np.exp(-grad / 56)
    )
    return Image.fromarray(np.clip(S[:, :, None] * np.array([1, 0.94, 0.804]), 0, 255).astype("uint8"))


def stroke(a, b, w=2, opacity=150, c=(24, 39, 52), j=1.15):
    x, y = a
    dx = b[0] - x
    dy = b[1] - y
    n = max(2, int(math.hypot(dx, dy) / u(14, 42)))
    p = (x + u(-j, j), y + u(-j, j))
    for i in range(1, n + 1):
        q = (x + dx * i / n + u(-j, j), y + dy * i / n + u(-j, j))
        d.line([p, q], (*c, int(opacity * u(0.45, 1))), max(1, int(w * u(0.8, 1.35))))
        p = q


def path(pts, w=2, op=160, **kw):
    for p, q in zip(pts, pts[1:]):
        stroke(p, q, w, op, **kw)


def fill(pts, c, op):
    d.polygon(pts, (*c, op))


def mix(a, b, t):
    return tuple(i + (j - i) * t for i, j in zip(a, b))


def hatch(a, b, c, e, n, op):
    for k in range(n):
        t = u(0, 0.94)
        stroke(mix(a, b, t), mix(c, e, t + u(0.006, 0.055)), u(1, 4), u(0.2, 1) * op)


paper = page()
d = ImageDraw.Draw(paper, "RGBA")
# Wash and dry strokes drift across the page
for m in range(3000):
    x = u(150, 2700)
    y = r.gauss(1245 - 0.17 * (x - 1500), 180)
    length = u(6, 189)
    opacity = max(0, 1 - abs(x - 1490) / 1500) * u(13, 103)
    stroke((x, y), (x + length, y + u(-17, 15)), u(1, 5), opacity, c=(28, 65, 84), j=2)
for k in range(7):
    x = u(200, 2000)
    y = u(465, 740)
    for t in range(135):
        xx = x + u(0, 600)
        yy = y + u(-40, 60) + 50 * sin(xx / 90) + u(-10, 20)
        stroke((xx, yy), (xx + u(1, 150), yy + u(-40, 0)), u(2, 8), u(5, 22))
for k in range(3):
    stroke((151, 818 + k * 3), (2860, 819 + k * 4), 2, 64)
# angular floating runway
A = (366, 1143)
B = (2335, 762)
C = (2522, 846)
D = (643, 1342)
E = (655, 1542)
F = (2499, 969)
G = (374, 1322)
fill([A, B, C, D], (206, 201, 181), 240)
fill([D, C, F, E], (104, 111, 107), 192)
fill([A, D, E, G], (165, 157, 148), 206)
hatch(D, C, E, F, 858, 210)
hatch(A, D, G, E, 142, 150)
for k in range(160):
    t = u(0, 1)
    p = mix(D, C, t)
    q = mix(E, F, t)
    stroke(p, q, u(1, 4), u(10, 66), c=(255, 249, 225))
for k in range(220):
    t = u(0, 0.995)
    stroke(mix(A, D, t), mix(B, C, t), r.choice([1, 2, 3]), u(4, 18))
for w, op in [(5, 218), (4, 167), (3, 190), (4, 112)]:
    path([A, B, C, D, A, G, E, F, C], w, op, j=u(1, 4))
    stroke(D, E, w, op)
for k in [0.07, 0.09, 0.89, 0.91]:
    stroke(mix(A, D, k), mix(B, C, k), 4, 201)
for i in range(21):
    stroke(
        mix(mix(A, D, 0.5), mix(B, C, 0.5), i / 21),
        mix(mix(A, D, 0.5), mix(B, C, 0.5), (i + 0.48) / 21),
        6,
        245,
        c=(250, 243, 202),
    )
for k in range(67):
    t = u(0, 1)
    p = mix(E, F, t)
    stroke((p[0] - 47, p[1] + u(-8, 15)), (p[0] + 70, p[1] + u(-15, 6)), u(2, 9), 193, c=(248, 239, 218))
# Offset control cabin silhouette
for x, y, length, h in [
    (1358, 978, 204, 45),
    (1410, 929, 102, 48),
    (1397, 879, 118, 18),
    (1413, 864, 81, 28),
]:
    pts = [
        (x, y),
        (x + length, y - length * 0.19),
        (x + length, y - h - length * 0.19),
        (x, y - h),
        (x - 35, y - h - 13),
        (x - 35, y - 13),
    ]
    fill(pts, (63, 70, 70), 255)
    path(pts + [pts[0]], 4, 230)
    stroke((x, y), (x, y - h), 4, 220)
    for i in range(8, length, 16):
        stroke((x + i, y - 0.19 * i - 12), (x + i + 5, y - 0.19 * i - 13), 5, 186, c=(249, 239, 202))
stroke((1435, 826), (1435, 722), 4, 225)
stroke((1435, 738), (1501, 828), 2, 170)


# small civilian plane with high wings and fixed gear
def plane(x, y, s):
    def pt(a, b):
        return (x + (a + b * 0.67) * s, y + (-0.215 * a + b * 0.64) * s)

    for points in [
        [
            (-85, -2),
            (-96, -20),
            (-86, -22),
            (-68, -7),
            (25, -13),
            (49, -25),
            (67, -24),
            (73, -12),
            (93, -9),
            (97, 6),
            (32, 13),
            (-70, 3),
        ],
        [(15, -7), (-37, -112), (-19, -115), (45, -5), (35, 6), (42, 100), (19, 100), (5, 5)],
        [(-78, -1), (-90, -25), (-77, -26), (-55, 0), (-60, 23), (-78, 23)],
    ]:
        P = [pt(*p) for p in points]
        fill(P, (26, 40, 51), 255)
        path(P + [P[0]], 2, 245)
    for i in [-53, 59]:
        p = pt(i, 3)
        d.ellipse((p[0] - 4, p[1] + 6, p[0] + 4, p[1] + 14), (26, 40, 51))


plane(965, 1160, 1.18)
# drafting overshoots and soft erased underdrawing
for a, b in [(A, B), (D, C), (E, F), (A, D), (C, B)]:
    for _ in range(3):
        p = mix(a, b, -u(0.03, 0.15))
        q = mix(a, b, 1 + u(0.04, 0.15))
        stroke(p, (q[0], q[1] + u(-65, 70)), 2, u(22, 82))
for i in range(5):
    x = u(130, 2680)
    y = u(265, 1820)
    stroke((x, y), (x + u(35, 180), y + u(-15, 15)), 1, 58)
# graphite dragged by the heel of a hand, tide lines, erased construction
for k in range(680):
    t = u(0, 1)
    x, y = mix(E, F, t)
    stroke((x, y + u(4, 14)), (x + u(-150, 150), y + u(8, 70)), u(1, 4), u(15, 91))
for a, b in [(A, B), (B, C), (E, F), (A, D), (D, C), (E, G), (D, E), (C, F)]:
    for i in range(10):
        start = u(-0.16, 0.92)
        p = mix(a, b, start)
        q = mix(a, b, start + u(0.12, 0.6))
        stroke((p[0] + u(-17, 13), p[1] + u(-19, 21)), q, u(1, 4), u(30, 99))
for a, b in [(D, E), (C, F), (A, G)]:
    for k in range(2):
        stroke(mix(a, b, -3), mix(a, b, 1.6), 2, 61)
for j in range(27):
    x = u(200, 2800)
    y = u(940, 1830)
    for i in range(11):
        stroke((x + u(-70, 70), y + u(-15, 15)), (x + u(0, 140), y + u(-17, 17)), u(1, 4), u(12, 85))


def save(name):
    global paper
    A = np.array(paper).astype(np.float32)
    if name == "concept.jpg":
        A = A.mean(axis=2)[:, :, None] * np.array([1.055, 1.035, 0.978], dtype=np.float32)
        graphite = np.clip((189.0 - A[:, :, 0]) / 135.0, 0, 1)
        A += (noise(W, H) * (13 + graphite * 37) + noise(500, 350) * (3 + graphite * 17))[:, :, None]
        A += (noise(16, 12) * 4)[:, :, None]
    else:
        A += noise(W, H)[:, :, None] * 8
    Image.fromarray(np.clip(A, 0, 255).astype("uint8")).save(out / name, quality=95)


save("concept.jpg")

paper = page()
d = ImageDraw.Draw(paper, "RGBA")
for y in range(145, 2020, 75):
    stroke((50, y), (2950, y), 2, 154, c=(50, 89, 106), j=0)
for x in [65, 73, 610, 1050, 1240, 1350, 1450, 1630, 2200, 2500, 2630, 2780, 2925, 2935]:
    stroke((x, 68), (x, 2024), 3, 195, c=(132, 46, 32), j=0)
for y in [90, 96, 1985, 1993, 299, 304, 1672, 1678]:
    stroke((65, y), (2935, y), 3, 201, c=(129, 49, 37), j=0)
# stains, rubbed-out areas. No writing.
for i in range(490):
    x = u(0, W)
    y = u(0, H)
    if r.random() < 0.6:
        x = r.choice([u(10, 260), u(W - 260, W)])
    rad = u(1, 14)
    d.ellipse((x - rad, y - rad, x + rad, y + rad), (111, 79, 38, int(u(6, 42))))
for k in range(23):
    x = u(0, W)
    y = u(0, H)
    for i in range(50):
        stroke((x + u(-50, 50), y + u(-18, 29)), (x + u(-5, 125), y + u(-39, 14)), u(1, 4), u(7, 40))
save("ruled.jpg")
