"""Invented civilian apron equipment in metres. Origin on the ground, +Y forward.

The tug pin at Y -1.30 meets the cart eye at +1.90, both Z .36.
Parent the cart to the tug and place the cart at (0, -3.20, 0).
Call roll(root, distance_in_metres) on each root for absolute wheel angle.
"""

from math import atan2, cos, pi, sin, sqrt
from random import Random
from types import SimpleNamespace

import bpy
from mathutils import Vector as V

from scenic import Batch, Graph, TAU, link


def _material(name, color, rough=0.62, metal=0, kind=""):
    tag = "Portage / " + name
    if tag in bpy.data.materials:
        return bpy.data.materials[tag]
    g = Graph(tag, color, rough, metal)
    g.mat.diffuse_color = (*color, 1)
    p = g.node("TexCoord").outputs["Object"]
    if kind in ("oak", "cross"):
        q = g.vec("MULTIPLY", p, (30, 1.8, 30) if kind == "oak" else (1.8, 30, 30))
        grain = g.noise(q, 1, 3, 0.56, 0.78)
        broad = g.noise(p, 3.2, 3)
        value = g.math(
            "ADD", g.range(grain, 0.25, 0.75, 0.32, 1.0), g.range(broad, 0.25, 0.75, 0.02, 0.76)
        )
        g.feed(
            g.bs,
            "Base Color",
            g.vec("MULTIPLY", color, g.mix((0.28,) * 3, (1.52,) * 3, g.range(value, 0.32, 1.7))),
        )
        g.bump(grain, 0.003, 0.46)
    elif kind == "paint":
        spots = g.noise(p, 5.2, 5, 0.68, 0.37)
        grit = g.noise(p, 93, 2)
        wear = g.math("ADD", spots, g.math("MULTIPLY", grit, 0.27))
        patina = g.mix(tuple(0.61 * v for v in color), color, g.range(spots, 0.26, 0.63))
        g.feed(g.bs, "Base Color", g.mix(patina, (0.092, 0.039, 0.014), g.range(wear, 0.759, 0.794)))
        g.feed(g.bs, "Roughness", g.range(wear, 0.51, 0.91, 0.3, 0.83))
        g.feed(g.bs, "Coat Weight", 0.11)
        g.bump(g.math("ADD", g.range(wear, 0.759, 0.794, 1, 0), grit), 0.0013, 0.45)
    elif kind in ("cloth", "hide", "rubber"):
        broad = g.noise(p, 6, 5, 0.67, 0.26)
        g.feed(
            g.bs,
            "Base Color",
            g.mix(
                tuple(0.42 * v for v in color),
                tuple(1.47 * v for v in color),
                g.range(broad, 0.26, 0.71),
            ),
        )
        g.bump(g.noise(p, 230 if kind == "cloth" else 105, 2), 0.0015, 0.38)
        if kind == "cloth":
            g.feed(g.bs, "Sheen Weight", 0.17)
    elif kind == "lens":
        g.feed(g.bs, "Coat Weight", 0.56)
        g.feed(g.bs, "Coat Roughness", 0.08)
        g.feed(g.bs, "Emission Color", (0.96, 0.66, 0.33))
        g.feed(g.bs, "Emission Strength", 0.34)
        g.bump(g.math("SINE", g.math("MULTIPLY", g.xyz(p)[0], 635)), 0.0007, 0.45)
    return g.finish()


