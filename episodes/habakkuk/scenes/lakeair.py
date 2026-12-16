"""Aerial match from the proposed flight deck to the Patricia Lake test structure.

The empty skiff is a scale cue. Its placement, the shoreline and the surface
finishes are imagined. The roof and structure are from the summer scene.
"""

from itertools import pairwise
from math import atan2, cos, pi, sin, sqrt
from random import Random

import bpy
import numpy as np
import patricia as lake
from mathutils import Matrix
from mathutils import Vector as V

X = V((cos(-0.423), sin(-0.423), 0))
Y = V((-X.y, X.x, 0))
Z = V((0, 0, 1))


def camera(sc):
    d = bpy.data.cameras.new("Above the test model")
    d.sensor_fit = "VERTICAL"
    d.sensor_height = 36
    d.lens = 56
    d.clip_end = 1400
    cam = lake.link("Rise from the roof", d)
    sc.camera = cam
    cam.rotation_mode = "QUATERNION"
    f = d.lens / 36
    # Match normalized endpoints in a 9:16 picture, screen y measured down.
    a, b = (0.291, 0.121), (0.719, 0.578)
    dx = (b[0] - a[0]) * 9 / 16
    dy = b[1] - a[1]
    roll = atan2(dx, dy)
    length = sqrt(dx * dx + dy * dy)
    tilt0 = 0.459

    h = 9.48
    half = f * h * cos(tilt0) / length
    near = half + sqrt(half * half + (h * sin(tilt0)) ** 2)
    offset = f * h * cos(tilt0) / (near + h * sin(tilt0))
    sx = (0.5 - a[0]) * 9 / 16 - offset * sin(roll)
    sy = a[1] - 0.5 + offset * cos(roll)
    for t in np.linspace(0, 1, 23):
        u = 0.72 * t + 0.28 * t * t
        zoom = 1 + 0.896 * u
        angle = tilt0 + 0.537 * u
        arc = 0.133 * u
        orient = roll - 0.129 * u
        x = X * cos(arc) + Y * sin(arc)
        y = Y * cos(arc) - X * sin(arc)
        z = Z * cos(angle) - y * sin(angle)
        up = Z * sin(angle) + y * cos(angle)
        basis = Matrix(
            [x * cos(orient) - up * sin(orient), x * sin(orient) + up * cos(orient), z]
        ).transposed()
        cam.location = V((0.006, 0, 4.372)) + z * near * zoom
        cam.rotation_quaternion = basis.to_quaternion()
        d.shift_x = sx * (1 - u) + 0.041 * u
        d.shift_y = sy * (1 - u) - 0.074 * u
        fr = 1 + t * (sc.frame_end - 1)
        cam.keyframe_insert("location", frame=fr)
        cam.keyframe_insert("rotation_quaternion", frame=fr)
        d.keyframe_insert("shift_x", frame=fr)
        d.keyframe_insert("shift_y", frame=fr)
    lake.linear(cam)
    lake.linear(d)


