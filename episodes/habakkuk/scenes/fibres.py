"""Matched workshop portraits of the ice and pulp samples. Original geometry.

Appearance references only, no external assets used.
https://journals.pan.pl/Content/129472/PDF/art13_int.pdf?handler=pdf#page=9 (figure 4)
https://commons.wikimedia.org/wiki/File:Block_of_pykrete.jpg
https://unsplash.com/photos/close-up-of-ice-with-trapped-air-bubbles-zEGnvch2eeQ
Window and amber/blue light reference https://x.com/sharifshameem/status/2131470229683548483
Use build("ice") or build("pulp") in an empty Cycles scene.
"""

from itertools import pairwise
from math import cos, exp, pi, sin
from random import Random

import bpy
from mathutils import Vector, noise

V = Vector
TAU = 2 * pi


def obj(name, data):
    o = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(o)
    return o


def geo(name, verts, faces, mats, indices=None, smooth=False):
    d = bpy.data.meshes.new(name)
    d.from_pydata(verts, [], faces)
    for m in mats if isinstance(mats, list) else [mats]:
        d.materials.append(m)
    if smooth:
        d.polygons.foreach_set("use_smooth", [True] * len(faces))
    if indices:
        d.polygons.foreach_set("material_index", indices)
    d.update()
    return obj(name, d)


def box(name, pos, dims, m, bevel=0, angle=0):
    a, b, c = [x / 2 for x in dims]
    o = geo(
        name,
        [(i * a, j * b, k * c) for k in [-1, 1] for i, j in [(-1, -1), (1, -1), (1, 1), (-1, 1)]],
        [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)],
        m,
    )
    o.location = pos
    o.rotation_euler.z = angle
    if bevel:
        b = o.modifiers.new("Hand finished edges", "BEVEL")
        b.width = bevel
        b.segments = 3
        b.harden_normals = True
    return o


def lathe(name, x, y, profile, m, K=64):
    verts = [(x + r * cos(TAU * i / K), y + r * sin(TAU * i / K), z) for r, z in profile for i in range(K)]
    f = [
        (k + i, k + (i + 1) % K, k + (i + 1) % K + K, k + i + K)
        for k in range(0, len(verts) - K, K)
        for i in range(K)
    ]
    return geo(name, verts, f, m, smooth=True)


class Surface:
    def __init__(self, name, color, rough=0.4, metal=0, trans=0, ior=1.45):
        self.m = bpy.data.materials.new(name)
        self.m.use_nodes = True
        self.t = self.m.node_tree
        self.b = self.t.nodes.get("Principled BSDF")
        self.out = self.t.nodes.get("Material Output")
        self.b.inputs["Base Color"].default_value = (*color, 1)
        for k, v in [("Roughness", rough), ("Metallic", metal), ("Transmission Weight", trans), ("IOR", ior)]:
            self.b.inputs[k].default_value = v
        self.coord = self.node("TexCoord").outputs["Object"]

    def set(self, n, k, v):
        if isinstance(v, bpy.types.NodeSocket):
            self.t.links.new(v, n.inputs[k])
        else:
            n.inputs[k].default_value = v

    def node(self, kind, **fields):
        n = self.t.nodes.new("ShaderNode" + kind)
        for k, v in fields.items():
            self.set(n, k, v)
        return n

    def op(self, kind, x, y):
        n = self.node("Math")
        n.operation = kind
        self.set(n, 0, x)
        self.set(n, 1, y)
        return n.outputs[0]

    def scale(self, vec, fac):
        n = self.node("VectorMath")
        n.operation = "MULTIPLY"
        self.set(n, 0, vec)
        self.set(n, 1, fac)
        return n.outputs[0]

    def tex(self, scale, detail=3, rough=0.58, dist=0, vec=None):
        return self.node(
            "TexNoise",
            Vector=self.coord if vec is None else vec,
            Scale=scale,
            Detail=detail,
            Roughness=rough,
            Distortion=dist,
        ).outputs[0]

    def ramp(self, f, pts):
        node = self.node("ValToRGB", Fac=f)
        r = node.color_ramp
        for i, (k, c) in enumerate(pts):
            e = r.elements[i] if i < 2 else r.elements.new(k)
            e.position = k
            e.color = (*(c if isinstance(c, tuple) else (c, c, c)), 1)
        return node.outputs[0]

    def bump(self, h, amp, d, normal=None):
        b = self.node("Bump", Height=h, Strength=amp, Distance=d)
        if normal is not None:
            self.set(b, "Normal", normal)
        self.set(self.b, "Normal", b.outputs[0])
        return b.outputs[0]


