"""Geometry, motion and node utilities for miniature and full-scale sets."""

from itertools import pairwise
from math import cos, pi, sin
from pathlib import Path

import bpy
import numpy as np
from mathutils import Euler, Vector

ASSETS = Path(__file__).resolve().parents[1] / "assets" / "ocean"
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


def xyz_mesh(name, vertices, faces, material=None, smooth=False):
    me = bpy.data.meshes.new(name)
    me.from_pydata(vertices, [], faces)
    if material is not None:
        me.materials.append(material)
    if smooth:
        me.polygons.foreach_set("use_smooth", np.ones(len(faces), bool))
    me.update()
    return link(name, me)


def move(ob, prop, path):
    keys(ob, prop, path, bpy.context.scene.frame_end)
    linear(ob)


def dolly(name, positions, looks, lens=40, fstop=5.6, focus=None, bank=0.0, offset=(0, 0)):
    """Unwrapped rotations prevent a false spin when north crosses ±pi."""
    sc = bpy.context.scene
    data = bpy.data.cameras.new(name)
    data.sensor_fit = "VERTICAL"
    data.sensor_height = 36
    data.clip_start = 0.13
    data.clip_end = 80000.0
    data.lens = lens
    data.shift_x, data.shift_y = offset
    camera = link(name, data)
    sc.camera = camera
    angles = []
    distances = []
    for i, (xyz, to) in enumerate(zip(positions, looks)):
        view = V(to) - V(xyz)
        orient = view.to_track_quat("-Z", "Y")
        if bank:
            orient = (
                orient
                @ Euler((0, 0, bank if isinstance(bank, (int, float)) else bank[i])).to_quaternion()
            )
        e = orient.to_euler("XYZ", angles[-1]) if angles else orient.to_euler("XYZ")
        angles.append(e)
        distances.append((V(focus[i]) - V(xyz)).length if focus else view.length)
    if len(positions) == 1:
        camera.location = positions[0]
        camera.rotation_euler = angles[0]
    else:
        move(camera, "location", positions)
        move(camera, "rotation_euler", angles)
    if fstop:
        data.dof.use_dof = True
        data.dof.aperture_fstop = fstop
        data.dof.aperture_blades = 9
        for i, d in enumerate(distances):
            data.dof.focus_distance = d
            data.dof.keyframe_insert(
                "focus_distance", frame=1 + i * (sc.frame_end - 1) / max(1, len(distances) - 1)
            )
        linear(data)
    return camera


class Shader(Graph):
    def add(self, a, b):
        return self.math("ADD", a, b)

    def sub(self, a, b):
        return self.math("SUBTRACT", a, b)

    def mul(self, a, b):
        return self.math("MULTIPLY", a, b)

    def mx(self, a, b):
        return self.math("MAXIMUM", a, b)

    def mn(self, a, b):
        return self.math("MINIMUM", a, b)

    def ab(self, a):
        return self.math("ABSOLUTE", a)

    def combine(self, x, y, z=0):
        n = self.node("CombineXYZ")
        for i, v in enumerate((x, y, z)):
            self.feed(n, i, v)
        return n.outputs[0]

    def shift(self, p, travel=(0.5, 0.2, 0)):
        n = self.node("VectorMath")
        n.operation = "ADD"
        self.feed(n, 0, p)
        sc = bpy.context.scene
        t = (sc.frame_end - 1) / sc.render.fps
        sock = n.inputs[1]
        for f, val in [(1, (0, 0, 0)), (sc.frame_end, tuple(-v * t for v in travel))]:
            sock.default_value = val
            sock.keyframe_insert("default_value", frame=f)
        linear(self.t)
        return n.outputs[0]

    def image(self, filename, p, linear_data=False, box=False):
        m = self.node("TexImage")
        m.image = bpy.data.images.load(str(ASSETS / filename), check_existing=True)
        m.image.colorspace_settings.name = "Non-Color" if linear_data else "sRGB"
        if box:
            m.projection = "BOX"
            m.projection_blend = 0.12
        self.feed(m, "Vector", p)
        return m.outputs[0]

    def attribute(self, name, output="Fac"):
        a = self.node("Attribute")
        a.attribute_name = name
        return a.outputs[output]

    def set(self, k, v):
        self.feed(self.bs, k, v)

    def pos(self):
        return self.node("NewGeometry").outputs["Position"]