def contacts(g, t, flicker, wind):
    """Small decaying disturbances at the tender, booms and walls. Distances in metres."""
    m, r = g.math, g.range
    add, sub, mul = (
        (lambda a, b: m("ADD", a, b)),
        (lambda a, b: m("SUBTRACT", a, b)),
        (lambda a, b: m("MULTIPLY", a, b)),
    )

    def local(name):
        ref = g.node("TexCoord")
        ref.object = bpy.data.objects[name]
        return g.xyz(ref.outputs["Object"])[:2]

    def radial(x, y):
        return m("SQRT", add(mul(x, x), mul(y, y)))

    def falloff(d, far):
        return m("POWER", r(d, 0, far, 1, 0), 1.61)

    def crest(d, length, phase):
        k = 2 * pi / length
        # Outward phase speed is set by the deep-water dispersion relation.
        return m("SINE", add(phase, sub(mul(k, d), mul(sqrt(9.81 * k), t))))

    # Local coordinates keep each disturbance on its moving source.
    x, y = local("The test model")

    def box(a, b):
        dx = m("MAXIMUM", a, 0)
        dy = m("MAXIMUM", b, 0)
        return radial(dx, dy)

    wall = box(sub(m("ABSOLUTE", x), 4.64), sub(m("ABSOLUTE", y), 9.15))
    center = sub(y, r(x, 4.53, 14.33, 0.112, 0.265))
    floats = m("MINIMUM", sub(m("ABSOLUTE", add(center, 6.731)), 0.299), m("ABSOLUTE", sub(center, 3.9)))
    rail = box(sub(m("ABSOLUTE", sub(x, 9.43)), 4.98), sub(floats, 0.145))
    x, y = local("Lake tender")
    # Rounded transom and narrowing waterline. The painter is clear of the water.
    s = r(y, -2.06, 2.058)
    transom = sub(1, mul(0.378, m("POWER", m("MAXIMUM", 0, sub(1, mul(2.47, s))), 2)))
    bow = sub(1, m("POWER", r(s, 0.36, 1.0), 2.14))
    beam = add(0.012, mul(0.572, mul(bow, transom)))
    boat = box(sub(m("ABSOLUTE", x), beam), sub(m("ABSOLUTE", add(y, 0.124)), 1.923))
    wood = m("MINIMUM", rail, wall)
    spatter = r(flicker, 0.181, 0.787, -0.073, 0.073)
    unsteady = r(wind, 0.213, 0.718, -0.116, 0.113)
    change = add(spatter, unsteady)
    waves = 0.0
    touch = 0.0
    glint = 0.0
    for index, (d, reach, period, depth) in enumerate(
        ((boat, 1.44, 0.296, 0.054), (wood, 1.16, 0.273, 0.048))
    ):
        mod = add(d, mul(change, add(0.357, mul(1.37, d))))
        primary = crest(mod, period, index * 1.75)
        secondary = crest(add(mod, mul(0.67, spatter)), period * 0.622, index + 0.764)
        current = mul(add(primary, mul(secondary, 0.395)), falloff(d, reach))
        shape = mul(current, r(flicker, 0.151, 0.712, 0.13, 1.144))
        waves = add(waves, mul(depth, shape))
        touch = add(touch, falloff(add(d, spatter), 0.395))
        glint = add(glint, r(shape, 0.109, 0.848))
    return waves, touch, glint


