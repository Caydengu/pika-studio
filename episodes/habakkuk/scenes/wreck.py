"""An interpretive close-up of the Patricia Lake remains, not a site survey.

Field references for the inclined bed, scattered iron ducts, sheets of asphalt,
wood in the distance and powdery sediment:
https://doi.org/10.7202/800233ar (Langley, 1986, pp. 127–128, plates 4–5)
https://www.albertaunderwatercouncil.com/single-post/2016/10/10/diving-jaspers-habbakuk-wreck
https://jaspermuseum.org/habbakuk-1943-model-ice-sawdust-ship/
https://albertaaviationmuseum.com/operation-habbakuk-the-iceberg-aircraft-carrier/
Water colour reference: https://www.youtube.com/watch?v=eF2XQM1nyJk
All geometry and materials are procedural. The exact arrangement and filtered
light are artistic interpretations. The wall was reported by divers in 2009.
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
                (0, (0.0009, 0.007, 0.008)),
                (0.34, (0.005, 0.049, 0.046)),
                (0.55, (0.013, 0.114, 0.101)),
                (0.751, (0.028, 0.268, 0.227)),
                (1, (0.102, 0.592, 0.491)),
            ],
        )
        drift = self.vector("MULTIPLY", ray, (2.6, 1.72, 1.63))
        cloudy = self.noise(1.23, 4, 0.6, 0.28, drift)
        cloud = self.ramp(cloudy, [(0.19, (0.567, 0.67, 0.698)), (0.55, (1, 1, 1)), (0.849, (1.31, 1.29, 1.2))])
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
        density = self.op("MAXIMUM", 0, self.add(d, -1.756))
        loss = self.op("POWER", 2.71828, self.mul(density, -0.505))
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
            (0.24, (0.036, 0.034, 0.022)),
            (0.44, (0.128, 0.132, 0.089)),
            (0.58, (0.219, 0.213, 0.151)),
            (0.72, (0.424, 0.397, 0.294)),
        ],
    )
    cover = s.ramp(s.add(s.mul(up, 0.38), s.mul(dust, 0.62)), [(0.427, 0.036), (0.558, 0.582), (0.711, 0.94)])
    if kind == "Iron":
        pits = s.noise(20, 5, 0.71, 0.48)
        f = s.add(s.mul(s.noise(4.74, 5), 0.63), s.mul(pits, 0.37))
        shell = s.ramp(
            f,
            [
                (0.23, (0.035, 0.039, 0.034)),
                (0.398, (0.047, 0.033, 0.027)),
                (0.486, (0.121, 0.05, 0.022)),
                (0.546, (0.292, 0.119, 0.043)),
                (0.606, (0.073, 0.093, 0.066)),
                (0.75, (0.031, 0.048, 0.039)),
            ],
        )
        salt = s.ramp(s.add(s.mul(pits, 0.54), s.mul(grit, 0.46)), [(0.42, 0.37), (0.526, 0.87), (0.62, 1.32)])
        s.surface(
            s.vector("MULTIPLY", s.mix(cover, shell, mud), salt),
            s.add(s.mul(pits, 1.44), s.add(grains, grit)),
            0.31,
            0.658,
            0.81,
            0.021,
        )
    elif kind == "Timber":
        v = s.vector("MULTIPLY", s.tex.outputs["Object"], (3.6, 5, 0.33))
        grain = s.noise(13, 5, 0.64, 0.34, v)
        wood = s.ramp(
            grain, [(0.33, (0.017, 0.018, 0.011)), (0.54, (0.084, 0.057, 0.026)), (0.68, (0.228, 0.158, 0.078))]
        )
        s.surface(s.mix(cover, wood, mud), s.add(soil, s.add(grain, grit)), 0.0, 0.91, 0.67, 0.016)
    elif kind == "Pitch":
        chips = s.noise(9, 5, 0.58)
        bitumen = s.ramp(
            chips, [(0.34, (0.006, 0.011, 0.014)), (0.59, (0.035, 0.045, 0.042)), (0.73, (0.08, 0.079, 0.064))]
        )
        s.surface(s.mix(s.mul(cover, 0.66), bitumen, mud), s.add(grit, chips), 0.03, 0.71, 0.67, 0.025)
    elif kind == "Bed":
        dark = s.noise(0.61, 5, 0.74, 0.14)
        wet = s.ramp(dark, [(0.245, 0.128), (0.442, 0.321), (0.66, 0.663), (0.783, 1.18)])
        s.surface(
            s.vector("MULTIPLY", wet, mud), s.add(s.mul(soil, 1.4), s.add(grains, grit)), 0.01, 0.94, 0.64, 0.03
        )
    elif kind == "Patina":
        c = s.ramp(
            dust, [(0.26, (0.033, 0.043, 0.021)), (0.52, (0.12, 0.153, 0.059)), (0.72, (0.326, 0.296, 0.128))]
        )
        s.surface(c, s.add(grit, soil), 0.01, 0.93, 0.61, 0.011)
    return s.m


def ground(x, y):
    v = V((x, y, 0.89))
    return (
        -0.278 * x
        + 0.122 * y
        + 0.095 * noise.fractal(v * 0.64, 1.1, 2.4, 4)
        + 0.026 * noise.fractal(v * 4, 1.23, 2, 4)
    )


def mantle(x, y):
    # Shore-derived sediment trapped above the wreck and in its lee.
    p = V((x, y, 0.813))
    drift = noise.fractal(p * 1.82, 1.06, 2.34, 5)
    k = 0.122 + 0.12 * drift + 0.031 * noise.fractal(p * 6.2, 0.91, 2.17, 4)
    k += 0.352 * exp(-(((x + 0.659) / 0.728) ** 2 + ((y + 1.077) / 0.445) ** 2))
    k += 0.432 * exp(-(((x - 0.91) / 0.759) ** 2 + ((y + 0.226) / 0.884) ** 2))
    k += 0.212 * exp(-(((x + 0.97) / 0.966) ** 2 + ((y - 0.884) / 1.13) ** 2))
    k += 0.136 * exp(-(((x + 0.02) / 0.68) ** 2 + ((y + 0.566) / 0.6) ** 2))
    k += 0.181 * exp(-(((x - 0.556) / 0.675) ** 2 + ((y + 1.241) / 0.363) ** 2))
    return ground(x, y) + k


def terrain(m):
    n = 252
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
                (width * x * 0.5 + r.uniform(-0.023, 0.023), depth * y * 0.5 + r.uniform(-0.033, 0.031), z)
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
    plank("Buried side rail", (-0.647, -0.624, 0.346), (1.11, -1.166, -0.216), 0.133, 0.093, wood, r)
    plank("Sheathing", (-1.53, 0.238, 0.91), (1.531, 0.361, 0.36), 0.417, 0.079, tar, r)
    plank("Side framing", (-2.21, 0.08, 1.077), (1.698, 0.626, 0.28), 0.157, 0.112, wood, r)
    plank("Asphalt lip", (-1.847, -0.38, 1.238), (0.531, 0.214, 0.612), 0.169, 0.068, tar, r)
    plank("Displaced timber", (-0.458, 0.74, 0.893), (1.29, 1.234, 0.541), 0.162, 0.154, wood, r)
    plank("Vertical framing", (0.413, 0.881, 0.307), (1.804, 1.99, 1.45), 0.153, 0.096, wood, r)
    plank("Lost spar", (-1.91, 0.07, 1.24), (-0.693, 1.104, 1.146), 0.142, 0.092, wood, r)
    plank("Side fragments", (0.21, 0.496, 0.291), (1.98, 0.222, 1.069), 0.203, 0.163, wood, r)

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
        plank("Broken wall", wall(-3.8, z), wall(-1.42 + r.uniform(-0.34, 0.52), z), 0.09, 0.228, wood, r)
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
            if up < -0.45 or crust_rng.random() > 0.395 + 0.118 * up:
                continue
            patch = noise.noise(point * 7.052)
            end = a < k or a >= k * (n - 2)
            if patch < 0.023 and not end:
                continue
            for _ in range(crust_rng.randint(2, 9)):
                u = crust_rng.random()
                v = crust_rng.random()
                sample = point + f * min(u, v) + e * max(0, u - v) + g * max(0, v - u)
                size = 0.0017 + crust_rng.random() ** 1.15 * (0.0081 if end else 0.0112)
                deposits.append((sample, (size, size * 0.948, size * 0.91), crust_rng.choice([0, 0, 1, 1, 2])))
    o = mesh(name, verts, faces, iron, True)
    so = o.modifiers.new("Open sheet iron", "SOLIDIFY")
    so.thickness = rad * 0.051
    if quality > 1:
        q = o.modifiers.new("Weathered lips", "BEVEL")
        q.width = 0.0021
        q.segments = 2


def ducts(iron, bed, algae):
    deposits = []
    r = Random(1205)

    def P(a, rad):
        pipe("Rust and flaking seams", a, rad, iron, r, 2.134, deposits)

    # A single torn seam almost level with the bed at left. The large
    # uphill duct is caved in, with an open, uneven lip to catch the light.
    P(
        [
            (-0.488, -1.072, 0.481),
            (-0.619, -0.347, 0.643),
            (-0.922, 0.223, 0.759),
            (-1.62, 1.014, 0.841),
            (-2.63, 1.66, 0.944),
        ],
        0.155,
    )
    P(
        [
            (-1.728, 0.584, 0.638),
            (-0.637, 0.388, 0.861),
            (-0.539, 0.358, 1.072),
            (-0.417, 0.306, 1.524),
            (-0.39, 0.304, 1.609),
            (-0.219, 0.227, 1.677),
            (-0.103, 0.134, 1.722),
            (0.043, -0.151, 1.819),
        ],
        0.136,
    )
    P(
        [
            (-1.86, -0.631, 1.218),
            (-1.423, -0.532, 1.102),
            (-0.482, -0.386, 0.884),
            (0.344, -0.284, 0.718),
            (0.58, -0.219, 0.661),
            (0.803, -0.228, 0.594),
            (1.23, -0.513, 0.188),
            (1.645, -0.856, -0.292),
        ],
        0.087,
    )
    P(
        [
            (0.821, -0.576, -0.286),
            (0.726, 0.083, 0.166),
            (0.692, 0.461, 0.504),
            (1.221, 0.81, 0.74),
            (1.819, 1.098, 0.978),
        ],
        0.117,
    )
    P([(-2.133, -1.39, 0.923), (-0.788, -0.752, 0.52), (0.462, -0.387, 0.116), (0.881, -0.281, -0.132)], 0.105)
    P(
        [
            (-2.16, 0.86, 1.673),
            (-1.747, 0.871, 1.601),
            (-1.661, 0.87, 1.59),
            (-1.119, 0.526, 0.847),
            (-1.12, -0.244, 0.482),
        ],
        0.093,
    )
    for profile, radius in [
        (
            [
                (-1.36, -0.13, 0.861),
                (-0.81, 0.88, 0.896),
                (-0.91, 1.45, 1.001),
                (-1.32, 1.87, 1.464),
                (-1.46, 2.153, 2.06),
            ],
            0.067,
        ),
        (
            [
                (-1.568, 0.595, 1.213),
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
                (0.879, 1.623, 1.148),
                (0.843, 1.761, 1.372),
            ],
            0.076,
        ),
        ([(1.735, -0.349, 0.861), (1.461, 0.513, 0.764), (1.432, 0.897, 0.216), (1.773, 1.038, 0.092)], 0.134),
        ([(0.073, 1.492, 0.237), (-0.574, 1.605, 0.643), (-1.47, 1.561, 1.173), (-1.827, 1.48, 2.014)], 0.083),
        ([(1.438, -0.337, 0.262), (0.778, 0.671, 0.363), (0.163, 1.384, 0.591), (-0.127, 2.211, 0.455)], 0.081),
        ([(-2.067, 0.651, 1.097), (-0.974, 0.816, 0.89), (0.124, 1.224, 0.87), (0.65, 1.65, 0.72)], 0.102),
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
    for i in range(1455):
        x = r.uniform(-0.615, -0.349)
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

    area("Sky piercing water", (-2.97, 0.82, 4.21), (0, 0.26, 0.74), 2.82, (0.281, 0.706, 0.638), 852)
    area("Rim", (0.15, 1.67, 2.238), (-0.342, 0.322, 1.215), 1.081, (0.18, 0.676, 0.607), 135)
    # A broad diving light loses warmth before it reaches the far wall.
    lamp = bpy.data.lights.new("Dive light", "SPOT")
    lamp.energy = 934
    lamp.color = (0.854, 0.89, 0.841)
    lamp.shadow_soft_size = 0.175
    lamp.spot_size = 0.769
    lamp.spot_blend = 0.941
    torch = obj("Diffuse exploration light", lamp)
    for f, u in [(1, 0), (sc.frame_end, 1)]:
        torch.location = (-0.344 - 0.53 * u, -2.521 + 0.49 * u, 2.216 - 0.306 * u)
        torch.rotation_euler = (
            (V((-0.495 + 0.659 * u, 0.06, 0.712 + 0.764 * u)) - torch.location)
            .to_track_quat("-Z", "Y")
            .to_euler()
        )
        torch.keyframe_insert("location", frame=f)
        torch.keyframe_insert("rotation_euler", frame=f)
    area("Glacial bounce", (0.81, -2.811, 2.54), (-0.15, 0.11, 0.5), 1.7, (0.627, 0.915, 0.831), 49)


def camera(sc):
    data = bpy.data.cameras.new("Drift lens")
    cam = obj("Descending", data)
    sc.camera = cam
    data.lens = 27
    data.dof.use_dof = True
    data.dof.aperture_fstop = 0.772
    data.dof.aperture_blades = 9
    for frame, t in [(1, 0), (sc.frame_end, 1)]:
        p = V((0.857 - 0.717 * t, -4.089 + 0.901 * t, 1.533 - 0.461 * t))
        aim = V((-0.148 + 0.087 * t, 0.18, 0.789 + 0.019 * t))
        cam.location = p
        cam.rotation_euler = (aim - p).to_track_quat("-Z", "Y").to_euler()
        data.dof.focus_distance = (p - aim).length - 0.747 + 0.414 * t
        cam.keyframe_insert("location", frame=frame)
        cam.keyframe_insert("rotation_euler", frame=frame)
        data.dof.keyframe_insert("focus_distance", frame=frame)
    for thing in [data, cam]:
        for curve in thing.animation_data.action.fcurves:
            for k in curve.keyframe_points:
                k.interpolation = "LINEAR"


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
    for i in range(12838):
        x = r.uniform(-2.8, 2.8)
        y = r.uniform(-2.8, 2.44)
        z = mantle(x, y)
        size = r.uniform(0.0009, 0.0069) + 0.021 * r.random() ** 6
        stones.append(((x, y, z + 0.0017), (size, size * 0.85, size * 0.56), r.choice([0, 0, 0, 0, 0, 1, 2])))
    for i in range(127):
        x = r.uniform(-1.3, 1.18)
        y = r.uniform(-1.93, -0.13)
        for _ in range(r.randrange(4, 26)):
            dx = x + r.gauss(0, 0.045)
            dy = y + r.gauss(0, 0.039)
            z = mantle(dx, dy)
            size = r.uniform(0.0018, 0.012)
            stones.append(((dx, dy, z + 0.002), (size, size * 0.78, size * 0.36), r.choice([0, 0, 0, 1, 2])))
    scatter("Grit on the glacial till", stones, [silt, tar, algae])


def drift(n):
    r = Random(9251)
    mats = []
    for intensity in [0.076, 0.194, 0.354, 0.646, 1.24]:
        s = Shader("Backlit particles")
        s.set(
            s.output,
            "Surface",
            s.node("Emission", Color=(0.614, 0.823, 0.676, 1), Strength=intensity).outputs[0],
        )
        s.m.cycles.emission_sampling = "NONE"
        mats.append(s.m)
    for layer in range(4):
        flocs = []
        for j in range(1020):
            x = r.uniform(-2.34, 2.34)
            y = r.uniform(-3.078, 2.55)
            z = r.uniform(-0.43, 3.9)
            a = 0.000973 + r.random() ** 3 * 0.00314
            flocs.append(
                ((x, y, z), (a, a * 0.78, a * r.uniform(0.63, 1.55)), r.choice([0, 0, 0, 1, 1, 1, 2, 2, 3, 4]))
            )
        o = scatter("Suspended rock flour", flocs, mats)
        o.visible_shadow = False
        o.visible_diffuse = False
        o.visible_glossy = False
        for f, t in [(1, 0), (n, 0.96)]:
            o.location = (t * (0.035 + 0.018 * layer), -0.04 * t, -t * (0.033 + 0.018 * layer))
            o.keyframe_insert("location", frame=f)
        for fc in o.animation_data.action.fcurves:
            for k in fc.keyframe_points:
                k.interpolation = "LINEAR"


def build(shot):
    if shot != "wreck":
        raise ValueError(shot)
    sc = bpy.context.scene
    bed = silted("Bed")
    tar = silted("Pitch")
    algae = silted("Patina")
    terrain(bed)
    sediments(bed, tar, algae)
    drift(sc.frame_end)
    timbers(tar, silted("Timber"))
    ducts(silted("Iron"), bed, algae)
    illuminate(sc)
    camera(sc)
