"""Patricia Lake. The summer view draws on JYMA 84.32.251.
The later view imagines an undated, partially submerged stage after removal
of the equipment. No exact resting angle or interval is known. See Susan
Langley (1986), pp. 126–129, https://doi.org/10.7202/800233ar .
All distances are scenic.  External assets are a CC0 sky and public-domain SRTM3 relief (see assets/patricia).
"""

from itertools import pairwise
from math import cos, pi, sin
from pathlib import Path
from random import Random

import bpy
import numpy as np
from mathutils import Euler, Vector

ASSETS = Path(__file__).resolve().parents[1] / "assets" / "patricia"
V = Vector
TAU = pi * 2


def link(name, data):
    ob = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def keys(o, path, vals, n):
    for i, v in enumerate(vals):
        if i and n <= 1:
            break
        setattr(o, path, v)
        o.keyframe_insert(data_path=path, frame=1 + i * (n - 1) / (len(vals) - 1))


def linear(o):
    if o.animation_data and o.animation_data.action:
        for fc in o.animation_data.action.fcurves:
            for k in fc.keyframe_points:
                k.interpolation = "LINEAR"


class Graph:
    """Small utility for readable, locally scoped procedural materials."""

    def __init__(self, name, col=None, rough=0.65, metal=0, world=False):
        self.mat = (bpy.data.worlds if world else bpy.data.materials).new(name)
        self.mat.use_nodes = True
        self.t = self.mat.node_tree
        self.t.nodes.clear()
        self.out = self.node("OutputWorld" if world else "OutputMaterial")
        if world:
            return
        self.bs = self.node("BsdfPrincipled")
        self.feed(self.bs, "Base Color", col or (0.18, 0.18, 0.18))
        self.feed(self.bs, "Roughness", rough)
        self.feed(self.bs, "Metallic", metal)
        self.feed(self.out, "Surface", self.bs.outputs[0])

    def node(self, typ):
        return self.t.nodes.new("ShaderNode" + typ)

    def feed(self, node, key, val):
        sock = node.inputs[key]
        if hasattr(val, "node"):
            self.t.links.new(val, sock)
        else:
            if sock.type == "RGBA" and len(val) == 3:
                val = (*val, 1)
            sock.default_value = val

    def math(self, op, a, b=0, clamp=False):
        m = self.node("Math")
        m.operation = op
        m.use_clamp = clamp
        self.feed(m, 0, a)
        self.feed(m, 1, b)
        return m.outputs[0]

    def vec(self, op, a, b):
        m = self.node("VectorMath")
        m.operation = op
        self.feed(m, 0, a)
        self.feed(m, 1, b)
        return m.outputs[0]

    def xyz(self, a):
        m = self.node("SeparateXYZ")
        self.feed(m, 0, a)
        return m.outputs

    def noise(self, p, scale=1, detail=4, rough=0.55, dist=0, w=None):
        m = self.node("TexNoise")
        if w is not None:
            m.noise_dimensions = "4D"
            self.feed(m, "W", w)
        for k, v in [
            ("Vector", p),
            ("Scale", scale),
            ("Detail", detail),
            ("Roughness", rough),
            ("Distortion", dist),
        ]:
            self.feed(m, k, v)
        return m.outputs[0]

    def range(self, a, lo, hi, u=0, v=1):
        m = self.node("MapRange")
        m.clamp = True
        for k, x in enumerate((a, lo, hi, u, v)):
            self.feed(m, k, x)
        return m.outputs[0]

    def mix(self, a, b, f, kind="MIX"):
        m = self.node("MixRGB")
        m.blend_type = kind
        self.feed(m, 0, f)
        self.feed(m, 1, a)
        self.feed(m, 2, b)
        return m.outputs[0]

    def bump(self, h, dist, strength=0.35):
        b = self.node("Bump")
        self.feed(b, "Distance", dist)
        self.feed(b, "Strength", strength)
        self.feed(b, "Height", h)
        self.feed(self.bs, "Normal", b.outputs[0])
        return b

    def finish(self):
        # Space shader nodes in columns by graph depth for later inspection.
        depths = {}

        def visit(node, d):
            if depths.get(node, -1) >= d:
                return
            depths[node] = d
            for sock in node.inputs:
                for edge in sock.links:
                    visit(edge.from_node, d + 1)

        visit(self.out, 0)
        rows = {}
        for node, d in depths.items():
            node.location = (-d * 280, rows.get(d, 0))
            rows[d] = rows.get(d, 0) - (540 if node.type in ("TEX_NOISE", "BSDF_PRINCIPLED") else 350)
        return self.mat


def basic(name, col, rough=0.65, metal=0, glow=0):
    g = Graph(name, col, rough, metal)
    if glow:
        g.feed(g.bs, "Emission Color", col)
        g.feed(g.bs, "Emission Strength", glow)
    return g.finish()


class Batch:
    """Merge static details. Local axes may be rotated on the finished object."""

    def __init__(self):
        self.verts = []
        self.faces = []
        self.idx = []
        self.mats = []

    def add(self, verts, faces, m):
        i = len(self.verts)
        self.verts.extend(verts)
        if m not in self.mats:
            self.mats.append(m)
        k = self.mats.index(m)
        for f in faces:
            self.faces.append(tuple(i + j for j in f))
            self.idx.append(k)

    def box(self, c, d, m, rot=None):
        x, y, z = (q * 0.5 for q in d)
        pts = [
            (-x, -y, -z),
            (x, -y, -z),
            (x, y, -z),
            (-x, y, -z),
            (-x, -y, z),
            (x, -y, z),
            (x, y, z),
            (-x, y, z),
        ]
        if rot is not None:
            mat = Euler(rot).to_matrix() if isinstance(rot, tuple) else rot
            pts = [V(c) + mat @ V(v) for v in pts]
        else:
            pts = [(c[0] + a, c[1] + b, c[2] + e) for a, b, e in pts]
        self.add(
            pts, [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], m
        )

    def rod(self, a, b, r, m, r2=None, n=7):
        d = (V(b) - V(a)).normalized()
        u = d.orthogonal().normalized()
        v = d.cross(u)
        ring = [cos(TAU * i / n) * u + sin(TAU * i / n) * v for i in range(n)]
        self.add(
            [V(a) + r * p for p in ring] + [V(b) + (r if r2 is None else r2) * p for p in ring],
            [tuple(reversed(range(n))), tuple(range(n, n * 2))]
            + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)],
            m,
        )

    def line(self, pts, r, m, n=6):
        for a, b in pairwise(pts):
            self.rod(a, b, r, m, n=n)

    def ball(self, c, r, m, rot=(0, 0, 0), n=20):
        mat = Euler(rot).to_matrix()
        vs = []
        fs = []
        for j in range(n // 2 + 1):
            a = j * TAU / n - pi / 2
            for i in range(n):
                t = i * TAU / n
                vs.append(
                    V(c) + mat @ V((r[0] * cos(a) * cos(t), r[1] * cos(a) * sin(t), r[2] * sin(a)))
                )
                if j < n // 2:
                    s = j * n + i
                    u = j * n + (i + 1) % n
                    fs.append((s, u, u + n, s + n))
        self.add(vs, fs, m)

    def obj(self, name, bevel=0, smooth=False):
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.verts, [], self.faces)
        for m in self.mats:
            me.materials.append(m)
        me.polygons.foreach_set("material_index", np.asarray(self.idx, np.int32))
        if smooth:
            me.polygons.foreach_set("use_smooth", np.ones(len(self.faces), bool))
        me.update()
        ob = link(name, me)
        if bevel:
            mod = ob.modifiers.new("Edge wear", "BEVEL")
            mod.width = bevel
            mod.segments = 2
            mod.limit_method = "ANGLE"
            mod.harden_normals = True
        return ob


def light(name, typ, loc, energy, color, direction=None, size=1):
    lamp = bpy.data.lights.new(name, typ)
    lamp.energy = energy
    lamp.color = color
    if typ == "SUN":
        lamp.angle = size
    elif typ == "POINT":
        lamp.shadow_soft_size = size
    elif typ == "AREA":
        lamp.shape = "DISK"
        lamp.size = size
    ob = link(name, lamp)
    ob.location = loc
    if direction:
        ob.rotation_euler = V(direction).to_track_quat("-Z", "Y").to_euler()
    return ob


def sky(sc, late=False):
    g = Graph("Cloudbreak • CC0 Poly Haven", world=True)
    tex = g.node("TexEnvironment")
    tex.image = bpy.data.images.load(str(ASSETS / "kloppenheim_06_puresky_4k.hdr"), check_existing=True)
    pos = g.node("TexCoord").outputs["Generated"]
    rot = g.node("VectorRotate")
    rot.rotation_type = "Z_AXIS"
    g.feed(rot, "Vector", pos)
    g.feed(rot, "Angle", 1.27 if late else -1.96)
    g.feed(tex, "Vector", rot.outputs[0])
    bg = g.node("Background")
    hue = g.node("HueSaturation")
    g.feed(hue, "Color", tex.outputs[0])
    g.feed(hue, "Saturation", 0.303 if late else 1.19)
    if late:
        # Under a low bank of cloud, reflections go steel blue.
        grey = g.mix(hue.outputs[0], (0.499, 0.722, 0.87), 1, "MULTIPLY")
        low = g.mix(grey, (0.382, 0.529, 0.549), 0.145)
        g.feed(bg, "Color", low)
    else:
        g.feed(bg, "Color", hue.outputs[0])
    g.feed(bg, "Strength", 0.35)
    g.feed(g.out, "Surface", bg.outputs[0])
    sc.world = g.finish()
    if late:
        light(
            "Break in rain",
            "SUN",
            (0, 0, 150),
            1.856,
            (0.971, 0.909, 0.811),
            (-0.694, -0.531, -0.457),
            0.307,
        )
        light("Skylight in the gable", "AREA", (-4, -16, 11), 1620, (0.78, 0.866, 1), (2.5, 6, -7), 16)
        return
    light(
        "Last sun through the pass",
        "SUN",
        (0, 0, 150),
        4.0,
        (1, 0.71, 0.485),
        (-0.89, 0.32, -0.38),
        0.037,
    )
    light("Lake fill", "AREA", (3, -15, 11), 890, (0.60, 0.79, 1), (-3, 10, -10), 12)


