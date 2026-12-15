"""An interpretive close-up of the Patricia Lake remains.

Field references for the inclined bed, scattered iron ducts, sheets of asphalt,
wood in the distance and powdery sediment:
https://doi.org/10.7202/800233ar (Langley, 1986, pp. 127–128, plates 4–5)
https://www.albertaunderwatercouncil.com/single-post/2016/10/10/diving-jaspers-habbakuk-wreck
https://jaspermuseum.org/habbakuk-1943-model-ice-sawdust-ship/
https://albertaaviationmuseum.com/operation-habbakuk-the-iceberg-aircraft-carrier/
Water colour reference: https://www.youtube.com/watch?v=eF2XQM1nyJk
All geometry and materials are procedural. The exact arrangement and filtered
light are artistic interpretations. The wall was reported by divers in 2009.
The sheet-metal elbow repeats the dimensions of the construction study to
evoke the passage of time. It is an invented staging of surviving material,
not identification of a specific pipe or a claim about present conditions.
"""

from math import sin, cos, pi, exp
from itertools import pairwise
from random import Random
import bpy
from mathutils import Vector as V, noise

TAU = 2 * pi


def obj(name, data):
    o = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(o)
    return o


def mesh(name, verts, faces, mat, smooth=False, ids=None):
    d = bpy.data.meshes.new(name)
    d.from_pydata(verts, [], faces)
    for m in mat if isinstance(mat, list) else [mat]:
        d.materials.append(m)
    if smooth:
        d.polygons.foreach_set("use_smooth", [True] * len(faces))
    if ids:
        d.polygons.foreach_set("material_index", ids)
    d.update()
    return obj(name, d)


class Shader:
    def __init__(self, name, world=False):
        self.m = (bpy.data.worlds if world else bpy.data.materials).new(name)
        self.m.use_nodes = True
        self.t = self.m.node_tree
        self.t.nodes.clear()
        self.output = self.node("OutputWorld" if world else "OutputMaterial")
        self.tex = self.node("TexCoord")
        self.geom = self.node("NewGeometry")
        self.coord = self.geom.outputs["Position"]

    def set(self, n, k, x):
        if hasattr(x, "node"):
            self.t.links.new(x, n.inputs[k])
        else:
            n.inputs[k].default_value = x

    def node(self, kind, **params):
        node = self.t.nodes.new("ShaderNode" + kind)
        for k, x in params.items():
            self.set(node, k, x)
        return node

    def op(self, kind, x, y):
        node = self.node("Math")
        node.operation = kind
        self.set(node, 0, x)
        self.set(node, 1, y)
        return node.outputs[0]

    def mul(self, x, y):
        return self.op("MULTIPLY", x, y)

    def add(self, x, y):
        return self.op("ADD", x, y)

    def vector(self, kind, x, y):
        node = self.node("VectorMath")
        node.operation = kind
        self.set(node, 0, x)
        self.set(node, 1, y)
        return node.outputs[0]

    def noise(self, scale, d=3, r=0.62, dist=0.1, v=None):
        node = self.node(
            "TexNoise",
            Vector=(self.coord if v is None else v),
            Scale=scale,
            Detail=d,
            Roughness=r,
            Distortion=dist,
        )
        return node.outputs[0]

    def ramp(self, value, stops):
        n = self.node("ValToRGB", Fac=value)
        for i, (p, c) in enumerate(stops):
            elem = n.color_ramp.elements[i] if i < 2 else n.color_ramp.elements.new(p)
            elem.position = p
            elem.color = (*(c if isinstance(c, tuple) else (c, c, c)), 1)
        return n.outputs[0]

    def mix(self, fac, a, b):
        n = self.node("MixRGB", Fac=fac)
        for k, x in [(1, a), (2, b)]:
            self.set(n, k, (*x, 1) if isinstance(x, tuple) else x)
        return n.outputs[0]

    def scattering(self, world=False):
        # Diffuse green daylight at depth. The entire upper hemisphere
        # contributes. A streak of brightness beneath the surface is
        # softened by suspended flour before reaching the camera.
        direction = self.tex.outputs["Normal"] if world else self.geom.outputs["Incoming"]
        ray = self.vector("MULTIPLY", direction, (-1, -1, -1))
        xyz = self.node("SeparateXYZ", Vector=ray)
        x = xyz.outputs[0]
        z = xyz.outputs[2]
        t = self.add(0.441, self.add(self.mul(z, 1.063), self.mul(x, -0.213)))
        col = self.ramp(
            t,
            [
                (0, (0.0007, 0.0045, 0.0067)),
                (0.34, (0.0041, 0.032, 0.035)),
                (0.55, (0.012, 0.083, 0.081)),
                (0.751, (0.023, 0.138, 0.129)),
                (1, (0.093, 0.335, 0.292)),
            ],
        )
        drift = self.vector("MULTIPLY", ray, (2.6, 1.72, 1.63))
        cloudy = self.noise(1.23, 4, 0.6, 0.28, drift)
        cloud = self.ramp(
            cloudy, [(0.19, (0.567, 0.67, 0.698)), (0.55, (1, 1, 1)), (0.849, (1.31, 1.29, 1.2))]
        )
        return self.vector("MULTIPLY", col, cloud)

    def surface(self, c, h, metal=0.13, rough=0.79, strength=0.55, distance=0.016):
        b = self.node("BsdfPrincipled", Metallic=metal, Roughness=rough)
        normal = self.node("Bump", Strength=strength, Distance=distance, Height=h)
        self.set(b, "Normal", normal.outputs[0])
        self.set(b, "Base Color", c)
        self.finish(b.outputs[0])

    def finish(self, bsdf):
        path = self.node("LightPath")
        d = path.outputs["Ray Length"]
        density = self.op("MAXIMUM", 0, self.add(d, -0.76))
        loss = self.op("POWER", 2.71828, self.mul(density, -0.396))
        haze = self.mul(path.outputs["Is Camera Ray"], self.op("SUBTRACT", 1, loss))
        m = self.node("MixShader", Fac=haze)
        self.set(m, 1, bsdf)
        self.set(m, 2, self.node("Emission", Color=self.scattering(), Strength=0.87).outputs[0])
        self.set(self.output, "Surface", m.outputs[0])