def _kit():
    m = _material
    return SimpleNamespace(
        ochre=m("Saffron enamel", (0.91, 0.398, 0.048), 0.38, 0.25, "paint"),
        oxide=m("Red primer", (0.41, 0.057, 0.022), 0.5, 0.27, "paint"),
        iron=m("Blued steel", (0.043, 0.052, 0.055), 0.48, 0.66),
        zinc=m("Dulled nickel", (0.54, 0.51, 0.42), 0.29, 0.84),
        brass=m("Latch brass", (0.53, 0.282, 0.081), 0.36, 0.71),
        dark=m("Radiator shadow", (0.005, 0.008, 0.009), 0.74),
        ivory=m("Enamel cream", (0.76, 0.69, 0.48), 0.44, 0.19),
        tire=m("Carbon rubber", (0.018, 0.021, 0.023), 0.78, 0, "rubber"),
        tread=m("Dusted tread", (0.043, 0.044, 0.041), 0.74, 0, "rubber"),
        hide=m("Boot leather", (0.083, 0.029, 0.012), 0.48, 0, "hide"),
        strap=m("Saddle leather", (0.24, 0.078, 0.021), 0.55, 0, "hide"),
        light=m("Prismatic glass", (0.86, 0.78, 0.53), 0.18, 0.34, "lens"),
        ruby=m("Stop glass", (0.37, 0.008, 0.006), 0.19, 0.23),
        oak=[
            m("Ash %s" % i, c, 0.72, 0, "oak")
            for i, c in enumerate([(0.32, 0.171, 0.068), (0.42, 0.244, 0.11), (0.27, 0.13, 0.053)])
        ],
        end=[
            m("Rough crosscut %s" % i, c, 0.68, 0, "cross")
            for i, c in enumerate([(0.38, 0.21, 0.096), (0.295, 0.152, 0.061)])
        ],
        tarp=m("Waxed canvas", (0.147, 0.169, 0.102), 0.78, 0, "cloth"),
        sand=m("Cotton duck", (0.52, 0.367, 0.173), 0.81, 0, "cloth"),
        slate=m("Blue holdall", (0.034, 0.081, 0.116), 0.81, 0, "cloth"),
        rope=m("Flax rope", (0.44, 0.335, 0.176), 0.89, 0, "cloth"),
    )


def _root(name):
    obj = link(name, None)
    obj.empty_display_type = "PLAIN_AXES"
    obj.empty_display_size = 0.2
    return obj


def _part(parent, b, tag, edge=0, smooth=False, loc=(0, 0, 0), turn=0):
    ob = b.obj(parent.name + " / " + tag, edge, smooth)
    ob.parent = parent
    ob.location = loc
    ob.rotation_euler.z = turn
    return ob


def _ring(b, c, r, wire, mat, axis=(1, 0, 0), steps=36, sides=8):
    normal = V(axis).normalized()
    u = normal.orthogonal().normalized()
    v = normal.cross(u)
    vertices = []
    faces = []
    for i in range(steps):
        radial = u * cos(TAU * i / steps) + v * sin(TAU * i / steps)
        for j in range(sides):
            angle = TAU * j / sides
            vertices.append(V(c) + radial * (r + wire * cos(angle)) + normal * (wire * sin(angle)))
            a = i * sides + j
            h = ((i + 1) % steps) * sides + j
            faces.append((a, h, h - j + (j + 1) % sides, a - j + (j + 1) % sides))
    b.add(vertices, faces, mat)


