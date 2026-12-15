"""Patricia Lake, during construction. Interpretive detail, not a site survey.

The open timber casing, blocks of lake ice, and sheet-metal ducts follow
Langley (1986), pp. 123–125, and the historical photographs linked in
assets/coldroom/CREDITS.md. The upturned elbow echoes the wreck shot.
The paths under the blocks, bands and condensation are illustrative.
All geometry, textures, lighting and motion are generated here.
"""

from math import pi, sin, cos, exp, sqrt, acos, atan2
from random import Random
import bpy
from mathutils import Vector as V, Euler, Matrix, noise
import numpy as np

TAU = 2 * pi


def add(name, data):
    ob = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def geom(name, points, faces, mats, smooth=False, bevel=0, ids=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata(points, [], faces)
    for m in mats if isinstance(mats, list) else [mats]:
        me.materials.append(m)
    if ids is not None:
        me.polygons.foreach_set("material_index", ids)
    if smooth:
        me.polygons.foreach_set("use_smooth", [True] * len(faces))
    me.update()
    ob = add(name, me)
    if bevel:
        mod = ob.modifiers.new("Worn corners", "BEVEL")
        mod.width = bevel
        mod.segments = 3
        mod.harden_normals = True
    return ob


def box(name, c, size, mat, rot=(0.0, 0.0, 0.0), bevel=0.002):
    a, b, h = [d * 0.5 for d in size]
    verts = [(x, y, z) for z in [-h, h] for x, y in [(-a, -b), (a, -b), (a, b), (-a, b)]]
    faces = [(3, 2, 1, 0), (4, 5, 6, 7)] + [(i, (i + 1) % 4, (i + 1) % 4 + 4, i + 4) for i in range(4)]
    ob = geom(name, verts, faces, mat, bevel=bevel)
    ob.location = c
    ob.rotation_euler = rot
    return ob


class Surface:
    def __init__(self, name, col=(0.3, 0.3, 0.3), rough=0.55, metal=0):
        self.m = bpy.data.materials.new(name)
        self.m.use_nodes = True
        self.t = self.m.node_tree
        self.t.nodes.clear()
        self.out = self.node("OutputMaterial")
        self.bs = self.node("BsdfPrincipled")
        self.feed(self.bs, "Base Color", col)
        self.feed(self.bs, "Roughness", rough)
        self.feed(self.bs, "Metallic", metal)
        self.feed(self.out, "Surface", self.bs.outputs[0])
        self.geo = self.node("NewGeometry")
        self.p = self.geo.outputs["Position"]
        self.q = self.node("TexCoord").outputs["Object"]

    def node(self, typ):
        return self.t.nodes.new("ShaderNode" + typ)

    def feed(self, n, k, v):
        s = n.inputs[k]
        if hasattr(v, "node"):
            self.t.links.new(v, s)
        else:
            if s.type == "RGBA" and len(v) == 3:
                v = (*v, 1)
            s.default_value = v

    def op(self, key, x, y):
        n = self.node("Math")
        n.operation = key
        self.feed(n, 0, x)
        self.feed(n, 1, y)
        return n.outputs[0]

    def vec(self, key, x, y):
        n = self.node("VectorMath")
        n.operation = key
        self.feed(n, 0, x)
        self.feed(n, 1, y)
        return n.outputs[0]

    def xyz(self, p):
        n = self.node("SeparateXYZ")
        self.feed(n, 0, p)
        return n.outputs

    def scale(self, p, x, y, z):
        return self.vec("MULTIPLY", p, (x, y, z))

    def noise(self, p, s, d=4, r=0.61, w=0.19):
        n = self.node("TexNoise")
        for k, v in [("Vector", p), ("Scale", s), ("Detail", d), ("Roughness", r), ("Distortion", w)]:
            self.feed(n, k, v)
        return n.outputs[0]

    def ramp(self, x, a, b, u=0, v=1):
        n = self.node("MapRange")
        for i, k in enumerate([x, a, b, u, v]):
            self.feed(n, i, k)
        return n.outputs[0]

    def mix(self, a, b, t, kind="MIX"):
        n = self.node("MixRGB")
        n.blend_type = kind
        for i, k in enumerate((t, a, b)):
            self.feed(n, i, k)
        return n.outputs[0]

    def bump(self, x, d, s):
        n = self.node("Bump")
        self.feed(n, "Distance", d)
        self.feed(n, "Strength", s)
        self.feed(n, "Height", x)
        self.feed(self.bs, "Normal", n.outputs[0])
        return n

    def finish(self):
        levels = {}

        def walk(n, level):
            if levels.get(n, -1) >= level:
                return
            levels[n] = level
            for s in n.inputs:
                for link in s.links:
                    walk(link.from_node, level + 1)

        walk(self.out, 0)
        rows = {}
        for n, d in levels.items():
            n.location = (-d * 302, rows.get(d, 0))
            rows[d] = n.location.y - (680 if n.type.startswith(("TEX", "BSDF")) else 410)
        for n in list(self.t.nodes):
            if n not in levels:
                self.t.nodes.remove(n)
        return self.m


def timber(axis, shade):
    g = Surface("Unfinished fir")
    p = g.q
    grain = [104, 104, 104]
    grain[axis] = 2.7
    drift = g.noise(p, 7.5, 2, 0.53, 0.11)
    bend = g.vec("ADD", p, g.scale(drift, 0.018, 0.027, 0.022))
    fine = g.noise(g.vec("MULTIPLY", bend, grain), 1, 3, 0.56, 0.17)
    bands = g.noise(g.vec("MULTIPLY", bend, grain), 0.18, 3, 0.6, 0.18)
    dry = g.mix((0.052, 0.023, 0.009), (0.574, 0.367, 0.195), g.ramp(fine, 0.27, 0.76))
    tone = g.mix(dry, (0.082, 0.038, 0.015), g.ramp(bands, 0.41, 0.73, 0, 0.63))
    knots = g.noise(p, 4.7, 2, 0.57, 0.307)
    gouge = g.ramp(knots, 0.604, 0.791, 0, 0.827)
    graincol = g.mix(tone, (0.056, 0.026, 0.01), gouge)
    damp = g.noise(g.p, 3.48, 5, 0.63, 0.541)
    age = g.mix(graincol, (0.035, 0.021, 0.011), g.ramp(damp, 0.471, 0.72, 0, 0.716))
    g.feed(g.bs, "Base Color", g.mix(age, shade, 1, "MULTIPLY"))
    g.feed(g.bs, "Roughness", g.ramp(damp, 0.331, 0.694, 0.823, 0.396))
    g.bump(g.op("ADD", fine, gouge), 0.0069, 0.728)
    return g.finish()


def site(mats):
    r = Random(840)
    boards = [[timber(a, (k, k, k)) for k in (0.144, 0.219, 0.274, 0.331)] for a in (0, 2)]
    backing = Surface("Dark insulating board", (0.021, 0.019, 0.015), 0.79)
    patch = backing.noise(backing.p, 10, 6, 0.71)
    backing.feed(
        backing.bs,
        "Base Color",
        backing.mix((0.009, 0.008, 0.006), (0.039, 0.032, 0.022), backing.ramp(patch, 0.345, 0.679)),
    )
    backing.bump(patch, 0.028, 0.47)
    tar = backing.finish()
    for i in range(11):
        z = -0.38 + i * 0.172
        box(
            "Timber casing",
            (0, 1.91 + r.uniform(-0.005, 0.005), z),
            (5, 0.058, 0.169),
            r.choice(boards[0]),
        )
    box("Insulation", (0, 1.852, 0.09), (5, 0.037, 0.86), tar)
    for x in (-2.1, -1.67, -1.215, -0.671, -0.302, 0.206, 0.697, 1.164, 1.706, 2.153):
        box(
            "Vertical member",
            (x, 1.753, 0.65),
            (0.088, 0.14, r.uniform(2.61, 2.79)),
            r.choice(boards[1]),
        )
    for z in (1.214, 1.692):
        box("Ledger", (0, 1.655, z), (5.1, 0.076, 0.161), r.choice(boards[0]))
    for x, angle in [(-0.857, -0.72), (1.522, 0.391)]:
        box(
            "Temporary stay", (x, 1.561, 1.02), (0.115, 0.079, 2.964), r.choice(boards[1]), (0, angle, 0)
        )
    for x in (-1.72, 1.72):
        for i in range(9):
            box(
                "Construction boards",
                (x, 0, i * 0.162 - 0.134),
                (0.078, 4.065, 0.159),
                r.choice(boards[0]),
                (0, 0, 0),
            )
        for y in (-1.4, -0.7, 0, 0.7, 1.4):
            box("Stud", (x * 0.932, y, 0.78), (0.115, 0.094, 2.36), r.choice(boards[1]))
    box("Lower layer", (0, 0, -0.473), (4.5, 4.8, 0.132), tar)
    box(
        "Crossing timber",
        (0.061, -0.979, 0.129),
        (3.14, 0.244, 0.108),
        boards[0][0],
        (0.078, 0.013, -0.339),
    )
    box(
        "Crossing timber",
        (0.061, -1.254, 0.116),
        (3.14, 0.25, 0.079),
        boards[0][0],
        (0.043, 0.028, -0.325),
    )
    # Shadow of the framing across the ice.
    for i in [0, 1]:
        o = box(
            "Overhead brace",
            (-0.045, -0.893 + i * 0.066, 1.244 + i * 0.188),
            (4.7, 0.816, 0.067),
            boards[0][0],
            (0.01, 0.03, -0.54),
        )
        o.visible_camera = False
    # Cut ends and temporary ledgers echo the sparse historical timber box.
    b = boards[1][0]
    for x in (-0.646, 0.855):
        box(
            "Timber upright",
            (x, -1.209, 0.136),
            (0.072, 0.094, 0.414),
            b,
            (0.063, -0.113 if x > 0 else 0.126, 0.091),
        )
    area(
        "Skylight on the siding",
        (-1.23, 1.082, 1.841),
        (-0.651, 1.706, 1.112),
        (0.773, 0.858, 1),
        14,
        0.592,
        0.991,
    )
    # Wood chips, worn nail heads and splinters break up the edge of the temporary walkway.
    r = Random(613)
    nail = Surface("Nail heads", (0.052, 0.051, 0.052), 0.336, 0.713).finish()
    for x in [-0.187, 0.247, 0.321]:
        for t in [-0.075, 0.062]:
            y = -0.979 - 0.35 * (x - 0.061) + t
            z = 0.185 - 0.013 * (x - 0.061) + 0.076 * t
            box(
                "Dark fastener",
                (x, y, z),
                (0.014, 0.014, 0.004),
                nail,
                (0.066, 0.012, r.random() * 3.6),
                0.002,
            )
    bundle = Scatter(1318)
    for x in [-0.228, 0.139, 0.241]:
        for j in range(32):
            xx = x + r.gauss(0, 0.084)
            y = -0.979 - 0.352 * (xx - 0.061) + r.uniform(0.041, 0.109)
            z = 0.183 - 0.013 * (xx - 0.061) + 0.078 * (y + 0.979 + 0.352 * (xx - 0.061))
            length = r.uniform(0.0031, 0.04)
            bundle.flake(
                V((xx, y, z)),
                (length, 0.0022, 0.0015),
                r.choice([0, 1, 2]),
                4,
                Euler((0.054, 0.022, -0.34 + r.gauss(0, 0.221))).to_matrix(),
            )
    bundle.finish("Loose splinters", boards[0])
    frost = Scatter(68)
    for x in [-0.235, -0.172, 0.426]:
        for j in range(71):
            xx = x + r.gauss(0, 0.057)
            t = r.uniform(0.041, 0.122)
            y = -0.979 - 0.352 * (xx - 0.061) + t
            z = 0.183 - 0.013 * (xx - 0.061) + 0.078 * t
            size = 0.001 + 0.008 * r.random() ** 2
            frost.chip(V((xx, y, z)), size, r.choice((0, 1, 1, 2)))
    frost.finish("Snow caught on the boards", mats, True)
    # Darkened heads at the shadowed joins in the old staging.
    for x in (-1.215, -0.671, -0.302, 0.206, 0.697):
        for z in (1.162, 1.254, 1.661):
            box(
                "Wrought iron brad",
                (x + r.uniform(-0.016, 0.016), 1.616, z),
                (0.024, 0.012, 0.027),
                nail,
                (0.11, 0.05, 0.267),
                0.0044,
            )
    box(
        "Shadow under the catwalk",
        (0.061, -1.415, 0.041),
        (3.14, 0.438, 0.074),
        boards[0][0],
        (0.043, 0.028, -0.325),
    )
    return boards


def sky(sc):
    w = bpy.data.worlds.new("Late winter")
    sc.world = w
    w.use_nodes = True
    n = w.node_tree.nodes["Background"]
    n.inputs[0].default_value = (0.486, 0.671, 1, 1)
    n.inputs[1].default_value = 0.084


def area(name, p, target, col, power, size, height):
    d = bpy.data.lights.new(name, "AREA")
    d.color = col
    d.energy = power
    d.shape = "RECTANGLE"
    d.size = size
    d.size_y = height
    o = add(name, d)
    o.location = p
    o.rotation_euler = (V(target) - V(p)).to_track_quat("-Z", "Y").to_euler()
    d.spread = 1.231
    return o


def lighting(sc):
    sky(sc)
    area(
        "Light over the wall",
        (-1.48, 0.714, 1.595),
        (-0.11, 0, 0.33),
        (0.609, 0.83, 1),
        42,
        0.516,
        0.913,
    )
    area(
        "Copper reflection",
        (1.30, -0.07, 1.64),
        (0.02, 0.018, 0.53),
        (1, 0.604, 0.288),
        26,
        0.164,
        1.08,
    )
    area(
        "Reflected sunlight off the wall",
        (-0.951, 1.091, 1.385),
        (-0.207, 1.744, 0.621),
        (1, 0.624, 0.298),
        6.46,
        0.343,
        0.809,
    )
    # Soften the reflected light below the lens with a dark overhead edge.
    # Visible in reflections only, like the flags a photographer would place.
    dark = Surface("Shade", (0.003, 0.004, 0.005), 0.91).finish()
    for x in (-1, 1):
        ob = box(
            "Framing shadow",
            (x * 1.094, -0.727, 1.29),
            (0.763, 1.613, 0.071),
            dark,
            (0.128, 0.029, x * -0.427),
        )
        ob.visible_camera = False
    # A narrow fragment of pale sky reflected by the dented edge.
    area(
        "Broken reflection",
        (0.641, -0.962, 1.067),
        (0.087, 0.041, 0.512),
        (1, 0.713, 0.478),
        3.69,
        0.037,
        0.638,
    )
    area("Diffuse bounce", (-0.286, -1.62, 1.61), (0, 0, 0.43), (0.62, 0.755, 1), 4, 2.75, 1.45)


def duct_material():
    g = Surface("Weathered galvanized sheet")
    p = g.p
    zinc = g.node("TexVoronoi")
    g.feed(zinc, "Vector", p)
    g.feed(zinc, "Scale", 129)
    flake = g.xyz(zinc.outputs["Color"])[0]
    cloud = g.noise(p, 12, 6, 0.69, 0.42)
    stain = g.noise(g.scale(p, 2.3, 2.3, 0.31), 18.5, 5, 0.586, 0.339)
    grain = g.noise(p, 683, 3, 0.598, 0.21)
    shine = g.mix((0.082, 0.091, 0.095), (0.317, 0.336, 0.312), g.ramp(cloud, 0.27, 0.72))
    sheen = g.mix(shine, g.ramp(flake, 0, 1, 0.791, 1.156), 1, "MULTIPLY")
    coat = g.mix(sheen, (0.107, 0.089, 0.068), g.ramp(stain, 0.50, 0.732, 0, 0.796))
    crystals = g.noise(p, 97, 5, 0.62, 0.31)
    dust = g.op(
        "ADD",
        g.op("ADD", g.op("MULTIPLY", cloud, 0.61), g.op("MULTIPLY", crystals, 0.545)),
        g.op("MULTIPLY", grain, 0.41),
    )
    up = g.xyz(g.geo.outputs["Normal"])[2]
    threshold = g.op("ADD", dust, g.ramp(up, -0.45, 0.948, 0, 0.113))
    cold = g.node("Attribute")
    cold.attribute_name = "hoarfrost"
    threshold = g.op("ADD", threshold, g.op("MULTIPLY", cold.outputs["Fac"], 0.159))
    frost = g.ramp(threshold, 0.968, 1.098)
    # Variations in the brushed pitch follow individual metal joins. The gold
    # in the edges is mostly light reflected off the timber, with oxidation
    # confined to intermittent specks at the worn edges of the coating.
    inside = g.geo.outputs["Backfacing"]
    wear = g.node("Attribute")
    wear.attribute_name = "rim"
    joint = g.node("Attribute")
    joint.attribute_name = "pitch"
    drip = g.noise(g.scale(p, 1, 1, 0.136), 104, 3, 0.669, 0.379)
    rubbed = g.op("ADD", wear.outputs["Fac"], g.ramp(crystals, 0.25, 0.714, -0.39, 0.41))
    oxide = g.op("ADD", rubbed, g.ramp(drip, 0.377, 0.674, -0.338, 0.477))
    oxide = g.ramp(oxide, 0.847, 1.286, 0, 0.897)
    coat = g.mix(coat, (0.156, 0.062, 0.016), oxide)
    film = g.op("ADD", joint.outputs["Fac"], g.ramp(crystals, 0.295, 0.747, -0.263, 0.223))
    film = g.op("ADD", film, g.ramp(drip, 0.39, 0.747, -0.067, 0.224))
    tar = g.ramp(film, 0.464, 0.628)
    pitch = g.mix((0.009, 0.005, 0.004), (0.049, 0.03, 0.017), g.ramp(grain, 0.27, 0.69))
    coated = g.mix(coat, pitch, tar)
    coated = g.mix(coated, (0.039, 0.037, 0.034), g.op("MULTIPLY", inside, 0.666))
    z = g.xyz(p)[2]
    wet_foot = g.ramp(
        g.op("ADD", z, g.ramp(stain, 0.327, 0.711, -0.033, 0.01)), 0.093, 0.157, 0.293, 1.0
    )
    coated = g.mix(coated, wet_foot, 1, "MULTIPLY")
    col = g.mix(coated, (0.788, 0.838, 0.862), frost)
    # Pull down the warm bounce on the lower duct lost in the shadow of the ice.
    shade = g.ramp(g.xyz(p)[1], 0.212, 0.319, 1, 0.414)
    g.feed(g.bs, "Base Color", g.mix(col, shade, 1, "MULTIPLY"))
    metal = g.op("MAXIMUM", frost, g.op("MAXIMUM", g.op("MULTIPLY", oxide, 0.633), tar))
    g.feed(g.bs, "Metallic", g.ramp(metal, 0, 1, 0.808, 0.017))
    rough = g.op("ADD", g.ramp(stain, 0.285, 0.761, 0.393, 0.603), g.op("MULTIPLY", frost, 0.263))
    g.feed(g.bs, "Roughness", g.op("ADD", rough, g.op("MULTIPLY", oxide, 0.118)))
    scrape = g.noise(g.scale(p, 2.6, 0.071, 1.4), 392, 2, 0.5, 0.036)
    bump = g.op("ADD", g.op("MULTIPLY", flake, 0.127), g.op("ADD", g.op("MULTIPLY", grain, 0.38), frost))
    bump = g.op("ADD", bump, g.op("MULTIPLY", tar, 0.693))
    bump = g.op("ADD", bump, g.op("MULTIPLY", g.ramp(scrape, 0.676, 0.862), 0.224))
    g.bump(bump, 0.00163, 0.588)
    return g.finish()


def elbow_point(t):
    # An independent scenic arc with a leaning stem and outward sweep. The broken
    # remains inspired the silhouette, though the exact bend is speculative.
    low = V((-0.152, 0.008, -0.21))
    up = V((0.171, -0.023, 1)).normalized()
    end = V((0.883, -0.895, 0.368)).normalized()
    base = low + up * 0.66
    if t < -0.129:
        # Sweep the same rolled sheet from the course below. Use arc length
        # through the lower turn to keep both joins tangent to the straights.
        axis = up.cross(end).normalized()
        incoming = V((-axis.y, axis.x, 0)).normalized()
        theta = acos(up.dot(incoming))
        radius = (base.z - 0.129 * up.z - 0.128) / (up.z - incoming.dot(up) * up.z) * sin(theta)
        side = (incoming - up * cos(theta)).normalized()
        length = -0.129 - t
        turn = min(theta, length / radius)
        q = base - up * 0.129 - radius * (up * sin(turn) + side * (1 - cos(turn)))
        return q - incoming * max(0, length - theta * radius), up * cos(turn) + side * sin(turn)
    if t <= 0:
        return base + up * t, up
    if t >= 1:
        return base + up * 0.138 + end * (0.138 + (t - 1) * 0.28), end
    return base + up * (0.138 * (2 * t - t * t)) + end * (0.138 * t * t), (
        up * (1 - t) + end * t
    ).normalized()


def pipe():
    metal = duct_material()
    axis = V((0.171, -0.023, 1)).cross(V((0.883, -0.895, 0.368))).normalized()
    r = 0.111
    pts = []
    faces = []
    paint = []
    rim = []
    cold = []
    rings = np.r_[
        np.linspace(-1.566, 0, 579, endpoint=False),
        np.linspace(0, 1, 92, endpoint=False),
        np.linspace(1, 2, 166),
    ]
    m = 178
    points = []
    for j, t in enumerate(rings):
        c, d = elbow_point(t)
        b = d.cross(axis)
        for i in range(m):
            a = i * TAU / m
            n = axis * cos(a) + b * sin(a)
            offset = 3.422 if t < 0.108 else (4.11 if t < 0.934 else 3.596)
            seam = exp(-(((a - offset + 0.024 * sin(t * 6)) / 0.036) ** 2))
            collar = t + 0.007 * sin(2 * a + 0.6)
            dz = t - 0.011 * sin(a) - 0.003 * sin(5 * a)
            h = r + 0.00127 * sin(a * 3 + t * 0.68) + 0.00257 * seam
            h += 0.00051 * sin(a * 14 + 9 * t) * exp(-(((t - 0.861) / 0.415) ** 2))
            h -= 0.00696 * exp(-(((t - 1.454) / 0.134) ** 2) - ((a - 3.88) / 0.224) ** 2)
            h += 0.00321 * exp(-(((collar - 0.524) / 0.029) ** 2))
            h += 0.00176 * exp(-(((collar - 0.611) / 0.019) ** 2))
            h += 0.0032 * exp(-(((t + 0.257) / 0.006) ** 2)) + 0.0054 * exp(
                -(((t + 0.228) / 0.009) ** 2)
            )
            h += 0.0047 * exp(-(((collar - 0.104) / 0.025) ** 2)) + 0.00361 * exp(
                -(((collar - 0.924) / 0.024) ** 2)
            )
            h += 0.0048 * exp(-(((dz - 1.685) / 0.03) ** 2)) + 0.007 * exp(
                -(((dz - 1.803) / 0.034) ** 2)
            )
            h += 0.0016 * exp(-(((dz - 1.92) / 0.015) ** 2)) + 0.0031 * exp(
                -(((t - 1.976) / 0.021) ** 2)
            )
            # Rolled beads and irregular tar at the joints in the exposed run.
            join = t + 0.667 + 0.002 * sin(5 * a)
            h += 0.0045 * exp(-(((join + 0.019) / 0.006) ** 2))
            h += 0.0038 * exp(-(((join - 0.019) / 0.006) ** 2))
            h += 0.0031 * exp(-(((t + 0.447 + 0.002 * sin(3 * a)) / 0.006) ** 2))
            # High, scraped folds. A few ragged runs of the dark coating.
            run = (
                0.036 * exp(-(((a - 3.86) / 0.028) ** 2))
                + 0.017 * exp(-(((a - 4.36) / 0.052) ** 2))
                + 0.009 * exp(-(((a - 3.12) / 0.054) ** 2))
            )
            dt = t + 0.241 + 0.00229 * sin(a * 11) + 0.0041 * sin(a * 4)
            lower = max(0.0, 1.24 - abs(dt + 0.5 * run) / (0.026 + run * 0.54))
            upper = max(0.0, 1.21 - abs(dz - 1.745 + 0.022 * sin(a * 8)) / 0.078)
            junction = max(0.0, 0.859 - abs(collar - 0.063 + 0.019 * sin(a * 3)) / 0.054)
            tar = max(0.0, 1.27 - abs(join + 0.003 * sin(9 * a)) / 0.021)
            bead = max(upper, lower, junction, tar)
            # Feathery rime on the shoulders of each bead, leaving the
            # painted creases and the scraped centres of the panels visible.
            shoulder = min(
                abs(dt) / 0.042,
                abs(join) / 0.052,
                abs(dz - 1.765) / 0.177,
                abs(t + 0.447) / 0.031,
                abs(collar - 0.107) / 0.132,
                abs(t - 1.973) / 0.076,
                abs(collar - 0.933) / 0.105,
                abs(collar - 0.54) / 0.091,
            )
            deposit = exp(-(shoulder**2)) * (1 - 0.745 * min(1, bead))
            cold.append(deposit)
            paint.append(bead)
            rim.append(
                max(
                    bead,
                    exp(-(((t - 1.987) / 0.034) ** 2)),
                    0.799 * seam,
                    0.738 * exp(-(((collar - 0.58) / 0.037) ** 2)),
                )
            )
            h += 0.00242 * bead + 0.00134 * sin(19 * a + t * 27) * bead
            q = c + n * h
            q += n * (0.00228 * noise.noise(q * 12) + 0.00041 * noise.noise(q * 102))
            if t > 1.92:
                q += d * (0.0029 * sin(a * 3) + 0.0013 * sin(8 * a)) * ((t - 1.92) / 0.08)
            pts.append(q)
            if j:
                k = (j - 1) * m + i
                adjacent = (j - 1) * m + (i + 1) % m
                faces.append((k, adjacent, adjacent + m, k + m))
            if j % 3 == 0 and t > -0.99:
                points.append((q, n, deposit))
    ob = geom("Sheet metal • upturned mouth", pts, faces, metal, True)
    for name, data in (("pitch", paint), ("rim", rim), ("hoarfrost", cold)):
        attr = ob.data.attributes.new(name, "FLOAT", "POINT")
        attr.data.foreach_set("value", data)
    # Solidify gives the folded sheet two outward-facing surfaces. A
    # separate finish keeps the dry, shaded inner wall free of outer rime.
    bore = Surface("Dull inner skin", rough=0.496, metal=0.602)
    stain = bore.noise(bore.p, 24, 5, 0.638, 0.212)
    finish = bore.mix((0.021, 0.017, 0.014), (0.16, 0.145, 0.117), bore.ramp(stain, 0.36, 0.716))
    bore.feed(bore.bs, "Base Color", finish)
    bore.bump(bore.noise(bore.p, 234, 3, 0.587), 0.00133, 0.414)
    ob.data.materials.append(bore.finish())
    mod = ob.modifiers.new("Sheet", "SOLIDIFY")
    mod.material_offset = 1
    mod.thickness = 0.00254
    mod = ob.modifiers.new("Rolled edge", "BEVEL")
    mod.width = 0.00086
    mod.segments = 2
    return points


def coupling():
    # Rolled strap at the lap, folded out into two ears for the through bolt.
    c, d = elbow_point(-0.667)
    front = V((-d.y, d.x, 0))
    z = V((0, 0, 1))
    a = 1.081
    n = front * cos(a) + z * sin(a)
    v = z * cos(a) - front * sin(a)
    g = Surface("Blackened band iron", (0.079, 0.071, 0.06), 0.37, 0.778)
    patina = g.noise(g.p, 98, 4, 0.679)
    g.feed(
        g.bs,
        "Base Color",
        g.mix((0.036, 0.035, 0.034), (0.267, 0.158, 0.079), g.ramp(patina, 0.43, 0.838)),
    )
    g.bump(patina, 0.0011, 0.494)
    iron = g.finish()
    steel = Surface("Worn bolt", (0.235, 0.201, 0.156), 0.329, 0.782).finish()
    verts, faces = [], []
    wall = [(-0.023, 0.113), (0.023, 0.113), (0.023, 0.119), (-0.023, 0.119)]
    for i, t in enumerate(np.linspace(a + 0.055, a + TAU - 0.055, 128)):
        radial = front * cos(t) + z * sin(t)
        for b, h in wall:
            verts.append(c + radial * (h + 0.0007 * sin(3 * t)) + d * b)
        if i:
            for j in range(4):
                k, nxt = 4 * i + j, 4 * i + (j + 1) % 4
                faces.append((k - 4, nxt - 4, nxt, k))
    faces.extend([(3, 2, 1, 0), tuple(range(len(verts) - 4, len(verts)))])
    geom("Strap over the join", verts, faces, iron, bevel=0.0011)
    for sign in (-1, 1):
        box(
            "Turned lug",
            c + n * 0.13 + v * (0.007 * sign),
            (0.046, 0.029, 0.0047),
            iron,
            Matrix((d, n, v)).transposed().to_euler(),
            0.0011,
        )
    for y, radius, depth, count, mat in [
        (-0.014, 0.013, 0.009, 6, steel),
        (0.014, 0.013, 0.009, 6, steel),
        (0.002, 0.0056, 0.045, 16, iron),
    ]:
        bpy.ops.mesh.primitive_cylinder_add(
            vertices=count,
            radius=radius,
            depth=depth,
            location=c + n * 0.133 + v * y,
            rotation=v.to_track_quat("Z", "Y").to_euler(),
        )
        bolt = bpy.context.object
        bolt.name = "Hex nut" if count == 6 else "Bolt"
        bolt.data.materials.append(mat)
        bevel = bolt.modifiers.new("Turned edges", "BEVEL")
        bevel.width = 0.0009
        bevel.segments = 2


def second_run(mats):
    # Glimpsed in the next course, partly hidden by the blocks in front.
    steel = bpy.data.materials["Weathered galvanized sheet"]
    vertices, faces, paint, cold = [], [], [], []
    drift = Scatter(392)
    r = Random(522)
    sides = 97
    for j, x in enumerate(np.linspace(-1.631, 1.62, 630)):
        for i in range(sides):
            a = TAU * i / sides
            n = V((0, cos(a), sin(a)))
            u = min(abs(x - seam + 0.0025 * sin(5 * a)) for seam in (-1.042, -0.328, 0.39, 1.108))
            bead = exp(-(((u - 0.016) / 0.006) ** 2))
            h = 0.111 + 0.0052 * bead + 0.00155 * sin(4 * a + 2 * x)
            p = V((x, 0.45, 0.131)) + h * n
            p += n * (0.002 * noise.noise(p * 19))
            vertices.append(p)
            paint.append(max(0, 1.31 - u / 0.021))
            cold.append(exp(-(((u - 0.031) / 0.046) ** 2)))
            if n.z > 0.46 and r.random() < (0.086 if u < 0.06 else 0.018):
                drift.chip(p, r.uniform(0.001, 0.007), r.choice([0, 1, 2]))
            if j:
                k = (j - 1) * sides + i
                b = (j - 1) * sides + (i + 1) % sides
                faces.append((k, b, b + sides, k + sides))
    ob = geom("Far duct in the next course", vertices, faces, steel, True)
    for name, data in (("pitch", paint), ("rim", paint), ("hoarfrost", cold)):
        attr = ob.data.attributes.new(name, "FLOAT", "POINT")
        attr.data.foreach_set("value", data)
    drift.finish("Frost along the rear course", mats)


def ice_material():
    g = Surface("Cut lake ice", (0.396, 0.759, 0.873), 0.163)
    p = g.p
    op = g.op
    cloud = g.noise(p, 5.4, 6, 0.64, 0.246)
    chips = g.noise(p, 112, 4, 0.614, 0.36)
    snow = g.noise(g.scale(p, 0.612, 0.599, 5.91), 13, 4, 0.541, 0.131)
    scratch = g.noise(g.scale(p, 3.64, 3.64, 0.118), 18, 3, 0.62, 0.158)
    edge = g.node("Attribute")
    edge.attribute_name = "chipped"
    cracks = g.node("TexVoronoi")
    cracks.feature = "DISTANCE_TO_EDGE"
    vec = g.vec("ADD", p, g.scale(g.noise(p, 15, 3), 0.019, 0.024, 0.011))
    g.feed(cracks, "Vector", vec)
    g.feed(cracks, "Scale", 5.5)
    vein = op(
        "MULTIPLY",
        g.ramp(cracks.outputs["Distance"], 0.009, 0.002),
        g.ramp(cloud, 0.456, 0.621, 0, 0.483),
    )
    scuff = op("MULTIPLY", g.ramp(scratch, 0.608, 0.726, 0, 0.285), g.ramp(snow, 0.35, 0.563))
    haze = op("MULTIPLY", g.ramp(snow, 0.508, 0.734, 0, 0.518), g.ramp(cloud, 0.32, 0.672))
    z = g.xyz(g.node("TexCoord").outputs["Generated"])[2]
    band = op("ADD", z, g.ramp(chips, 0.31, 0.691, -0.032, 0.034))
    dirty = g.ramp(band, 0.911, 0.987, 0, 0.698)
    layer = g.ramp(snow, 0.476, 0.722, 0, 0.55)
    cap = op("MULTIPLY", dirty, op("ADD", 0.42, layer))
    edgefrost = op("MULTIPLY", edge.outputs["Fac"], g.ramp(chips, 0.338, 0.675, 0.067, 0.825))
    frost = op("ADD", op("ADD", op("ADD", edgefrost, cap), vein), op("ADD", scuff, haze))
    tint = g.mix((0.117, 0.247, 0.292), (0.666, 0.749, 0.761), g.ramp(cloud, 0.29, 0.711))
    g.feed(g.bs, "Base Color", g.mix(tint, (0.631, 0.791, 0.821), frost))
    g.feed(g.bs, "Transmission Weight", g.ramp(frost, 0.02, 1, 0.884, 0.096))
    g.feed(g.bs, "IOR", 1.309)
    g.feed(g.bs, "Roughness", g.ramp(frost, 0, 0.969, 0.125, 0.526))
    g.feed(g.bs, "Emission Color", (0.182, 0.489, 0.639))
    g.feed(g.bs, "Emission Strength", g.ramp(cloud, 0.33, 0.671, 0.004, 0.074))
    g.m.cycles.emission_sampling = "NONE"
    g.bump(
        op("ADD", op("MULTIPLY", frost, 0.511), op("ADD", op("MULTIPLY", scratch, 0.28), chips)),
        0.0038,
        0.458,
    )
    return g.finish()


def block(loc, size, mat, r, detail, broken_corner=False):
    # Saw-cut faces with independent bevels and fractured edge chips.
    pts = []
    faces = []
    chips = []
    lookup = {}
    half = V(size) * 0.5
    steps = [round(x * detail) + 2 for x in size]
    seed = V((r.uniform(0, 12), r.uniform(0, 12), r.uniform(0, 12)))

    def vertex(ijk):
        key = tuple(ijk)
        if key in lookup:
            return lookup[key]
        index = len(pts)
        p = V([(2 * u / v - 1) * w for u, v, w in zip(ijk, steps, half)])
        n = p + seed
        coarse = noise.noise(n * 11.9)
        fine = noise.noise(n * 82.2)
        width = 0.016 + 0.034 * coarse + 0.022 * fine
        width = max(0.006, min(0.065, width))
        near = V([max(-a + width, min(a - width, b)) for a, b in zip(half, p)])
        axis = (p - near).normalized()
        edge = sorted([a - abs(b) for a, b in zip(half, p)])[1]
        chip = max(0, 1 - edge / (width * 1.7))
        radius = width + 0.0031 * noise.noise(n * 16) + 0.00058 * fine
        radius += chip * (0.013 * noise.noise(n * 47) + 0.008 * fine - 0.0048)
        vertex_pos = near + axis * radius
        if broken_corner:
            # The front edge caught the saw. Split off a sloping flake,
            # exposing a new rough face where this block meets the walk.
            normal = V((0.63, -0.65, 0.42)).normalized()
            dist = (vertex_pos - V((half.x, -half.y, half.z))).dot(normal) + 0.109
            if dist > 0:
                broken = min(1.0, dist / 0.02)
                shift = 0.036 * noise.noise(n * 22) + 0.021 * fine
                vertex_pos -= normal * (dist + broken * shift)
                chip = max(chip, 0.615 * broken)
        pts.append(vertex_pos)
        chips.append(chip)
        lookup[key] = index
        return index

    for k in range(3):
        u = (k + 1) % 3
        v = (k + 2) % 3
        for side in (0, 1):

            def ij(i, j):
                p = [0, 0, 0]
                p[k] = side * steps[k]
                p[u] = i
                p[v] = j
                return vertex(p)

            for i in range(steps[u]):
                for j in range(steps[v]):
                    a, b, c, d = ij(i, j), ij(i + 1, j), ij(i + 1, j + 1), ij(i, j + 1)
                    faces.append((a, b, c, d) if side else (a, d, c, b))
    ob = geom("Lake ice • cut face", pts, faces, mat, True)
    attr = ob.data.attributes.new("chipped", "FLOAT", "POINT")
    attr.data.foreach_set("value", chips)
    ob.location = loc
    ob.rotation_euler = (r.uniform(-0.009, 0.01), r.uniform(-0.012, 0.011), r.uniform(-0.023, 0.028))
    return ob


def masonry():
    blocks = []
    mat = ice_material()
    r = Random(876)
    for j in range(-2, 4):
        for i in range(-2, 3):
            x = 0.541 * i + 0.041 + (0.185 if j % 2 else 0)
            if abs(x) > 1.37:
                continue
            blocks.append(
                block(
                    (x, j * 0.482, -0.181 + r.uniform(-0.003, 0.006)),
                    (0.537, 0.479, 0.37),
                    mat,
                    r,
                    19,
                )
            )
    blocks.append(block((-0.545, -0.082, 0.2565), (0.61, 0.651, 0.529), mat, r, 74, broken_corner=True))
    for x, y, z, dx, dy, h in [
        (-1.154, -0.022, 0, 0.6, 0.57, 0.441),
        (0.58, 0.075, -0.011, 0.576, 0.484, 0.227),
        (1.221, 0.082, 0, 0.667, 0.45, 0.37),
        (-0.711, 0.783, 0, 0.801, 0.387, 0.548),
        (-0.014, 0.771, 0, 0.578, 0.382, 0.419),
        (0.612, 0.771, 0, 0.654, 0.383, 0.341),
        (-1.433, 0.787, 0, 0.626, 0.39, 0.54),
        (-0.472, 1.298, 0, 0.731, 0.627, 0.421),
        (0.234, 1.321, 0, 0.67, 0.676, 0.165),
        (-0.913, 0.781, 0.542, 0.632, 0.362, 0.468),
        (0.912, 1.196, 0, 0.634, 0.458, 0.193),
    ]:
        blocks.append(
            block(
                (x, y, z + h * 0.5),
                (dx, dy, h),
                mat,
                r,
                74 if y < 1 else 29,
            )
        )

    # A sawn cap bears on two strips of ice astride the duct.
    centre, direction = elbow_point(-1.205)
    cross = V((-direction.y, direction.x, 0))
    for offset, z, size in [
        (-0.235, 0.132, (0.372, 0.205, 0.265)),
        (0.189, 0.132, (0.372, 0.119, 0.265)),
        (-0.045, 0.337, (0.379, 0.583, 0.147)),
    ]:
        c = centre + offset * cross
        slab = block((c.x, c.y, z), size, mat, r, 79)
        slab.rotation_euler.z = atan2(direction.y, direction.x)
        blocks.append(slab)
    return blocks


class Scatter:
    """Collect small independent surfaces in a single mesh."""

    def __init__(self, seed):
        self.r = Random(seed)
        self.v = []
        self.f = []
        self.ids = []

    def flake(self, c, s, kind=0, N=5, orientation=None, rough=0.36):
        r = self.r
        if orientation is None:
            orientation = Euler(
                (r.random() * 2.01, r.uniform(-1.25, 1.25), r.random() * TAU)
            ).to_matrix()
        offset = len(self.v)
        for zz in (-1, 1):
            for j in range(N):
                a = TAU * j / N
                x, y = cos(a), sin(a)
                xx = x + r.uniform(-rough, rough)
                yy = y + r.uniform(-rough, rough)
                self.v.append(
                    c + orientation @ V((s[0] * xx, s[1] * yy, s[2] * (zz + r.uniform(-rough, rough))))
                )
        self.f.append(tuple(offset + i for i in reversed(range(N))))
        for i in range(N):
            j = (i + 1) % N
            self.f.append((offset + i, offset + j, offset + j + N, offset + i + N))
        self.f.append(tuple(offset + N + i for i in range(N)))
        self.ids.extend([kind] * (N + 2))

    def shard(self, c, s, kind):
        # Angular splinters have broad scuffed facets with short, broken edges.
        r = self.r
        n = r.choice([5, 6, 6, 7])
        rot = Euler((r.uniform(-1.14, 1.14), r.uniform(-1.06, 1.06), r.uniform(0, TAU))).to_matrix()
        k = len(self.v)
        for a in [TAU * i / n + r.uniform(-0.23, 0.23) for i in range(n)]:
            u = r.uniform(0.58, 1.18)
            self.v.append(
                c + rot @ V((s * cos(a) * u, s * sin(a) * u * 0.766, s * r.uniform(-0.27, 0.28)))
            )
        for d in (-1, 1):
            self.v.append(
                c
                + rot
                @ V(
                    (
                        s * r.uniform(-0.366, 0.375),
                        s * r.uniform(-0.378, 0.382),
                        s * d * r.uniform(0.382, 0.834),
                    )
                )
            )
        for i in range(n):
            j = (i + 1) % n
            self.f.extend([(k + i, k + j, k + n + 1), (k + j, k + i, k + n)])
            self.ids.extend((kind, kind))

    def chip(self, c, size, kind):
        # Truncated fracture faces. The pair of uneven shoulders catches
        # light where an exposed edge has started to melt.
        r = self.r
        if size < 0.003:
            self.shard(c, size, kind)
            return
        n = r.randint(5, 8)
        rot = Euler((r.uniform(-0.7, 0.7), r.uniform(-0.95, 0.95), r.random() * TAU)).to_matrix()
        width = r.uniform(0.43, 0.93)
        depth = r.uniform(0.32, 0.74)
        taper = r.uniform(-0.33, 0.33)
        k = len(self.v)
        for i in range(n):
            a = (i + r.uniform(-0.24, 0.24)) * TAU / n
            radius = r.uniform(0.76, 1.19)
            x, y = radius * cos(a), radius * sin(a) * width
            z = 1 + taper * x
            for h, scale in [(-1, 0.63), (-0.46, 0.99), (0.6, 0.94), (1, 0.69)]:
                u = scale * r.uniform(0.8, 1.13)
                v = depth * z * (h + r.uniform(-0.14, 0.14))
                self.v.append(c + rot @ V((size * x * u, size * y * u, size * v)))
            j = k + i * 4
            b = k + ((i + 1) % n) * 4
            self.f.extend((j + h, b + h, b + h + 1, j + h + 1) for h in range(3))
        self.f.append(tuple(k + i * 4 for i in reversed(range(n))))
        self.f.append(tuple(k + i * 4 + 3 for i in range(n)))
        # Large chalky clumps are a clouded core carrying much finer frost.
        snow = kind == 0
        self.ids.extend([2 if snow else kind] * (3 * n + 2))
        if snow:
            for _ in range(r.randint(8, 18)):
                j = k + 4 * r.randrange(n)
                p = self.v[j + 2].lerp(self.v[j + 3], r.random())
                self.shard(p, r.uniform(0.00043, 0.00221), r.choice((0, 0, 1, 2)))

    def dew(self, c, norm, size, rise=1, N=7):
        u = norm.cross(V((0, 0.1, 1))).normalized()
        w = norm.cross(u)
        base = len(self.v)
        for j in range(4):
            a = (j + 0.07) * pi / 6.16
            for i in range(N):
                b = TAU * i / N
                self.v.append(
                    c + size * (sin(a) * norm * 0.81 + cos(a) * (sin(b) * u + cos(b) * w * rise))
                )
                if j:
                    k = base + (j - 1) * N + i
                    adjacent = base + (j - 1) * N + (i + 1) % N
                    self.f.append((k, k + N, adjacent + N, adjacent))
                    self.ids.append(0)
        self.f.append(tuple(base + 3 * N + i for i in reversed(range(N))))
        self.ids.append(0)

    def finish(self, name, mats, smooth=False):
        if self.v:
            return geom(name, self.v, self.f, mats, smooth, ids=self.ids)


def grains():
    white = Surface("Snow • broken tips", (0.712, 0.761, 0.812), 0.583)
    blue = Surface("Ice • loose chips", (0.673, 0.789, 0.847), 0.162)
    blue.feed(blue.bs, "Transmission Weight", 0.527)
    blue.feed(blue.bs, "IOR", 1.309)
    blue.feed(blue.bs, "Coat Weight", 0.39)
    thick = Surface("Crushed ice", (0.686, 0.766, 0.779), 0.427)
    thick.feed(thick.bs, "Transmission Weight", 0.562)
    return [white.finish(), blue.finish(), thick.finish()]


def hoar(points, mats):
    flakes = Scatter(138)
    beads = Scatter(606)
    r = Random(6192)
    c, axis = elbow_point(2)
    for p, n, deposit in points:
        q = noise.noise(p * 14.13)
        mask = q + 0.536 * noise.noise(p * 89) + 0.271 * n.z + 0.371 * deposit - 0.074
        if p.z < 0.261 and p.y < -0.121:
            mask += 0.134
        lip = (c - p).dot(axis)
        if lip < 0.041:
            mask += 0.394 * exp(-((lip / 0.019) ** 2))
        if 0.076 < p.z < 0.891 and mask > (0.381 if p.z > 0.117 else 0.043):
            for i in range(r.randint(3, 9)):
                delta = V((r.gauss(0, 0.0025), r.gauss(0, 0.0024), r.gauss(0, 0.0023)))
                pos = p + delta - n * n.dot(delta)
                rad = r.uniform(0.00031, 0.00178)
                if lip < 0.012 or p.y < -0.29:
                    rad *= 1.43
                rad *= 1 + 0.86 * deposit
                flakes.shard(pos + n * (rad * 0.23), rad, r.choice((0, 0, 0, 1, 2)))
        elif r.random() < 0.118 and n.y < -0.18 and -0.35 < mask < 0.319 and p.z > 0.129:
            rad = 0.00058 + 0.00294 * r.random() ** 2.8
            beads.dew(p - n * (rad * 0.215), n, rad, 1 + r.random() * 0.766)
    flakes.finish("Hoar around the rims", mats)
    wet = Surface("Condensation", (0.687, 0.796, 0.86), 0.079)
    wet.feed(wet.bs, "Transmission Weight", 0.906)
    wet.feed(wet.bs, "IOR", 1.333)
    beads.finish("Dew on metal", wet.finish(), True)


def chip_ice(frost):
    g = Surface("Sawn ice • cloudy fracture" if frost else "Sawn ice • clear fracture")
    pitting = g.noise(g.p, 310, 2, 0.59, 0.11)
    cloud = g.noise(g.p, 91, 3, 0.62, 0.22)
    fog = g.ramp(cloud, 0.36, 0.72, 0.21, 0.90) if frost else g.ramp(cloud, 0.52, 0.74, 0, 0.46)
    g.feed(g.bs, "Base Color", g.mix((0.891, 0.969, 0.991), (0.731, 0.871, 0.903), fog))
    g.feed(g.bs, "Transmission Weight", g.ramp(fog, 0, 1, 0.987, 0.18))
    g.feed(g.bs, "Roughness", g.ramp(fog, 0, 1, 0.054, 0.38))
    g.feed(g.bs, "IOR", 1.309)
    # Keep a flat core to each face as the edges catch the skylight.
    g.feed(g.bs, "Coat Weight", g.ramp(fog, 0, 1, 0.84, 0.19))
    g.feed(g.bs, "Coat IOR", 1.333)
    g.feed(g.bs, "Coat Roughness", 0.061)
    normal = g.mix(g.geo.outputs["True Normal"], g.geo.outputs["Normal"], 0.37)
    g.feed(g.bs, "Coat Normal", normal)
    bump = g.bump(pitting, 0.00046, 0.38)
    g.feed(bump, "Normal", normal)
    # Let sky through a shallow bed of slivers on shadow rays. The camera
    # and reflections still see both sides of the refractive surface.
    shadow = g.node("BsdfTransparent")
    g.feed(shadow, "Color", g.mix((0.716, 0.813, 0.857), (0.166, 0.241, 0.276), fog))
    mix = g.node("MixShader")
    g.feed(mix, 0, g.node("LightPath").outputs["Is Shadow Ray"])
    g.feed(mix, 1, g.bs.outputs[0])
    g.feed(mix, 2, shadow.outputs[0])
    g.feed(g.out, "Surface", mix.outputs[0])
    return g.finish()


def pack(mats):
    r = Random(225)
    spill = Scatter(78)

    # Pack slush along both sides of the duct, with uneven shoulders
    # partway up the sheet. Keep the entry to the next course visible.
    foot, direction = elbow_point(-0.451)

    def distance(x, y):
        a, b = x - foot.x, y - foot.y
        along = max(0, min(0.596, -a * direction.x - b * direction.y))
        return sqrt((a + along * direction.x) ** 2 + (b + along * direction.y) ** 2)

    # Granular pack between the adjacent ice faces.
    def height(x, y):
        d = sqrt((x + 0.104) ** 2 + y**2)
        h = (
            0.015
            + 0.041 * exp(-(((d - 0.113) / 0.066) ** 2))
            + 0.039 * exp(-(((x - 0.266) / 0.039) ** 2))
        )
        h += 0.019 * noise.noise(V((x * 13, y * 13, 2.68))) + 0.0096 * noise.noise(
            V((x * 47, y * 49, 1.08))
        )
        h += 0.013 * noise.noise(V((x * 58, y * 87, 1.415))) * exp(-(((d - 0.118) / 0.041) ** 2))
        if y < -0.168:
            shoreline = (
                -0.302
                + 0.023 * sin(36 * x)
                + 0.013 * sin(86 * x)
                + 0.029 * noise.noise(V((x * 29, y * 43, 2.135)))
            )
            a = max(0, min(1, (y - shoreline) / 0.111))
            h = h * a - 0.018 * (1 - a)
        if y < -0.099:
            ridge = distance(x, y) - 0.091
            rough = noise.noise(V((13 * x, 14 * y, 0.243)))
            ramp = min(1, max(0, (-y - 0.099) / 0.117))
            shore = 0.097 + 0.073 * rough + 0.027 * noise.noise(V((41 * x, 37 * y, 3.811)))
            h = max(h, -0.019 + ramp * shore * exp(-((ridge / 0.083) ** 2)))
        if y > 0.294:
            rough = noise.noise(V((x * 21, y * 33, 4.64)))
            h += (0.044 + 0.024 * rough) * exp(-(((y - 0.367) / 0.034) ** 2))
        return max(-0.021, h)

    g = Surface("Slush in the cut", (0.359, 0.595, 0.642), 0.228)
    p = g.p
    grain = g.noise(p, 149, 5, 0.721, 0.34)
    clump = g.noise(p, 12.2, 5, 0.643, 0.31)
    shade = g.op("ADD", clump, g.op("MULTIPLY", grain, 0.843))
    # Fine wet contact with metal, stronger shadow where the ice is packed tight.
    x, y, _ = g.xyz(g.vec("SUBTRACT", p, foot))
    along = g.op("ADD", g.op("MULTIPLY", x, -direction.x), g.op("MULTIPLY", y, -direction.y))
    along = g.ramp(along, 0, 0.596, 0, 0.596)
    dx = g.op("ADD", x, g.op("MULTIPLY", along, direction.x))
    dy = g.op("ADD", y, g.op("MULTIPLY", along, direction.y))
    r2 = g.op("ADD", g.op("MULTIPLY", dx, dx), g.op("MULTIPLY", dy, dy))
    contact = g.ramp(r2, 0.0081, 0.0196, 0.269, 1.0)
    colour = g.mix((0.244, 0.435, 0.466), (0.697, 0.809, 0.837), g.ramp(shade, 0.677, 1.11))
    g.feed(g.bs, "Base Color", g.mix(colour, contact, 1, "MULTIPLY"))
    g.feed(g.bs, "Transmission Weight", g.ramp(shade, 0.69, 1.102, 0.548, 0.051))
    g.feed(g.bs, "Emission Color", (0.274, 0.625, 0.736))
    g.feed(g.bs, "Emission Strength", g.op("MULTIPLY", contact, 0.067))
    g.m.cycles.emission_sampling = "NONE"
    g.bump(grain, 0.006, 0.719)
    pts = []
    faces = []
    for j, y in enumerate(np.linspace(-0.812, 0.458, 197)):
        for i, x in enumerate(np.linspace(-0.381, 0.738, 148)):
            pts.append((x, y, height(x, y)))
            k = len(pts) - 1
            if i and j:
                faces.append((k - 149, k - 148, k, k - 1))
    geom("Packed layer", pts, faces, g.finish(), True)
    for i in range(9831):
        x = r.uniform(-0.242, 0.289)
        y = r.uniform(-0.291, 0.306)
        d = sqrt((x + 0.104) ** 2 + y**2)
        if d < 0.108:
            continue
        z = height(x, y)
        rad = 0.00198 + 0.0073 * r.random() ** 2.7
        if r.random() < 0.027:
            rad *= 2.22
        spot = noise.noise(V((x * 19, y * 23, 1.14)))
        if spot + 0.29 * r.random() < 0.01:
            continue
        spill.chip(V((x, y, z - 0.168 * rad)), rad, r.choice((0, 1, 1, 1, 2, 2, 2)))
    for k in range(8900):
        u = r.uniform(-0.116, 0.581)
        width = r.gauss(0.118, 0.048) * r.choice((-1, 1))
        xx = foot.x - direction.x * u + direction.y * width
        yy = foot.y - direction.y * u - direction.x * width
        h = height(xx, yy)
        if noise.noise(V((xx * 13, yy * 21, 1.318))) > 0.237:
            continue
        size = r.uniform(0.0028, 0.0093)
        if r.random() < 0.065:
            size *= 2.11
        spill.chip(V((xx, yy, max(0.003, h) - size * 0.116)), size, r.choice((0, 1, 1, 1, 2, 2)))
    # Shards knocked off along the walking boards.
    for cx, cy, size in [(-0.231, -0.462, 0.033), (-0.203, -0.482, 0.021), (-0.279, -0.49, 0.022)]:
        spill.chip(V((cx, cy, 0.005 + size * 0.43)), size, 1)
        for _ in range(117):
            x, y = r.gauss(cx, 0.051), r.gauss(cy, 0.055)
            scale = r.uniform(0.002, 0.013)
            spill.chip(V((x, y, 0.004 + scale * 0.28)), scale, r.choice((0, 1, 1, 2)))
    # Loose chips bedded in the shoulder of the far cut.
    for _ in range(1941):
        x = r.uniform(-0.364, 0.413)
        y = r.uniform(0.296, 0.377)
        rad = r.uniform(0.003, 0.016)
        spill.chip(V((x, y, height(x, y) - rad * 0.21)), rad, r.choice((0, 1, 2, 2)))
    # Slush pushed into the gap where the pipe vanishes under the cap.
    for _ in range(1514):
        u = r.uniform(0.442, 0.585)
        t = r.uniform(0.064, 0.145) * r.choice((-1, 1))
        x = foot.x - direction.x * u + direction.y * t
        y = foot.y - direction.y * u - direction.x * t
        rad = r.uniform(0.003, 0.014)
        spill.chip(V((x, y, height(x, y))), rad, r.choice((0, 1, 2, 2)))
    spill.finish("Chopped pack at the foot", mats, True)


def crystals(blocks, mats):
    from mathutils.bvhtree import BVHTree

    r = Random(6113)
    crust = Scatter(448)
    for ob in blocks:
        c = V(ob.location)
        dim = ob.dimensions * 0.5
        if c.y > 1.6 or abs(c.x) > 1.15:
            continue
        rotation = ob.rotation_euler.to_matrix()
        bv = BVHTree.FromObject(ob, bpy.context.evaluated_depsgraph_get())
        for _ in range(104):
            x = r.uniform(-dim.x + 0.013, dim.x - 0.013)
            y = r.uniform(-dim.y + 0.013, dim.y - 0.013)
            centre = c + rotation @ V((x, y, dim.z))
            chance = noise.noise(centre * 9.28)
            if (chance < 0.104 and r.random() < 0.88) or (c.y < -0.33 and r.random() < 0.89):
                continue
            for i in range(r.randint(9, 31)):
                pos = V((x + r.gauss(0, 0.022), y + r.gauss(0, 0.015), dim.z + 0.077))
                point, normal, _, _ = bv.ray_cast(pos, V((0, 0, -1)), 0.135)
                if point is None or normal.z < 0.512:
                    continue
                p = c + rotation @ point
                rad = 0.00071 + 0.0069 * r.random() ** 2
                if r.random() < 0.047:
                    rad *= 1.93
                crust.chip(p, rad, r.choice([0, 0, 1, 1, 2]))
    crust.finish("Snow left on the sawn blocks", mats, True)


def buried():
    # Interrupted ribbons and elongated bubble clouds caught below the surface.
    mat = Surface("Bubbles trapped beneath the cuts", (0.684, 0.867, 0.904), 0.244)
    mat.feed(mat.bs, "Emission Color", (0.396, 0.687, 0.738))
    mat.feed(mat.bs, "Emission Strength", 0.296)
    mat.m.cycles.emission_sampling = "NONE"
    ob = Scatter(907)
    r = Random(776)
    for x, y, z, w, h in [
        (-0.55, -0.377, 0.02, 0.487, 0.44),
        (0.563, -0.142, 0.02, 0.436, 0.168),
        (-0.014, 0.599, 0.04, 0.405, 0.331),
        (0.608, 0.596, 0.034, 0.503, 0.266),
    ]:
        for _ in range(42):
            cx = x + r.uniform(-w * 0.48, w * 0.48)
            top = z + r.uniform(0.038, h)
            depth = r.uniform(0.015, 0.087)
            length = r.uniform(0.024, 0.193)
            for _ in range(35):
                t = r.uniform(0, length)
                p = V((cx + r.gauss(0, 0.006) + 0.126 * t, y + r.gauss(0, 0.005) + depth, top - t))
                if p.z < 0.024:
                    continue
                size = 0.00064 + 0.00145 * r.random() ** 1.5
                ob.flake(p, (size * 0.69, size * 0.674, size * 1.44), 0, 4)
    ob.finish("Veins of air", mat.finish(), True)


def motes(sc):
    # Faint airborne ice dust crossing the shaft of light. Each stratum
    # travels with the breeze while settling at a different rate.
    r = Random(612)
    shade = Surface("Flecks in the skylight", (0.645, 0.747, 0.76), 0.419)
    shade.feed(shade.bs, "Emission Color", (0.675, 0.802, 0.916))
    shade.feed(shade.bs, "Emission Strength", 0.38)
    shade.m.cycles.emission_sampling = "NONE"
    mat = shade.finish()
    seconds = (sc.frame_end - 1) * sc.render.fps_base / sc.render.fps
    for k in range(6):
        sca = Scatter(51 + k)
        for i in range(34):
            center = V((r.uniform(-0.922, 0.948), r.uniform(-0.276, 1.32), r.uniform(0.428, 1.867)))
            scale = 0.00024 + 0.00096 * r.random() ** 2.5
            sca.flake(center, (scale, scale * 0.62, scale * 0.921), 0, 3)
        ob = sca.finish("Airborne ice dust", mat)
        speed = r.uniform(0.024, 0.09)
        phase = TAU * r.random()
        for f in np.linspace(1, sc.frame_end, 9):
            t = (f - 1) * seconds / max(1, sc.frame_end - 1)
            ob.location = (
                0.048 * t + 0.022 * sin(phase + 2.06 * t),
                0.011 * t,
                -speed * t + 0.015 * sin(phase + t),
            )
            ob.keyframe_insert("location", frame=f)
        for fc in ob.animation_data.action.fcurves:
            for key in fc.keyframe_points:
                key.interpolation = "LINEAR"


def condensation(sc):
    # A cool draught starts in the throat, then falls as it spills over the lip.
    # Transport two scales of turbulence along the stream inside a soft envelope.
    c, axis = elbow_point(2)
    g = Surface("Breath at the mouth")
    g.t.links.remove(g.out.inputs["Surface"].links[0])
    flow = g.node("Value")
    for f in (1, sc.frame_end):
        flow.outputs[0].default_value = (f - 1) * sc.render.fps_base / sc.render.fps
        flow.outputs[0].keyframe_insert("default_value", frame=f)
    for curve in g.t.animation_data.action.fcurves:
        for key in curve.keyframe_points:
            key.interpolation = "LINEAR"
    age = flow.outputs[0]
    op = g.op

    def squared(x):
        return op("MULTIPLY", x, x)

    rel = g.vec("SUBTRACT", g.p, c)
    dot = g.node("VectorMath")
    dot.operation = "DOT_PRODUCT"
    g.feed(dot, 0, rel)
    lateral = V((axis.x, axis.y, 0))
    g.feed(dot, 1, lateral / lateral.length_squared)
    u = dot.outputs["Value"]
    fall = op("MULTIPLY", squared(op("MAXIMUM", u, 0)), 4.71)
    stream = g.vec("ADD", rel, g.scale(fall, 0, 0, 1))
    center = g.vec("MULTIPLY", u, axis)
    # The draught shifts most at the foot of the turn. Carry
    # the slight eddies downstream, keeping the source at the opening fixed.
    age_in_stream = op("SUBTRACT", age, op("MULTIPLY", u, 4.425))
    sway = op("SINE", op("MULTIPLY", age_in_stream, 4.34), 0)
    gust = op("SINE", op("MULTIPLY", age_in_stream, 7.19), 0)
    flicker = op("ADD", sway, op("MULTIPLY", gust, 0.43))
    swing = op("MULTIPLY", g.ramp(u, 0.018, 0.282, 0, 0.048), flicker)
    stream = g.vec("ADD", stream, g.scale(swing, 0.684, 0.674, 0.539))
    offset = g.vec("SUBTRACT", stream, center)
    advect = g.vec("SUBTRACT", stream, g.vec("MULTIPLY", age, axis * 0.226))
    curl = g.noise(advect, 11.5, 4, 0.564, 0.44)
    fine = g.noise(advect, 36, 2, 0.57, 0.174)
    billow = op("ADD", curl, op("MULTIPLY", fine, 0.422))
    radius = g.ramp(u, 0, 0.413, 0.084, 0.194)
    length = g.node("VectorMath")
    length.operation = "LENGTH"
    g.feed(length, 0, offset)
    d = op("DIVIDE", length.outputs["Value"], radius)
    feather = g.ramp(d, 0.45, 1.0, 1, 0)
    fade = op("MULTIPLY", g.ramp(u, -0.047, 0.077), g.ramp(u, 0.244, 0.402, 1, 0))
    amount = op("MULTIPLY", op("MULTIPLY", feather, fade), g.ramp(billow, 0.624, 0.839, 0, 2.274))
    mist = g.node("VolumePrincipled")
    g.feed(mist, "Color", (0.76, 0.878, 1))
    g.feed(mist, "Density", amount)
    g.feed(mist, "Emission Color", (0.523, 0.771, 1))
    g.feed(mist, "Emission Strength", op("MULTIPLY", amount, 0.527))
    g.feed(g.out, "Volume", mist.outputs[0])
    g.m.cycles.emission_sampling = "NONE"
    box(
        "Condensation in the air",
        c + V((0.163, -0.146, -0.278)),
        (0.712, 0.759, 1.167),
        g.finish(),
        bevel=0,
    )


def camera(sc):
    data = bpy.data.cameras.new("Cut ice • close lens")
    data.sensor_fit = "VERTICAL"
    data.sensor_height = 36
    data.lens = 47
    data.dof.use_dof = True
    data.dof.aperture_fstop = 2.55
    data.dof.aperture_blades = 9
    cam = add("Float past the timber", data)
    sc.camera = cam
    for s in np.linspace(0, 1, 17):
        glide = s * (1.31 - 0.31 * s)
        p = V((-0.774 + 1.071 * s, -2.822 + 0.502 * glide, 2.087 - 1.171 * glide))
        q = V((0.215 - 0.083 * glide, -0.167 + 0.154 * glide, 0.235 - 0.058 * glide))
        f = 1 + (sc.frame_end - 1) * s
        cam.location = p
        cam.rotation_euler = (q - p).to_track_quat("-Z", "Y").to_euler()
        cam.keyframe_insert("location", frame=f)
        cam.keyframe_insert("rotation_euler", frame=f)
        data.dof.focus_distance = (p - V((0.246, -0.331, 0.179 + 0.482 * glide))).length
        data.dof.keyframe_insert("focus_distance", frame=f)
    for ob in [cam, data]:
        for fc in ob.animation_data.action.fcurves:
            for k in fc.keyframe_points:
                k.interpolation = "LINEAR"


def build(shot):
    if shot != "pipes":
        raise ValueError(shot)
    sc = bpy.context.scene
    lighting(sc)
    mats = grains()
    chips = [mats[0], chip_ice(False), chip_ice(True)]
    site(chips)
    hoar(pipe(), mats)
    coupling()
    second_run(mats)
    blocks = masonry()
    bpy.context.view_layer.update()
    crystals(blocks, chips)
    pack(chips)
    buried()
    motes(sc)
    condensation(sc)
    camera(sc)