def flat(*args):
    return Surface(*args).m


def glow(name, c, power):
    s = Surface(name, (0, 0, 0))
    s.set(s.out, "Surface", s.node("Emission", Color=(*c, 1), Strength=power).outputs[0])
    return s.m


def aim(o, target):
    o.rotation_euler = (V(target) - o.location).to_track_quat("-Z", "Y").to_euler()


def panel(name, position, target, wh, rgb, energy):
    d = bpy.data.lights.new(name, "AREA")
    d.shape = "RECTANGLE"
    d.size, d.size_y = wh
    d.energy = energy
    d.color = rgb
    o = obj(name, d)
    o.location = position
    aim(o, target)
    return o


def workshop():
    r = Random(324)
    s = Surface("Waxed black walnut", (0.1, 0.05, 0.02))
    grain = s.tex(3.6, 5, 0.57, 0.53, s.scale(s.coord, (0.32, 6.1, 1.8)))
    pores = s.tex(32, 3, 0.55, 0.3, s.scale(s.coord, (0.21, 5.2, 2)))
    t = s.op("ADD", s.op("MULTIPLY", grain, 0.72), s.op("MULTIPLY", pores, 0.28))
    s.set(
        s.b,
        "Base Color",
        s.ramp(
            t,
            [
                (0.29, (0.019, 0.008, 0.003)),
                (0.415, (0.049, 0.017, 0.009)),
                (0.54, (0.105, 0.043, 0.019)),
                (0.66, (0.19, 0.073, 0.035)),
            ],
        ),
    )
    s.set(s.b, "Roughness", s.ramp(s.tex(4), [(0.25, 0.266), (0.72, 0.58)]))
    s.bump(s.op("ADD", grain, pores), 0.57, 0.012)
    scratch = flat("Open grain", (0.016, 0.005, 0.002), 0.81)
    sliver = flat("Old scratches", (0.215, 0.096, 0.031), 0.46)
    e = Random(89)
    verts = []
    faces = []
    ids = []
    for j in range(912):
        x = e.uniform(-2, 2)
        y = e.uniform(-2.8, 0.6)
        if abs(y + 0.92) < 0.017:
            continue
        w = e.uniform(0.001, 0.0038)
        u = e.random() ** 2 * 0.39 + 0.015
        v = u * e.gauss(0, 0.036 if j < 795 else 0.39)
        k = len(verts)
        verts.extend([(x - u, y - v, 0.0004), (x, y - w, 0.0004), (x + u, y + v, 0.0004), (x, y + w, 0.0004)])
        faces.append((k, k + 1, k + 2, k + 3))
        ids.append(int(e.random() > 0.75))
    geo("Workbench scars", verts, faces, [scratch, sliver], ids)
    for j in range(-3, 6):
        box("Walnut bench", (-1 + r.random(), j * 1.68 - 0.08, -0.12), (15, 1.673, 0.24), s.m, 0.012)
    iron = flat("Blued steel", (0.061, 0.067, 0.071), 0.34, 0.81)
    brass = flat("Old brass", (0.37, 0.197, 0.073), 0.35, 0.75)
    paper = flat("Manila", (0.22, 0.118, 0.061), 0.76)
    # Two planes of depth behind the sample, then a high bank of windows.
    for i in range(9):
        box(
            "Ledger paper",
            (-2.85 + r.uniform(-0.05, 0.04), 2, 0.012 + i * 0.018),
            (1.92, 1.31, 0.014),
            paper,
            0.005,
            -0.28 + r.random() * 0.04,
        )
    box(
        "Ledger binding",
        (-2.85, 2, 0.19),
        (1.99, 1.36, 0.053),
        flat("Bookcloth", (0.028, 0.053, 0.041)),
        0.014,
        -0.26,
    )
    glass = flat("Amber apothecary glass", (0.215, 0.066, 0.017), 0.216, 0.17, 0.41)
    for x, y, rad, h in [
        (1.75, 2.85, 0.43, 1.64),
        (-2.71, 2.25, 0.38, 1.34),
        (-2.15, 2.13, 0.25, 0.94),
        (0.06, 2.33, 0.31, 1.15),
        (1.12, 3.46, 0.25, 1.09),
    ]:
        lathe(
            "Specimen bottle",
            x,
            y,
            [
                (a * rad, b * h)
                for a, b in [
                    (0, 0),
                    (0.89, 0),
                    (0.99, 0.03),
                    (1, 0.09),
                    (1, 0.68),
                    (0.97, 0.74),
                    (0.84, 0.78),
                    (0.44, 0.812),
                    (0.37, 0.84),
                    (0.37, 0.92),
                    (0.45, 0.93),
                    (0.45, 0.97),
                    (0.31, 0.97),
                    (0.29, 0.84),
                    (0.3, 0.8),
                    (0.9, 0.71),
                    (0.9, 0.095),
                    (0, 0.095),
                ]
            ],
            glass,
        )
        lathe(
            "Ground stopper",
            x,
            y,
            [(0, h * 0.93), (0.33 * rad, h * 0.93), (0.48 * rad, h * 1.04), (0, h * 1.04)],
            brass,
        )
    for z, rad in [(0.006, 0.69), (0.08, 0.67), (0.108, 0.65)]:
        lathe(
            "Stacked brass lids",
            1.58,
            1.05,
            [(0, z), (rad, z), (rad + 0.01, z + 0.005), (rad, z + 0.022), (0, z + 0.022)],
            brass,
        )
    paint = flat("Workshop green", (0.043, 0.078, 0.071), 0.65)
    box("Wainscot", (0, 6.1, 1), (20, 0.35, 6), paint)
    panes = [
        glow("Overcast panes", (0.28, 0.524, 0.671), 0.26),
        glow("Afternoon panes", (0.313, 0.544, 0.661), 0.46),
    ]
    for i in range(-5, 6):
        for j in range(4):
            box("Clerestory", (i * 1.32, 5.88, 1.58 + 1.43 * j), (1.21, 0.06, 1.33), panes[int(i < 0)])
    box("Sill", (0, 5.67, 0.85), (18, 0.45, 0.14), iron, 0.04)
    for i in range(10):
        box("Partitions", (i * 1.32 - 5.94, 5.67, 2), (0.08, 0.26, 6), paint, 0.018)
    shade = flat("Aged timber", (0.053, 0.024, 0.011), 0.66)
    box("Upright", (-2.12, 4.74, 2), (0.43, 0.64, 6), shade, 0.016)
    box("Cross brace", (-0.75, 4.35, 1.06), (4.3, 0.41, 0.17), shade, 0.01)
    for i in range(5):
        x = r.uniform(-2.15, 0.34)
        y = r.uniform(3.21, 4)
        rad = r.uniform(0.17, 0.28)
        h = r.uniform(0.63, 1.23)
        lathe(
            "Tins",
            x,
            y,
            [(0, 0), (rad, 0), (rad, h), (rad * 1.06, h), (rad * 1.06, h + 0.06), (0, h + 0.06)],
            iron,
        )
        lathe("Brass lip", x, y, [(rad * 1.07, h - 0.015), (rad * 1.07, h + 0.01)], brass)
    panel("Low western light", (-2.51, 3.6, 1.67), (0, 0, 0.45), (0.64, 1.48), (1, 0.544, 0.272), 177)
    panel("Cut of sunlight", (-2.69, -0.68, 1.36), (0, 0, 0.6), (0.69, 0.47), (1, 0.602, 0.329), 64)
    panel("Sky strip", (1.92, 0.24, 1.78), (0, 0, 0.36), (0.88, 2.1), (0.383, 0.707, 1), 63)
    panel("Cool bounce", (-0.88, -2.41, 1.21), (0, 0, 0.42), (2.9, 1.4), (0.58, 0.794, 1), 33)
    panel("Warm glint", (-1.23, 1.23, 0.64), (0, 0, 0.43), (0.49, 0.48), (1, 0.703, 0.466), 21)