def _wheel(parent, kit, x, y, r, width, paint):
    s = 1 if x > 0 else -1
    p = _root(parent.name + (" / left" if s < 0 else " / right") + " wheel")
    p.parent = parent
    p.location = (x, y, r)
    p["rolling_radius"] = r
    b = Batch()
    # Cross-section of a rounded casing, with separate shoulder and sidewall beads.
    profile = [
        (-0.39, 0.55),
        (-0.5, 0.66),
        (-0.52, 0.78),
        (-0.46, 0.91),
        (-0.31, 0.973),
        (0.31, 0.973),
        (0.46, 0.91),
        (0.52, 0.78),
        (0.5, 0.66),
        (0.39, 0.55),
    ]
    pts = []
    faces = []
    n = 48
    for j, (f, q) in enumerate(profile):
        for i in range(n):
            a = i * TAU / n
            pts.append((width * f, r * q * sin(a), r * q * cos(a)))
            k = (j + 1) % len(profile)
            faces.append((j * n + i, k * n + i, k * n + (i + 1) % n, j * n + (i + 1) % n))
    b.add(pts, faces, kit.tire)
    for side in (-1, 1):
        _ring(b, (side * 0.513 * width, 0, 0), 0.738 * r, 0.005, kit.tire)
        _ring(b, (side * 0.45 * width, 0, 0), 0.566 * r, 0.013, paint)
    _part(p, b, "Pneumatic casing", smooth=True)
    b = Batch()
    for i in range(32):
        for side in (-1, 1):
            a = (i + side * 0.125) * TAU / 32
            b.box(
                (width * side * 0.18, 0.976 * r * sin(a), 0.976 * r * cos(a)),
                (width * 0.385, r * 0.128, r * 0.042),
                kit.tread,
                (-a, 0, 0.21 * side),
            )
    b.rod((-width * 0.45, 0, 0), (width * 0.45, 0, 0), r * 0.56, paint, n=32)
    rim = s * width * 0.454
    for length, f, mat in [
        (0.012, 0.39, kit.iron),
        (0.025, 0.36, paint),
        (0.062, 0.19, kit.iron),
        (0.07, 0.142, kit.zinc),
    ]:
        b.rod((rim, 0, 0), (rim + s * length, 0, 0), r * f, mat, n=24)
    for i in range(6):
        a = i * TAU / 6
        h = 0.263 * r * sin(a)
        z = 0.263 * r * cos(a)
        b.rod((rim + s * 0.026, h, z), (rim + s * 0.044, h, z), 0.014, kit.zinc, n=6)
    _part(p, b, "Lugs and split rim", 0.002)


def roll(root, metres):
    """Absolute signed travel. Keyframe each returned wheel's rotation_euler as needed."""
    wheels = []
    for wheel in root.children:
        if "rolling_radius" in wheel:
            wheel.rotation_euler.x = -metres / wheel["rolling_radius"]
            wheels.append(wheel)
    return wheels


def _axle(parent, b, k, y, r, x, width, paint):
    b.rod((-x, y, r), (x, y, r), 0.058, k.iron, n=14)
    for s in (-1, 1):
        _wheel(parent, k, s * x, y, r, width, paint)
        # Layered semi-elliptic springs and shackles.
        for layer in range(3):
            length = 0.34 - layer * 0.046
            b.line(
                [
                    (s * (x - 0.16), y + j * length / 5, r + 0.022 * layer + 0.061 * (j / 5) ** 2)
                    for j in range(-5, 6)
                ],
                0.016,
                k.iron,
            )
        for end in (-1, 1):
            b.box((s * (x - 0.16), y + end * 0.329, r + 0.096), (0.048, 0.058, 0.126), paint)