def timber(name, base, axis=0, late=False, summer=False):
    g = Graph(name)
    p = g.node("TexCoord").outputs["Object"]
    z = g.xyz(g.node("NewGeometry").outputs["Position"])[2]
    scales = [18, 18, 18]
    scales[axis] = 0.8
    # Small grain deflections and resin stains follow timber, even at the waterline.
    warp = g.noise(p, 4.8, 3, 0.52, 0.17)
    vp = g.vec("ADD", p, g.vec("MULTIPLY", warp, (0.028, 0.023, 0.026)))
    grain = g.noise(g.vec("MULTIPLY", vp, scales), 1, 3, 0.56, 0.28)
    age = g.noise(g.vec("MULTIPLY", p, (2.2, 2.2, 0.32)), 1.3, 4, 0.55, 0.48)
    graincol = g.mix(
        tuple(k * 0.35 for k in base), tuple(k * 1.55 for k in base), g.range(grain, 0.27, 0.73)
    )
    wash = g.mix(graincol, (0.28, 0.255, 0.216), g.range(age, 0.4, 0.75, 0, 0.48))
    # Capillary rise and old water stains follow the boat. Only the lower
    # meniscus is attached to the moving lake surface.
    local_z = g.xyz(p)[2]
    water = g.math("ADD", local_z, g.range(age, 0.264, 0.71, -0.189, 0.191))
    tide = g.math("ADD", water, g.range(grain, 0.23, 0.72, -0.042, 0.042))
    dry = g.range(tide, 0.161, 0.566, 0.171, 1)
    pockets = g.noise(g.vec("MULTIPLY", p, (6.5, 6.5, 1.1)), 1, 5, 0.51, 0.57)
    streak = g.range(pockets, 0.52, 0.759, 0, 0.58)
    stain = g.mix(wash, (0.055, 0.052, 0.038), streak)
    knots = g.noise(
        g.vec("MULTIPLY", vp, [4.6 if j == axis else 11.1 for j in range(3)]), 1.1, 2, 0.51, 0.22
    )
    gouge = g.math("ADD", grain, g.math("MULTIPLY", knots, 0.66))
    weather = g.range(gouge, 0.985, 1.161, 0, 0.84)
    stain = g.mix(stain, (0.049, 0.031, 0.015), weather)
    stain = g.mix(stain, dry, 1, "MULTIPLY")
    mineral = g.math("MULTIPLY", g.range(tide, 0.216, 0.25), g.range(tide, 0.252, 0.309, 1, 0))
    stain = g.mix(stain, (0.29, 0.234, 0.148), g.math("MULTIPLY", mineral, 0.36))
    wet = g.range(g.math("ADD", z, g.range(age, 0.23, 0.71, -0.047, 0.046)), 0.037, 0.18, 1, 0)
    stain = g.mix(stain, (0.012, 0.016, 0.012), g.math("MULTIPLY", wet, 0.73))
    if summer:
        # Dry residue follows the boards as the whole model moves. Preserve the
        # moving meniscus below it and the full height of the shiplap above.
        patches = g.noise(g.vec("MULTIPLY", p, (0.463, 0.463, 0.125)), 1, 4, 0.55, 0.37)
        line = g.math("ADD", tide, g.range(patches, 0.28, 0.71, -0.34, 0.34))
        wicking = g.range(line, 0.44, 0.75, 0.77, 0.0)
        deposit = g.math("MULTIPLY", g.range(line, 0.47, 0.54), g.range(line, 0.56, 0.64, 1, 0))
        stain = g.mix(stain, (0.19, 0.24, 0.17), wicking, "MULTIPLY")
        stain = g.mix(stain, (0.204, 0.156, 0.086), g.math("MULTIPLY", deposit, 0.19))
        runs = g.math("ADD", patches, g.math("MULTIPLY", age, 0.78))
        stain = g.mix(stain, (0.37, 0.32, 0.26), g.range(runs, 0.937, 1.16, 0, 0.83), "MULTIPLY")
    if late:
        # The surface is dark at the new, higher waterline.
        tide = g.math("ADD", z, g.range(pockets, 0.264, 0.711, -0.146, 0.189))
        dry = g.range(tide, 0.086, 0.484, 0.172, 1)
        wet = g.range(tide, 0.024, 0.283, 1, 0.016)
        stain = g.mix(stain, (0.092, 0.071, 0.054), g.range(age, 0.242, 0.714, 0.132, 0.612))
        seam = g.math("MULTIPLY", g.range(tide, 0.103, 0.161), g.range(tide, 0.161, 0.198, 1, 0))
        stain = g.mix(stain, (0.158, 0.129, 0.076), g.math("MULTIPLY", seam, 0.41))
        stain = g.mix(stain, dry, 1, "MULTIPLY")
    g.feed(g.bs, "Base Color", stain)
    g.feed(g.bs, "Roughness", g.mix(g.range(dry, 0.23, 1, 0.31, 0.814), (0.146, 0.146, 0.146), wet))
    g.bump(gouge, 0.019, 0.57)
    return g.finish()


def tin(level, late=False, summer=False):
    g = Graph("Pressed zinc • " + str(level), rough=0.55, metal=0.43)
    p = g.node("TexCoord").outputs["Object"]
    v = g.vec("MULTIPLY", p, (0.45, 7.11, 0.43))
    oxidation = g.noise(p, 1.74, 6, 0.62, 0.39)
    threads = g.noise(v, 1.54, 5, 0.63, 0.21)
    misted = g.noise(g.vec("MULTIPLY", p, (1.21, 4.6, 0.63)), 0.65, 5, 0.62, 0.27)
    tone = [
        (0.183, 0.204, 0.212),
        (0.221, 0.245, 0.26),
        (0.254, 0.279, 0.293),
        (0.29, 0.296, 0.31),
        (0.302, 0.29, 0.267),
    ][level]
    coat = g.mix(tone, (0.081, 0.077, 0.069), g.range(misted, 0.415, 0.781, 0, 0.63))
    coat = g.mix(coat, (0.371, 0.381, 0.36), g.range(threads, 0.35, 0.8, 0, 0.41))
    rust = g.math("ADD", oxidation, g.math("MULTIPLY", threads, 0.81))
    sheet = g.mix(coat, (0.128, 0.064, 0.033), g.range(rust, 1.008, 1.29, 0, 0.93))
    condition = g.noise(p, 0.56, 4, 0.588, 0.53)
    sheet = g.mix(sheet, (0.101, 0.078, 0.062), g.range(condition, 0.53, 0.757, 0, 0.741))
    if summer:
        # Rain flushing down the pitches accumulates residue near the eaves.
        trail = g.noise(g.vec("MULTIPLY", p, (0.24, 0.82, 0.15)), 1, 4, 0.55, 0.31)
        skirt = g.range(g.xyz(p)[2], 1.75, 4.3, 1.0, 0.37)
        residue = g.math("ADD", trail, g.math("MULTIPLY", threads, 0.49))
        band = g.math("MULTIPLY", skirt, g.range(residue, 0.66, 0.916, 0, 0.91))
        sheet = g.mix(sheet, (0.050, 0.035, 0.023), band)
    if late:
        scale = g.noise(g.vec("MULTIPLY", p, (0.266, 2.214, 0.284)), 1.038, 5, 0.624, 0.468)
        oxide = g.range(
            g.math("ADD", scale, g.math("MULTIPLY", oxidation, 0.62)), 0.821, 1.095, 0, 0.946
        )
        sheet = g.mix(sheet, (0.158, 0.055, 0.018), oxide)
        sheet = g.mix(sheet, (0.049, 0.051, 0.045), g.range(threads, 0.47, 0.678, 0, 0.566))
        z = g.xyz(g.node("NewGeometry").outputs["Position"])[2]
        edge = g.math("ADD", z, g.range(threads, 0.319, 0.621, -0.084, 0.122))
        damp = g.range(edge, 0.012, 0.237, 0.175, 1)
        run = g.noise(g.vec("MULTIPLY", p, (0.24, 2.137, 0.39)), 0.751, 5, 0.645, 0.333)
        oxide = g.range(g.math("ADD", run, g.math("MULTIPLY", threads, 0.55)), 0.819, 1.012, 0, 0.183)
        sheet = g.mix(sheet, (0.162, 0.054, 0.016), oxide)
        patch = g.noise(g.vec("MULTIPLY", p, (0.56, 0.73, 0.308)), 0.867, 5, 0.581, 0.31)
        old = g.math("ADD", g.math("MULTIPLY", patch, 0.751), g.math("MULTIPLY", threads, 0.589))
        sheet = g.mix(sheet, (0.157, 0.054, 0.026), g.range(old, 0.788, 0.922, 0, 0.72))
        sheet = g.mix(sheet, damp, 1, "MULTIPLY")
        g.feed(g.bs, "Coat Weight", g.range(oxidation, 0.29, 0.662, 0.484, 0.037))
        g.feed(g.bs, "Coat Roughness", 0.252)
    g.feed(g.bs, "Base Color", sheet)
    g.feed(
        g.bs,
        "Metallic",
        g.range(rust, 0.74, 1.26, 0.381, 0.042) if late else g.range(rust, 0.85, 1.29, 0.49, 0.068),
    )
    g.feed(
        g.bs,
        "Roughness",
        g.range(edge, 0.01, 0.185, 0.108, 0.428)
        if late
        else g.range(oxidation, 0.29, 0.72, 0.296, 0.838),
    )
    g.bump(g.math("ADD", g.math("MULTIPLY", oxidation, 0.75), threads), 0.007, 0.33)
    return g.finish()


