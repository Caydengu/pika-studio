"""Rain on the apron. Install once on a fresh copy of the approach scene."""

import random
import sys

import bpy
import bmesh
from pathlib import Path
from mathutils import Vector

from math import sin, cos, pi, exp, sqrt

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scenes"))
try:
    from scenic import Shader, linear
finally:
    sys.path.pop(0)

W = Vector((3.52, -213.25940039, 15.80))


def geo(scene, name, mat, vs, fs, loc=W, smooth=True):
    m = bpy.data.meshes.new(name)
    m.from_pydata(vs, [], fs)
    m.materials.append(mat)
    if smooth:
        m.polygons.foreach_set("use_smooth", [True] * len(fs))
    m.update()
    ob = bpy.data.objects.new(name, m)
    scene.collection.objects.link(ob)
    ob.location = loc
    return ob


def rubber():
    g = Shader("Salt and rubber")
    p = g.node("TexCoord").outputs["Object"]
    x, y, z = g.xyz(p)
    scuff = g.noise(g.vec("MULTIPLY", p, (124, 6, 7)), 1, 3, 0.66, 0.4)
    broad = g.noise(p, 18, 5, 0.58, 0.4)
    stipple = g.noise(p, 430, 2, 0.61)
    fleck = g.noise(p, 128, 3, 0.62, 0.32)
    tooth = g.range(fleck, 0.60, 0.75)
    mud = g.range(g.add(g.mul(broad, 0.72), g.mul(scuff, 0.28)), 0.37, 0.72)
    moist = g.range(g.add(g.mul(stipple, 0.12), g.add(broad, g.mul(tooth, 0.06))), 0.46, 0.61, 1, 0)
    coat = g.mx(moist, g.range(z, 0.005, 0.032, 1, 0.08))
    base = g.mix((0.013, 0.015, 0.017), (0.066, 0.057, 0.046), mud)
    g.set("Base Color", g.mix(base, (0.13, 0.119, 0.097), g.mul(mud, tooth)))
    g.set("Roughness", g.range(g.add(scuff, g.mul(broad, 0.5)), 0.48, 0.98, 0.33, 0.74))
    g.set("Coat Weight", coat)
    g.set("Coat Roughness", g.range(stipple, 0.25, 0.75, 0.078, 0.22))
    g.set("Coat IOR", 1.333)
    b = g.bump(g.add(broad, g.mul(scuff, 0.48)), 0.00182, 0.75)
    c = g.bump(g.add(stipple, g.mul(fleck, 1.5)), 0.00064, 0.68)
    g.feed(c, "Normal", b.outputs[0])
    g.set("Coat Normal", c.outputs[0])
    return g.finish()


def tread(scene):
    # Only the near wheel is within focus. Keep all fittings intact.
    gear = scene.objects["Dawn transport • Undercarriage"]
    mesh = gear.data.copy()
    gear.data = mesh
    slots = {
        i
        for i, m in enumerate(mesh.materials)
        if m.name in ["Transport • Rubber", "Transport • Anti-glare"]
    }
    bm = bmesh.new()
    bm.from_mesh(mesh)
    center = Vector((3.52, 3.18, -2.39))
    f = [
        q
        for q in bm.faces
        if q.material_index in slots and (q.calc_center_median() - center).length < 0.64
    ]
    if len(f) != 1560:
        raise RuntimeError(f"Expected 1560 faces of the near wheel, got {len(f)}")
    bmesh.ops.delete(bm, geom=f, context="FACES")
    bm.to_mesh(mesh)
    bm.free()
    # Rounded shoulder + softened twin drainage grooves and a fine mould seam.
    half = [
        (0, 0.594),
        (0.015, 0.5938),
        (0.017, 0.5935),
        (0.0185, 0.5925),
        (0.022, 0.585),
        (0.023, 0.5838),
        (0.0246, 0.5838),
        (0.026, 0.585),
        (0.028, 0.592),
        (0.029, 0.593),
        (0.031, 0.5933),
        (0.044, 0.5928),
        (0.061, 0.5912),
        (0.075, 0.5888),
        (0.09, 0.584),
        (0.104, 0.5775),
        (0.116, 0.5685),
        (0.127, 0.558),
        (0.137, 0.546),
        (0.146, 0.532),
        (0.154, 0.517),
        (0.158, 0.506),
        (0.159, 0.503),
        (0.1598, 0.502),
        (0.16, 0.500),
        (0.1598, 0.499),
        (0.161, 0.496),
        (0.162, 0.495),
        (0.1622, 0.494),
        (0.162, 0.493),
        (0.163, 0.49),
        (0.165, 0.483),
        (0.169, 0.464),
        (0.172, 0.442),
        (0.174, 0.421),
        (0.1745, 0.412),
        (0.175, 0.4105),
        (0.176, 0.41),
        (0.1765, 0.409),
        (0.1765, 0.408),
        (0.175, 0.407),
        (0.175, 0.383),
        (0.174, 0.372),
        (0.171, 0.352),
        (0.164, 0.321),
        (0.151, 0.29),
        (0.142, 0.278),
        (0.124, 0.256),
    ]
    profile = [(-x, r) for x, r in half[:0:-1]] + half
    # Seat arc in ground plane, flattening by 20 mm and broadening slightly.
    n = 384
    vs = []
    fs = []
    for j, (x, r) in enumerate(profile):
        for i in range(n):
            a = (i / n) * 2 * pi
            y = r * sin(a)
            z = 0.594 - r * cos(a)
            bulge = exp(-(((z - 0.058) / 0.097) ** 2))
            h = z - 0.021 * exp(-((z / 0.111) ** 2))
            z = 0.5 * (h + sqrt(h * h + 0.004**2)) - 0.00037
            vs.append((x * (1 + 0.097 * bulge), y, z))
            k = j * n + i
            u = j * n + (i + 1) % n
            if j:
                fs.append((k - n, u - n, u, k))
    return geo(scene, "Pressed sidewall", rubber(), vs, fs)