A, B, H = 0.66, 0.49, 0.93


def specimen(pulp):
    s = Surface("Wood pulp in ice" if pulp else "Meltwater lens", (0.96, 0.985, 1), 0.11, 0, 0.985, 1.313)
    crust = s.node("Attribute")
    crust.attribute_name = "Bloom"
    cloudy = s.tex(8, 5, 0.66, 0.41)
    grain = s.tex(142, 2, 0.59)
    f = s.op("ADD", s.op("MULTIPLY", crust.outputs["Fac"], 0.39), cloudy)
    frost = s.ramp(f, [(0.51, 0), (0.712, 0.157), (0.969, 0.85)])
    s.set(s.b, "Roughness", s.op("ADD", 0.074, s.op("MULTIPLY", frost, 0.69)))
    s.set(s.b, "Transmission Weight", s.op("SUBTRACT", 0.939 if pulp else 0.992, s.op("MULTIPLY", frost, 0.73)))
    a = s.bump(s.tex(15, 4, 0.52, 0.22), 0.28, 0.015)
    s.bump(grain, s.op("ADD", 0.045, s.op("MULTIPLY", frost, 0.81)), 0.006, a)

    s.set(s.b, "Base Color", (0.988, 0.914, 0.791, 1) if pulp else (0.412, 0.766, 0.913, 1))
    verts = []
    faces = []
    attr = []
    ids = {}
    steps = (66, 49, 47)
    half = V((A, B, H / 2))

    def vertex(ijk):
        if ijk in ids:
            return ids[ijk]
        p = V([(2 * i / n - 1) * h for i, n, h in zip(ijk, steps, half)])
        wobble = noise.fractal(p * 3.67, 1.12, 2.16, 4)
        rad = 0.07 + 0.035 * wobble
        core = V([max(-h + rad, min(h - rad, w)) for w, h in zip(p, half)])
        normal = (p - core).normalized()
        d = sorted(h - abs(k) for h, k in zip(half, p))[1]
        close = exp(-max(0, d) / 0.081)
        crust = close + max(0, wobble * 0.3)
        q = core + normal * (
            rad + 0.012 * wobble + (0.0021 + 0.013 * close) * noise.fractal(p * 19, 1.19, 2, 3)
        )
        q.z += H / 2 - 0.009
        ids[ijk] = len(verts)
        verts.append(q[:])
        attr.append(crust)
        return len(verts) - 1

    for ax in range(3):
        i = (ax + 1) % 3
        j = (ax + 2) % 3
        for side in [0, 1]:
            for a in range(steps[i]):
                for b in range(steps[j]):
                    f = []
                    for da, db in [(0, 0), (1, 0), (1, 1), (0, 1)]:
                        idx = [0, 0, 0]
                        idx[ax] = steps[ax] * side
                        idx[i] = a + da
                        idx[j] = b + db
                        f.append(vertex(tuple(idx)))
                    faces.append(f if side else f[::-1])
    o = geo("Sample", verts, faces, s.m, smooth=True)
    col = o.data.attributes.new("Bloom", "FLOAT", "POINT")
    col.data.foreach_set("value", attr)
    sub = o.modifiers.new("Melted corners", "SUBSURF")
    sub.render_levels = 1