def pressed_roof(side, angle, roof, small, b, coats, iron, trim, boards, late=False):
    # Slightly bowed zinc sheets over straight battens. The folds, overlap and
    # lifted lower lip are formed in the sheet itself, including at the silhouette.
    rnd = Random(9936 + side)
    split = np.linspace(-9.414, 9.414, 51)
    split[1:-1] += [rnd.uniform(-0.047, 0.047) for _ in range(49)]
    slope = 5.04 / cos(angle)

    def position(s, y, q):
        return (side * (s * cos(angle) + q * sin(angle)), y, 4.388 - s * sin(angle) + q * cos(angle))

    seam = [rnd.uniform(0.024, 0.047) for _ in split]
    lip = [rnd.uniform(-0.064, 0.091) for _ in split]
    for i, (y1, y2) in enumerate(pairwise(split)):
        k = rnd.choice([0, 1, 1, 1, 2, 2, 2, 2, 3, 3, 4])
        high = rnd.uniform(0.003, 0.031)
        phase = rnd.random() * TAU
        bow = rnd.uniform(0.006, 0.023)
        corrugation = rnd.uniform(0.003, 0.009)
        # The seam slopes differ at each fold. This avoids thin, high-contrast
        # lines disappearing and reappearing under small changes of viewing angle.
        widths = (0, 0.044, 0.063, 0.188, 0.37, 0.67, 0.892, 0.941, 0.976, 1)
        tt = np.r_[np.linspace(0, 0.984, 22), 0.998, 1.0]
        points = []
        faces = []
        for j, t in enumerate(tt):
            for col, u in enumerate(widths):
                tooth = (u - 0.5) * 2
                run = t * (slope + (0.86 * lip[i] + 0.14 * lip[i + 1]) * 0.7)
                y = y1 + (y2 - y1) * u + 0.0021 * sin(19 * t + phase) * sin(u * pi)
                # A little sag at the purlins, and occasional lifted corners.
                lift = high + bow * sin(pi * u) * sin(6 * t + phase)
                lift += corrugation * sin(21 * t + phase) * sin(pi * u)
                lift += 0.005 * sin(13 * y + 4 * t) + 0.0034 * sin(6.1 * y + 5 * t)
                if late:
                    # Rain makes the bends in the old metal visible against the sky.
                    lift += 0.007 * sin(7.56 * t + phase) * sin(u * pi)
                    if i in (5, 6, 24, 31, 32, 46):
                        lift += 0.058 * max(0.0, 1 - 6.1 * t) * (0.61 + 0.39 * sin(u * pi))
                    lift += 0.0093 * sin(5.56 * y + 3.53 * t) * sin(t * 4.1 + 0.126 * y)
                if col < 2:
                    lift += seam[i] * (1 - 0.1 * col)
                if col >= 8:
                    lift += seam[i + 1] * (1 - 0.12 * (9 - col))
                if t > 0.953:
                    lift += (0.009 * sin(3.48 * y) + 0.01 * tooth) * ((t - 0.953) / 0.047)
                if j == len(tt) - 1:
                    lift -= 0.028
                points.append(position(run, y, lift + 0.015))
                if j and col:
                    o = j * len(widths) + col
                    face = (o - len(widths) - 1, o - 1, o, o - len(widths))
                    faces.append(face if side > 0 else tuple(reversed(face)))
        roof.add(points, faces, coats[k])
        if i % 2 == 0:
            for t in (0.042, 0.425, 0.927):
                y = y1 + 0.062
                start = position(t * slope, y, 0.031)
                stop = position(t * slope, y, 0.058)
                small.rod(start, stop, 0.015, iron, n=6)
        if rnd.random() < 0.27:
            y = y1 + 0.047
            strip = position(slope - 0.062, y, 0.028)
            small.rod(strip, (strip[0] + side * 0.015, y, strip[2] - 0.11), 0.011, iron)
    for y1, y2 in pairwise((-9.452, -7.718, -3.936, -2.511, 1.963, 4.071, 6.12, 9.452)):
        # Fascia has visible end-grain breaks instead of a continuous extruded edge.
        rot = (rnd.uniform(-0.009, 0.009), rnd.uniform(-0.03, 0.03), rnd.uniform(-0.003, 0.003))
        b.box(
            (side * rnd.uniform(4.979, 5.007), (y1 + y2) / 2, rnd.uniform(1.412, 1.456)),
            (0.132, y2 - y1 - 0.014, rnd.uniform(0.123, 0.172)),
            rnd.choice(boards[:3]),
            rot,
        )
    for y in np.linspace(-9.06, 9.06, 26):
        b.box(
            (side * 4.801, y + rnd.uniform(-0.025, 0.025), 1.495),
            (rnd.uniform(0.612, 0.697), 0.089, rnd.uniform(0.099, 0.136)),
            trim,
            (0, side * angle, 0),
        )


def weathered_joins(b, small, xwood, iron, rope):
    # Bare gable with the shadow of the old work platform and the remains of a tie.
    r = Random(1519)
    for x in (-3.74, -2.46, -1.947, -1.056, -0.531, 0.487, 1.923, 2.684):
        for i in range(16):
            z = 1.705 + i * 0.169 + 0.009 * r.random()
            if z > 4.133 - 0.584 * abs(x):
                continue
            small.rod((x, -9.039, z), (x, -9.064, z), 0.0122, iron)
    for x in (-0.423, 0.431):
        b.box((x, -8.942, 2.742), (0.085, 0.217, 2.068), xwood[0])
    for z in (2.06, 3.46):
        small.box((-0.36, -9.106, z), (0.21, 0.043, 0.062), iron, (0, 0.055, 0))
        small.rod((-0.412, -9.14, z - 0.091), (-0.412, -9.14, z + 0.091), 0.019, iron)
    small.line(
        [
            (-2.191, -9.419, 2.941),
            (-2.222, -9.404, 2.691),
            (-2.286, -9.554, 2.018),
            (-2.242, -9.601, 1.718),
            (-2.216, -9.589, 1.051),
        ],
        0.018,
        rope,
    )
    for j in range(4):
        small.line(
            [
                (-2.179, -9.399, 2.889 + j * 0.029),
                (-2.221, -9.475, 2.896 + j * 0.026),
                (-2.291, -9.429, 2.915 + j * 0.026),
            ],
            0.013,
            rope,
        )


def sag(pt):
    x, y, z = pt
    dip = (0.124 + 0.027 * sin(0.854 * y + 0.219 * x) + 0.014 * cos(1.914 * y)) * max(
        0, 1 - (y * 0.106) ** 2
    )
    return x, y, z - dip