def silted(kind):
    s = Shader(kind)
    up = s.node("SeparateXYZ", Vector=s.geom.outputs["Normal"]).outputs[2]
    soil = s.noise(3.5, 5, 0.67, 0.21)
    grit = s.noise(43, 3, 0.654, 0.2)
    grains = s.noise(171, 2)
    dust = s.add(s.mul(soil, 0.56), s.mul(grit, 0.44))
    mud = s.ramp(
        dust,
        [
            (0.24, (0.032, 0.033, 0.024)),
            (0.44, (0.128, 0.132, 0.089)),
            (0.58, (0.219, 0.213, 0.151)),
            (0.72, (0.424, 0.397, 0.294)),
        ],
    )
    cover = s.ramp(
        s.add(s.mul(up, 0.38), s.mul(dust, 0.62)), [(0.427, 0.036), (0.558, 0.582), (0.711, 0.94)]
    )
    if kind == "Iron":
        # Large islands of intact coating, black pits and local ochre scale.
        # Keep the brightest oxide at edges reached by the moving lamp.
        def field(name):
            a = s.node("Attribute")
            a.attribute_name = name
            return a.outputs["Fac"]

        lap = field("lap")
        wear = field("wear")
        aged = field("aged")
        big = s.noise(3.25, 4, 0.55, 0.256)
        ribs = s.vector("MULTIPLY", s.coord, (1.61, 1.29, 0.49))
        streak = s.noise(16.0, 5, 0.68, 0.163, ribs)
        pits = s.noise(34.0, 5, 0.72, 0.215)
        flakes = s.noise(96.0, 3, 0.6, 0.086)
        islands = s.add(s.mul(big, 0.59), s.add(s.mul(streak, 0.23), s.mul(pits, 0.18)))
        field = s.add(s.add(islands, s.mul(wear, 0.031)), s.mul(aged, -0.043))
        iron = s.ramp(
            field,
            [
                (0.24, (0.009, 0.012, 0.013)),
                (0.416, (0.021, 0.027, 0.026)),
                (0.454, (0.040, 0.045, 0.037)),
                (0.475, (0.074, 0.038, 0.016)),
                (0.526, (0.156, 0.056, 0.021)),
                (0.551, (0.286, 0.122, 0.041)),
                (0.592, (0.166, 0.069, 0.026)),
                (0.624, (0.061, 0.072, 0.047)),
                (0.74, (0.154, 0.131, 0.075)),
            ],
        )
        seal = s.ramp(s.add(s.mul(lap, 0.73), s.mul(pits, 0.439)), [(0.52, 0.0), (0.682, 0.93)])
        binder = s.ramp(
            flakes,
            [
                (0.26, (0.014, 0.012, 0.012)),
                (0.59, (0.045, 0.033, 0.024)),
                (0.70, (0.121, 0.073, 0.044)),
            ],
        )
        scale = s.ramp(
            s.add(s.mul(pits, 0.68), s.mul(flakes, 0.32)),
            [(0.362, 0.12), (0.424, 0.39), (0.47, 0.68), (0.553, 1.14), (0.618, 1.37), (0.71, 0.93)],
        )
        stain = s.vector("MULTIPLY", s.mix(seal, iron, binder), scale)
        oxide = s.ramp(
            s.add(s.mul(wear, 0.59), s.mul(flakes, 0.77)), [(0.663, 0), (0.772, 0.74), (0.95, 0.86)]
        )
        embossed = s.mix(oxide, stain, (0.164, 0.065, 0.021))
        sediment = s.ramp(
            s.add(s.mul(up, 0.394), s.mul(dust, 0.606)),
            [(0.414, 0.013), (0.533, 0.12), (0.621, 0.851), (0.733, 0.969)],
        )
        grain = s.ramp(
            s.add(s.mul(flakes, 0.51), s.mul(grains, 0.49)),
            [(0.343, 0.235), (0.43, 0.55), (0.526, 1.048), (0.621, 1.41), (0.727, 1.22)],
        )
        # Cooler pools of remaining metal interrupt the scaly oxide.
        depth = s.add(s.mul(s.noise(5.11, 4, 0.69, 0.203), 0.698), s.mul(pits, 0.302))
        bald = s.ramp(depth, [(0.314, 0.933), (0.416, 0.863), (0.458, 0.16), (0.486, 0.026)])
        bare = s.ramp(
            streak,
            [
                (0.29, (0.016, 0.024, 0.023)),
                (0.44, (0.053, 0.067, 0.062)),
                (0.55, (0.121, 0.122, 0.098)),
                (0.664, (0.049, 0.069, 0.053)),
            ],
        )
        disturbed = s.mix(bald, embossed, bare)
        cut = s.ramp(
            s.add(s.mul(wear, 0.801), s.mul(flakes, 0.648)), [(0.913, 0.0), (0.964, 0.382), (1.0, 0.507)]
        )
        remnants = s.mix(cut, disturbed, (0.224, 0.167, 0.123))
        rich = s.mix(sediment, s.vector("MULTIPLY", remnants, grain), mud)
        edge = s.ramp(
            pits, [(0.331, 0.18), (0.407, 0.27), (0.475, 0.723), (0.494, 0.74), (0.621, 0.876)]
        )
        relief = s.add(s.mul(edge, 0.56), s.add(s.mul(flakes, 0.18), s.mul(grains, 0.113)))
        rough = s.mix(
            sediment, s.ramp(flakes, [(0.214, 0.26), (0.535, 0.486), (0.7, 0.721)]), (0.88, 0.88, 0.88)
        )
        gloss = s.mix(cut, rough, (0.31, 0.31, 0.31))
        metal = s.add(0.109, s.add(s.mul(cut, 0.36), s.mul(bald, 0.19)))
        s.surface(rich, relief, metal, gloss, 0.71, 0.00821)

    elif kind == "Timber":
        v = s.vector("MULTIPLY", s.tex.outputs["Object"], (5.6, 6.9, 0.41))
        grain = s.noise(13, 5, 0.64, 0.34, v)
        wood = s.ramp(
            grain,
            [
                (0.33, (0.017, 0.018, 0.011)),
                (0.54, (0.084, 0.057, 0.026)),
                (0.68, (0.228, 0.158, 0.078)),
            ],
        )
        decay = s.ramp(soil, [(0.284, 0.17), (0.412, 0.46), (0.534, 0.73), (0.687, 1.18)])
        boards = s.vector("MULTIPLY", wood, decay)
        s.surface(s.mix(cover, boards, mud), s.add(soil, s.add(grain, grit)), 0.0, 0.91, 0.67, 0.016)
    elif kind == "Pitch":
        chips = s.noise(9, 5, 0.58)
        bitumen = s.ramp(
            chips,
            [(0.34, (0.006, 0.011, 0.014)), (0.59, (0.035, 0.045, 0.042)), (0.73, (0.08, 0.079, 0.064))],
        )
        s.surface(s.mix(s.mul(cover, 0.66), bitumen, mud), s.add(grit, chips), 0.03, 0.71, 0.67, 0.025)
    elif kind == "Bed":
        # Glacial flour sits in soft banks. Finer streaks run down the slope.
        downstream = s.vector("MULTIPLY", s.coord, (0.57, 2.16, 1.31))
        drifts = s.noise(1.83, 4, 0.53, 0.16, downstream)
        silt = s.ramp(
            s.add(s.mul(drifts, 0.72), s.mul(soil, 0.28)),
            [
                (0.18, (0.021, 0.021, 0.018)),
                (0.358, (0.072, 0.070, 0.056)),
                (0.476, (0.121, 0.117, 0.087)),
                (0.58, (0.185, 0.169, 0.124)),
                (0.718, (0.242, 0.235, 0.177)),
            ],
        )
        powder = s.ramp(
            s.add(s.mul(grains, 0.46), s.mul(grit, 0.54)),
            [(0.29, 0.63), (0.45, 0.871), (0.63, 1.12), (0.81, 1.3)],
        )
        s.surface(
            s.vector("MULTIPLY", silt, powder),
            s.add(s.mul(soil, 0.91), s.add(s.mul(grains, 0.183), s.mul(grit, 0.38))),
            0.0,
            0.87,
            0.49,
            0.011,
        )

    elif kind == "Patina":
        c = s.ramp(
            dust,
            [(0.26, (0.033, 0.043, 0.021)), (0.52, (0.12, 0.153, 0.059)), (0.72, (0.326, 0.296, 0.128))],
        )
        s.surface(c, s.add(grit, soil), 0.01, 0.93, 0.61, 0.011)
    return s.m