def build_tug(name):
    """Open driver station. Cushion top near (0, -.53, .79), hitch (0, -1.30, .36)."""
    root = _root(name)
    k = _kit()
    b = Batch()
    for y, r in [(-0.73, 0.344), (0.747, 0.301)]:
        _axle(root, b, k, y, r, 0.53, 0.213, k.ochre)
    for s in (-1, 1):
        b.box((s * 0.293, 0, 0.368), (0.088, 2.25, 0.119), k.iron)
        b.box((s * 0.506, -0.018, 0.38), (0.286, 0.624, 0.06), k.iron)
        for j in range(7):
            b.box((s * 0.51, -0.256 + 0.077 * j, 0.414), (0.245, 0.015, 0.012), k.zinc)
        b.box((s * 0.515, -0.758, 0.747), (0.32, 0.875, 0.069), k.ochre)
        b.box((s * 0.514, 0.747, 0.677), (0.311, 0.776, 0.063), k.ochre)
        for j in (-1, 1):
            b.box(
                (s * 0.515, -0.758 + j * 0.398, 0.671), (0.311, 0.065, 0.139), k.ochre, (j * -0.25, 0, 0)
            )
            b.box(
                (s * 0.515, 0.747 + j * 0.352, 0.617), (0.31, 0.055, 0.124), k.ochre, (j * -0.19, 0, 0)
            )
        b.box((s * 0.534, -1.126, 0.528), (0.215, 0.051, 0.192), k.tire)
        b.box((s * 0.53, -0.892, 0.859), (0.27, 0.436, 0.16), k.ochre)
        b.box((s * 0.53, -0.892, 0.947), (0.282, 0.447, 0.019), k.iron)
        b.box((s * 0.53, -0.892, 0.968), (0.287, 0.447, 0.026), k.ochre)
        b.line(
            [
                (s * 0.53, -1.04, 0.97),
                (s * 0.53, -1.04, 1.018),
                (s * 0.53, -0.806, 1.018),
                (s * 0.53, -0.806, 0.97),
            ],
            0.013,
            k.zinc,
        )
    b.box((0, -0.457, 0.48), (0.82, 1.42, 0.136), k.ochre)
    b.box((0, -0.85, 0.557), (0.865, 0.68, 0.244), k.ochre)
    b.box((0, -0.55, 0.665), (0.423, 0.471, 0.121), k.iron)
    b.box((0, 0.664, 0.554), (0.804, 1.016, 0.232), k.ochre)
    b.box((0, 1.167, 0.419), (1.35, 0.148, 0.19), k.iron)
    b.box((0, -1.205, 0.449), (1.35, 0.098, 0.213), k.ochre)
    for s in (-1, 1):
        for j in (-1, 1):
            b.box((s * (0.295 + 0.155 * j), 1.245, 0.419), (0.117, 0.012, 0.18), k.ivory, (0, 0.37, 0))
            b.box((s * (0.295 + 0.155 * j), -1.259, 0.449), (0.117, 0.013, 0.208), k.iron, (0, -0.37, 0))
        b.rod((s * 0.507, -1.176, 0.648), (s * 0.507, -1.211, 0.648), 0.061, k.iron, n=20)
        b.rod((s * 0.507, -1.207, 0.648), (s * 0.507, -1.222, 0.648), 0.045, k.ruby, n=20)
    for z in (0.303, 0.417):
        b.box((0, -1.257, z), (0.16, 0.206, 0.028), k.iron)
    b.rod((0, -1.30, 0.261), (0, -1.30, 0.469), 0.027, k.zinc, n=12)
    _part(root, b, "Ladder frame • steps and leaf springs", 0.008)

    b = Batch()
    b.box((0, 0.642, 0.874), (0.751, 1.037, 0.551), k.ochre)
    _part(root, b, "Pressed bonnet", 0.079)
    b = Batch()
    b.box((0, 0.113, 0.833), (0.786, 0.152, 0.688), k.ochre)
    b.box((0, 0.656, 1.15), (0.535, 0.977, 0.013), k.ochre)
    b.rod((0, 0.205, 1.165), (0, 1.107, 1.165), 0.013, k.zinc, n=12)
    b.rod((0, 0.994, 1.163), (0, 0.994, 1.201), 0.062, k.zinc, n=18)
    b.box((0, 1.16, 0.864), (0.597, 0.031, 0.457), k.iron)
    b.box((0, 1.18, 0.863), (0.555, 0.016, 0.404), k.dark)
    for j in range(-7, 8):
        b.box((j * 0.0356, 1.196, 0.86), (0.012, 0.023, 0.40), k.ochre)
    b.box((0, 1.204, 0.876), (0.564, 0.016, 0.023), k.zinc)
    b.rod((0, 1.209, 0.876), (0, 1.228, 0.876), 0.056, k.brass, n=24)
    for s in (-1, 1):
        b.box((s * 0.378, 0.65, 1.042), (0.018, 0.911, 0.019), k.ivory)
        b.box((s * 0.378, 0.64, 0.789), (0.018, 0.917, 0.011), k.iron)
        for j in range(10):
            b.box((s * 0.379, 0.377 + 0.061 * j, 0.92), (0.011, 0.03, 0.156), k.iron, (-0.12, 0, 0))
            b.box((s * 0.385, 0.366 + 0.061 * j, 0.925), (0.014, 0.016, 0.154), k.ochre, (-0.12, 0, 0))
        for y in (0.261, 1.016):
            b.box((s * 0.385, y, 0.759), (0.025, 0.038, 0.123), k.zinc)
        x = s * 0.52
        b.rod((x, 0.976, 0.709), (x, 0.976, 0.878), 0.028, k.iron)
        b.ball((x, 0.972, 0.903), (0.128, 0.143, 0.128), k.ochre)
        b.rod((x, 1.012, 0.903), (x, 1.103, 0.903), 0.129, k.iron, n=28)
        _ring(b, (x, 1.107, 0.903), 0.113, 0.014, k.zinc, (0, 1, 0))
        b.ball((x, 1.111, 0.903), (0.103, 0.051, 0.103), k.light, n=28)
    _part(root, b, "Cooling slots • headlamps and enamel", 0.003)
    b = Batch()
    b.box((0, -0.542, 0.751), (0.515, 0.494, 0.103), k.hide)
    b.box((0, -0.818, 0.958), (0.506, 0.112, 0.377), k.hide, (0.15, 0, 0))
    _part(root, b, "Leather driver's chair", 0.045)
    b = Batch()
    for x in (-0.174, 0.174):
        b.line([(x, -0.612, 0.649), (x, -0.842, 0.669), (x, -0.899, 1.057)], 0.019, k.iron)
    for x, r in [(-0.235, 0.042), (-0.09, 0.068), (0.058, 0.037), (0.17, 0.032)]:
        b.rod((x, 0.044, 1.029), (x, 0.017, 1.029), r, k.zinc, n=18)
        b.rod((x, 0.017, 1.029), (x, 0.01, 1.029), r * 0.83, k.dark, n=18)
        b.rod((x, 0.006, 1.029), (x + 0.35 * r, 0.006, 1.029 + 0.58 * r), 0.004, k.ivory)
    center = V((0, -0.232, 1.184))
    axis = V((0, -0.32, 0.72)).normalized()
    b.rod((0, 0.086, 0.614), center, 0.033, k.iron, n=16)
    _ring(b, center, 0.221, 0.016, k.hide, axis)
    for j in range(3):
        a = TAU * j / 3
        b.rod(
            center,
            center + V((0.22 * cos(a), 0.22 * axis.z * sin(a), -0.22 * axis.y * sin(a))),
            0.012,
            k.zinc,
        )
    b.rod(center, center + axis * 0.04, 0.046, k.iron, n=20)
    b.rod((0.281, -0.367, 0.55), (0.281, -0.253, 0.908), 0.013, k.zinc)
    b.ball((0.281, -0.253, 0.908), (0.034, 0.034, 0.034), k.dark)
    _part(root, b, "Dashboard and wheel")
    return root