# Frame of impact, metres from patch centre, radius in mm
DROPS = [
    (5.44, 0.286, -0.154, 2.8),
    (16.7, 0.335, -0.062, 1.85),
    (32.86, 0.323, -0.234, 3.22),
    (44.13, 0.36, 0.052, 1.82),
]


def watermat():
    g = Shader("Shallow standing water", (0.012, 0.015, 0.017), 0.052)
    p = g.node("TexCoord").outputs["Object"]
    x, y, z = g.xyz(p)
    drift = g.shift(p, (0.08, -0.112, 0))
    roll = g.noise(g.vec("MULTIPLY", drift, (6.1, 23.9, 1)), 1, 3, 0.47, 0.21)
    small = g.noise(g.vec("MULTIPLY", drift, (28.1, 62.8, 1)), 1, 2, 0.5)
    h = g.add(g.mul(roll, 0.00135), g.mul(small, 0.00024))
    clock = g.node("Value").outputs[0]
    for f in [0, 55]:
        clock.default_value = f
        clock.keyframe_insert("default_value", frame=f)
    linear(g.t)
    for frame, u, v, r in DROPS:
        t = g.mul(g.sub(clock, frame), 1 / 24)
        dist = g.node("VectorMath")
        dist.operation = "DISTANCE"
        g.feed(dist, 0, p)
        g.feed(dist, 1, (u, v, 0.003))
        d = dist.outputs["Value"]
        # Two dispersing concentric crests. Wind-driven texture remains on top.
        q = g.sub(d, g.mul(t, 0.286))
        freq = g.math("DIVIDE", 242, g.add(1, g.mul(g.mx(t, 0), 0.41)))
        w = g.math("COSINE", g.mul(q, freq))
        bell = g.mx(g.add(0.012, g.mul(t, 0.044)), 0.009)
        s = g.math("DIVIDE", g.add(q, 0.005), bell)
        falloff = g.math("EXPONENT", g.mul(-1, g.mul(s, s)))
        decay = g.math("DIVIDE", 0.00099 * r, g.add(1, g.mul(g.mx(t, 0), 8.6)))
        strength = g.mul(g.range(t, 0, 0.017), g.range(t, 0.82, 1.37, 1, 0))
        h = g.add(h, g.mul(g.mul(w, falloff), g.mul(decay, strength)))
    # Windblown aggregate emerges through the perimeter of the puddle.
    xn = g.mul(g.sub(x, 0.179), 1 / 0.568)
    yn = g.mul(g.add(y, 0.066), 1 / 0.627)
    edge = g.add(g.mul(xn, xn), g.mul(yn, yn))
    fine = g.noise(p, 78, 2, 0.61, 0.5)
    coarse = g.noise(p, 6.8, 4, 0.63, 0.31)
    breaks = g.add(edge, g.add(g.mul(g.sub(coarse, 0.5), 2.8), g.mul(g.sub(fine, 0.5), 1.19)))
    mask = g.range(breaks, 0.778, 0.842, 1, 0)
    rough = g.range(breaks, 0.17, 0.8, 0.049, 0.189)
    g.set("Roughness", rough)
    g.bump(g.add(h, g.mul(fine, g.range(breaks, 0.32, 0.9, 0, 0.0016))), 1, 1)
    g.set("IOR", 1.333)
    mx = g.node("MixShader")
    g.feed(mx, 0, mask)
    g.feed(mx, 1, g.node("BsdfTransparent").outputs[0])
    g.feed(mx, 2, g.bs.outputs[0])
    g.feed(g.out, "Surface", mx.outputs[0])
    return g.finish()