def ground(x, y):
    v = V((x, y, 0.89))
    return (
        -0.278 * x
        + 0.122 * y
        + 0.069 * noise.fractal(v * 0.64, 1.1, 2.4, 4)
        + 0.016 * noise.fractal(v * 4, 1.23, 2, 4)
    )


def mantle(x, y):
    # Shore-derived sediment trapped above the wreck and in its lee.
    p = V((x, y, 0.813))
    drift = noise.fractal(p * 1.82, 1.06, 2.34, 5)
    k = 0.122 + 0.068 * drift + 0.019 * noise.fractal(p * 6.2, 0.91, 2.17, 4)
    k += 0.137 * exp(-(((x + 1.124) / 0.303) ** 2 + ((y + 0.214) / 0.282) ** 2))
    k += 0.091 * exp(-(((x + 0.647) / 0.313) ** 2 + ((y - 0.155) / 0.34) ** 2))
    k += 0.068 * exp(-(((x + 0.21) / 0.43) ** 2 + ((y + 1.411) / 0.236) ** 2))
    k += 0.115 * exp(-(((x + 0.646) / 0.441) ** 2 + ((y - 0.037) / 0.47) ** 2))
    k += 0.301 * exp(-(((x + 0.659) / 0.728) ** 2 + ((y + 1.077) / 0.445) ** 2))
    k += 0.432 * exp(-(((x - 0.91) / 0.759) ** 2 + ((y + 0.226) / 0.884) ** 2))
    k += 0.212 * exp(-(((x + 0.97) / 0.966) ** 2 + ((y - 0.884) / 1.13) ** 2))
    k += 0.116 * exp(-(((x + 0.02) / 0.68) ** 2 + ((y + 0.566) / 0.6) ** 2))
    k += 0.181 * exp(-(((x - 0.556) / 0.675) ** 2 + ((y + 1.241) / 0.363) ** 2))
    # Sediment banks between the trapped inlet and the uphill duct.
    k += (0.277 + 0.08 * drift) * exp(
        -(((x + 0.621 + y * 0.32) / 0.518) ** 2 + ((y - 0.043) / 0.473) ** 2)
    )
    k += (0.117 + 0.047 * noise.fractal(p * 8.7, 1.04, 2.1, 4)) * exp(
        -(((x + 0.428) / 0.307) ** 2 + ((y - 0.093) / 0.225) ** 2)
    )
    return ground(x, y) + k


def terrain(m):
    n = 342
    v = []
    f = []
    for j in range(n):
        for i in range(n):
            # Concentrate geometry near the buried edges.
            u = i / n - 0.5
            t = j / n - 0.354
            x = 6.04 * u + 21 * u**3
            y = 5.5 * t + 31 * t**3
            v.append((x, y, mantle(x, y)))
            k = len(v) - 1
            if i and j:
                f.append((k - n - 1, k - n, k, k - 1))
    mesh("Snowlike drift of glacial rock flour", v, f, m, True)


def plank(name, a, b, width, depth, mat, r):
    shape = []
    faces = []
    a = V(a)
    b = V(b)
    length = (b - a).length
    for i in range(8):
        t = i / 7
        for x, y in [(-1, -1), (1, -1), (1, 1), (-1, 1)]:
            z = (t - 0.5) * length
            if i in (0, 7):
                z += r.uniform(-0.13, 0.13)
            shape.append(
                (
                    width * x * 0.5 + r.uniform(-0.013, 0.013),
                    depth * y * 0.5 + r.uniform(-0.021, 0.017),
                    z,
                )
            )
        if i:
            for j in range(4):
                k = 4 * (i - 1) + j
                next_vertex = 4 * (i - 1) + (j + 1) % 4
                faces.append((k, next_vertex, next_vertex + 4, k + 4))
    faces.extend([(3, 2, 1, 0), (28, 29, 30, 31)])
    o = mesh(name, shape, faces, mat)
    o.rotation_euler = (b - a).to_track_quat("Z", "Y").to_euler()
    o.location = (a + b) / 2
    bev = o.modifiers.new("Silt-softened edges", "BEVEL")
    bev.width = 0.006
    bev.segments = 2
    bev.harden_normals = True