def boathouse(sc, late=False, summer=False):
    rnd = Random(1943)

    def pal(prefix, axis):
        return [
            timber(
                prefix + " " + str(i), tuple(s * k for k in (0.339, 0.223, 0.134)), axis, late, summer
            )
            for i, s in enumerate((0.54, 0.82, 1.0, 1.15))
        ]

    xwood = pal("Spruce • transverse", 0)
    ywood = pal("Spruce • longitudinal", 1)
    trim = timber("Rough cut framing", (0.246, 0.145, 0.069), 2, late, summer)
    frame = timber("Waterlogged timber", (0.077, 0.048, 0.034), 0, late)
    zinc = [tin(i, late, summer) for i in range(5)]
    edge = basic("Raised seams", (0.176, 0.185, 0.189), 0.51, 0.71)
    iron = basic("Black iron", (0.046, 0.035, 0.029), 0.48, 0.51)
    rope = basic("Hemp", (0.164, 0.113, 0.057))
    inside = basic("Unlit recess", (0.009, 0.006, 0.004))
    if not late:
        glow = basic("Lamp mantle", (1, 0.28, 0.053), glow=4.2)
    boat = link("The test model", None)
    boat.rotation_euler[2] = -0.423
    # Individual timber courses, exposed joints and occasional staggered butt joints.
    b = Batch()
    small = Batch()
    roof = Batch()
    structure = Batch()
    b.box((0, 0, 0.455), (8.96, 17.96, 1.83), frame)
    for side in (-1, 1):
        for j in range(10):
            z = 0.005 + 0.161 * j
            joints = [-4.495, rnd.uniform(-2, 2), 4.495]
            for a, c in pairwise(joints):
                b.box(
                    ((a + c) / 2, side * rnd.uniform(9.01, 9.022), z),
                    (c - a - 0.006, 0.082, 0.157),
                    rnd.choice(xwood),
                )
            joints = [-9.06, rnd.uniform(-5.9, -3.7), rnd.uniform(-2.1, 1), rnd.uniform(3, 5.8), 9.06]
            for a, c in pairwise(joints):
                b.box(
                    (side * rnd.uniform(4.51, 4.53), (a + c) / 2, z),
                    (0.09, c - a - 0.009, 0.156),
                    rnd.choice(ywood),
                )
            for x in (-4.29, -3.03, -1.7, -0.1, 1.7, 3.04, 4.31):
                small.rod((x, -9.04, z), (x, -9.072, z), 0.013, iron)
        b.box((side * 4.56, 0, 1.54), (0.17, 18.36, 0.235), ywood[0])
        b.box((0, side * 9.07, 1.565), (9.34, 0.19, 0.16), xwood[2])
        for k in range(-4, 5):
            y = k * 2.11
            b.box((side * 4.56, y, 1.317), (0.16, 0.134, 0.44), trim)
            b.box((side * 4.67, y, 1.302), (0.106, 0.14, 0.475), trim, (0, side * 0.52, 0))
            small.rod((side * 4.62, y, 1.112), (side * 4.685, y, 1.112), 0.023, iron)
        for y in (-9.04, 9.04):
            b.box((side * 4.49, y, 0.712), (0.144, 0.14, 1.625), trim)
    # Gable cladding stops at the open door and the two small side openings.
    for side in (-1, 1):
        for j in range(15):
            z = 1.693 + j * 0.169
            w = (4.227 - z) / 0.565
            if w <= 0.06:
                continue
            spans = [(-w, w)]
            if side < 0:
                for lo, hi, bot, top in [
                    (-0.4, 0.4, 1.56, 3.82),
                    (-1.72, -1.18, 2.0, 3.205),
                    (1.14, 1.69, 1.96, 3.205),
                ]:
                    if not bot < z < top:
                        continue
                    spans = [
                        pair
                        for a, c in spans
                        for pair in [(a, min(c, lo)), (max(a, hi), c)]
                        if pair[1] - pair[0] > 0.01
                    ]
            for a, c in spans:
                b.box(((a + c) / 2, side * 9.006, z), (c - a, 0.082, 0.165), rnd.choice(xwood))
        for x in np.linspace(-3.93, 3.93, 11):
            if side < 0 and abs(x) < 1.8:
                continue
            top = 4.264 - abs(x) * 0.565
            b.box((x, side * 8.9, (top + 1.58) / 2), (0.103, 0.105, top - 1.58), trim)
    b.box((0, 0, 1.569), (8.86, 17.95, 0.07), frame)
    if not late:
        b.add([(-4.47, -7.28, 1.56), (4.47, -7.28, 1.56), (0, -7.28, 4.125)], [(0, 1, 2)], inside)
    for x, w, low, high in [
        (0, 0.82, 1.598, 3.816),
        (-1.45, 0.548, 1.968, 3.13),
        (1.416, 0.55, 1.969, 3.137),
    ]:
        for s in (-1, 1):
            b.box(
                (x + s * (w / 2 + 0.029), -9.062, (low + high) / 2),
                (0.076, 0.095, high - low + 0.08),
                trim,
            )
        for z in (low, high):
            b.box((x, -9.066, z), (w + 0.178, 0.135, 0.084), xwood[1])
    if not late:
        # One shutter in place. Other opening stays dark.
        for i in range(4):
            b.box((1.2 + 0.143 * i, -9.068, 2.54), (0.134, 0.053, 1.156), trim)
        for z in (2.09, 2.979):
            b.box((1.41, -9.11, z), (0.586, 0.057, 0.079), xwood[2])
            b.box((1.657, -9.145, z), (0.263, 0.024, 0.044), iron)
    if late:
        # The fittings have gone. The open door now catches a very faint
        # blue reflection from the lake and reveals the empty timber bay.
        shade = light(
            "Light reflected from the lake",
            "AREA",
            (-0.784, -8.681, 2.234),
            21,
            (0.406, 0.681, 0.906),
            (0.166, 1, 0.222),
            1.72,
        )
        shade.parent = boat
        shade.visible_glossy = False
        # This glancing light reaches the empty recess but stays hidden from camera.
        reflected = light(
            "Reflection on the framing",
            "AREA",
            (0.954, -6.501, 2.783),
            10.29,
            (0.498, 0.725, 0.926),
            (-0.691, -0.642, -0.201),
            1.07,
        )
        reflected.parent = boat
        reflected.visible_glossy = False
        b.box((0.498, -7.621, 2.803), (0.112, 0.156, 2.198), trim)
        b.box((1.97, -6.611, 2.215), (0.082, 0.141, 1.433), trim)
        for i in range(11):
            z = 1.688 + i * 0.18
            w = (4.138 - z) / 0.579
            b.box((0, -4.373, z), (w * 2, 0.052, 0.175), xwood[(i + 2) % 3])
        for x in (-1.43, -0.606, 0.166, 1.159, 1.988):
            top = 4.127 - 0.581 * abs(x)
            b.box((x, -6.472, (1.576 + top) * 0.5), (0.119, 0.128, top - 1.576), trim)
        b.box((-1.34, -7.645, 2.881), (1.739, 0.082, 0.133), frame, (0, -0.483, 0.01))
        b.box((-1.713, -7.153, 2.702), (0.092, 0.143, 1.395), trim)
        b.box((-0.128, -7.821, 3.364), (0.972, 0.139, 0.138), xwood[0], (0, -0.508, 0))
        # The narrow shutter over the right opening hangs ajar, exposing
        # silvered end grain and the iron of the hinge.
        angle = 2.207

        def at(u, v, z):
            return (1.735 - u * cos(angle) + v * sin(angle), -9.114 - u * sin(angle) - v * cos(angle), z)

        for i in range(4):
            b.box(at(i * 0.143 + 0.0715, 0, 2.538), (0.136, 0.048, 1.134), trim, (0, 0.018, angle))
        for z in (2.051, 2.937):
            b.box(at(0.29, 0.043, z), (0.611, 0.049, 0.089), xwood[1], (0, 0.016, angle))
            small.box(at(0.129, 0.074, z), (0.304, 0.026, 0.066), iron, (0, 0.052, angle))
            small.rod(at(0, 0.012, z - 0.067), at(0, 0.012, z + 0.076), 0.021, iron)
        for x in (-1.743, -1.193, -0.423, 0.431, 1.129, 1.733):
            for z in (2.068, 2.951):
                small.rod((x, -9.087, z), (x, -9.125, z), 0.0164, iron)
    # Slim projecting sill, knees and two stays as in the summer photograph.
    for j in range(5):
        b.box((-0.053, -9.17 - 0.13 * j, 1.658), (4.2, 0.125, 0.095), xwood[(j + 1) % 4])
    for x in (-1.604, 1.508):
        b.box((x, -9.412, 1.528), (0.166, 1.037, 0.152), trim)
        b.box((x, -9.416, 0.857), (0.111, 0.107, 1.673), trim, (0.473, 0, 0))
        small.rod((x, -9.92, 1.52), (x, -9.952, 1.52), 0.041, iron)
    for x in (-0.44, 0.42):
        small.rod((x, -9.125, 1.56), (x, -9.125, 3.772), 0.018, iron)
    if not late:
        # Cast-iron hooks and loosely gathered mooring line over the front brace.
        small.rod((1.466, -9.605, 1.593), (1.468, -9.773, 1.741), 0.023, iron)
        for k in range(6):
            pts = []
            for a in np.linspace(0, TAU, 26):
                pts.append(
                    (
                        1.469 + (0.107 + k * 0.008) * cos(a) + 0.076 * sin(a),
                        -9.81 - 0.021 * k + 0.045 * sin(a) + 0.014 * cos(a),
                        1.405 + 0.063 * sin(k * 4) + (0.274 + 0.006 * k) * sin(a),
                    )
                )
            small.line(pts, 0.012, rope)
        small.line(
            [
                (1.56, -9.798, 1.651),
                (1.613, -9.851, 1.121),
                (1.579, -9.828, 0.94),
                (1.602, -9.778, 0.769),
            ],
            0.011,
            rope,
        )
        # Small glint in shadow. No modern fixtures.
        small.rod((0.144, -8.74, 3.82), (0.144, -8.74, 3.084), 0.009, iron)
        small.rod((0.144, -8.74, 3.095), (0.144, -8.74, 3.004), 0.039, iron, 0.164)
        small.ball((0.145, -8.756, 2.951), (0.042, 0.042, 0.066), glow)
        lamp = light(
            "Warm interior practical", "POINT", (0.143, -8.753, 2.915), 61, (1, 0.381, 0.092), size=0.092
        )
        lamp.parent = boat
    # Low metal roof, narrow raised ribs and wood fascia.
    angle = 0.518
    for side in (-1, 1):
        rot = (0, side * angle, 0)
        slope = 5.04 / cos(angle)
        h = 4.388 - 2.52 * sin(angle) / cos(angle)
        if late:
            for a, c in pairwise(np.linspace(-9.395, 9.395, 41)):
                roof.box((side * 2.52, (a + c) / 2, h - 0.082), (slope, c - a, 0.132), frame, rot)
        else:
            roof.box((side * 2.52, 0, h - 0.082), (slope, 18.79, 0.132), frame, rot)
        pressed_roof(side, angle, roof, small, b, zinc, iron, trim, ywood, late)
        for end in (-1, 1):
            b.box((side * 2.5, end * 9.394, h - 0.073), (slope, 0.082, 0.164), xwood[2], rot)
            small.box((side * 2.53, end * 9.451, h + 0.005), (slope, 0.056, 0.042), edge, rot)
        for s in (-1, 1):
            small.rod((side * 4.902, s * 9.46, 1.427), (side * 4.959, s * 9.48, 1.476), 0.05, iron)
    # The two short boards across the edge of the tin are visible in JYMA 84.32.252.
    for i, (y, length, off) in enumerate(((-6.714, 5.43, 0), (-0.462, 5.79, -0.087))):
        roof.box(
            (4.692 + off, y, 1.843 - off * 0.558),
            (0.094, length, 0.041),
            ywood[i + 1],
            (0.005, angle, 0.008),
        )
    # Sagging tie at the eave, a lower hatch and the blackened edges of the transom.
    for y in (-7.12, -6.31):
        small.rod((4.77, y, 0.032), (4.77, y, 0.42), 0.038, iron)
        small.rod((4.724, y, 0.406), (4.826, y, 0.406), 0.027, iron)
    small.line(
        [
            (4.88, -8.87, 1.436),
            (4.839, -8.801, 1.185),
            (4.853, -8.62, 0.729),
            (4.889, -8.302, 0.497),
            (4.914, -7.946, 0.398),
            (4.951, -7.442, 0.39),
            (4.801, -7.12, 0.416),
            (4.757, -6.889, 0.32),
            (4.787, -6.647, 0.309),
            (4.762, -6.31, 0.42),
        ],
        0.015,
        rope,
    )
    for j in range(4):
        x = 4.777 + j * 0.013
        small.line(
            [
                (x, -7.138, 0.427),
                (x, -7.067, 0.385),
                (x, -7.079, 0.258),
                (x, -7.137, 0.223),
                (x, -7.182, 0.288),
                (x, -7.155, 0.425),
            ],
            0.008,
            rope,
        )
    b.box((4.567, -2.932, 0.51), (0.057, 0.343, 0.358), frame)
    b.box((4.604, -2.936, 0.514), (0.028, 0.294, 0.294), iron)
    b.box((4.612, -2.924, 0.7), (0.113, 0.411, 0.036), ywood[0])
    for y in (-6.765, -1.788, 4.842):
        b.box((4.577, y, 0.898), (0.043, 0.102, 1.286), trim)
        for z in (0.32, 0.589, 1.125):
            small.rod((4.599, y, z), (4.621, y, z), 0.019, iron)
    if late:
        roof.line(
            [(0, y, 4.409 + 0.017 * sin(y * 2.103)) for y in np.linspace(-9.48, 9.48, 61)],
            0.076,
            edge,
            n=12,
        )
        weathered_joins(b, small, xwood, iron, rope)
        roof.verts = [sag(p) for p in roof.verts]
    else:
        roof.rod((0, -9.48, 4.409), (0, 9.48, 4.409), 0.076, edge, n=12)
    for mesh, name, r in [
        (roof, "Rolled sheets", 0.006),
        (b, "Summer shiplap", 0.005),
        (small, "Bolts • exposed fittings" if late else "Bolts • shutter • lamp", 0),
    ]:
        ob = mesh.obj(name, r)
        ob.parent = boat
    # Relative movement is deliberately small on a sheltered lake.
    if late:
        # A second observation after the equipment is gone. This is already
        # the settled position. There is no accelerated sinking within the shot.
        phase = [
            i * (sc.frame_end - 1) * sc.render.fps_base / sc.render.fps for i in np.linspace(0, 1, 16)
        ]
        keys(
            boat,
            "location",
            [(0.008 * sin(1.31 * t), 0, -1.53 + 0.021 * sin(t * 1.78)) for t in phase],
            sc.frame_end,
        )
        keys(
            boat,
            "rotation_euler",
            [
                (0.029 + 0.002 * sin(2.09 * t), 0.141 + 0.00273 * cos(1.69 * t), -0.39 + 0.00086 * t)
                for t in phase
            ],
            sc.frame_end,
        )
        return
    phase = [i * (sc.frame_end - 1) / 24 for i in np.linspace(0, 1, 12)]
    keys(boat, "location", [(0, 0, -0.037 + 0.012 * sin(t * 2.37)) for t in phase], sc.frame_end)
    keys(
        boat,
        "rotation_euler",
        [(0.001 * sin(1.32 * t), 0.00148 * cos(1.51 * t), -0.423 + 0.00055 * t) for t in phase],
        sc.frame_end,
    )
    for side in (-1, 1):
        for a, tip in [
            ((side * 4.81, -9.219, 1.46), (side * 25, -28, -0.2)),
            ((side * 4.91, 9.119, 1.39), (side * 25, 19, -0.21)),
        ]:
            pts = [V(a).lerp(V(tip), u) - V((0, 0, 1.77 * u * (1 - u))) for u in np.linspace(0, 1, 18)]
            structure.line(pts, 0.019, rope)
    # Keep the visible free ends out on the water. Seat the other ends
    # against the wall and land each crosspiece on both tapered poles.
    cap = basic("Sun on damp end battens", (0.203, 0.127, 0.067), 0.413)
    for y in (-7.03, -6.432, 3.9):
        for j in range(2):
            a = (4.53, y + 0.224 * j, 0.04)
            c = (14.33, y + 0.19 * j + 0.17, 0.034)
            structure.rod(a, c, 0.106, xwood[2], 0.079, n=12)
        for x in (5.18, 9.252, 13.99):
            t = (x - 4.53) / 9.8
            structure.box((x, y + 0.112 + 0.153 * t, 0.163 - 0.033 * t), (0.17, 0.574, 0.055), cap)
    structure.obj("Lines to shore").parent = boat