def beads(name, spec, m, k=8, rings=5, invert=False):
    verts = []
    faces = []
    ring = [
        (sin(pi * j / rings) * cos(TAU * i / k), sin(pi * j / rings) * sin(TAU * i / k), -cos(pi * j / rings))
        for j in range(rings + 1)
        for i in range(k)
    ]
    for x, y, z, a, b, c in spec:
        offset = len(verts)
        verts.extend((x + a * u, y + b * v, z + c * w) for u, v, w in ring)
        for j in range(rings):
            for i in range(k):
                n = offset + j * k
                u = n + i
                v = n + (i + 1) % k
                faces.append((u, u + k, v + k, v) if invert else (u, v, v + k, u + k))
    return geo(name, verts, faces, m, smooth=True)


def water():
    r = Random(883)
    drops = flat("Surface droplets", (0.946, 0.995, 1), 0.058, 0, 1, 1.33)
    v = [(0, 0, 0.005)]
    for i in range(384):
        t = i * TAU / 384
        d = (
            1
            + 0.085 * sin(4 * t)
            + 0.062 * cos(7 * t)
            + 0.075 * noise.fractal(V((cos(t) * 3, sin(t) * 3, 0)), 1.3, 2, 4)
        )
        v.append((0.89 * d * cos(t), 0.71 * d * sin(t), 0.005))
    puddle = geo("Waterline", v, [(0, i + 1, 1 + (i + 1) % 384) for i in range(384)], drops)
    puddle.modifiers.new("Film", "SOLIDIFY").thickness = 0.016
    b = puddle.modifiers.new("Meniscus", "BEVEL")
    b.width = 0.0048
    b.segments = 3
    b.use_clamp_overlap = False
    specks = []
    for i in range(185):
        x = r.uniform(-1.4, 1.4)
        y = r.uniform(-1.76, 1.12)
        if x * x / 0.84 + y * y / 0.59 < 1:
            continue
        a = 0.002 + 0.045 * r.random() ** 4
        specks.append((x, y, -a * 0.27, a, a * 0.96, a * 0.89))
    for i in range(130):
        x, y, z = r.uniform(-0.58, 0.58), r.uniform(-0.41, 0.41), r.uniform(0.07, H - 0.075)
        a = 0.003 + 0.022 * r.random() ** 4
        if i < 80:
            specks.append((x, -B + 0.32 * a, z - 0.009, a, 0.76 * a, 1.18 * a))
        else:
            specks.append((A - 0.32 * a, y, z - 0.009, 0.76 * a, a, 1.22 * a))
    for i in range(71):
        x = r.uniform(-0.525, 0.52)
        y = r.uniform(-0.372, 0.383)
        a = 0.003 + 0.014 * r.random() ** 3
        specks.append((x, y, H - 0.009 - 0.17 * a, a, a, 0.914 * a))
    beads("Condensation", specks, drops, 12, 7)