def pool(scene):
    return geo(
        scene,
        "Rainwater",
        watermat(),
        [(-1, -1, 0.003), (1, -1, 0.003), (1, 1, 0.003), (-1, 1, 0.003)],
        [(0, 1, 2, 3)],
    )


def glass():
    g = Shader("Runoff", (0.861, 0.905, 0.922), 0.028)
    g.set("Transmission Weight", 1)
    g.set("IOR", 1.333)
    return g.finish()


def sph(vs, fs, centre, rx, ry, rz, n=8):
    m = n // 2
    start = len(vs)
    for j in range(m + 1):
        a = pi * j / m
        for k in range(n):
            b = k * 2 * pi / n
            vs.append(
                (
                    centre[0] + rx * sin(a) * cos(b),
                    centre[1] + ry * sin(a) * sin(b),
                    centre[2] + rz * cos(a),
                )
            )
            if j:
                left = start + j * n + k
                u = start + j * n + (k + 1) % n
                fs.append((u - n, left - n, left, u))


def beads(scene, tire, mat):
    rnd = random.Random(43813)
    vs = []
    fs = []
    # Use tyre surface queries so beads stay seated on the deformed shoulder.
    bpy.context.view_layer.update()
    dep = bpy.context.evaluated_depsgraph_get()
    ref = tire.evaluated_get(dep)
    for i in range(4700):
        p = Vector(
            (
                rnd.uniform(0.04, 0.24),
                rnd.uniform(-0.482, 0.31),
                rnd.uniform(0.005, 0.457),
            )
        )
        hit, q, n, idx = ref.closest_point_on_mesh(p)
        if not hit or (q - p).length > 0.079 or q.z < 0.002:
            continue
        rad = 0.00037 + 0.00212 * rnd.random() ** 4
        sph(
            vs,
            fs,
            q - n * rad * 0.29,
            rad * 0.89,
            rad * 0.95,
            rad * (1 + rnd.uniform(0, 0.52)),
            10,
        )
    geo(scene, "Beads", mat, vs, fs)


def impacts(scene, mat):
    rnd = random.Random(10664)

    def ball(u, v, frame, r, vx, vy, vz, fall):
        vs = []
        fs = []
        sph(vs, fs, (0, 0, 0), r, r, r * 1.06, 12)
        o = geo(scene, "Drip" if fall else "Splash", mat, vs, fs)
        for k in range(-4, 3) if fall else range(-1, 13):
            t = k / 24
            h = 0.003 + vz * t - 4.905 * t * t
            o.location = W + Vector((u + vx * t, v + vy * t, h))
            o.keyframe_insert("location", frame=frame + k)
            scale = 0 if (fall and (k > 0 or k <= -4) or not fall and k < 0 or h < 0) else 1
            o.scale = (scale,) * 3
            o.keyframe_insert("scale", frame=frame + k)
        linear(o)

    for f, u, v, r in DROPS:
        ball(u, v, f, r * 0.001, 0.215, -0.33, -4.8, True)
        for i in range(int(5 * r)):
            a = 2 * pi * rnd.random()
            sp = rnd.uniform(0.19, 0.66)
            ball(
                u,
                v,
                f,
                r * 0.001 * rnd.uniform(0.135, 0.395),
                cos(a) * sp,
                sin(a) * sp,
                rnd.uniform(0.24, 0.83),
                False,
            )


def bounce(scene, tire, val=93):
    m = bpy.data.lights.new("Sky return", "AREA")
    m.energy = val
    m.shape = "RECTANGLE"
    m.size = 1.2
    m.size_y = 0.57
    m.color = (0.642, 0.818, 1)
    ob = bpy.data.objects.new(m.name, m)
    scene.collection.objects.link(ob)
    # Keep the cool fill off the wing and the apron in the wider cameras.
    receivers = bpy.data.collections.new("Rain | light on rubber")
    receivers.objects.link(tire)
    ob.light_linking.receiver_collection = receivers
    ob.location = W + Vector((-0.8, -1.44, 0.54))
    ob.rotation_euler = (W + Vector((0, 0, 0.195)) - ob.location).to_track_quat("-Z", "Y").to_euler()


def embellish(scene):
    import portraits
    import rain_light
    import near_sea

    portraits.refine(scene)
    near_sea.refine(scene)
    tire = tread(scene)
    pool(scene)
    mat = glass()
    beads(scene, tire, mat)
    impacts(scene, mat)
    bounce(scene, tire)
    rain_light.refine(scene)
