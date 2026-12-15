"""Matched workshop portraits of the ice and pulp samples. Original geometry.

Appearance references only, no external assets used.
https://journals.pan.pl/Content/129472/PDF/art13_int.pdf?handler=pdf#page=9 (figure 4)
https://commons.wikimedia.org/wiki/File:Block_of_pykrete.jpg
https://unsplash.com/photos/close-up-of-ice-with-trapped-air-bubbles-zEGnvch2eeQ
Window and amber/blue light reference https://x.com/sharifshameem/status/2131470229683548483
Use build("ice") or build("pulp") in an empty Cycles scene.
The pulp portrait changes to an extreme close-up halfway through the shot.
The liquid follows the surface with animated geometry. It is an illustration
of meltwater and embedded fibres, with no simulated strength measurement.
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
    verts = [
        (x + r * cos(TAU * i / K), y + r * sin(TAU * i / K), z) for r, z in profile for i in range(K)
    ]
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
        for k, v in [
            ("Roughness", rough),
            ("Metallic", metal),
            ("Transmission Weight", trans),
            ("IOR", ior),
        ]:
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
        verts.extend(
            [(x - u, y - v, 0.0004), (x, y - w, 0.0004), (x + u, y + v, 0.0004), (x, y + w, 0.0004)]
        )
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
    s = Surface(
        "Wood pulp in ice" if pulp else "Meltwater lens", (0.96, 0.985, 1), 0.11, 0, 0.985, 1.313
    )
    crust = s.node("Attribute")
    crust.attribute_name = "Bloom"
    cloudy = s.tex(8, 5, 0.66, 0.41)
    grain = s.tex(142, 2, 0.59)
    f = s.op("ADD", s.op("MULTIPLY", crust.outputs["Fac"], 0.39), cloudy)
    frost = s.ramp(f, [(0.51, 0), (0.712, 0.157), (0.969, 0.85)])
    s.set(s.b, "Roughness", s.op("ADD", 0.074, s.op("MULTIPLY", frost, 0.69)))
    s.set(
        s.b,
        "Transmission Weight",
        s.op("SUBTRACT", 0.986 if pulp else 0.992, s.op("MULTIPLY", frost, 0.73)),
    )
    a = s.bump(s.tex(15, 4, 0.52, 0.22), 0.113 if pulp else 0.28, 0.015)
    s.bump(grain, s.op("ADD", 0.016 if pulp else 0.045, s.op("MULTIPLY", frost, 0.81)), 0.006, a)

    s.set(s.b, "Base Color", (0.747, 0.895, 0.968, 1) if pulp else (0.412, 0.766, 0.913, 1))
    verts = []
    faces = []
    attr = []
    ids = {}
    if pulp:
        # The bead is immersed in the outer film. Where a transmitted ray
        # hits this face from just outside, don't add a second air interface.
        light = s.node("LightPath")
        side = s.node("NewGeometry").outputs["Backfacing"]
        near = s.op("LESS_THAN", light.outputs["Ray Length"], 0.084)
        transmitted = s.op("GREATER_THAN", light.outputs["Transmission Depth"], 0.5)
        wet = s.op("MULTIPLY", s.op("MULTIPLY", near, transmitted), s.op("SUBTRACT", 1, side))
        blend = s.node("MixShader", Fac=wet)
        s.set(blend, 1, s.b.outputs[0])
        s.set(blend, 2, s.node("BsdfTransparent").outputs[0])
        s.set(s.out, "Surface", blend.outputs[0])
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
        (
            sin(pi * j / rings) * cos(TAU * i / k),
            sin(pi * j / rings) * sin(TAU * i / k),
            -cos(pi * j / rings),
        )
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
                (
                    x + r.gauss(0, 0.03),
                    y + r.gauss(0, 0.02),
                    z + r.gauss(0, 0.046),
                    a,
                    a,
                    a * r.uniform(1, 2.3),
                )
            )
    for i in range(195):
        a = 0.001 + 0.017 * r.random() ** 5
        specks.append(
            (
                r.uniform(-0.56, 0.56),
                r.uniform(-0.4, 0.4),
                r.uniform(0.08, 0.85),
                a,
                a,
                a * r.uniform(1, 1.44),
            )
        )
    beads("Trapped air", specks, flat("Air boundary", (1, 1, 1), 0.074, 0, 1, 1.31), invert=True)


def fracture(n):
    """A four-frame illustration of an opening fault, timed to the ice break."""
    onset = min(int(bpy.context.scene.get("beat_ice_break", 32)), max(1, n - 4))
    advance = 0.298
    r = Random(218)
    stages = [[], [], [], []]
    verts, scatter, travel = [], [], []
    specks = [[] for _ in stages]
    dust = Random(8317)
    # The paired faces look into a thin air gap. A ray in the ice hits
    # the back of the first face, as it does at the trapped bubbles.
    s = Surface("Split ice / air", (0.978, 0.994, 1), 0.07, 0, 0.991, 1.313)
    rim = s.node("Attribute")
    rim.attribute_name = "Crushed edge"
    path = s.node("Attribute")
    path.attribute_name = "Front distance"
    grain = s.tex(93, 2, 0.62)
    s.bump(s.tex(38, 3), 0.09, 0.004)
    mist = s.op("MULTIPLY", rim.outputs["Fac"], s.ramp(grain, [(0.29, 0.08), (0.67, 1)]))
    s.set(s.b, "Roughness", s.op("ADD", 0.033, s.op("MULTIPLY", mist, 0.23)))
    s.set(s.b, "Transmission Weight", s.op("SUBTRACT", 0.996, s.op("MULTIPLY", mist, 0.51)))
    # Brief raking light on rough facets trails the advancing front.
    key = s.node("Value").outputs[0]
    for frame, v in [(onset - 1, -0.08), (onset, 0.158), (onset + 3, 0.974), (onset + 6, 1.79)]:
        key.default_value = v
        key.keyframe_insert("default_value", frame=frame)
    d = s.op("SUBTRACT", path.outputs["Fac"], key)
    bright = s.op("DIVIDE", 0.064, s.op("ADD", s.op("MULTIPLY", d, d), 0.012))
    s.set(s.b, "Emission Color", (0.954, 0.967, 1, 1))
    s.set(s.b, "Emission Strength", s.op("MULTIPLY", mist, s.op("ADD", 1.55, bright)))

    # Some parts of the two surfaces still touch. Clear islands leave
    # the transmitted image of the bench intact between mirrored patches.
    cloud = s.tex(13, 4, 0.64, 0.25, s.scale(s.coord, (1.42, 0.66, 1.77)))
    contact = s.ramp(cloud, [(0.31, 0.02), (0.465, 0.09), (0.613, 0.41), (0.738, 1)])
    mix = s.node("MixShader", Fac=s.op("MULTIPLY", contact, s.op("SUBTRACT", 1, rim.outputs["Fac"])))
    s.set(mix, 1, s.b.outputs[0])
    s.set(mix, 2, s.node("BsdfTransparent").outputs[0])
    s.set(s.out, "Surface", mix.outputs[0])

    def plane(guides, width, offset=0):
        # Pairs of control points on the near and far edges of the fault.
        # Both edges meander independently between the pinned junctions.
        guides = [(V(a), V(a).lerp(V(b), 0.59)) for a, b in guides]
        levels = 3
        steps = 2**levels
        rows = [guides[0]]
        dist = [offset]
        for (a, b), (c, d) in pairwise(guides):
            section = [(a, b), (c, d)]
            for _ in range(levels):
                split = [section[0]]
                for left, right in pairwise(section):
                    mid = []
                    for p, q in zip(left, right):
                        jitter = V([r.uniform(-1, 1) for _ in range(3)])
                        mid.append((p + q) * 0.5 + jitter * ((p - q).length * 0.101))
                    split.extend([tuple(mid), right])
                section = split
            rows.extend(section[1:])
            start = dist[-1]
            dist.extend(start + (a - c).length * i / steps for i in range(1, steps + 1))

        fractions = (0, 0.038, 0.125, 0.27, 0.48, 0.71, 0.927, 1)
        whitening = (1, 0.57, 0.05, 0.018, 0, 0.006, 0.08, 0.46)
        stride = 2 * len(fractions)
        for i, (a, b) in enumerate(rows):
            along = rows[min(i + 1, len(rows) - 1)][0] - rows[max(0, i - 1)][0]
            normal = along.cross(b - a).normalized()
            stage = min(3, int(dist[i] / advance))
            if width > 0.00065 and dust.random() < 0.31:
                center = a.lerp(b, dust.choice([0, 0.06, 0.78, 0.98]))
                for _ in range(dust.randint(4, 15)):
                    q = center + V([dust.gauss(0, 0.008) for _ in range(3)])
                    q.z = min(0.903, max(0.024, q.z))
                    size = dust.uniform(0.00058, 0.0026)
                    specks[stage].append((*q, size, size * 0.61, size * dust.uniform(0.75, 1.88)))
            k = len(verts)
            craze = r.uniform(0.22, 1)
            for j, t in enumerate(fractions):
                p = a.lerp(b, t)
                p += normal * (r.uniform(-0.0017, 0.0017) * sin(pi * t))
                opening = width * (0.17 + sin(pi * t) ** 0.56) * (1 - 0.88 * i / (len(rows) - 1))
                # The back of the sheet opens a fraction of a frame later.
                distance = dist[i] + t * 0.064
                for side in (-1, 1):
                    verts.append((p + normal * (side * opening))[:])
                    scatter.append(craze * whitening[j])
                    travel.append(distance)
                faces = stages[min(3, int(distance / advance))]
                h = k + 2 * j
                if j and i:
                    faces.extend(
                        [
                            (h - stride - 2, h - 2, h, h - stride),
                            (h - stride - 1, h - stride + 1, h + 1, h - 1),
                        ]
                    )
                if i and j in (0, len(fractions) - 1):
                    f = (h - stride, h - stride + 1, h + 1, h)
                    faces.append(f if j == 0 else f[::-1])
                if j and i in (0, len(rows) - 1):
                    f = (h - 2, h, h + 1, h - 1)
                    faces.append(f if i == 0 else f[::-1])
        return [(a, b, d) for (a, b), d in zip(rows[::steps], dist[::steps])]

    # The main split opens under the top corner and dives back into
    # the block. The steep fork on the right turns toward the side face.
    main = plane(
        [
            ((0.314, -0.397, 0.899), (0.24, 0.31, 0.895)),
            ((0.215, -0.388, 0.787), (0.246, 0.041, 0.752)),
            ((0.103, -0.431, 0.687), (0.09, -0.038, 0.589)),
            ((0.051, -0.399, 0.562), (0.102, -0.108, 0.482)),
            ((-0.084, -0.381, 0.462), (-0.128, 0.035, 0.356)),
            ((-0.155, -0.354, 0.336), (-0.19, 0.084, 0.283)),
            ((-0.259, -0.319, 0.23), (-0.239, -0.108, 0.152)),
            ((-0.362, -0.337, 0.028), (-0.349, -0.265, 0.031)),
        ],
        0.0019,
    )

    def fork(at, reach, width, knots):
        a, b, d = at
        return plane([(a, a.lerp(b, reach)), *knots], width, d)

    right = fork(
        main[2],
        0.69,
        0.0013,
        [
            ((0.181, -0.346, 0.592), (0.152, -0.019, 0.434)),
            ((0.242, -0.273, 0.51), (0.272, 0.034, 0.32)),
            ((0.351, -0.264, 0.376), (0.406, 0.053, 0.201)),
            ((0.483, -0.197, 0.299), (0.521, -0.046, 0.243)),
            ((0.607, -0.111, 0.246), (0.618, -0.092, 0.239)),
        ],
    )
    left = fork(
        main[3],
        0.55,
        0.0011,
        [
            ((-0.116, -0.409, 0.602), (-0.078, -0.143, 0.641)),
            ((-0.227, -0.423, 0.663), (-0.202, -0.212, 0.668)),
            ((-0.387, -0.37, 0.618), (-0.401, -0.239, 0.609)),
            ((-0.563, -0.316, 0.68), (-0.575, -0.309, 0.679)),
        ],
    )
    fork(
        main[5],
        0.35,
        0.0008,
        [
            ((-0.253, -0.35, 0.318), (-0.271, -0.102, 0.254)),
            ((-0.408, -0.352, 0.223), (-0.475, -0.191, 0.119)),
            ((-0.579, -0.32, 0.18), (-0.579, -0.297, 0.16)),
        ],
    )
    fork(
        right[2],
        0.29,
        0.0008,
        [
            ((0.338, -0.301, 0.487), (0.391, -0.173, 0.487)),
            ((0.509, -0.363, 0.567), (0.511, -0.348, 0.568)),
        ],
    )
    fork(
        left[2],
        0.4,
        0.0007,
        [
            ((-0.274, -0.405, 0.753), (-0.281, -0.331, 0.777)),
            ((-0.359, -0.355, 0.847), (-0.357, -0.343, 0.847)),
        ],
    )
    fork(
        main[4],
        0.35,
        0.0007,
        [
            ((-0.078, -0.235, 0.36), (-0.089, -0.078, 0.337)),
            ((-0.089, -0.153, 0.234), (-0.061, -0.074, 0.259)),
            ((0.055, -0.146, 0.092), (0.053, -0.135, 0.101)),
        ],
    )
    fork(
        main[1],
        0.45,
        0.0007,
        [
            ((0.267, -0.36, 0.73), (0.285, -0.181, 0.683)),
            ((0.432, -0.336, 0.717), (0.437, -0.322, 0.714)),
        ],
    )
    fork(
        left[1],
        0.23,
        0.0007,
        [
            ((-0.193, -0.394, 0.507), (-0.213, -0.306, 0.473)),
            ((-0.289, -0.407, 0.433), (-0.296, -0.398, 0.426)),
        ],
    )

    # A second set of cleavage planes opens off the far edge.
    def deep(at, knots):
        a, b, d = at
        plane([(a.lerp(b, 0.91), b), *knots], 0.00095, d + 0.068)

    deep(
        main[2],
        [
            ((0.035, -0.145, 0.642), (-0.113, 0.201, 0.564)),
            ((-0.058, -0.146, 0.671), (-0.187, 0.177, 0.516)),
            ((-0.249, -0.124, 0.788), (-0.257, -0.11, 0.794)),
        ],
    )
    deep(
        right[2],
        [
            ((0.339, -0.071, 0.417), (0.546, 0.157, 0.287)),
            ((0.475, 0.057, 0.299), (0.553, 0.263, 0.136)),
            ((0.614, 0.201, 0.131), (0.621, 0.235, 0.129)),
        ],
    )

    # Filamentary splinters fan out at bends, some under the face,
    # some branching off the rear of the gap.
    for at, dx, dy, dz in [
        (main[2], -0.21, 0.008, 0.065),
        (main[3], 0.051, 0.11, -0.26),
        (main[4], -0.162, -0.047, -0.021),
        (main[6], -0.124, -0.011, -0.018),
        (right[2], 0.025, -0.07, -0.176),
        (right[3], 0.074, 0.031, -0.235),
        (left[3], -0.071, 0.036, -0.124),
        (left[2], -0.175, 0.017, 0.124),
    ]:
        a, b, d = at
        aim = V((dx, dy, dz))
        for j in range(3):
            start = a.lerp(b, j * 0.36)
            end = start + aim * (1 - 0.29 * j) + V([r.uniform(-0.02, 0.02) for _ in range(3)])
            m = start.lerp(end, 0.46) + V([r.uniform(-0.017, 0.017) for _ in range(3)])
            plane(
                [
                    (start, start.lerp(b, 0.16)),
                    (m, m + V((0.009, 0.051, -0.008))),
                    (end, end + V((0, 0.001, 0))),
                ],
                0.00034,
                d + 0.021 * j,
            )

    # Return across the top and into the side visible in the dolly move.
    fork(
        main[0],
        0.26,
        0.0007,
        [
            ((0.283, -0.312, 0.894), (0.208, -0.136, 0.843)),
            ((0.162, -0.245, 0.9), (0.124, -0.201, 0.852)),
            ((0.036, -0.158, 0.907), (0.02, -0.132, 0.903)),
        ],
    )
    fork(
        right[3],
        0.37,
        0.00085,
        [
            ((0.505, -0.111, 0.421), (0.547, 0.056, 0.381)),
            ((0.612, 0.076, 0.541), (0.627, 0.165, 0.517)),
            ((0.634, 0.284, 0.523), (0.64, 0.328, 0.524)),
        ],
    )

    fleck = Surface("Stress whitening", (0.94, 0.984, 1), 0.24, 0, 0.71, 1.313)
    fleck.set(fleck.b, "Emission Color", (0.92, 0.964, 1, 1))
    fleck.set(fleck.b, "Emission Strength", 0.43)
    for i, faces in enumerate(stages):
        subset = sorted({v for face in faces for v in face})
        indices = {v: j for j, v in enumerate(subset)}
        layer = geo(
            "Internal fracture",
            [verts[k] for k in subset],
            [tuple(indices[k] for k in face) for face in faces],
            s.m,
        )
        for name, values in [("Crushed edge", scatter), ("Front distance", travel)]:
            attr = layer.data.attributes.new(name, "FLOAT", "POINT")
            attr.data.foreach_set("value", [values[k] for k in subset])
        dust_layer = beads("Inclusions", specks[i], fleck.m, 6, 4, invert=True)
        for o in (layer, dust_layer):
            for f, hidden in [(onset + i - 1, True), (onset + i, False)]:
                o.hide_render = hidden
                o.keyframe_insert("hide_render", frame=f)
                o.hide_viewport = hidden
                o.keyframe_insert("hide_viewport", frame=f)


def detail(sc, cam, data):
    """Cut between shutter exposures, using a single camera for scene delivery."""
    if sc.frame_end < 8:
        return
    cut = 1 + sc.frame_end // 2
    sc.timeline_markers.new("Meltwater close-up", frame=cut)
    data.dof.aperture_fstop = 0.349
    data.dof.keyframe_insert("aperture_fstop", frame=1)
    for t, x, z, d, a, e, focus, ap in [
        (cut - 1, 0.0, 0.255, 6.25, 0.552, 0.241, 0.477, 0.349),
        (cut, 0.361, 0.712, 1.58, 0.801, 0.201, -0.008, 1.18),
        (sc.frame_end, 0.397, 0.436, 1.15, 0.837, 0.062, 0.019, 1.88),
    ]:
        target = V((x, -0.01 if t < cut - 0.50 else -0.49, z))
        cam.location = target + d * V((sin(a) * cos(e), -cos(a) * cos(e), sin(e)))
        aim(cam, target)
        data.dof.focus_distance = d - focus
        data.dof.aperture_fstop = ap
        cam.keyframe_insert("location", frame=t)
        cam.keyframe_insert("rotation_euler", frame=t)
        data.dof.keyframe_insert("focus_distance", frame=t)
        data.dof.keyframe_insert("aperture_fstop", frame=t)
    n = cut + round(0.30 * (sc.frame_end - cut))
    data.dof.focus_distance = 1.58 - 0.43 * (n - cut) / (sc.frame_end - cut) - 0.031
    data.dof.keyframe_insert("focus_distance", frame=n)
    # The studio uses a centred shutter of 0.46 frame. Position the jump
    # entirely in the unexposed gap, avoiding a smeared or blended cut.
    for ob in (cam, data):
        for curve in ob.animation_data.action.fcurves:
            for key in curve.keyframe_points:
                if key.co.x in (cut - 1, cut):
                    key.co.x += 0.29 if key.co.x == cut - 1 else -0.29
            curve.update()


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
        if shot == "pulp" and u and sc.frame_end >= 8:
            break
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
    if shot == "pulp":
        detail(sc, cam, data)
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
        glass = bpy.data.materials["Amber apothecary glass"].node_tree.nodes["Principled BSDF"]
        glass.inputs["Roughness"].default_value = 0.355
        sc.cycles.sample_clamp_direct = 12
        panel(
            "Strip reflected in dew",
            (-1.79, -1.92, 1.53),
            (0.3, -0.4, 0.6),
            (0.098, 1.13),
            (0.823, 0.904, 1),
            12,
        )
        panel(
            "Cool window at shoulder",
            (1.72, 1.71, 1.56),
            (0.3, -0.4, 0.6),
            (0.92, 1.73),
            (0.523, 0.704, 1),
            45,
        )
        if sc.frame_end >= 8:
            trickle(sc)
        recipients = bpy.data.collections.new("Meltwater glints")
        for o in sc.objects:
            if o.name.startswith(("A bead of meltwater", "Condensed water")):
                recipients.objects.link(o)
        # A bank of uneven workshop windows reflected in moving water.
        for pos, w, h, power in [
            ((-0.74, -1.77, 1.53), 0.43, 0.87, 245),
            ((-0.33, -1.92, 1.53), 0.26, 0.87, 126),
            ((1.63, -1.15, 0.91), 0.47, 1.19, 163),
            ((-1.24, -1.83, 0.38), 1.19, 0.44, 42),
            ((0.44, -2.13, 0.45), 1.10, 1.91, 56),
            ((1.65, -1.31, 0.61), 0.20, 1.07, 266),
            ((-1.86, -1.34, 0.67), 1.32, 1.84, 70),
        ]:
            glint = panel(
                "Window glints", pos, (0.38, -0.49, 0.64), (w, h), (0.646, 0.874, 1), power * 0.69
            )
            glint.light_linking.receiver_collection = recipients
        near_surface_air()
    camera(shot, sc)


def near_surface_air():
    r = Random(113)
    air = []
    for i in range(435):
        x = r.uniform(-0.532, 0.576)
        z = r.uniform(0.08, 0.85)
        rad = 0.0011 + 0.0094 * r.random() ** 4
        if compression(V((x, -B, z))) < 0.04:
            air.append((x, -B + r.uniform(0.019, 0.047), z, rad, rad, rad * r.uniform(1.05, 2.1)))
            for j in range(5):
                a = r.uniform(0.00037, 0.0022)
                air.append((x + r.gauss(0, 0.009), -B + 0.026, z + r.gauss(0, 0.016), a, a, a * 1.43))
    beads("Small trapped air pockets", air, bpy.data.materials["Air boundary"], 10, 7, invert=True)


def trickle(scene):
    """A pinned drop stretches and releases along the irregular ice face.

    A shaped meniscus follows the sample via surface queries. These are
    authored poses of a single bead of water, not a fluid simulation.
    """
    from mathutils.bvhtree import BVHTree

    mesh = bpy.data.objects["Sample"].evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    wall = BVHTree.FromPolygons([v.co for v in mesh.vertices], [p.vertices[:] for p in mesh.polygons])

    def face(x, z):
        pt = wall.ray_cast(V((x, -0.7, z)), V((0, 1, 0)), 0.4)[0]
        return pt.y if pt else -B

    def path(z):
        return 0.386 + 0.009 * sin(36 * z) + 0.002 * cos(52 * z) + 0.002 * sin(61 * z)

    # One continuous air/water surface. The advancing edge is round and
    # steep. The receding edge draws out a narrow uneven film, fixed in
    # the surface coordinates of the block as the bulb moves down.
    cap, film, seg = 48, 116, 24
    faces = []
    for j in range(cap + film):
        for i in range(seg):
            a = j * (seg + 1) + i
            faces.append((a, a + 1, a + seg + 2, a + seg + 1))

    def profile(z, rad, tail):
        verts = []
        shoulder = z + 1.17 * rad + tail * 0.79
        top = max(0.823, shoulder + 0.003)
        for j in range(cap + film + 1):
            if j <= cap:
                t = j / cap
                h = -cos(pi * t)
                depth = z + h * 1.17 * rad + tail * 0.79 * max(0, h) ** 3
            else:
                depth = shoulder + (top - shoulder) * (j - cap) / film
                h = 1.0
            bend = min(1, 0.14 + 0.86 * max(0, h) ** 2)
            x = path(z) + bend * (path(depth) - path(z))
            cap_width = (
                1.19 * rad * max(0, 1 - h * h) ** 0.5 * (1 - 0.12 * h) / (1 + tail * 18 * max(0, h) ** 2)
            )
            remnant = min(1, max(0, (top - depth) / 0.018)) ** 0.5
            film_width = 0.0031 + 0.00108 * sin(128 * depth) + 0.00051 * cos(283 * depth)
            film_width *= remnant * max(0, h) ** 2
            w = (cap_width**2 + film_width**2) ** 0.5
            bulge = (0.48 + 0.045 * sin(z * 96) - 0.071 * h) * cap_width**2 / (1.19 * rad)
            height = bulge + film_width * (0.102 + 0.051 * sin(depth * 182))
            for i in range(seg + 1):
                edge = -cos(pi * i / seg)
                u = x + w * edge
                y = face(u, depth)
                crown = (1 - edge**2) * (1 + edge * 0.14 * sin(58 * depth))
                verts.append((u, y + 0.000045 - height * crown, depth))
        return verts

    water = Surface("Meltwater", (0.56, 0.795, 1), 0.082, 0, 1, 1.333)
    side = water.node("NewGeometry").outputs["Backfacing"]
    shadow = water.node("LightPath").outputs["Is Shadow Ray"]
    join = water.node("MixShader", Fac=water.op("MAXIMUM", side, shadow))
    # The moist interface lets some of the soft colour of the frosted
    # block show through the otherwise clear, magnifying lens.
    frost = water.node("MixShader", Fac=0.221)
    water.set(frost, 1, water.b.outputs[0])
    water.set(frost, 2, water.node("BsdfTransparent", Color=(0.79, 0.93, 1, 1)).outputs[0])
    water.set(join, 1, frost.outputs[0])
    water.set(join, 2, water.node("BsdfTransparent").outputs[0])
    water.set(water.out, "Surface", join.outputs[0])
    material = water.m
    poses = [
        (0, 0.813, 0.014, 0.001),
        (0.48, 0.793, 0.023, 0.004),
        (0.57, 0.787, 0.024, 0.007),
        (0.625, 0.758, 0.025, 0.019),
        (0.68, 0.690, 0.023, 0.048),
        (0.716, 0.653, 0.0235, 0.064),
        (0.755, 0.641, 0.026, 0.028),
        (0.808, 0.631, 0.027, 0.010),
        (0.84, 0.613, 0.026, 0.024),
        (0.89, 0.535, 0.024, 0.066),
        (0.93, 0.477, 0.026, 0.048),
        (0.975, 0.466, 0.027, 0.010),
        (1, 0.464, 0.027, 0.005),
    ]
    # Re-evaluate the attachment surface through the fast part of each slip.
    poses = [(1 + round(t * (scene.frame_end - 1)), z, r, tail) for t, z, r, tail in poses]
    samples = [poses[0]]
    for i in range(len(poses) - 1):
        p, q = poses[i : i + 2]
        a, b = poses[max(0, i - 1)], poses[min(len(poses) - 1, i + 2)]
        steps = 1 if i == 0 else q[0] - p[0]
        for j in range(1, steps + 1):
            u = j / steps
            h = q[0] - p[0]
            fields = []
            for k in range(1, 4):
                m = (q[k] - a[k]) / (q[0] - a[0]) if (q[k] - p[k]) * (p[k] - a[k]) > 0 else 0
                n = (b[k] - p[k]) / (b[0] - p[0]) if (b[k] - q[k]) * (q[k] - p[k]) > 0 else 0
                fields.append(
                    p[k] + (q[k] - p[k]) * u * u * (3 - 2 * u) + h * u * (1 - u) * ((1 - u) * m - u * n)
                )
            samples.append((q[0] if i == 0 else p[0] + j, *fields))
    poses = samples
    bead = geo("A bead of meltwater", profile(*poses[0][1:]), faces, material, smooth=True)
    bead.shape_key_add(name="Basis")
    for i, (_, z, rad, tail) in enumerate(poses[1:], 1):
        key = bead.shape_key_add(name=f"Surface {i:02d}", from_mix=False)
        for p, q in zip(key.data, profile(z, rad, tail)):
            p.co = q
        for j in range(i - 1, min(i + 2, len(poses))):
            key.value = float(j == i)
            key.keyframe_insert("value", frame=int(poses[j][0]))
    for curve in bead.data.shape_keys.animation_data.action.fcurves:
        for k in curve.keyframe_points:
            k.interpolation = "LINEAR"

    # Two smaller drops coalesce with the descending bead. Leave tiny pearls
    # pinned where the long tail breaks on the imperfect surface.
    def time(f):
        return 1 + f * (scene.frame_end - 1)

    def pearl(z, rad, off, start, end, merge):
        x = path(z) + off
        o = beads("Condensed water", [(0, 0, 0, rad, rad * 0.61, rad * 1.10)], material, 24, 14)
        o.location = (x, face(x, z) + rad * 0.19, z)
        for t, s in [(start, 1 if merge else 0.001), (end, 0.001 if merge else 1)]:
            o.scale = (s, s, s)
            o.keyframe_insert("scale", frame=time(t))
        o.location.y = face(x, z) + rad * 0.19
        o.keyframe_insert("location", frame=time(start if merge else end))
        o.location.y += rad * 0.55
        o.keyframe_insert("location", frame=time(end if merge else start))

    pearl(0.718, 0.013, -0.002, 0.632, 0.666, True)
    pearl(0.552, 0.015, 0.006, 0.853, 0.888, True)
    for z, rad, off, t in [
        (0.790, 0.0039, 0.0, 0.644),
        (0.762, 0.0026, -0.002, 0.673),
        (0.718, 0.0054, 0.002, 0.718),
        (0.661, 0.0031, 0.001, 0.823),
        (0.629, 0.0046, -0.001, 0.873),
        (0.556, 0.0033, -0.001, 0.925),
    ]:
        pearl(z, rad, off, t, t + 0.011, False)


def compression(p):
    """Fold the pulp into broad layers, leaving narrow lenses of clearer ice."""
    x, y, z = p
    a = noise.noise(V((x * 3.4 + 1.2, y * 3.4, z * 4.6)))
    h = z + 0.057 * a + 0.045 * sin(8 * x + 3 * y + 5 * z)
    return noise.noise(V((x * 2.8, y * 3.5, h * 8.3))) + 0.32 * a


def pulp_core():
    """Cast pulp-rich core with an undulating boundary, fully inside the ice."""
    m = Surface("Frozen cellulose", (0.4, 0.2, 0.08), 0.51)
    tide = m.tex(3.7, 4, 0.62, 0.46, m.scale(m.coord, (0.86, 1.3, 2.64)))
    streak = m.tex(13, 3, 0.59, 0.61, m.scale(m.coord, (0.72, 1.4, 3.4)))
    fines = m.tex(71, 3, 0.54, 0.36, m.scale(m.coord, (0.41, 1.7, 3.3)))
    mix = m.op("ADD", m.op("MULTIPLY", tide, 0.59), m.op("MULTIPLY", streak, 0.26))
    mix = m.op("ADD", mix, m.op("MULTIPLY", fines, 0.15))
    tint = m.ramp(
        mix,
        [
            (0.31, (0.073, 0.032, 0.008)),
            (0.42, (0.245, 0.107, 0.024)),
            (0.49, (0.654, 0.389, 0.121)),
            (0.535, (0.947, 0.725, 0.392)),
            (0.58, (0.95, 0.874, 0.686)),
            (0.631, (0.677, 0.838, 0.96)),
        ],
    )
    density = m.node("Attribute")
    density.attribute_name = "Fibre fraction"
    absorption = m.ramp(density.outputs["Fac"], [(0.12, 0.96), (0.32, 0.73), (0.475, 0.0), (0.55, 0.0)])
    ice = m.node("MixRGB")
    m.set(ice, 0, absorption)
    m.set(ice, 1, tint)
    m.set(ice, 2, (0.113, 0.163, 0.177, 1))
    tint = ice.outputs[0]
    m.set(m.b, "Base Color", tint)
    m.set(m.b, "Emission Color", tint)
    m.set(m.b, "Emission Strength", m.ramp(tide, [(0.31, 0.021), (0.50, 0.119), (0.64, 0.24)]))
    m.bump(fines, 0.39, 0.009)
    verts, faces = [], []
    center = V((0, 0, H / 2 - 0.009))
    half = V((A, B, H / 2))
    ids = {}
    concentrations = []
    steps = (90, 64, 80)

    def point(key):
        if key in ids:
            return ids[key]
        p = V([(2 * i / n - 1) * h for i, n, h in zip(key, steps, half)])
        rad = 0.106
        c = V([max(rad - h, min(h - rad, k)) for k, h in zip(p, half)])
        normal = (p - c).normalized()
        f = compression(center + p)
        d = 0.066 - 0.041 * f + 0.091 * max(0, 0.1 - f) ** 2 + 0.01 * noise.noise(p * 28)
        q = c + normal * (rad - min(0.16, max(0.032, d)))
        concentrations.append(max(0, min(1, 0.516 + f * 0.57)))
        ids[key] = len(verts)
        verts.append((q + center)[:])
        return ids[key]

    for ax in range(3):
        i, j = (ax + 1) % 3, (ax + 2) % 3
        for side in (0, 1):
            for a in range(steps[i]):
                for b in range(steps[j]):
                    f = []
                    for da, db in [(0, 0), (1, 0), (1, 1), (0, 1)]:
                        key = [0, 0, 0]
                        key[ax] = side * steps[ax]
                        key[i], key[j] = a + da, b + db
                        f.append(point(tuple(key)))
                    faces.append(f if side else f[::-1])
    o = geo("Matted pulp", verts, faces, m.m, smooth=True)
    attr = o.data.attributes.new("Fibre fraction", "FLOAT", "POINT")
    attr.data.foreach_set("value", concentrations)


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
        (0.272, 0.123, 0.045),
    ]
    mats = [flat("Pulp strand", c, 0.41) for c in pigments]
    pulp_core()
    for m, col in zip(mats, pigments):
        shader = m.node_tree.nodes["Principled BSDF"]
        shader.inputs["Emission Color"].default_value = (*col, 1)
        shader.inputs["Emission Strength"].default_value = 0.078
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

    def strand(p, u, v, length, width, tag):
        # Flat, slightly cupped strands twist about their long axis. Surface
        # normals, frayed ends and curved tips break up the dark silhouettes.
        n = u.cross(v).normalized()
        side = n.cross(u)
        tw = r.uniform(-1.35, 1.35)
        angle = r.uniform(-0.75, 0.75)
        phase = r.random() * TAU
        bend = r.uniform(-0.107, 0.107) * length
        drift = r.uniform(-0.06, 0.06) * length
        fork = r.random() < 0.23
        K = 10
        for i in range(K + 1):
            t = i / K
            turn = angle + tw * t + 0.25 * sin(phase + TAU * t)
            direction = side * cos(turn) + n * sin(turn)
            up = n * cos(turn) - side * sin(turn)
            spine = (
                p
                + u * ((t - 0.5) * length)
                + side * (bend * sin(phase + t * pi * 1.41))
                + n * (drift * sin(t * pi))
            )
            spine += side * (0.12 * width * sin(phase + t * 18))
            span = width * (0.07 + 0.48 * sin(pi * t) ** 0.55) * r.uniform(0.84, 1.13)
            ridges = 0.23 * span
            k = len(verts)
            offset = width * 0.64 * max(0, 3 * t - 2) if fork else 0
            verts.extend(
                [
                    (spine - direction * span)[:],
                    (spine + up * ridges)[:],
                    (spine + direction * (span + offset))[:],
                ]
            )
            if i:
                faces.extend([(k - 3, k - 2, k + 1, k), (k - 2, k - 1, k + 2, k + 1)])
                idx.extend([tag, tag])

    # Vary concentration and direction together so the fibres collect in
    # billows rather than filling the face uniformly. A few strands bridge gaps.
    for i in range(3700):
        axis = r.choice([0, 0, 1, 1, 1, 1, 1, 2, 2])
        a, b = (axis + 1) % 3, (axis + 2) % 3
        p = V((0, 0, H / 2 - 0.009))
        half = (A, B, H / 2)
        p[axis] += ([1, -1, 1][axis]) * (half[axis] - r.uniform(0.023, 0.057))
        p[a] += r.uniform(-1, 1) * (half[a] - 0.052)
        p[b] += r.uniform(-1, 1) * (half[b] - 0.052)
        field = compression(p)
        if field < -0.14 and i % 5:
            continue
        tilt = 0.19 * sin(7 * p.x + 9 * p.z + 4 * p.y) + 0.65 * noise.noise(p * 5)
        if axis == 1:
            tilt += pi / 2
        if i % 8 == 0:
            tilt += r.uniform(-1, 1) * 1.38
        base = r.choice([1, 2, 3, 3, 3, 4, 5, 5, 5, 6])
        spread = 0.005 + 0.018 * r.random()
        for j in range(1 if field < -0.14 else r.randint(3, 8)):
            angle = tilt + r.gauss(0, 0.233)
            u = V((0, 0, 0))
            v = u.copy()
            u[a], u[b] = cos(angle), sin(angle)
            v[a], v[b] = -sin(angle), cos(angle)
            q = p + v * r.gauss(0, spread * 0.44) + u * r.gauss(0, spread * 0.76)
            q[axis] += r.uniform(-0.005, 0.005)
            v[axis] = r.uniform(-0.63, 0.63)
            length = 0.012 + 0.072 * r.random() ** 2
            centered = q - V((0, 0, H / 2 - 0.009))
            length = min(
                length,
                1.57 * (half[a] - 0.025 - abs(centered[a])),
                1.57 * (half[b] - 0.025 - abs(centered[b])),
            )
            if length < 0.006:
                continue
            width = r.uniform(0.00064, 0.00347) if j else r.uniform(0.0038, 0.0078)
            strand(q, u, v, length, width, r.randrange(7) if j % 3 else base)
    r = Random(132)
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