def _soft_load(root, k, loc, size, angle, fabric, phase=0, cover=False):
    """Rounded rectangular loft with irregular hems and pinched upper corners."""
    b = Batch()
    w, d, h = size
    n = 88
    rows = 25
    pts = []
    faces = []

    def xy(v):
        return (1 if v >= 0 else -1) * abs(v) ** (0.23 if cover else 0.45)

    edge = []
    for j in range(rows):
        u = j / (rows - 1)
        taper = (
            0.96 + 0.042 * sin(pi * u) - 0.062 * u - 0.28 * u**16
            if cover
            else 0.91 + 0.094 * sin(pi * u) - 0.16 * u - 0.47 * u**11
        )
        for i in range(n):
            a = i * TAU / n
            fold = (
                0.016 * sin(a * 13 + u * 2)
                + 0.011 * sin(21 * a + 1.4 * u)
                + 0.013 * cos(8 * a - 2.1 * u)
            )
            q = taper + fold * (2.06 if cover else 0.95) * (1 - u * 0.84)
            x = xy(cos(a)) * w * 0.5 * q
            y = xy(sin(a)) * d * 0.5 * q
            z = h * u
            if cover:
                z += h * (0.087 + 0.052 * cos(5 * a + phase) + 0.021 * sin(17 * a)) * (1 - u) ** 3
                z += h * u**6 * (0.016 * sin(a * 6) + 0.024 * cos(a * 2))
            else:
                z += h * (0.031 * cos(a * 4 + u * 4 + phase) + 0.016 * sin(a * 8 - u * 7)) * u
            pts.append((x, y, z))
            if j == 0:
                edge.append((x, y, z))
            lo = j * n + i
            ni = j * n + (i + 1) % n
            if j < rows - 1:
                faces.append((lo, ni, ni + n, lo + n))
    top = len(pts)
    pts.append((0, 0, h * 1.016))
    for i in range(n):
        faces.append((top - n + i, top - n + (i + 1) % n, top))
    faces.append(tuple(reversed(range(n))))
    b.add(pts, faces, fabric)
    _part(root, b, "Canvas cover" if cover else "Travel bag", smooth=True, loc=loc, turn=angle)
    b = Batch()
    b.line(edge + [edge[0]], 0.008, k.rope if cover else k.hide)
    for sign in (-1, 1):
        hand = sign * w * 0.207
        # Intersect each cloth ring with the vertical tie plane, including the
        # closing top fan. The strap stays on the rippled fabric at oblique angles.
        path = []
        for j in range(rows):
            strip = pts[j * n : (j + 1) * n]
            for a, c in zip(strip, strip[1:] + strip[:1]):
                if (a[0] <= hand) != (c[0] <= hand):
                    f = (hand - a[0]) / (c[0] - a[0])
                    y = a[1] + f * (c[1] - a[1])
                    z = a[2] + f * (c[2] - a[2])
                    path.append((hand, y * 1.012, z + 0.004))
        for x, y, z in strip:
            if hand * x > 0 and abs(x) > abs(hand):
                f = hand / x
                path.append((hand, y * f, pts[-1][2] * (1 - f) + z * f + 0.005))
        path.sort(key=lambda v: atan2(v[1], v[2] - 0.49 * h))
        if cover:
            b.line(path, 0.013, k.rope)
        else:
            for a, c in zip(path, path[1:]):
                v = V(c) - V(a)
                b.box(
                    (V(a) + V(c)) * 0.5,
                    (0.039, v.length + 0.006, 0.012),
                    k.hide,
                    (atan2(v.z, v.y), 0, 0),
                )
            for s in (-1, 1):
                b.box((hand, s * d * 0.46, h * 0.52), (0.052, 0.024, 0.047), k.brass)
                b.box((hand, s * d * 0.474, h * 0.52), (0.028, 0.007, 0.026), k.hide)
    if not cover:
        for s in (-1, 1):
            b.line(
                [
                    (
                        0.146 * w * cos(j * pi / 12),
                        s * d * (0.11 + 0.04 * sin(j * pi / 12)),
                        h * 0.956 + 0.086 * sin(j * pi / 12),
                    )
                    for j in range(13)
                ],
                0.014,
                k.hide,
            )
        b.rod((-w * 0.163, 0, h * 1.017), (w * 0.163, 0, h * 1.017), 0.006, k.brass)
    _part(root, b, "Piping and ties", loc=loc, turn=angle)