def bubbles(pulp):
    r = Random(945)
    specks = []
    for j in range(83 if not pulp else 18):
        x, y, z = r.uniform(-0.56, 0.56), r.uniform(-0.4, 0.4), r.uniform(0.12, 0.78)
        for i in range(r.randint(6, 29)):
            a = 0.00092 + 0.0066 * r.random() ** 5
            specks.append(
                (x + r.gauss(0, 0.03), y + r.gauss(0, 0.02), z + r.gauss(0, 0.046), a, a, a * r.uniform(1, 2.3))
            )
    for i in range(195):
        a = 0.001 + 0.017 * r.random() ** 5
        specks.append(
            (r.uniform(-0.56, 0.56), r.uniform(-0.4, 0.4), r.uniform(0.08, 0.85), a, a, a * r.uniform(1, 1.44))
        )
    beads("Trapped air", specks, flat("Air boundary", (1, 1, 1), 0.074, 0, 1, 1.31), invert=True)


def fracture(n):
    # Grow the fault by path distance, with daughter branches starting
    # only once the main line reaches their junction. Four exposures are
    # an editorial visualization of the event, not a physical simulation.
    onset = min(32, max(1, n - 4))
    stages = [[], [], [], []]
    ice_dust = [[], [], [], []]
    dust_rng = Random(8317)
    r = Random(218)
    m = Surface("Fault planes", (0.91, 0.973, 1), 0.138, 0.135, 0.881, 1.17)
    m.bump(m.tex(47, 2), 0.11, 0.003)
    s = Surface("Raking glint", (0.86, 0.94, 1), 0.34, 0.31, 0.48)
    pos = s.node("NewGeometry").outputs["Position"]
    sep = s.node("SeparateXYZ", Vector=pos)
    d = s.op("ADD", sep.outputs[2], s.op("MULTIPLY", sep.outputs[0], 0.36))
    key = s.node("Value").outputs[0]
    for frame, v in [
        (onset - 1, 1.124),
        (onset, 0.819),
        (onset + 1, 0.681),
        (onset + 2, 0.515),
        (onset + 3, 0.361),
        (onset + 7, 0.079),
        (onset + 11, -0.235),
    ]:
        key.default_value = v
        key.keyframe_insert("default_value", frame=frame)
    line = s.op("SUBTRACT", d, key)
    line = s.op("MULTIPLY", line, line)
    bright = s.op("DIVIDE", 0.029, s.op("ADD", line, 0.0037))
    s.set(s.b, "Emission Color", (1, 0.9, 0.673, 1))
    s.set(s.b, "Emission Strength", s.op("ADD", 0.27, bright))
    verts = []

    def branch(start, end, width, depth, offset=0):
        start = V(start)
        end = V(end)
        diff = end - start
        # Recursive midpoint split, with protected endpoints.
        points = [start, end]
        for count in range(6 if depth > 0 else 3):
            pts = [points[0]]
            for a, b in pairwise(points):
                off = V((r.uniform(-1, 1), r.uniform(-0.7, 0.7), r.uniform(-1, 1)))
                pts.extend([(a + b) * 0.5 + off * (b - a).length * 0.104, b])
            points = pts
        cross = V((-diff.z, 0, diff.x)).normalized()
        rake = r.uniform(-0.57, 0.53)
        deep = V((0, 1, 0)) + cross * rake
        for i, p in enumerate(points):
            frac = i / (len(points) - 1)
            thick = (1 - 0.94 * frac) ** 0.73 * width
            root = p + deep * 0.0017 * r.random()
            sparkle = 0.001 + 0.0063 * r.random() ** 2
            k = len(verts)
            verts.extend(
                [
                    root[:],
                    (root + cross * sparkle * (min(1, thick * 37)))[:],
                    (root + deep * thick + cross * (thick * 0.054 * sin(17 * frac)))[:],
                ]
            )
            if i:
                distance = offset + frac * diff.length
                stage = min(3, int(distance / 0.298))
                stages[stage].extend(
                    [
                        ((k - 3, k - 2, k + 1, k), 1 if r.random() < 0.93 else 0),
                        ((k - 2, k - 1, k + 2, k + 1), 0),
                    ]
                )
                # Fine white inclusions at the edges of the fault. Keep them
                # behind the wet surface. No outward burst of fragments.
                if depth and dust_rng.random() < 0.53:
                    for _ in range(dust_rng.randint(2, 7)):
                        p0 = root + V(
                            (dust_rng.gauss(0, 0.011), dust_rng.gauss(-0.006, 0.008), dust_rng.gauss(0, 0.013))
                        )
                        size = 0.0005 + 0.00225 * dust_rng.random() ** 2
                        ice_dust[stage].append((*p0, size, size * 0.71, size * dust_rng.uniform(0.71, 1.9)))
        if depth:
            for count in range(7 if depth == 2 else 3):
                i = r.randint(3, len(points) - 5)
                a = points[i]
                b = a + diff * r.uniform(0.055, 0.198) + cross * r.choice([-1, 1]) * r.uniform(0.025, 0.132)
                b.z = min(H - 0.036, max(0.05, b.z))
                b.x = max(-0.56, min(0.56, b.x))
                branch(
                    a, b, width * r.uniform(0.08, 0.34), depth - 1, offset + diff.length * i / (len(points) - 1)
                )
        return points

    root = branch((0.28, -0.424, 0.91), (-0.29, -0.404, 0.033), 0.32, 2)
    branch(root[14], (0.574, -0.412, 0.34), 0.15, 1, 0.229)
    branch(root[27], (-0.555, -0.416, 0.635), 0.148, 1, 0.441)
    branch(root[50], (-0.49, -0.38, 0.107), 0.059, 1, 0.816)
    dust = flat("Internal ice crystals", (0.89, 0.966, 1), 0.31, 0.13, 0.27, 1.312)
    for i, stage in enumerate(stages):
        faces, idx = zip(*stage)
        # Re-index to avoid unrelated vertices padding each object's bounds.
        subset = sorted({v for face in faces for v in face})
        indices = {v: j for j, v in enumerate(subset)}
        layer = geo(
            "Internal fracture",
            [verts[k] for k in subset],
            [tuple(indices[k] for k in face) for face in faces],
            [m.m, s.m],
            idx,
        )
        flecks = beads("Stress whitening", ice_dust[i], dust, 6, 4)
        for o in [layer, flecks]:
            for f, hidden in [(onset + i - 1, True), (onset + i, False)]:
                o.hide_render = hidden
                o.keyframe_insert("hide_render", frame=f)
                o.hide_viewport = hidden
                o.keyframe_insert("hide_viewport", frame=f)