def timbers(tar, wood):
    r = Random(911)

    def above(x, y, z):
        return V((x, y, z + ground(x, y)))

    for i in range(28):
        x = r.uniform(-3, 3)
        y = r.uniform(0, 3.3)
        a = above(x, y, 0.055)
        b = above(x + r.uniform(-0.8, 1.1), y + r.uniform(-1.27, 1.8), r.uniform(-0.169, 0.174))
        plank("Fallen boards", a, b, r.uniform(0.136, 0.261), 0.063, wood, r)
    for i in range(35):
        x = r.uniform(-3.49, 3.1)
        y = r.uniform(-1.28, 3.53)
        a = above(x, y, 0.031)
        b = above(x + r.uniform(0.45, 1.8), y + 0.34, r.uniform(-0.154, 0.126))
        plank("Asphalt slab", a, b, r.uniform(0.31, 0.72), 0.077, tar, r)

    # Partial edge of the fallen side, most of it lost beneath the silt.
    plank("Buckled tar sheet", (-1.49, -0.676, 0.527), (0.784, -1.294, -0.13), 0.415, 0.057, tar, r)
    plank("Buried side rail", (-0.142, -0.59, 0.086), (0.915, -0.721, -0.33), 0.133, 0.093, wood, r)
    plank("Sheathing", (-0.981, 0.57, 0.69), (1.531, 0.697, 0.208), 0.417, 0.079, tar, r)
    plank("Side framing", (-1.068, 0.553, 0.796), (1.698, 0.845, 0.166), 0.157, 0.112, wood, r)
    plank("Asphalt lip", (-0.679, 0.43, 0.279), (0.164, 0.23, -0.154), 0.169, 0.068, tar, r)
    plank("Displaced timber", (-0.458, 0.682, 0.724), (1.29, 1.234, 0.698), 0.162, 0.154, wood, r)
    plank("Vertical framing", (0.413, 0.881, 0.307), (1.804, 1.99, 1.45), 0.153, 0.096, wood, r)
    plank("Lost spar", (-1.91, 0.07, 1.24), (-0.693, 1.104, 1.146), 0.142, 0.092, wood, r)
    plank("Side fragments", (0.21, 0.79, 0.256), (1.906, 0.711, 1.318), 0.203, 0.163, wood, r)

    # A remaining section of wall, off axis and receding into haze.
    def wall(x, z):
        return V((x + 0.173 * z, 4.31 + 0.745 * x + 0.721 * z, 0.561 - 0.268 * x + z))

    for i in range(14):
        x = -3.45 + i * 0.511
        h = r.uniform(0.68, 1.95) if i in [1, 2, 3, 6] else r.uniform(1.393, 1.99)
        if i in (5, 7, 10, 12):
            h = 1.96 - (i - 5) * 0.023
        plank("Stud", wall(x, -0.73), wall(x, h), 0.14, 0.135, wood, r)
    for j in range(7):
        z = 0.03 + j * 0.228
        plank(
            "Broken wall", wall(-3.8, z), wall(-1.42 + r.uniform(-0.34, 0.52), z), 0.09, 0.228, wood, r
        )
        plank("Broken wall", wall(0.09 + r.uniform(-0.31, 0.69), z), wall(3.59, z), 0.096, 0.23, wood, r)
    plank("Cross beam", wall(-1.04, 1.91), wall(2.85, 1.727), 0.168, 0.15, wood, r)
    plank("Tilted wall plate", wall(-3.1, 1.18), wall(-0.54, 0.09), 0.14, 0.16, wood, r)


def pipe(name, coords, rad, iron, r, quality=1, deposits=None):
    path = [V(p) for p in coords]
    # Smooth only the bends and preserve long straight, crumpled sections.
    for _ in range(3):
        pts = [path[0]]
        for a, b in pairwise(path):
            pts.extend([a.lerp(b, 0.24), a.lerp(b, 0.76)])
        pts.append(path[-1])
        path = pts
    segs = [0]
    for i in range(1, len(path)):
        segs.append(segs[-1] + (path[i] - path[i - 1]).length)
    L = segs[-1]
    n = max(15, int(L * quality * 17))
    k = int(24 * quality)
    count = 0
    verts = []
    faces = []
    crust_rng = Random(1000 + int(20 * L))
    seam = r.uniform(0.52, 0.92)
    start = r.random() * 7
    for j in range(n + 1):
        d = L * j / n
        while count < len(path) - 2 and segs[count + 1] < d:
            count += 1
        q = path[count].lerp(path[count + 1], (d - segs[count]) / (segs[count + 1] - segs[count]))
        axis = (path[count + 1] - path[count]).normalized()
        if not j:
            u = axis.orthogonal().normalized()
        v = axis.cross(u).normalized()
        u = v.cross(axis).normalized()
        cuff = abs((d - start) % seam - seam * 0.5)
        wide = rad * (1 + 0.074 * exp(-((cuff / 0.021) ** 2)))
        if quality > 1:
            wide *= (
                1
                + 0.069 * exp(-(((d - L + 0.241) / 0.023) ** 2))
                + 0.042 * exp(-(((d - L + 0.29) / 0.024) ** 2))
            )
        for i in range(k):
            t = TAU * i / k
            p = q + wide * (u * cos(t) + v * sin(t) * (1 - 0.101 * sin(d * 3.53 + start)))
            wobble = noise.fractal(p * 8, 1.18, 2.16, 3)
            # A lapped sheet seam and local fold in the weathered metal.
            ridge = exp(-(((t - pi * 0.67 - 0.08 * sin(d * 5)) / 0.095) ** 2))
            fold = exp(-(((t - 3.51) / 0.364) ** 2) - ((d - L * 0.679) / 0.16) ** 2)
            p += (p - q) * (0.077 * wobble + 0.023 * sin(t * 7 + 2 * d) + 0.042 * ridge - 0.137 * fold)
            if j in (0, n):
                p += axis * rad * (0.39 * wobble + 0.163 * sin(t * 3 + start) + r.uniform(-0.087, 0.086))
            # The unsupported rim of the high duct has folded in.
            if path[-1].z > 1.69 and abs(path[-1].x) < 0.35:
                fold = exp(-(((d - L) / 0.244) ** 2))
                along_v = (p - q).dot(v)
                p -= v * along_v * fold * 0.212
                if j == n:
                    p += axis * rad * fold * (0.108 * sin(6.4 * t) + 0.104 * sin(2 * t + 1.2))
            verts.append(p[:])
            if j and not (wobble > 0.534 and (j < 3 or j >= n - 2)):
                a = (j - 1) * k + i
                b = (j - 1) * k + (i + 1) % k
                faces.append((a, b, b + k, a + k))
    if deposits is not None:
        # Sample actual triangles so the sediment remains attached even at
        # torn edges. Most patches collect on up-facing surfaces.
        for a, b, c, d in faces:
            point = V(verts[a])
            e = V(verts[b]) - point
            f = V(verts[c]) - point
            g = V(verts[d]) - point
            up = e.cross(f).normalized().z
            if up < -0.45 or crust_rng.random() > 0.312 + 0.176 * up:
                continue
            patch = noise.noise(point * 7.052)
            end = a < k or a >= k * (n - 2)
            if patch < 0.023 and not end:
                continue
            for _ in range(crust_rng.randint(2, 9)):
                u = crust_rng.random()
                v = crust_rng.random()
                sample = point + f * min(u, v) + e * max(0, u - v) + g * max(0, v - u)
                size = 0.0017 + crust_rng.random() ** 1.15 * (0.0063 if end else 0.0071)
                deposits.append(
                    (sample, (size, size * 0.948, size * 0.91), crust_rng.choice([0, 0, 1, 1, 2]))
                )
    o = mesh(name, verts, faces, iron, True)
    attr = o.data.attributes.new("aged", "FLOAT", "POINT")
    attr.data.foreach_set("value", [0.31 + 0.63 * abs(sin(start * 4.2))] * len(verts))
    so = o.modifiers.new("Open sheet iron", "SOLIDIFY")
    so.thickness = rad * 0.029
    if quality > 1:
        q = o.modifiers.new("Weathered lips", "BEVEL")
        q.width = 0.0021
        q.segments = 2