def water(sc):
    g = lake.Graph("Shallow green • reflected cloud", (0.001, 0.017, 0.018), 0.061)
    g.feed(g.bs, "IOR", 1.335)
    p = g.node("NewGeometry").outputs["Position"]
    tm = g.node("Value")
    lake.keys(
        tm.outputs[0],
        "default_value",
        [0, (sc.frame_end - 1) * sc.render.fps_base / sc.render.fps],
        sc.frame_end,
    )
    lake.linear(g.t)
    t = tm.outputs[0]

    def move(v, s):
        return g.vec("MULTIPLY", g.vec("ADD", p, g.vec("MULTIPLY", t, v)), s)

    wind = g.noise(move((0.189, 0.121, 0.056), (0.309, 0.183, 0.15)), 1, 4, 0.613, 0.46)
    flashes = g.noise(move((-0.061, 0.106, 0.015), (3.027, 5.401, 1)), 1, 2, 0.477, 0.205)
    swells = g.noise(move((0.103, -0.169, 0.052), (0.912, 1.451, 1)), 1, 2, 0.417, 0.401)
    heave = g.noise(move((-0.077, -0.283, 0.015), (0.239, 0.493, 0.062)), 1, 2, 0.41, 0.478)
    pattern = g.math(
        "ADD",
        g.math("MULTIPLY", heave, 0.766),
        g.math("ADD", swells, g.math("MULTIPLY", flashes, 0.333)),
    )
    m = g.math
    waves, touch, glint = contacts(g, t, flashes, wind)
    crossed = g.noise(move((-0.117, 0.164, 0.061), (6.118, 3.1, 1)), 1, 2, 0.419, 0.18)
    pattern = m("ADD", m("MULTIPLY", pattern, 0.817), m("MULTIPLY", crossed, 0.217))
    bump = g.bump(m("ADD", pattern, waves), 0.109, 1)
    g.feed(bump, "Strength", g.range(wind, 0.171, 0.699, 0.486, 1.0))
    floor = g.noise(p, 0.099, 6, 0.625, 0.61)
    deep = g.mix((0.0007, 0.014, 0.021), (0.006, 0.048, 0.041), g.range(floor, 0.244, 0.734))
    x, y, _ = g.xyz(p)
    u = g.math("ADD", g.math("MULTIPLY", x, X.x), g.math("MULTIPLY", y, X.y))

    shelf = g.math("ADD", u, g.range(floor, 0.26, 0.751, -5.85, 5.86))
    shallow = g.range(shelf, 4.725, 23.288)
    gravel = g.noise(p, 1.34, 5, 0.635, 0.401)
    shoal = g.mix((0.008, 0.049, 0.04), (0.081, 0.153, 0.109), g.range(gravel, 0.281, 0.752))
    deep = g.mix(deep, shoal, shallow)
    # Depth tint and broken light reach under the hull. Ripples reflect the sky.
    chop = g.range(swells, 0.23, 0.743, 0.705, 1.271)
    deep = g.mix(deep, chop, 1, "MULTIPLY")
    deep = g.mix(deep, (0.00072, 0.0037, 0.0049), g.range(touch, 0.038, 1.0, 0, 0.81))
    deep = g.mix(deep, (0.154, 0.245, 0.211), m("MULTIPLY", glint, 0.102))
    g.feed(g.bs, "Base Color", deep)
    g.feed(g.bs, "Emission Color", deep)
    g.feed(g.bs, "Emission Strength", 0.263)
    lake.floodwater(sc, g.finish())


def zinc(level):
    # Close views reveal the clouded zinc surface and shallow beads of moisture.
    # Preserve the actual sheet edges and overlapped seams of the lower shot.
    g = lake.Graph("Scuffed zinc • " + str(level))
    p = g.node("TexCoord").outputs["Object"]
    op = g.math

    surface = g.noise(p, 1.68, 5, 0.713, 0.675)
    flux = g.noise(g.vec("MULTIPLY", p, (0.495, 9.788, 0.428)), 1.33, 6, 0.654, 0.33)
    acid = g.noise(g.vec("MULTIPLY", p, (0.573, 1.417, 0.469)), 0.811, 6, 0.646, 0.448)
    oxide = op("ADD", op("MULTIPLY", flux, 0.85), surface)
    fine = g.noise(p, 47, 5, 0.649, 0.481)
    grains = g.node("TexVoronoi")
    g.feed(grains, "Vector", p)
    g.feed(grains, "Scale", 89)
    facet = g.xyz(grains.outputs["Color"])[0]
    stain = g.range
    scale = [0.632, 0.771, 0.846, 0.932, 1.135][level]
    hue = g.mix((0.078, 0.107, 0.115), (0.336, 0.328, 0.302), stain(acid, 0.252, 0.766))
    tint = g.mix(hue, (0.133, 0.045, 0.014), stain(oxide, 0.995, 1.316, 0, 0.873))
    runs = op("ADD", flux, op("MULTIPLY", fine, 0.544))
    tint = g.mix(tint, (0.043, 0.049, 0.039), stain(runs, 0.829, 0.979, 0, 0.766))
    mottled = g.mix(tint, stain(facet, 0.15, 0.926, 0.793, 1.292), 1, "MULTIPLY")
    wet = op(
        "ADD",
        op("MULTIPLY", acid, 0.486),
        op("ADD", op("MULTIPLY", surface, 0.83), op("MULTIPLY", fine, 0.399)),
    )
    g.feed(g.bs, "Base Color", g.mix(mottled, (scale, scale, scale), 1, "MULTIPLY"))
    g.feed(g.bs, "Metallic", stain(oxide, 0.74, 1.112, 0.598, 0.139))
    g.feed(g.bs, "Roughness", stain(wet, 0.743, 1.003, 0.197, 0.713))
    g.feed(g.bs, "Coat Weight", stain(oxide, 0.694, 1.074, 0.207, 0.021))
    g.feed(g.bs, "Coat Roughness", 0.241)
    dent = op("ADD", flux, op("MULTIPLY", surface, 0.832))
    g.bump(op("ADD", dent, op("MULTIPLY", fine, 0.39)), 0.012, 0.582)
    return g.finish()