def drops(g, p, t, bump):
    # Short, irregular trains of ripples over the existing moving normals.
    op = g.math
    intensity = 0.0
    y = g.xyz(p)[1]
    for i, scale in enumerate((0.947, 1.793)):
        cell = g.node("TexVoronoi")
        cell.voronoi_dimensions = "2D"
        q = g.vec("ADD", p, (i * 47.14, i * 25.63, 0))
        g.feed(cell, "Vector", q)
        g.feed(cell, "Scale", scale)
        d = op("MULTIPLY", cell.outputs["Distance"], 1 / scale)
        seed, rand, frequency = g.xyz(cell.outputs["Color"])
        time = op(
            "ADD",
            op("MULTIPLY", seed, 4.51),
            op("MULTIPLY", t, g.range(frequency, 0, 1, 0.62 + i * 0.096, 0.921 + i * 0.155)),
        )
        age = op("FRACT", time)
        radius = op("MULTIPLY", age, 0.44 - 0.18 * i)
        delta = op("SUBTRACT", d, radius)
        phase = op("SINE", op("MULTIPLY", delta, 123 + i * 32))
        envelope = op("MULTIPLY", g.range(delta, -0.142, -0.014), g.range(delta, 0.003, 0.041, 1, 0))
        live = op("MULTIPLY", g.range(age, 0.012, 0.182), g.range(age, 0.27, 0.843, 1, 0))
        height = op(
            "MULTIPLY", op("MULTIPLY", live, phase), op("MULTIPLY", envelope, g.range(rand, 0.412, 0.67))
        )
        intensity = op("ADD", intensity, height)
    # At a grazing angle sub-pixel rings merge into the broader breeze.
    near = g.range(y, -12, -31)
    ring = g.bump(op("MULTIPLY", near, intensity), 0.00229, 0.674)
    g.feed(ring, "Normal", bump.outputs[0])


def floodwater(sc, m):
    # Low moving wave geometry changes the actual intersection of water with
    # the eave and threshold. Each sine/cosine pair describes one traveling swell.
    x, y = np.meshgrid(
        np.r_[-900, np.linspace(-15, 15, 341), 900].astype("f"),
        np.r_[-200, np.linspace(-18, 18, 389), 1200].astype("f"),
    )
    mask = np.clip((14.91 - abs(x)) * 0.294, 0, 1) * np.clip((17.89 - abs(y)) * 0.257, 0, 1)
    z = np.zeros_like(x)
    ob = grid("Water past the threshold", x, y, z, m)
    ob.shape_key_add(name="Mean water level")
    flow = noise2(x * 0.593, y * 0.42, 32)
    for i, (angle, wavelength, amplitude, omega) in enumerate(
        [(0.411, 3.177, 0.028, 3.53), (-0.835, 1.587, 0.0093, 5.21), (0.11, 0.734, 0.0047, 8.252)]
    ):
        phase = (cos(angle) * y + sin(angle) * x) * TAU / wavelength + 0.78 * flow + i * 0.91
        for j in range(2):
            wave = ob.shape_key_add(
                name="Wash {} • {}".format(i + 1, "crest" if j else "trough"), from_mix=False
            )
            wave.slider_min = -1
            h = mask * amplitude * np.sin(phase + j * pi * 0.5)
            wave.data.foreach_set(
                "co", np.column_stack([x.ravel(), y.ravel(), h.ravel()]).astype("f").ravel()
            )
            for frame in range(1, sc.frame_end + 1):
                u = (frame - 1) * sc.render.fps_base / sc.render.fps
                wave.value = cos(omega * u - j * pi * 0.5)
                wave.keyframe_insert("value", frame=frame)
    linear(ob.data.shape_keys)


def lake(sc, late=False):
    g = Graph("Patricia • capillary waves", (0.002, 0.021, 0.024), 0.026)
    g.feed(g.bs, "IOR", 1.334)
    p = g.node("NewGeometry").outputs["Position"]
    # Offset two scales of waves at different speeds and directions.
    tm = g.node("Value")
    keys(tm.outputs[0], "default_value", [0, (sc.frame_end - 1) / 24], sc.frame_end)
    linear(g.t)
    t = tm.outputs[0]

    def move(velocity, scale):
        return g.vec("MULTIPLY", g.vec("ADD", p, g.vec("MULTIPLY", t, velocity)), scale)

    a = g.noise(move((0.12, -0.267, 0.083), (0.67, 2.07, 1)), 1, 1.5, 0.38, 0.091)
    b = g.noise(move((-0.16, -0.079, 0.084), (2.3, 6.81, 2.5)), 1, 1.44, 0.35, 0.045)
    c = g.noise(move((0.11, -0.408, 0.009), (0.212, 0.481, 0.26)), 1, 1, 0.36)
    breeze = g.range(
        g.noise(move((0.18, 0.336, 0.05), (0.115, 0.195, 0.111)), 1, 2, 0.6), 0.32, 0.65, 0.38, 1.39
    )
    ripple = g.math("ADD", g.math("MULTIPLY", c, 1.22), g.math("ADD", a, g.math("MULTIPLY", b, 0.117)))
    bump = g.bump(ripple, 0.029 if late else 0.022, 1)
    g.feed(bump, "Strength", g.math("MULTIPLY", breeze, 0.77))
    g.feed(g.bs, "Emission Color", (0.002, 0.013, 0.016))
    g.feed(g.bs, "Emission Strength", 0.75)
    if late:
        g.feed(g.bs, "Base Color", (0.002, 0.014, 0.015))
        g.feed(g.bs, "Emission Color", (0.001, 0.017, 0.018))
        g.feed(g.bs, "Roughness", 0.039)
        drops(g, p, t, bump)
    m = g.finish()
    if late:
        floodwater(sc, m)
        return
    water = Batch()
    water.add([(-900, -200, 0), (900, -200, 0), (900, 1200, 0), (-900, 1200, 0)], [(0, 1, 2, 3)], m)
    water.obj("Patricia Lake • ripples")


def camera(sc, end):
    cam = bpy.data.cameras.new("Lakeside lens")
    cam.sensor_fit = "VERTICAL"
    cam.sensor_height = 36
    cam.lens = 42 if not end else 53
    cam.clip_end = 12000
    cam.clip_start = 0.07
    cam.dof.use_dof = True
    cam.dof.aperture_fstop = 2.1 if not end else 4
    cam.dof.aperture_blades = 9
    ob = link("At the water", cam)
    sc.camera = ob
    positions = []
    angles = []
    distance = []
    for t in np.linspace(0, 1, 16):
        if not end:
            p = V((2.37 - 4.95 * t, -45 + 3.6 * t, 1.64 + 0.68 * t))
            aim = V((-1.18 + 0.27 * t, 0, 3.0 - 0.68 * t))
        else:
            p = V((2.851 - 2.84 * t, -56 + 4.93 * t, 3.21 - 2.06 * t))
            aim = V((-1.13 + 0.05 * t, 0, 1.27 - 1.8 * t))
        positions.append(p)
        angles.append((aim - p).to_track_quat("-Z", "Y").to_euler())
        distance.append((p - V((-1, -5, 1.98))).length)
    keys(ob, "location", positions, sc.frame_end)
    keys(ob, "rotation_euler", angles, sc.frame_end)
    keys(cam.dof, "focus_distance", distance, sc.frame_end)
    linear(ob)
    linear(cam)


def noise2(x, y, seed):
    # Smooth deterministic value noise, independent of Blender's global RNG.
    lut = np.random.default_rng(seed).random((256, 256), dtype=np.float32) * 2 - 1
    i, j = np.floor(x).astype(np.int32), np.floor(y).astype(np.int32)
    a, b = x - i, y - j
    a = a * a * (3 - 2 * a)
    b = b * b * (3 - 2 * b)
    u, v = i & 255, j & 255
    w, h = (i + 1) & 255, (j + 1) & 255
    return (lut[u, v] * (1 - a) + lut[w, v] * a) * (1 - b) + (lut[u, h] * (1 - a) + lut[w, h] * a) * b


def grid(name, x, y, z, mat):
    rows, cols = x.shape
    verts = np.column_stack((x.ravel(), y.ravel(), z.ravel())).astype("f")
    base = np.arange(rows * cols, dtype=np.int32).reshape(rows, cols)[:-1, :-1].ravel()
    faces = np.column_stack((base, base + 1, base + cols + 1, base + cols)).astype("i")
    mesh = bpy.data.meshes.new(name)
    mesh.vertices.add(len(verts))
    mesh.vertices.foreach_set("co", verts.ravel())
    mesh.loops.add(faces.size)
    mesh.loops.foreach_set("vertex_index", faces.ravel())
    mesh.polygons.add(len(faces))
    mesh.polygons.foreach_set("loop_start", np.arange(0, faces.size, 4, dtype="i"))
    mesh.polygons.foreach_set("use_smooth", np.ones(len(faces), bool))
    mesh.materials.append(mat)
    mesh.update()
    return link(name, mesh)