def elbow(iron, deposits, bed):
    """Visual rhyme with the construction close-up. The exact fit and damage
    are speculative. The quarter turn and double joint remain recognizable."""
    from mathutils import Quaternion

    slump = Quaternion((0, 0, 1), -0.093) @ Quaternion((0, 1, 0), 0.184)
    up = slump @ V((0.171, -0.023, 1)).normalized()
    out = slump @ V((0.883, -0.895, 0.368)).normalized()
    axis = up.cross(out).normalized()
    knuckle = V((-0.314, 0.201, 1.166))

    def centre(t):
        if t < 0:
            return knuckle + up * t, up
        if t > 1:
            return knuckle + up * 0.138 + out * (0.138 + (t - 1) * 0.28), out
        return knuckle + up * (0.138 * (2 * t - t * t)) + out * (0.138 * t * t), (
            up * (1 - t) + out * t
        ).normalized()

    def section(a, b, n):
        return [a + (b - a) * i / n for i in range(n)]

    rings = (
        section(-0.732, 0, 128) + section(0, 1, 75) + section(1, 1.68, 51) + section(1.68, 2, 52) + [2.0]
    )
    m = 166
    pts = []
    faces = []
    wear = []
    laps = []
    silt = []
    shelf = []
    r = Random(9017)
    for j, t in enumerate(rings):
        c, d = centre(t)
        b = d.cross(axis)
        for i in range(m):
            a = TAU * i / m
            n = axis * cos(a) + b * sin(a)
            p = c + 0.111 * n
            patch = noise.fractal(p * 10.43, 1.12, 2.17, 4)
            scale = noise.fractal(p * 46.2, 1.13, 2.24, 3)
            fine = noise.noise(p * 113.0)
            # The edge has thinned and curled back. Lose small irregular
            # segments in connected patches rather than perforating at random.
            exposure = max(0.0, min(1.0, (t - 1.68) / 0.32))
            notch = exp(-(((a - 3.21) / 0.21) ** 2)) + 0.75 * exp(-(((a - 5.87) / 0.135) ** 2))
            wave = 0.006 * sin(3 * a) + 0.0034 * sin(8 * a) + 0.0021 * sin(13 * a)
            chip = wave - 0.011 * notch + 0.005 * scale + 0.0017 * fine
            dz = t - 0.011 * sin(a) - 0.003 * sin(5 * a) - 0.04 * patch
            band = exp(-(((dz - 1.685) / 0.029) ** 2)) + 1.54 * exp(-(((dz - 1.803) / 0.032) ** 2))
            ring = exp(-(((t + 0.257) / 0.008) ** 2)) + 1.5 * exp(-(((t + 0.228) / 0.009) ** 2))
            collar = t + 0.007 * sin(2 * a + 0.6) + 0.015 * patch
            lap = exp(-(((collar - 0.104) / 0.029) ** 2)) + exp(-(((collar - 0.924) / 0.026) ** 2))
            spiral = exp(-(((a - 3.596 + 0.024 * sin(t * 6.0)) / 0.039) ** 2))
            h = 0.111 + 0.0057 * band + 0.0055 * ring + 0.0049 * lap + 0.0028 * spiral
            h += 0.0033 * patch + 0.0016 * scale + 0.00092 * fine
            h += 0.0044 * sin(3 * a + 0.68 * t) - 0.0092 * exp(
                -(((t - 1.476) / 0.188) ** 2) - ((a - 3.88) / 0.275) ** 2
            )
            h += 0.0039 * exp(-(((t - 1.927) / 0.019) ** 2))
            h += exposure * (0.0025 * sin(7 * a + 0.12) + 0.0021 * scale) + 0.0024 * exp(
                -(((t - 1.973) / 0.016) ** 2)
            )
            h -= 0.007 * exposure**2 * notch
            q = c + n * h + d * chip * exposure**1.78
            q -= b * (q - c).dot(b) * (0.046 + 0.065 * exposure) * sin(t * 0.67)
            if t < -0.6:
                q.x -= 0.182 * ((t + 0.6) / 0.334) ** 2
            pts.append(q)
            # A cap of glacial flour eases into the old seam. Its scalloped
            # margins break into small patches near the eroded opening.
            rise = n.z - 0.602 + 0.315 * patch + 0.115 * scale - 0.577 * exposure**2
            h_silt = 0.062 * rise + 0.0021 * fine
            silt.append(q + V((0, 0, max(-0.0012, h_silt))))
            joint = max(
                exp(-(((dz - 1.746) / 0.061) ** 4)), exp(-(((t + 0.241) / 0.027) ** 4)), 0.7 * lap
            )
            laps.append(min(1, max(0, joint + 0.152 * patch + 0.1 * scale)))
            wear.append(
                min(
                    1,
                    max(
                        0,
                        0.67 * spiral
                        + 0.45 * band
                        + 0.38 * ring
                        + 0.55 * lap
                        + 0.63 * exposure**4
                        + 0.131 * scale,
                    ),
                )
            )
            if j:
                k = (j - 1) * m + i
                adjacent = (j - 1) * m + (i + 1) % m
                if (t > 1.96 and 0.7 * scale + 0.36 * fine + 0.49 * notch > 0.424) or (
                    t > 1.83 and patch + 0.49 * scale + 0.13 * fine > 0.618
                ):
                    continue
                faces.append((k, adjacent, adjacent + m, k + m))
                if n.z > 0.29 and t < 1.97:
                    shelf.append(faces[-1])
                # Tiny broken crusts cling to lifted edges and the upper faces.
                probability = 0.113 + 0.28 * max(0.0, n.z) + 0.61 * wear[-1]
                if r.random() < probability and patch + 0.49 * scale > -0.066:
                    for _ in range(r.randint(1, 3)):
                        w = r.uniform(0.00061, 0.0036) + 0.0029 * r.random() ** 4
                        point = q + n * r.uniform(-0.0017, 0.0008)
                        deposits.append(
                            (
                                point,
                                (w, w * 0.91, w * 0.65),
                                r.choice([0, 0, 0, 2]) if n.z < 0.32 else r.choice([0, 1, 1, 2]),
                            )
                        )
    mesh("Silt shelf on the high bend", silt, shelf, bed, True)
    o = mesh("Elbow | breached lap, double joint", pts, faces, iron, True)
    for name, values in (("lap", laps), ("wear", wear)):
        attr = o.data.attributes.new(name, "FLOAT", "POINT")
        attr.data.foreach_set("value", values)
    solid = o.modifiers.new("Thinning sheet metal", "SOLIDIFY")
    solid.thickness = 0.0024
    edge = o.modifiers.new("Lip of broken iron", "BEVEL")
    edge.width = 0.00076
    edge.segments = 2
    edge.angle_limit = 0.78