def roof():
    ob = bpy.data.objects["Rolled sheets"]
    m = ob.data.materials
    for i, mat in enumerate(m):
        if mat.name.startswith("Pressed zinc"):
            m[i] = zinc(int(mat.name[-1]))
    b = lake.Batch()
    wet = lake.basic("Ridge plate", (0.112, 0.122, 0.127), 0.429, 0.712)
    nail = lake.basic("Cap nails", (0.071, 0.055, 0.041), 0.266, 0.807)
    for y in np.linspace(-9.42, 9.293, 11):
        b.rod((0, y, 4.409), (0, y + 0.122, 4.409), 0.085, wet, n=16)
        for u in (-1, 1):
            b.rod((u * 0.064, y + 0.056, 4.437), (u * 0.098, y + 0.056, 4.461), 0.024, nail, n=6)
    b.obj("Ridge • lapped collar", 0.002).parent = bpy.data.objects["The test model"]


def boatwood(name, col):
    g = lake.Graph(name)
    p = g.node("TexCoord").outputs["Object"]
    q = g.noise(g.vec("MULTIPLY", p, (54, 1.48, 28)), 1, 4, 0.62, 0.25)
    a = g.noise(p, 3.41, 4, 0.58, 0.193)
    base = g.mix(tuple(x * 0.426 for x in col), tuple(x * 1.548 for x in col), g.range(q, 0.267, 0.742))
    g.feed(g.bs, "Base Color", g.mix(base, (0.045, 0.029, 0.013), g.range(a, 0.579, 0.698, 0, 0.713)))
    g.bump(q, 0.0058, 0.561)
    return g.finish()