def mist(g, height, bottom, top, base, high):
    g.mat.cycles.emission_sampling = "NONE"
    # Approximate vertically stratified haze analytically, including in reflections.
    z = g.xyz(g.node("NewGeometry").outputs["Position"])[2]
    n = g.noise(
        g.vec("MULTIPLY", g.node("NewGeometry").outputs["Position"], (0.28, 0.29, 1.8)),
        2 / height,
        4,
        0.54,
        0.28,
    )
    uneven = g.math("ADD", z, g.math("MULTIPLY", n, height * 0.41))
    air = g.range(uneven, 0, height, bottom, top)
    color = g.mix(base, high, g.range(z, 0, height))
    haze = g.node("Emission")
    g.feed(haze, "Color", color)
    comp = g.node("MixShader")
    g.feed(comp, 0, air)
    g.feed(comp, 1, g.bs.outputs[0])
    g.feed(comp, 2, haze.outputs[0])
    g.feed(g.out, "Surface", comp.outputs[0])


def mountain_mat():
    g = Graph("Pyramid • glacial ravines")
    geo = g.node("NewGeometry")
    p = geo.outputs["Position"]
    z = g.xyz(p)[2]
    slope = g.xyz(geo.outputs["Normal"])[2]
    erosion = g.node("Attribute")
    erosion.attribute_name = "drainage"
    flow = erosion.outputs["Fac"]
    m = g.math
    # Sunny ribs are warm. Snow survives first in the accumulation channels.
    rock = g.noise(g.vec("MULTIPLY", p, (1, 0.84, 1.13)), 0.038, 5, 0.659, 0.24)
    colour = g.noise(p, 0.0092, 5, 0.64, 0.29)
    beds = g.noise(g.vec("MULTIPLY", p, (1.73, 0.89, 1.8)), 0.024, 5, 0.58, 0.28)
    quartz = g.mix((0.083, 0.055, 0.043), (0.326, 0.169, 0.094), g.range(colour, 0.27, 0.77))
    outcrop = g.mix(quartz, (0.311, 0.257, 0.215), g.range(beds, 0.32, 0.75, 0, 0.572))
    # Intermittent bands of slanted bedding. Break up the strata with sheared faults.
    x, y, _ = g.xyz(p)
    band = m("ADD", m("ADD", z, m("MULTIPLY", x, 0.43)), m("MULTIPLY", y, 0.29))
    fault = m("ADD", g.range(beds, 0.24, 0.68, -5, 6), g.range(colour, 0.33, 0.67, -23, 27))
    layer = g.node("CombineXYZ")
    for j, u in enumerate((m("MULTIPLY", x, 0.128), m("MULTIPLY", y, 0.27), m("ADD", band, fault))):
        g.feed(layer, j, u)
    strata = g.noise(layer.outputs[0], 0.0307, 3, 0.54, 0.148)
    pale = g.mix(outcrop, (0.292, 0.259, 0.239), g.range(strata, 0.446, 0.682, 0, 0.91))
    worn = g.mix(pale, (0.036, 0.042, 0.05), g.range(strata, 0.485, 0.331, 0, 0.857))
    cliff = g.mix(worn, (0.023, 0.026, 0.028), g.range(rock, 0.352, 0.642, 0, 0.833))
    tree_noise = g.noise(p, 0.0094, 5, 0.613, 0.16)
    line = m("ADD", z, g.range(tree_noise, 0.26, 0.69, -367, 291))
    treeless = m("MAXIMUM", g.range(line, 811, 896), g.range(slope, 0.86, 0.61))
    fir = g.mix((0.004, 0.014, 0.012), (0.036, 0.054, 0.028), g.range(rock, 0.32, 0.59))
    rockface = g.mix(fir, cliff, treeless)
    hold = m("ADD", m("MULTIPLY", flow, 0.84), m("MULTIPLY", slope, 0.48))
    height = g.range(z, 825, 1515, -0.52, 0.214)
    score = m("ADD", m("ADD", hold, height), g.range(rock, 0.23, 0.73, -0.27, 0.18))
    snow = g.range(score, 0.683, 0.801)
    material = g.mix(rockface, (0.83, 0.875, 0.931), snow)
    cloud = g.range(g.noise(p, 0.00101, 3, 0.531, 0.26), 0.33, 0.62, 0.51, 1.467)
    # Large-scale fracture stains contrast with the cooler quartz beds.
    oxide = g.range(beds, 0.355, 0.66, 0.86, 1.095)
    density = m("MULTIPLY", cloud, oxide)
    g.feed(g.bs, "Base Color", g.mix(material, density, 1, "MULTIPLY"))
    grain = g.noise(p, 0.109, 4, 0.6, 0.39)
    cut = m("ADD", rock, m("MULTIPLY", strata, 0.824))
    g.bump(m("ADD", cut, m("MULTIPLY", grain, 0.573)), 14.3, 0.97)
    mist(g, 1550, 0.52, 0.089, (0.209, 0.272, 0.339), (0.154, 0.235, 0.329))
    return g.finish()


def mountain():
    # Georeferenced broad relief. The 6 m working grid includes artistic sub-grid details.
    x, y = np.meshgrid(np.arange(-3600, 3601, 6, dtype="f"), np.arange(1500, 7801, 6, dtype="f"))
    with np.load(ASSETS / "pyramid.npz") as tile:
        z = tile["elevation"].astype("f") * 0.1
        pockets = tile["gully"].astype("f") / 255
    ob = grid("Jasper skyline • Pyramid Mountain", x, y, z, mountain_mat())
    a = ob.data.attributes.new("drainage", "FLOAT", "POINT")
    a.data.foreach_set("value", pockets.ravel())


def wooded_mat(far):
    g = Graph("Forested slopes " + str(far))
    p = g.node("NewGeometry").outputs["Position"]
    small = g.noise(g.vec("MULTIPLY", p, (0.9, 1, 0.5)), 0.163, 3, 0.58, 0.28)
    grove = g.noise(p, 0.016, 5, 0.61, 0.56)
    forest = g.mix((0.01, 0.022, 0.014), (0.086, 0.093, 0.054), g.range(grove, 0.26, 0.75))
    g.feed(g.bs, "Base Color", g.mix(forest, (0.008, 0.01, 0.011), g.range(small, 0.30, 0.72)))
    g.bump(small, 2.76, 0.83)
    if far:
        mist(g, 243, 0.615, 0.25, (0.305, 0.353, 0.395), (0.134, 0.192, 0.26))
    else:
        mist(g, 120, 0.618, 0.109, (0.283, 0.35, 0.39), (0.128, 0.174, 0.22))
    return g.finish()


def foothills():
    x, y = np.meshgrid(np.linspace(-1170, 1170, 561), np.linspace(640, 1970, 146))
    z = 89 - abs(y - 1232) * 0.36 + 37 * np.sin(x * 0.004 - 0.47) + 63 * noise2(x / 245, y / 271, 3)
    for i in range(5):
        r = 0.5**i
        z += 18 * r * noise2(x / (166 * r), y / (352 * r), i + 98)
    grid("Blue saddle beyond the lake", x, y, z, wooded_mat(True))
    far = (x, y, z)
    x, y = np.meshgrid(np.linspace(-655, 655, 493), np.linspace(305, 965, 131))
    z = 48 - abs(y - 695) * 0.266 - 18 * np.sin(x * 0.008 + 0.72) + 23 * noise2(x / 152, y / 168, 5)
    for i in range(4):
        r = 0.56**i
        z += 13 * r * noise2(x / (77 * r), y / (93 * r), i + 2)
    grid("Lodgepole ridge", x, y, z, wooded_mat(False))
    return (x, y, z), far


def pine_mat(name, shade, level=0):
    g = Graph(name, shade, rough=0.89)
    r = g.node("ObjectInfo").outputs["Random"]
    g.feed(g.bs, "Base Color", g.mix(shade, g.range(r, 0, 1, 0.51, 1.62), 1, "MULTIPLY"))
    if level == 2:
        mist(g, 243, 0.615, 0.25, (0.305, 0.353, 0.395), (0.134, 0.192, 0.26))
    elif level == 0:
        mist(g, 39, 0.169, 0.051, (0.28, 0.337, 0.351), (0.118, 0.154, 0.197))
    else:
        mist(g, 120, 0.579, 0.122, (0.288, 0.342, 0.393), (0.121, 0.163, 0.209))
    return g.finish()


def pine_mesh(name, seed, mats, near):
    rnd = Random(seed)
    m = Batch()
    trunk, base, top, tips = mats
    bent = rnd.uniform(-0.032, 0.032)
    m.rod((0, 0, -0.08), (bent, 0, 1), 0.012, trunk, 0.002, 6)
    # Open boughs, narrower crowns and layered, downward draping spruce sprays.
    layers = 31 if near else 11
    start = rnd.uniform(0.05, 0.28)
    broad = rnd.uniform(0.078, 0.182)
    for i in range(layers):
        t = i / layers
        h = start + (1 - start) * t
        r = broad * (1 - t) ** 0.72 * rnd.uniform(0.77, 1.2)
        a0 = rnd.random() * TAU
        points = [(bent * h, 0, min(1.02, h + 0.175 * (1 - t) ** 0.4))]
        cnt = 18 if near else 11
        faces = []
        for j in range(cnt):
            angle = a0 + TAU * j / cnt
            span = r * rnd.uniform(0.54, 1.08) * (1 if j % 2 else 0.78)
            points.append(
                (bent * h + cos(angle) * span, sin(angle) * span, h + r * rnd.uniform(-0.51, 0.24))
            )
            faces.append((0, j + 1, (j + 1) % cnt + 1))
        m.add(points, faces, rnd.choice([base, base, top]) if t < 0.68 else top)
        if near:
            for j in range(7):
                a = a0 + TAU * (j + rnd.uniform(-0.4, 0.4)) / 7
                dr = V((cos(a), sin(a), 0))
                side = V((-sin(a), cos(a), 0))
                o = V((bent * h, 0, h + 0.048 * (1 - t) ** 0.7))
                p = o + dr * r * rnd.uniform(0.58, 1.25) - V((0, 0, r * rnd.uniform(0.31, 0.88)))
                e = p + dr * r * 0.17 + V((0, 0, r * rnd.uniform(-0.13, 0.21)))
                # Needle sprays project beyond the main limbs and separate the crowns.
                for ia in range(4):
                    branch_base = o.lerp(p, 0.28 + 0.179 * ia)
                    fg = (
                        dr * rnd.uniform(0.02, 0.3)
                        + side * rnd.choice([1, -1]) * rnd.uniform(0.09, 0.24)
                    ) * r
                    stop = branch_base + fg + V((0, 0, -rnd.uniform(0.063, 0.37) * r))
                    m.add(
                        [
                            branch_base,
                            stop + 0.037 * r * dr,
                            stop - 0.031 * r * dr,
                            branch_base.lerp(p, 0.21),
                        ],
                        [(0, 1, 2), (2, 3, 0)],
                        rnd.choice([base, base, top, tips]),
                    )
                m.add(
                    [o, p + side * r * 0.124, e, p - side * r * 0.114, p + V((0, 0, 0.25 * r))],
                    [(0, 4, 1), (0, 3, 4), (1, 4, 2), (4, 3, 2)],
                    rnd.choice([base, top, tips]),
                )
    ob = m.obj(name)
    ob.location = (0, -1000, -1000)
    return ob