def camera(shot, sc):
    # The last pose of ice is exactly the first pose of pulp. Frame each
    # from 1 through frame_end. A hard cut keeps the move continuous.
    data = bpy.data.cameras.new("Close focus 68")
    cam = obj("Dolly", data)
    sc.camera = cam
    data.lens = 68
    data.dof.use_dof = True
    data.dof.aperture_fstop = 0.349
    data.dof.aperture_blades = 9
    data.dof.aperture_ratio = 1
    for f, u in [(1, 0), (sc.frame_end, 1)]:
        s = (int(shot == "pulp") + u) / 2
        a = 0.275 + 0.33 * s
        elev = 0.384 - 0.165 * s
        d = 6.88 - 0.684 * s
        target = V((0, -0.01, 0.255))
        cam.location = target + d * V((sin(a) * cos(elev), -cos(a) * cos(elev), sin(elev)))
        aim(cam, target)
        data.dof.focus_distance = d - 0.402 - 0.088 * s
        cam.keyframe_insert("location", frame=f)
        cam.keyframe_insert("rotation_euler", frame=f)
        data.dof.keyframe_insert("focus_distance", frame=f)
    for d in [cam, data]:
        for curve in d.animation_data.action.fcurves:
            for k in curve.keyframe_points:
                k.interpolation = "LINEAR"