def skiff(sc):
    """A small unoccupied wooden boat as a familiar scale cue. Illustrative prop."""
    b = lake.Batch()
    bone = lake.basic("Paint • broken white", (0.627, 0.541, 0.365), 0.561)
    green = lake.basic("Paint • fir oil", (0.021, 0.055, 0.046), 0.488)
    wale = boatwood("Boat • oiled oak", (0.381, 0.183, 0.062))
    bench = boatwood("Boat • boards", (0.517, 0.31, 0.149))
    sole = boatwood("Boat • wet floorboards", (0.16, 0.072, 0.026))
    metal = lake.basic("Boat • old brass", (0.248, 0.154, 0.066), 0.37, 0.767)
    rope = lake.basic("Boat • sisal", (0.309, 0.223, 0.123))

    def hull(side, u, v):
        # Transom, hollow waterlines and a slight upward sheer toward the stem.
        y = (u - 0.5) * 4.118
        beam = 0.741 * (1 - 0.378 * max(0, 1 - u * 2.47) ** 2) * (1 - max(0, (u - 0.36) / 0.64) ** 2.14)
        w = 0.012 + beam * (0.477 + 0.523 * v**0.635)
        z = -0.189 + 0.491 * v + 0.19 * (u - 0.35) ** 2 + 0.147 * u**6
        return V((side * w, y + 0.194 * (v - 1) * u**5, z))

    for s in (-1, 1):
        for j in range(7):
            v = j / 7
            for a, c in pairwise(np.linspace(0, 1, 37)):
                p, q, r, t = hull(s, a, v), hull(s, c, v), hull(s, c, v + 1 / 7), hull(s, a, v + 1 / 7)
                if j:
                    p.x += s * 0.013
                    q.x += s * 0.013
                b.add([p, q, r, t], [(0, 1, 2, 3)], green if j < 5 else bone)
        for v, rad, mat in [(1, 0.037, wale), (0.916, 0.021, bone), (0.721, 0.012, wale)]:
            b.line([hull(s, u, v) for u in np.linspace(0, 1, 31)], rad, mat)
        for y in np.linspace(0.047, 0.913, 13):
            b.line([hull(s, y, v) - V((s * 0.036, 0, 0)) for v in np.linspace(0, 1, 6)], 0.018, sole)
        b.rod((s * 0.704, -0.261, 0.297), (s * 0.704, -0.261, 0.404), 0.016, metal)
        b.rod((s * 0.663, -0.261, 0.407), (s * 0.756, -0.261, 0.407), 0.018, metal)
    b.add([hull(s, 0, v) for s, v in [(-1, 0), (1, 0), (1, 1), (-1, 1)]], [(0, 1, 2, 3)], wale)
    b.rod(hull(1, 0, 1), hull(-1, 0, 1), 0.039, bone)
    # A dry timber sole covers the reflected water beneath the tender.
    for a, c in pairwise(np.linspace(0.015, 0.992, 34)):
        for u in (-1, 1):
            p = hull(u, a, 0.411)
            q = hull(u, c, 0.411)
            b.add([p, q, V((0, q.y, 0.054)), V((0, p.y, 0.054))], [(0, 1, 2, 3)], sole)
    for x in np.linspace(-0.287, 0.287, 7):
        b.box((x, -0.296, 0.072), (0.089, 3.324 - 0.647 * abs(x), 0.045), sole)
    for u, h in [(0.097, 0.221), (0.402, 0.208), (0.685, 0.226), (0.92, 0.298)]:
        w = hull(1, u, 0.76).x
        b.box((0, (u - 0.5) * 4.118, h), (w * 2, 0.269, 0.055), bench)
        for x in (-w + 0.069, w - 0.069):
            b.rod((x, (u - 0.5) * 4.118, h + 0.024), (x, (u - 0.5) * 4.118, h + 0.035), 0.024, metal)
    for i in (-1, 1):
        x = 0.182 * i
        b.rod((x - 0.144, -1.039, 0.282), (x + 0.148, 0.82, 0.283), 0.025, wale, 0.037, 9)
        b.box((x + 0.181, 1.019, 0.285), (0.139, 0.491, 0.042), bench, (0, 0.061, -0.154))
    for j in range(4):
        b.line(
            [
                (0.02 + 0.144 * cos(t), 1.613 + 0.18 * sin(t), 0.35 + 0.017 * j)
                for t in np.linspace(0, 2 * pi, 23)
            ],
            0.011,
            rope,
        )
    # Keep the painter secured at the corner as the tender drifts.
    end = V((-1.473, 7.346, 1.41))
    b.line(
        [(0, 2.01, 0.458), (-0.289, 3.003, 0.23), (-0.662, 4.438, 0.217), (-1.021, 5.752, 0.595), end],
        0.012,
        rope,
    )
    ob = b.obj("Lake tender", 0.004)
    times = np.linspace(0, (sc.frame_end - 1) * sc.render.fps_base / sc.render.fps, 12)
    angles = [
        (0.009 * sin(t * 2.51), 0.021 * sin(t * 2.96), pi - 0.364 + 0.019 * cos(t * 1.28)) for t in times
    ]
    origin = X * (-4.81) + Y * (-9.219) + Z * 1.431
    positions = [
        origin - Matrix.Rotation(a[2], 3, "Z") @ end + Z * (0.013 * cos(t * 2.54))
        for t, a in zip(times, angles)
    ]
    lake.keys(ob, "location", positions, sc.frame_end)
    lake.keys(ob, "rotation_euler", angles, sc.frame_end)
    lake.linear(ob)
    lake.light(
        "Tender • open skylight",
        "AREA",
        -X * 10 - Y * 1 + Z * 6,
        497,
        (0.89, 0.936, 1),
        X * 0.438 - Z,
        6.4,
    ).visible_glossy = False