def scatter(name, trees, positions, scale, rot):
    # Geometry Nodes instancing, with explicit deterministic scales and rotations.
    mesh = bpy.data.meshes.new(name)
    a = np.asarray(positions, np.float32)
    mesh.vertices.add(len(a))
    mesh.vertices.foreach_set("co", a.ravel())
    for k, arr in [("size", scale), ("lean", rot)]:
        attr = mesh.attributes.new(k, "FLOAT_VECTOR", "POINT")
        attr.data.foreach_set("vector", np.asarray(arr, np.float32).ravel())
    mesh.update()
    ob = link(name, mesh)
    group = bpy.data.node_groups.new(name, "GeometryNodeTree")
    group.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    group.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")

    def node(kind, x, y):
        nd = group.nodes.new(kind)
        nd.location = (x, y)
        return nd

    def edge(a, ak, b, bk):
        group.links.new(a.outputs[ak], b.inputs[bk])

    src = node("NodeGroupInput", -360, 220)
    dst = node("NodeGroupOutput", 320, 220)
    inst = node("GeometryNodeInstanceOnPoints", 30, 250)
    edge(src, 0, inst, "Points")
    edge(inst, 0, dst, 0)
    inst.inputs["Pick Instance"].default_value = True
    all_trees = node("GeometryNodeJoinGeometry", -350, 50)
    edge(all_trees, "Geometry", inst, "Instance")
    for i, t in enumerate(trees):
        info = node("GeometryNodeObjectInfo", -635, 240 - i * 268)
        info.inputs["Object"].default_value = t
        info.inputs["As Instance"].default_value = True
        edge(info, "Geometry", all_trees, "Geometry")
    for i, (attr, key) in enumerate([("size", "Scale"), ("lean", "Rotation")]):
        nd = node("GeometryNodeInputNamedAttribute", -330, -120 - 180 * i)
        nd.data_type = "FLOAT_VECTOR"
        nd.inputs["Name"].default_value = attr
        edge(nd, "Attribute", inst, key)
    ob.modifiers.new("Shoreline stands", "NODES").node_group = group
    return ob


def shore_mat():
    g = Graph("Silt • pebbles • shoreline sedges")
    p = g.node("NewGeometry").outputs["Position"]
    height = g.xyz(p)[2]
    sod = g.noise(p, 0.27, 5, 0.63, 0.17)
    stones = g.noise(p, 3.08, 4, 0.63, 0.17)
    cobble = g.mix((0.026, 0.021, 0.017), (0.232, 0.195, 0.135), g.range(stones, 0.29, 0.66))
    grass = g.mix((0.016, 0.031, 0.009), (0.17, 0.157, 0.055), g.range(sod, 0.27, 0.7))
    dry = g.math("ADD", height, g.range(sod, 0.2, 0.8, -0.45, 0.71))
    earth = g.mix(cobble, grass, g.range(dry, 0.32, 0.83))
    g.feed(g.bs, "Base Color", g.mix(earth, g.range(height, 0, 0.36, 0.29, 0.97), 1, "MULTIPLY"))
    g.bump(stones, 0.094, 0.85)
    mist(g, 22, 0.114, 0.082, (0.247, 0.327, 0.337), (0.111, 0.184, 0.198))
    return g.finish()


def rock_types(rng):
    out = []
    for i in range(6):
        value = rng.uniform(0.062, 0.28)
        g = Graph("Glacial erratic " + str(i))
        p = g.node("NewGeometry").outputs["Position"]
        rough = g.noise(p, 4.2, 4, 0.69, 0.21)
        wet = g.range(g.xyz(p)[2], 0.06, 0.27, 0.23, 1)
        stone = g.mix(
            (value * 0.8, value * 0.93, value),
            (value, value * 0.85, value * 0.69),
            g.range(rough, 0.31, 0.67),
        )
        g.feed(g.bs, "Base Color", g.mix(stone, wet, 1, "MULTIPLY"))
        g.feed(g.bs, "Roughness", g.range(wet, 0.23, 1, 0.24, 0.86))
        g.bump(rough, 0.046, 0.73)
        mist(g, 18, 0.088, 0.078, (0.24, 0.328, 0.34), (0.134, 0.195, 0.231))
        b = Batch()
        b.ball((0, 0, 0), (0.62, 0.46, 0.45), g.finish(), n=10)
        for v in b.verts:
            v.x += rng.gauss(0, 0.025)
            v.y += rng.gauss(0, 0.025)
            v.z = min(v.z, 0.32) + rng.gauss(0, 0.032)
        ob = b.obj("Glacial gravel " + str(i), smooth=True)
        ob.location = (0, -1050, -300)
        out.append(ob)
    return out


def willow_types(rng):
    browns = pine_mat("Willow • bark", (0.104, 0.076, 0.056))
    greens = [
        pine_mat("Mixed deciduous • " + str(i), c)
        for i, c in enumerate(
            [
                (0.013, 0.03, 0.012),
                (0.028, 0.061, 0.018),
                (0.042, 0.084, 0.025),
                (0.071, 0.103, 0.037),
                (0.106, 0.122, 0.051),
            ]
        )
    ]
    types = []
    for i in range(6):
        b = Batch()
        a = rng.uniform(0, TAU)
        for j in range(6):
            a += 2.4
            u = rng.uniform(0.082, 0.315)
            p = V((u * cos(a), u * sin(a), rng.uniform(0.603, 0.865)))
            b.rod((0, 0, -0.07), p, 0.019, browns, 0.005, n=4)
            mid = rng.randrange(1, 4)
            for k in range(40):
                centre = p + V((rng.gauss(0, 0.087), rng.gauss(0, 0.087), rng.gauss(0, 0.123)))
                radius = rng.uniform(0.029, 0.079)
                b.ball(
                    centre,
                    (radius, 1.08 * radius, 0.95 * radius),
                    rng.choice(greens[mid - 1 : mid + 2]),
                    n=6,
                )
        for v in b.verts:
            v.x += rng.gauss(0, 0.019)
            v.y += rng.gauss(0, 0.019)
            v.z += rng.gauss(0, 0.021)
        ob = b.obj("Mixed broadleaf " + str(i))
        ob.location = (0, -1050, -300)
        types.append(ob)
    return types


def shoreline(x, y, z, patch):
    rnd = Random(1124)
    for rock in (True, False):
        pts = []
        scales = []
        lean = []
        types = rock_types(rnd) if rock else willow_types(rnd)
        valid = (z > -0.16) & (z < 1.18) if rock else (z > 0.36) & (z < 8.7)
        density = noise2(x / 9, y / 5, 10)
        for k, j in zip(*np.nonzero(valid & (abs(x) < y * 0.39 + 20))):
            u, v, w = x[k, j], y[k, j], z[k, j]
            grove = patch[k, j]
            if rock:
                if rnd.random() > 0.27 + 0.31 * density[k, j] - 0.12 * grove:
                    continue
                size = 0.18 + 1.07 * rnd.random() ** 2
                if rnd.random() < 0.042:
                    size *= 1.74
                height = rnd.uniform(0.54, 1.13) * size
            else:
                if rnd.random() > 0.109 - 0.13 * grove + 0.088 * density[k, j]:
                    continue
                size = rnd.uniform(0.52, 2.72)
                height = size * rnd.uniform(0.45, 0.94)
                if w > 1.14 and grove < -0.165 and rnd.random() < 0.5:
                    height *= rnd.uniform(2.9, 6.4)
                    size = height * 0.61
            pts.append((u + rnd.gauss(0, 0.28), v + rnd.gauss(0, 0.26), w - 0.092 * height))
            scales.append((size, size, height))
            lean.append((rnd.gauss(0, 0.153), rnd.gauss(0, 0.147), rnd.random() * TAU))
        scatter(
            "Stones at the waterline" if rock else "Aspen • willow • alder", types, pts, scales, lean
        )
    drift = Batch()
    log = pine_mat("Silvered driftwood", (0.185, 0.154, 0.124))
    for x0 in range(-155, 155, 15):
        j = int(np.argmin(abs(x[0] - x0)))
        k = int(np.argmin(abs(z[:, j] - 0.21)))
        p = V((x[k, j], y[k, j], z[k, j]))
        q = p + V((rnd.uniform(1.54, 7.6), rnd.uniform(-2.3, 0.1), rnd.uniform(-0.35, 0.1)))
        drift.rod(p, q, rnd.uniform(0.082, 0.196), log, 0.086)
        drift.rod(p, p + V((-0.284, 0.224, 0.687)), 0.146, log, 0.056)
    drift.obj("Timber at water's edge")