def build_cart(name):
    root = _root(name)
    k = _kit()
    b = Batch()
    for y in (-0.674, 0.674):
        _axle(root, b, k, y, 0.236, 0.562, 0.125, k.oxide)
        b.box((0, y, 0.386), (1.01, 0.12, 0.135), k.iron)
    for s in (-1, 1):
        b.box((s * 0.362, 0, 0.441), (0.106, 1.996, 0.119), k.oxide)
        b.rod((s * 0.352, 0.818, 0.392), (0, 1.845, 0.36), 0.031, k.iron, n=10)
    _ring(b, (0, 1.90, 0.36), 0.057, 0.02, k.iron, (0, 0, 1))
    b.rod((0, 1.607, 0.37), (0, 1.839, 0.36), 0.039, k.oxide, n=10)
    for j in range(9):
        b.box(((j - 4) * 0.148, 0, 0.532), (0.144, 2, 0.065), k.oak[j % 3])
    for s in (-1, 1):
        for y in (-0.948, 0, 0.948):
            b.box((s * 0.672, y, 0.782), (0.044, 0.068, 0.544), k.oxide)
            b.box((s * 0.672, y, 1.053), (0.049, 0.075, 0.018), k.iron)
            for z in (0.535, 0.652, 0.797, 0.949):
                b.rod((s * 0.691, y, z), (s * 0.706, y, z), 0.014, k.zinc, n=8)
        for j in range(3):
            b.box((s * 0.632, 0, 0.649 + 0.148 * j), (0.038, 2, 0.107), k.oak[(j + 1) % 3])
            b.box((0, s * 0.968, 0.649 + 0.148 * j), (1.208, 0.047, 0.106), k.end[j % 2])
        b.box((s * 0.642, 0, 1.018), (0.084, 2.014, 0.036), k.oxide)
        for x in (-0.41, 0.41):
            b.box((x, s * 1.001, 0.707), (0.076, 0.021, 0.402), k.iron)
            b.rod((x - 0.06, s * 1.018, 0.569), (x + 0.06, s * 1.018, 0.569), 0.024, k.zinc)
    _part(root, b, "Slatted ash and steel luggage trailer", 0.004)
    loads = [
        ((-0.262, -0.47, 0.562), (0.864, 0.475, 0.44), 1.612, k.tarp),
        ((0.267, -0.462, 0.565), (0.866, 0.513, 0.422), 1.46, k.sand),
        ((-0.298, 0.449, 0.565), (0.82, 0.537, 0.452), 1.61, k.hide),
        ((0.273, 0.448, 0.565), (0.85, 0.507, 0.471), 1.43, k.slate),
        ((-0.018, -0.509, 0.946), (0.794, 0.381, 0.32), -0.19, k.slate),
        ((0.056, 0.143, 0.973), (0.993, 0.504, 0.376), 0.118, k.sand),
        ((-0.156, 0.673, 0.969), (0.75, 0.414, 0.302), -0.077, k.strap),
    ]
    for i, (loc, size, turn, material) in enumerate(loads):
        _soft_load(root, k, loc, size, turn, material, i)
    return root