def ducts(iron, bed, algae):
    deposits = []
    r = Random(1205)

    def P(a, rad):
        pipe("Rust and flaking seams", a, rad, iron, r, 2.134, deposits)

    # A single torn seam almost level with the bed at left. The large
    # uphill duct is caved in, with an open, uneven lip to catch the light.
    P(
        [
            (-0.574, -1.012, 0.453),
            (-0.692, -0.318, 0.656),
            (-0.848, 0.024, 0.398),
            (-1.426, 0.772, 0.31),
            (-2.43, 1.64, 0.429),
        ],
        0.155,
    )
    elbow(iron, deposits, bed)

    P(
        [
            (-1.86, -0.73, 1.199),
            (-1.423, -0.658, 1.128),
            (-0.482, -0.485, 0.811),
            (0.344, -0.381, 0.712),
            (0.58, -0.355, 0.64),
            (0.803, -0.351, 0.57),
            (1.23, -0.513, 0.188),
            (1.645, -0.856, -0.292),
        ],
        0.087,
    )
    P(
        [
            (1.489, -0.642, -0.479),
            (1.347, -0.377, -0.271),
            (1.049, -0.029, 0.336),
            (1.084, 0.081, 0.721),
            (1.241, 0.092, 0.893),
        ],
        0.117,
    )
    P(
        [
            (-0.784, -1.496, 0.181),
            (-0.503, -1.333, 0.191),
            (-0.21, -1.221, 0.194),
            (0.097, -1.096, 0.141),
            (0.263, -0.974, 0.061),
            (0.381, -0.951, -0.11),
        ],
        0.105,
    )
    P(
        [
            (-2.16, 0.86, 1.673),
            (-1.747, 0.871, 1.601),
            (-1.586, 0.369, 1.516),
            (-1.399, 0.194, 0.894),
            (-1.211, -0.346, 0.286),
        ],
        0.093,
    )
    for profile, radius in [
        (
            [
                (-1.129, -0.136, 0.344),
                (-0.968, 0.856, 0.774),
                (-0.91, 1.45, 1.001),
                (-1.32, 1.87, 1.464),
                (-1.689, 2.153, 1.867),
            ],
            0.067,
        ),
        (
            [
                (-1.245, 0.834, 1.178),
                (-0.38, 0.927, 0.976),
                (0.372, 1.27, 0.897),
                (1.08, 1.674, 0.567),
                (1.185, 1.807, 0.074),
            ],
            0.118,
        ),
        (
            [
                (0.883, -0.449, -0.022),
                (0.764, 0.18, 0.321),
                (1.133, 1.022, 0.677),
                (1.058, 1.591, 1.009),
                (1.213, 1.718, 1.151),
            ],
            0.076,
        ),
        (
            [
                (1.735, -0.349, 0.861),
                (1.461, 0.513, 0.764),
                (1.432, 0.897, 0.216),
                (1.773, 1.038, 0.092),
            ],
            0.134,
        ),
        (
            [
                (0.073, 1.492, 0.237),
                (-0.574, 1.605, 0.643),
                (-1.47, 1.561, 1.173),
                (-1.827, 1.48, 2.014),
            ],
            0.083,
        ),
        (
            [(1.64, 0.286, 0.185), (0.855, 0.745, 0.305), (0.163, 1.384, 0.591), (-0.127, 2.211, 0.455)],
            0.081,
        ),
        ([(-1.86, 1.42, 1.064), (-0.974, 1.56, 0.89), (0.124, 1.764, 0.87), (0.65, 1.91, 0.72)], 0.102),
    ]:
        pipe("Displaced duct", profile, radius, iron, r)
    for i in range(12):
        x = r.uniform(-2.68, 2.44)
        y = r.uniform(0.92, 2.675)
        pts = []
        orientation = r.uniform(-1.41, 1.028)
        for j in range(3):
            dx = x + cos(orientation) * j
            dy = y + sin(orientation) * j
            pts.append((dx, dy, ground(dx, dy) + r.uniform(0.025, 0.554)))
        pipe("Partly buried metalwork", pts, r.uniform(0.064, 0.122), iron, r, 0.72)
    # Settled fines form small feathered banks on the low side of the
    # metal and lie across the lip just inside the nearest opening.
    for i in range(113):
        x = r.uniform(-0.715, -0.419)
        y = r.uniform(-1.221, -0.821)
        z = mantle(x, y)
        if abs(z - 0.486) < 0.106:
            size = 0.0016 + 0.011 * r.random() ** 3
            deposits.append(
                ((x, y, z + 0.003), (size * 0.94, size * 0.91, size * 0.54), r.choice([1, 1, 1, 2]))
            )
    scatter("Encrusted rims", deposits, [iron, bed, algae])