def woods(domain):
    rnd = Random(178)
    for near in (False, True):
        mats = [
            pine_mat(kind + (" • shore" if near else " • hill"), col, 0 if near else 1)
            for kind, col in [
                ("Pine bark", (0.109, 0.071, 0.044)),
                ("Spruce", (0.009, 0.022, 0.012)),
                ("Lodgepole", (0.035, 0.052, 0.025)),
                ("New growth", (0.074, 0.088, 0.034)),
            ]
        ]
        types = [
            pine_mesh(("Spruce" if near else "Pine") + str(i), 89 + i * 151, mats, near)
            for i in range(5)
        ]
        if near:
            x, y = np.meshgrid(np.linspace(-245, 245, 691), np.linspace(202, 451, 325))
            shore = (
                275
                + 29 * np.sin(0.017 * x)
                + 51 * np.exp(-((x / 50) ** 2))
                + 16 * noise2(x / 78, y / 70, 11)
            )
            z = (y - shore) * 0.099 + 1.5 * noise2(x / 19, y / 24, 42) + 0.52 * noise2(x / 5, y / 8, 45)
            z += 9 * noise2(x / 81, y / 92, 4) * np.clip((y - shore) / 66, 0, 1)
            z += 0.16 * noise2(x / 1.93, y / 2.4, 37)
            grid("Far shore • forest floor", x, y, z, shore_mat())
        else:
            x, y, z = domain[0]
        p = []
        s = []
        r = []
        patch = noise2(x / 46, y / 29, 126) + 0.42 * noise2(x / 11, y / 14, 6)
        if near:
            shoreline(x, y, z, patch)
        for i in range(14800 if near else 50000):
            k = rnd.randrange(0, x.shape[0] - 1)
            j = rnd.randrange(0, x.shape[1] - 1)
            u, v, w = x[k, j], y[k, j], z[k, j]
            if w < (0.73 if near else 0.08) or abs(u) > 0.44 * v + 60:
                continue
            grove = patch[k, j]
            if rnd.random() > 0.715 + grove * 0.612:
                continue
            h = rnd.uniform(4, 16) * (1 + 0.38 * grove + 0.081 * sin(u * 0.54))
            if near and w < 1.64:
                h *= 0.53
            if near and rnd.random() < 0.051:
                h *= 1.46
            p.append((u + rnd.uniform(-1.42, 1.42), v + rnd.uniform(-1.3, 1.3), w - 0.66))
            s.append((h, h, h * rnd.uniform(0.73, 1.113)))
            r.append((rnd.gauss(0, 0.039), rnd.gauss(0, 0.047), rnd.random() * TAU))
        scatter("Black spruce • lake edge" if near else "Pines on the slope", types, p, s, r)
        if not near:
            p = []
            s = []
            r = []
            mats = [
                pine_mat("Distant spruce " + str(i), col, 2)
                for i, col in enumerate(
                    [
                        (0.093, 0.078, 0.051),
                        (0.016, 0.029, 0.016),
                        (0.041, 0.063, 0.033),
                        (0.066, 0.084, 0.036),
                    ]
                )
            ]
            types = [pine_mesh("Far pine" + str(i), i * 891 + 452, mats, False) for i in range(4)]
            x, y, z = domain[1]
            for k, j in zip(*np.nonzero((z > 0) & (abs(x) < y * 0.41))):
                if rnd.random() < 0.12:
                    continue
                u, v, w = x[k, j], y[k, j], z[k, j]
                for _ in range(rnd.randrange(6)):
                    h0 = rnd.uniform(4.3, 12.2)
                    p.append((u + rnd.uniform(-3, 3), v + rnd.uniform(-6, 6), w - 2.21))
                    s.append((h0, h0, h0 * rnd.uniform(0.81, 1.064)))
                    r.append((rnd.gauss(0, 0.052), rnd.gauss(0, 0.041), rnd.random() * TAU))
                h = rnd.uniform(5.5, 15)
                p.append((u + rnd.uniform(-2, 2), v + rnd.uniform(-3, 3), w - 1.7))
                s.append((h, h, h * rnd.uniform(0.67, 1.09)))
                r.append((0, rnd.gauss(0, 0.043), rnd.random() * TAU))
            scatter("High forest", types, p, s, r)


def shoreside(sc):
    """A few shore leaves like those framing the right edge of JYMA 84.32.251."""
    bark = timber("Aspen bark", (0.11, 0.088, 0.066), 2)
    leaves = []
    for i, c in enumerate(
        [(0.136, 0.202, 0.044), (0.113, 0.146, 0.024), (0.06, 0.117, 0.037), (0.179, 0.212, 0.041)]
    ):
        g = Graph("Quaking aspen " + str(i), c, 0.69)
        trans = g.node("BsdfTranslucent")
        g.feed(trans, "Color", c)
        mix = g.node("MixShader")
        g.feed(mix, 0, 0.35)
        g.feed(mix, 1, g.bs.outputs[0])
        g.feed(mix, 2, trans.outputs[0])
        g.feed(g.out, "Surface", mix.outputs[0])
        leaves.append(g.finish())
    rnd = Random(443)

    def leaf(b, base, stem):
        tip = base + stem
        b.rod(base, tip, 0.00155, bark, n=4)
        f = (
            stem.normalized() + V((rnd.gauss(0, 0.5), rnd.gauss(0, 0.63), -0.93))
        ).normalized() * rnd.uniform(0.061, 0.096)
        dr = (
            f.normalized()
            .cross(V((rnd.gauss(0, 0.32), rnd.uniform(0.35, 1.3), rnd.gauss(0, 0.27))))
            .normalized()
            * 0.43
            * f.length
        )
        n = dr.cross(f).normalized() * 0.007
        b.add(
            [
                tip,
                tip + f * 0.14 - dr * 0.81,
                tip + f * 0.55 - dr,
                tip + f,
                tip + f * 0.54 + dr,
                tip + f * 0.17 + dr * 0.82,
                tip + f * 0.38 + n,
            ],
            [(i, (i + 1) % 6, 6) for i in range(6)],
            rnd.choice(leaves),
        )

    def branch(b, base, delta, r, n):
        p = V(base)
        d = V(delta)
        count = 4 if n > 0 else 3
        for i in range(count):
            q = p + d / count + V((rnd.gauss(0, 0.032), rnd.gauss(0, 0.042), rnd.gauss(0, 0.023)))
            b.rod(p, q, r * (1 - 0.15 * i), bark, r * (1 - 0.15 * (i + 1)))
            if n:
                out = d * 0.42 + V((rnd.gauss(0, 0.135), rnd.gauss(0, 0.142), rnd.gauss(0.045, 0.17)))
                branch(b, q, out, r * 0.46, n - 1)
            else:
                for j in range(rnd.randrange(1, 5)):
                    a = rnd.random() * TAU
                    leaf(b, q, V((0.046 * cos(a), 0.046 * sin(a), rnd.gauss(0, 0.026))))
            p = q

    for i, (base, d) in enumerate(
        [
            ((3.853, -39.06, 2.62), (-0.797, 0.222, 1.592)),
            ((4.31, -39.54, 3.17), (-1.016, 0.14, 0.398)),
            ((4.42, -38.79, 1.56), (-0.495, 0.163, 0.859)),
            ((-4.14, -37.16, 0.004), (0.675, 0.223, 0.875)),
        ]
    ):
        b = Batch()
        branch(b, (0, 0, 0), d, 0.024, 2)
        ob = b.obj("Lakeshore • aspen")
        ob.location = base
        keys(
            ob,
            "rotation_euler",
            [
                (0, 0.018 * sin(i + t * TAU * 1.3), 0.026 * cos(i + t * TAU * 1.71))
                for t in np.linspace(0, 1, 15)
            ],
            sc.frame_end,
        )


def ground_fog(sc, end):
    """Shallow cold layers of lake mist, including their mirrored appearance.
    Weighted transmittance plus scattered sky light avoids Monte Carlo flicker.
    """
    sheets = [(156, 4.5, 0.048), (201, 7.3, 0.086), (245, 8.7, 0.122), (528, 25.2, 0.09)]
    if end:
        sheets = [
            (62, 6.74, 0.113),
            (129, 8.3, 0.152),
            (214, 23.45, 0.274),
            (332, 75.2, 0.393),
            (642, 312, 0.293),
            (1600, 1061, 0.837),
        ]
    for k, (distance, height, level) in enumerate(sheets):
        g = Graph("Suspended mist • " + str(k))
        g.mat.cycles.emission_sampling = "NONE"
        p = g.node("NewGeometry").outputs["Position"]
        m = g.math
        phase = g.node("Value")
        keys(phase.outputs[0], "default_value", [0, -(sc.frame_end - 1) * 0.009], sc.frame_end)
        linear(g.t)
        wind = g.vec("MULTIPLY", phase.outputs[0], (1, 0.046, 0.024))
        q = g.vec("ADD", p, wind)
        fine = g.noise(g.vec("MULTIPLY", q, (0.09, 0.06, 0.77)), 1.38 / height, 6, 0.642, 0.32)
        billow = g.noise(g.vec("MULTIPLY", q, (0.28, 0.14, 1.24)), 2.31 / height, 4, 0.558, 0.27)
        dew = m("ADD", g.xyz(p)[2], g.range(fine, 0.28, 0.72, -0.38 * height, 0.35 * height))
        falloff = g.range(dew, 0.019 * height, 0.99 * height, 1, 0)
        amount = m("MULTIPLY", falloff, g.range(billow, 0.249, 0.71, level * 0.38, level * 1.49))
        foot = g.range(g.xyz(p)[2], -0.02, height * (0.062 if end else 0.14), 0, 1)
        roll = g.range(fine, 0.282, 0.648, 0.48, 1.26)
        amount = m("MULTIPLY", amount, m("MULTIPLY", foot, roll))
        transparency = g.node("BsdfTransparent")
        g.feed(transparency, "Color", m("SUBTRACT", 1.0, amount))
        glow = g.node("Emission")
        g.feed(glow, "Color", (0.206, 0.295, 0.344) if end else (0.518, 0.674, 0.77))
        g.feed(glow, "Strength", amount)
        mix = g.node("AddShader")
        g.feed(mix, 0, glow.outputs[0])
        g.feed(mix, 1, transparency.outputs[0])
        g.feed(g.out, "Surface", mix.outputs[0])
        mat = g.finish()
        b = Batch()
        span = 200 if end else 100
        for i in range(-span, span):
            x = i * 5
            x2 = x + 5
            y = distance + 11 * sin(0.032 * x + k * 3.3) + 6 * sin(0.074 * x + k)
            y2 = distance + 11 * sin(0.032 * x2 + k * 3.3) + 6 * sin(0.074 * x2 + k)
            b.add(
                [(x, y, -0.32), (x2, y2, -0.32), (x2, y2, height * 1.56), (x, y, height * 1.56)],
                [(0, 1, 2, 3)],
                mat,
            )
        ob = b.obj("Early drift " + str(k))
        ob.visible_shadow = False
        ob.visible_diffuse = False
        ob.visible_transmission = False


def build(shot):
    """Populate an empty scene. The caller supplies frame_end, 24 fps, and portrait render settings."""
    if shot not in ("lake", "lake_end"):
        raise ValueError("Expected lake or lake_end")
    sc = bpy.context.scene
    end = shot == "lake_end"
    sky(sc, end)
    boathouse(sc, end)
    lake(sc, end)
    camera(sc, end)
    mountain()
    ground_fog(sc, end)
    woods(foothills())
    if not end:
        shoreside(sc)