def build(shot):
    """Populate the current empty scene. Set frame_end before calling."""
    sc = bpy.context.scene
    if shot not in ("ice", "pulp"):
        raise ValueError(shot)
    world = bpy.data.worlds.new("Glacial skylight")
    world.use_nodes = True
    w = world.node_tree.nodes["Background"]
    w.inputs["Color"].default_value = (0.047, 0.095, 0.167, 1)
    w.inputs["Strength"].default_value = 0.36
    sc.world = world
    workshop()
    specimen(shot == "pulp")
    water()
    bubbles(shot == "pulp")
    if shot == "ice":
        fracture(sc.frame_end)
    else:
        fibres()
    camera(shot, sc)


def fibres():
    """A matted centre, branching ribbons within the outer lens, dry curls on the bench."""
    r = Random(3817)
    pigments = [
        (0.205, 0.073, 0.019),
        (0.63, 0.4, 0.174),
        (0.385, 0.151, 0.053),
        (0.881, 0.687, 0.443),
        (0.523, 0.321, 0.172),
        (0.84, 0.61, 0.275),
        (0.135, 0.065, 0.021),
    ]
    mats = [flat("Pulp strand", c, 0.66) for c in pigments]
    core = Surface("Dense pulp", (0.2, 0.08, 0.04), 0.67)
    wave = core.tex(9, 5, 0.68, 1.2, core.scale(core.coord, (0.95, 1.2, 1.52)))
    strand = core.tex(71, 3, 0.63, 0.52, core.scale(core.coord, (0.38, 1.7, 3.8)))
    t = core.op("ADD", core.op("MULTIPLY", wave, 0.47), core.op("MULTIPLY", strand, 0.29))
    cloud = core.tex(3.71, 4, 0.63, 0.41, core.scale(core.coord, (0.91, 1.22, 1.85)))
    t = core.op("ADD", t, core.op("MULTIPLY", cloud, 0.24))
    core.set(
        core.b,
        "Base Color",
        core.ramp(
            t,
            [
                (0.32, (0.11, 0.045, 0.011)),
                (0.44, (0.354, 0.156, 0.038)),
                (0.56, (0.811, 0.576, 0.279)),
                (0.69, (0.96, 0.857, 0.641)),
            ],
        ),
    )
    core.bump(strand, 0.49, 0.013)
    core.set(core.b, "Emission Color", (0.863, 0.579, 0.302, 1))
    core.set(core.b, "Emission Strength", core.ramp(cloud, [(0.25, 0.018), (0.57, 0.055), (0.761, 0.197)]))
    box("Compressed centre", (0, 0, H / 2), (1.22, 0.874, 0.836), core.m, 0.083)
    verts = []
    faces = []
    idx = []

    def strip(p, u, v, length, w, tag, bend, turn=0, K=5):
        phase = r.random() * TAU
        for i in range(K + 1):
            h = i / K
            alpha = h * turn
            t = (h - 0.5) if turn == 0 else sin(alpha) / turn
            b = (1 - cos(alpha)) / turn if turn else 0
            q = (
                p
                + u * (length * t)
                + v * (length * b + bend * sin(h * pi + phase) + r.uniform(-0.21, 0.21) * w)
            )
            across = (v * cos(alpha) - u * sin(alpha)) * (
                w * 0.54 * (0.14 + sin(pi * h) ** 0.49) * r.uniform(0.58, 1.35)
            )
            k = len(verts)
            verts.extend([(q + across)[:], (q - across)[:]])
            if i:
                faces.append((k - 2, k - 1, k + 1, k))
                idx.append(tag)

    for i in range(17381):
        axis = r.choice([0, 1, 1, 1, 2, 2])
        a, b = (axis + 1) % 3, (axis + 2) % 3
        p = V((0, 0, H / 2))
        half = (A, B, H / 2)
        p[axis] += ([1, -1, 1][axis]) * (half[axis] - r.uniform(0.018, 0.079))
        p[a] += r.uniform(-1, 1) * (half[a] - 0.058)
        p[b] += r.uniform(-1, 1) * (half[b] - 0.058)
        ra = r.gauss(0, 0.48) + 0.39 * sin(6 * p.x + 9 * p.z)
        if axis == 1:
            ra += pi * 0.5
        if i % 5 == 0:
            ra = r.random() * TAU
        u = V((0, 0, 0))
        v = u.copy()
        u[a] = cos(ra)
        u[b] = sin(ra)
        v[a] = -sin(ra)
        v[b] = cos(ra)
        v[axis] = r.uniform(-0.34, 0.34)
        length = 0.007 + (0.073 if i % 5 == 0 else 0.046) * r.random() ** 2
        centered = p - V((0, 0, H / 2))
        length = min(length, 1.7 * (half[a] - abs(centered[a])), 1.7 * (half[b] - abs(centered[b])))
        strip(p, u, v, length, r.uniform(0.00132, 0.0074), r.randrange(7), 0.076 * length)
    for center, spread, N in [
        ((-0.71, -0.64), 0.13, 445),
        ((0.77, -0.14), 0.098, 232),
        ((-0.35, -0.78), 0.155, 171),
        ((0.35, -0.83), 0.186, 89),
        ((0.98, 0.53), 0.18, 260),
    ]:
        for i in range(N):
            dx = r.gauss(0, spread)
            dy = r.gauss(0, spread * 0.72)
            x, y = center[0] + dx, center[1] + dy
            if abs(x) < A + 0.013 and abs(y) < B + 0.008:
                continue
            h = 0.071 * exp(-(dx * dx + dy * dy) / (spread * spread * 1.3)) * (N / 445)
            p = V((x, y, 0.012 + h * r.random()))
            ra = r.random() * TAU
            u = V((cos(ra), sin(ra), r.uniform(-0.118, 0.118)))
            v = V((-sin(ra), cos(ra), r.uniform(0.02, 0.63)))
            length = 0.011 + 0.133 * r.random() ** 3
            strip(p, u, v, length, r.uniform(0.0017, 0.013), r.randrange(1, 6), length * 0.13)
    # A few curls of planer waste. A ribbon wraps around a horizontal
    # axis, resting on the bench along its lower edge.
    for x, y, angle in [
        (-0.51, -0.826, 0.89),
        (-0.71, -0.68, 0.82),
        (0.713, -0.526, -0.8),
        (0.282, -0.794, 1.24),
        (-0.83, 0.08, 0.7),
    ]:
        p = V((x, y, 0.008))
        u = V((cos(angle), sin(angle), 0))
        v = V((-sin(angle), cos(angle), 0))
        radius = r.uniform(0.021, 0.039)
        tag = r.choice([1, 3, 5])
        width = r.uniform(0.008, 0.022)
        turn = r.uniform(4.9, 7.23)
        for i in range(42):
            t = i / 41
            a = t * turn - 0.52
            q = p + u * (radius * sin(a) * (1 - 0.21 * t)) + v * (t * 0.056)
            q.z += radius * (1 - 0.25 * t) * (1 - cos(a))
            wing = (v + V((0, 0, 0.26 * sin(1.23 * a)))) * width * r.uniform(0.83, 1.04)
            k = len(verts)
            verts.extend([(q - wing)[:], (q + wing)[:]])
            if i:
                faces.append((k - 2, k - 1, k + 1, k))
                idx.append(tag)
    geo("Embedded cellulose and shavings", verts, faces, mats, idx)