def illuminate(sc):
    w = Shader("Glacial water", True)
    w.set(w.output, "Surface", w.node("Background", Color=w.scattering(True), Strength=1).outputs[0])
    w.m.cycles.sampling_method = "NONE"
    sc.world = w.m

    def area(name, p, a, size, color, power):
        d = bpy.data.lights.new(name, "AREA")
        d.energy = power
        d.color = color
        d.shape = "DISK"
        d.size = size
        o = obj(name, d)
        o.location = p
        o.rotation_euler = (V(a) - V(p)).to_track_quat("-Z", "Y").to_euler()

    area("Light in suspension", (-2.7, 0.82, 4.34), (0, 0.26, 0.74), 3.02, (0.281, 0.699, 0.649), 553)
    area("Cold rim", (0.311, 1.762, 2.697), (-0.342, 0.322, 1.215), 1.47, (0.207, 0.579, 0.608), 143)
    area("Diffuse water light", (0.81, -2.811, 2.54), (-0.15, 0.11, 0.5), 1.7, (0.463, 0.791, 0.832), 47)
    # Follow the diver's approach with an off-axis searchlight. It travels
    # from the slumped pipe across the joint and catches the torn end.
    lamp = bpy.data.lights.new("Dive lamp", "SPOT")
    lamp.color = (0.792, 0.965, 0.94)
    lamp.shadow_soft_size = 0.081
    lamp.spot_size = 0.505
    lamp.spot_blend = 0.812
    torch = obj("Exploration light", lamp)
    for f in range(1, sc.frame_end + 1):
        t = glide((f - 1) / (sc.frame_end - 1))
        p, _ = placement(t)
        torch.location = p + V((-0.512 - 0.052 * sin(t * 5), 0.231, 0.319 + 0.115 * sin(t * 4)))

        def pass_over(start, end):
            v = min(1.0, max(0.0, (t - start) / (end - start)))
            return v * v * (3.0 - 2.0 * v)

        slide = pass_over(0.076, 0.584)
        lift = pass_over(0.43, 0.89)
        look = V(
            (
                -0.691 + 0.997 * slide - 0.342 * lift + 0.051 * sin(6.5 * t),
                -0.767 + 0.863 * slide - 0.145 * lift,
                0.652 + 0.123 * slide + 0.541 * lift + 0.042 * sin(9.74 * t),
            )
        )
        beam = look - torch.location
        torch.rotation_euler = beam.to_track_quat("-Z", "Y").to_euler()
        lamp.energy = (127.0 - 7.0 * lift) * beam.length**1.61
        torch.keyframe_insert("location", frame=f)
        torch.keyframe_insert("rotation_euler", frame=f)
        lamp.keyframe_insert("energy", frame=f)

    return torch


def glide(t):
    # Ease to rest over the last part of the approach. The water keeps moving.
    if t >= 0.895:
        return 1.0
    u = t / 0.895
    return u + u**4 * (1.0 - u)


def placement(t):
    # A short glide below the broken lip, slowing into a final hover.
    f = t + 0.918 * t * t - 0.918 * t * t * t
    breath = sin(t * TAU * 0.91)
    p = V((0.819 - 1.034 * f - 0.044 * breath, -3.485 + 1.943 * f, 1.469 - 0.241 * f + 0.029 * breath))
    aim = V(
        (
            -0.147 - 0.015 * f + 0.012 * breath,
            0.101 - 0.139 * f,
            0.915 + 0.148 * f + 0.012 * sin(6 * t + 0.67),
        )
    )
    return p, aim


def camera(sc):
    from mathutils import Quaternion

    data = bpy.data.cameras.new("Drift lens")
    cam = obj("Descending", data)
    sc.camera = cam
    data.lens = 28
    data.dof.use_dof = True
    data.dof.aperture_fstop = 1.56
    data.dof.aperture_blades = 9
    for f in range(1, sc.frame_end + 1):
        t = glide((f - 1) / (sc.frame_end - 1))
        p, aim = placement(t)
        cam.location = p
        bank = 0.026 * sin(4 * t - 0.85)
        cam.rotation_euler = (
            (aim - p).to_track_quat("-Z", "Y") @ Quaternion((0, 0, 1), bank)
        ).to_euler()
        data.dof.focus_distance = (p - V((-0.031, 0.011, 1.347))).length - 0.095
        cam.keyframe_insert("location", frame=f)
        cam.keyframe_insert("rotation_euler", frame=f)
        data.dof.keyframe_insert("focus_distance", frame=f)


def scatter(name, shapes, materials):
    r = Random(67043)
    verts = []
    faces = []
    idx = []
    for p, axes, tag in shapes:
        k = len(verts)
        a, b, c = axes
        for x, y, z in [
            (0, 0, 1),
            (0, 0, -1),
            (1, 0, 0),
            (0.19, 1, 0.08),
            (-1, -0.09, 0.17),
            (-0.05, -1, -0.06),
        ]:
            verts.append(
                (
                    p[0] + x * a * r.uniform(0.76, 1.19),
                    p[1] + y * b * r.uniform(0.75, 1.22),
                    p[2] + z * c * r.uniform(0.7, 1.19),
                )
            )
        for i in range(4):
            h = k + 2 + i
            u = k + 2 + (i + 1) % 4
            faces.extend([(k, h, u), (k + 1, u, h)])
            idx.extend([tag, tag])
    return mesh(name, verts, faces, materials, True, idx)