def _crate(root, k, loc, size, turn, seed):
    b = Batch()
    w, d, h = size
    rng = Random(seed)
    for i in range(6):
        b.box(((i - 2.5) * w / 6, 0, h - 0.024), (w / 6 - 0.005, d - 0.013, 0.04), rng.choice(k.oak))
    for s in (-1, 1):
        for i in range(5):
            z = (i + 0.5) * (h - 0.046) / 5
            b.box(
                (s * (w / 2 - 0.028), 0, z),
                (0.043, d - 0.013, (h - 0.046) / 5 - 0.003),
                rng.choice(k.oak),
            )
            b.box(
                (0, s * (d / 2 - 0.027), z),
                (w - 0.063, 0.043, (h - 0.046) / 5 - 0.003),
                rng.choice(k.end),
            )
        for t in (-1, 1):
            b.box((s * w / 2, t * (d / 2 - 0.052), h / 2), (0.048, 0.093, h), rng.choice(k.oak))
            b.box((s * (w / 2 - 0.05), t * d / 2, h / 2), (0.093, 0.046, h), rng.choice(k.end))
            for z in (0.056, h - 0.055):
                b.rod(
                    (s * w / 2, t * (d / 2 - 0.052), z),
                    (s * (w / 2 + 0.029), t * (d / 2 - 0.052), z),
                    0.011,
                    k.iron,
                )
                b.rod(
                    (s * (w / 2 - 0.05), t * d / 2, z),
                    (s * (w / 2 - 0.05), t * (d / 2 + 0.029), z),
                    0.011,
                    k.iron,
                )
        for z in (0.045, h - 0.044):
            b.box((s * w / 2, 0, z), (0.046, d - 0.18, 0.083), rng.choice(k.oak))
            b.box((0, s * d / 2, z), (w - 0.18, 0.047, 0.083), rng.choice(k.end))
        b.box(
            (0, s * d / 2, h / 2),
            (sqrt((w - 0.209) ** 2 + (h - 0.198) ** 2), 0.042, 0.078),
            k.end[0],
            (0, s * atan2(h - 0.198, w - 0.209), 0),
        )
    _part(root, b, "Nailed transport case", 0.004, loc=loc, turn=turn)