def banks():
    rng = Random(873)
    # Shore at the side of the boom. Keep the model in open water.
    u, v = np.meshgrid(np.linspace(13, 64, 234, dtype="f"), np.linspace(-76, 76, 508, dtype="f"))
    coast = (
        20.84
        + 2.701 * np.sin(v * 0.117)
        - 2.4 * np.cos(v * 0.057)
        + 1.94 * lake.noise2(u / 12, v / 6.7, 24)
    )
    z = (
        (u - coast) * 0.214
        + 0.328 * lake.noise2(u / 3, v / 3, 811)
        + 0.128 * lake.noise2(u / 0.966, v / 1.35, 11)
        + 0.057 * lake.noise2(u / 0.471, v / 0.363, 22)
    )
    x = u * X.x + v * Y.x
    y = u * X.y + v * Y.y
    lake.grid("Shore beside the test site", x, y, z, lake.shore_mat())
    rock = lake.rock_types(rng)
    pos = []
    size = []
    angles = []
    for j, i in zip(*np.nonzero((z > -0.244) & (z < 1.091))):
        if rng.random() > 0.396:
            continue
        rad = 0.114 + 0.556 * rng.random() ** 2.28
        if rng.random() < 0.033:
            rad *= 2.5
        pos.append(
            (
                x[j, i] + rng.uniform(-0.212, 0.211),
                y[j, i] + rng.uniform(-0.197, 0.255),
                z[j, i] - 0.106 * rad,
            )
        )
        size.append((rad, rad * rng.uniform(0.814, 1.214), rad * rng.uniform(0.463, 0.884)))
        angles.append(tuple(rng.uniform(-1, 1) for _ in range(3)))
    lake.scatter("Cobbles", rock, pos, size, angles)
    pine = [
        lake.basic(name, col, 0.912)
        for name, col in [
            ("Bark", (0.098, 0.062, 0.03)),
            ("Dark needles", (0.008, 0.019, 0.011)),
            ("Spruce", (0.021, 0.043, 0.022)),
            ("Tips", (0.072, 0.091, 0.035)),
        ]
    ]
    shapes = [lake.pine_mesh(f"Spruce {k}", k * 1941 + 31, pine, True) for k in range(6)]
    pos = []
    size = []
    angles = []
    for i in range(1607):
        j = rng.randrange(z.shape[0])
        k = rng.randrange(z.shape[1])
        if z[j, k] < 0.54:
            continue
        h = rng.uniform(4.11, 17.65) * min(1, z[j, k] * 0.835)
        if abs(v[j, k]) < 8 and h > 9:
            h *= 0.492
        pos.append((x[j, k], y[j, k], z[j, k] - 0.465))
        size.append((h * rng.uniform(0.945, 1.291), h, h * rng.uniform(0.858, 1.205)))
        angles.append((rng.gauss(0, 0.065), rng.gauss(0, 0.057), rng.uniform(-pi, pi)))
    lake.scatter("Spruce along the bank", shapes, pos, size, angles)


def build(shot):
    if shot != "match":
        raise ValueError(shot)
    sc = bpy.context.scene
    lake.sky(sc)
    lake.boathouse(sc)
    roof()
    skiff(sc)
    water(sc)
    camera(sc)
    # Wet hemp detail under the eaves.
    rig = bpy.data.objects["Lines to shore"].data.materials
    for i, m in enumerate(rig):
        if m.name == "Hemp":
            rig[i] = lake.basic("Damp hemp", (0.083, 0.061, 0.039), 0.792)

    banks()
    bpy.data.objects["Lake fill"].visible_glossy = False
    lake.light(
        "Skylight on the shore", "AREA", X * 29 + Z * 32, 10062, (0.42, 0.637, 0.988), -Z, 42
    ).visible_glossy = False