def sediments(silt, tar, algae):
    r = Random(318)
    stones = []
    for i in range(20901):
        x = r.uniform(-2.8, 2.8)
        y = r.uniform(-2.8, 2.44)
        z = mantle(x, y)
        size = r.uniform(0.00076, 0.0044) + 0.0104 * r.random() ** 6
        stones.append(
            ((x, y, z + 0.0007), (size, size * 0.85, size * 0.41), r.choice([0, 0, 0, 0, 0, 1, 2]))
        )
    for i in range(127):
        x = r.uniform(-1.3, 1.18)
        y = r.uniform(-1.93, -0.13)
        for _ in range(r.randrange(4, 26)):
            dx = x + r.gauss(0, 0.045)
            dy = y + r.gauss(0, 0.039)
            z = mantle(dx, dy)
            size = r.uniform(0.0018, 0.0073)
            stones.append(
                ((dx, dy, z + 0.002), (size, size * 0.78, size * 0.36), r.choice([0, 0, 0, 1, 2]))
            )
    # Fragments caught on the shallow side of the drift, closer to the bend.
    for _ in range(29):
        x = r.uniform(-0.81, -0.31)
        y = r.uniform(-0.357, 0.052)
        for _ in range(r.randint(4, 26)):
            dx, dy = x + r.gauss(0, 0.028), y + r.gauss(0, 0.026)
            z = mantle(dx, dy)
            w = 0.0013 + 0.0112 * r.random() ** 3
            stones.append(((dx, dy, z), (w, 0.71 * w, 0.39 * w), r.choice([0, 0, 0, 0, 1, 2])))
    scatter("Grit on the glacial till", stones, [silt, tar, algae])


def drift(n, torch):
    """Settling silt scatters more light inside the moving lamp cone.

    The source's local negative Z axis is its optical axis. Evaluate a
    soft cone there so the bright flecks travel with the pool of light
    and the unlit water stays quiet.
    """
    r = Random(9251)
    mats = []
    for power in [0.037, 0.071, 0.164, 0.266, 0.461]:
        s = Shader("Suspended fines • diffuse and beam")
        s.tex.object = torch
        local = s.tex.outputs["Object"]
        direction = s.node("VectorMath")
        direction.operation = "NORMALIZE"
        s.set(direction, 0, local)
        cosine = s.mul(-1, s.node("SeparateXYZ", Vector=direction.outputs[0]).outputs[2])
        cone = s.ramp(cosine, [(0.755, 0.02), (0.87, 0.122), (0.939, 0.55), (0.981, 0.945), (1.0, 1.0)])
        radius = s.node("VectorMath")
        radius.operation = "LENGTH"
        s.set(radius, 0, local)
        falloff = s.ramp(
            radius.outputs["Value"], [(0.23, 1.0), (1.23, 0.91), (2.3, 0.51), (4.79, 0.072)]
        )
        illuminated = s.mul(cone, falloff)
        colour = s.mix(illuminated, (0.521, 0.791, 0.693), (0.961, 0.938, 0.784))
        intensity = s.mul(power, s.add(0.821, s.mul(illuminated, 3.27)))
        # Translucent mineral specks contribute only scattered light;
        # solid black spots against the surface would read as lens dirt.
        glow = s.node("AddShader")
        s.set(glow, 0, s.node("BsdfTransparent").outputs[0])
        s.set(glow, 1, s.node("Emission", Color=colour, Strength=intensity).outputs[0])
        s.set(s.output, "Surface", glow.outputs[0])
        s.m.cycles.emission_sampling = "NONE"
        mats.append(s.m)
    for layer in range(5):
        flocs = []
        for j in range(1513):
            x = r.uniform(-2.34, 2.34)
            y = r.uniform(-1.29, 2.86)
            z = r.uniform(-0.38, 3.9)
            a = 0.00051 + r.random() ** 3.5 * 0.00273
            flocs.append(
                (
                    (x, y, z),
                    (a, a * 0.78, a * r.uniform(0.63, 1.55)),
                    r.choice([0, 0, 0, 1, 1, 1, 2, 2, 3, 4]),
                )
            )
        o = scatter("Suspended rock flour", flocs, mats)
        o.visible_shadow = o.visible_diffuse = o.visible_glossy = False
        for sample in range(6):
            t = sample / 5
            o.location = (
                t * (0.041 + 0.024 * layer) + 0.011 * sin(t * 4.2 + layer),
                -0.036 * t,
                -t * (0.049 + 0.016 * layer),
            )
            o.keyframe_insert("location", frame=1 + round(t * (n - 1)))


def sediment_chips(silt, tar, wood):
    """Thin wood and pitch splinters, half covered by the downhill drift."""
    rnd = Random(6441)
    points = []
    faces = []
    ids = []
    for j in range(67):
        x, y = rnd.uniform(-1.65, 1.68), rnd.uniform(-2.15, -0.66)
        for i in range(rnd.randint(2, 7)):
            cx = x + rnd.gauss(0.0, 0.064)
            cy = y + rnd.gauss(0.0, 0.063)
            length = 0.014 + 0.129 * rnd.random() ** 3
            width = length * rnd.uniform(0.041, 0.195)
            angle = rnd.uniform(-0.294, 0.294) + 0.054 * j
            dim = rnd.choice([0, 0, 1, 1, 2])
            height = rnd.uniform(-0.0028, 0.0017)
            k = len(points)
            for n in range(6):
                r = (n / 5 - 0.5) * length
                for sign in (-1, 1):
                    w = width * (0.31 + 0.52 * sin(n * pi / 5)) * sign * rnd.uniform(0.35, 1.29)
                    px = cx + r * cos(angle) - w * sin(angle)
                    py = cy + r * sin(angle) + w * cos(angle)
                    pz = mantle(px, py) + height + 0.0032 * sin(n * 0.61) + rnd.uniform(-0.0006, 0.0012)
                    points.append((px, py, pz))
                if n:
                    far = k + 2 * n
                    faces.append((far - 2, far, far + 1, far - 1))
                    ids.append(dim)
    flakes = mesh("Fragments in the drift", points, faces, [silt, tar, wood], False, ids)
    flakes.modifiers.new("Fragments • thin edges", "SOLIDIFY").thickness = 0.0017


def build(shot):
    if shot != "wreck":
        raise ValueError(shot)
    sc = bpy.context.scene
    bed = silted("Bed")
    tar = silted("Pitch")
    algae = silted("Patina")
    terrain(bed)
    sediments(bed, tar, algae)
    wood = silted("Timber")
    sediment_chips(bed, tar, wood)
    timbers(tar, wood)
    ducts(silted("Iron"), bed, algae)
    torch = illuminate(sc)
    drift(sc.frame_end, torch)
    camera(sc)