def build_cargo(name):
    """Two stacked pine cases, tied-down canvas and a timber-ended cable reel."""
    root = _root(name)
    k = _kit()
    _crate(root, k, (-0.739, -0.373, 0.003), (1.02, 0.723, 0.661), -0.061, 4)
    _crate(root, k, (-0.75, -0.358, 0.671), (0.826, 0.65, 0.55), 0.062, 8)
    _crate(root, k, (-0.684, 0.462, 0.003), (1.029, 0.682, 0.655), 0.025, 6)
    _soft_load(root, k, (0.601, 0.398, 0.005), (1.428, 1.114, 1.01), -0.045, k.tarp, 1.7, True)
    b = Batch()
    for s in (-1, 1):
        b.box((0.612 + s * 0.457, 0.369, 0.052), (0.104, 0.986, 0.103), k.oak[0])
    b.box((0.599, 0.371, 0.132), (1.313, 1.021, 0.084), k.end[0])
    _part(root, b, "Pallet", 0.006)
    b = Batch()
    for s in (-1, 1):
        b.rod((s * 0.291, 0, 0), (s * 0.331, 0, 0), 0.354, k.oak[1], n=40)
        b.rod((s * 0.331, 0, 0), (s * 0.361, 0, 0), 0.118, k.iron, n=24)
        b.rod((s * 0.362, 0, 0), (s * 0.392, 0, 0), 0.071, k.zinc, n=20)
        b.rod((s * 0.391, 0, 0), (s * 0.395, 0, 0), 0.047, k.dark, n=20)
        for j in range(6):
            a = j * pi / 3
            y = 0.207 * sin(a)
            z = 0.207 * cos(a)
            b.rod((s * 0.33, y, z), (s * 0.347, y, z), 0.019, k.iron, n=8)
        _ring(b, (s * 0.329, 0, 0), 0.338, 0.012, k.iron)
    b.rod((-0.291, 0, 0), (0.291, 0, 0), 0.254, k.tire, n=32)
    for j in range(14):
        _ring(b, ((j - 6.5) * 0.041, 0, 0), 0.267, 0.022, k.tire if j % 4 else k.tread)
    b.line(
        [
            (0.233, 0.011, -0.276),
            (0.278, -0.177, -0.322),
            (0.342, -0.292, -0.326),
            (0.562, -0.306, -0.326),
            (0.706, -0.224, -0.326),
        ],
        0.021,
        k.tire,
    )
    b.rod((0.706, -0.224, -0.326), (0.784, -0.181, -0.326), 0.029, k.brass, n=14)
    _part(root, b, "Cable reel", loc=(0.396, -0.575, 0.355), turn=0.138)
    return root
