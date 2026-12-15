"""Original period-inspired civilian tramp steamer, in metres.
No external files or operator context required. Static geometry is shared
between calls. Local +Y points forward. Z=0 is the loaded waterline.
"""

import itertools
from math import cos, pi, sin
from random import Random

import bpy
from mathutils import Vector

FUNNEL_OUTLET = (0.0, -6.5, 16.8)
_MESH = "UT.CivilSteamer.110"
TAU = 2 * pi


def build_steamer(name="Merchant"):
    root = bpy.data.objects.new(name, None)
    root.empty_display_type = "PLAIN_AXES"
    root.empty_display_size = 3
    bpy.context.collection.objects.link(root)
    mesh = bpy.data.meshes.get(_MESH)
    if not mesh:
        mesh = _construct()
    body = bpy.data.objects.new(name + " • hull and fittings", mesh)
    bpy.context.collection.objects.link(body)
    body.parent = root
    root["funnel_outlet"] = list(FUNNEL_OUTLET)
    return root


def _weathered_plates(mat, red=False):
    """Track the paint with the moving hull. Keep its first colour ramp for the fleet tints."""
    tree = mat.node_tree
    bs = tree.nodes["Principled BSDF"]
    coord = next(n for n in tree.nodes if n.type == "TEX_COORD").outputs["Object"]
    paint = next(n for n in tree.nodes if n.type == "VALTORGB").outputs[0]

    def node(kind):
        return tree.nodes.new("ShaderNode" + kind)

    def feed(n, k, v):
        if hasattr(v, "node"):
            tree.links.new(v, n.inputs[k])
        else:
            n.inputs[k].default_value = v

    def math(op, a, b=0, clamp=False):
        n = node("Math")
        n.operation = op
        n.use_clamp = clamp
        feed(n, 0, a)
        feed(n, 1, b)
        return n.outputs[0]

    def add(a, b):
        return math("ADD", a, b)

    def mul(a, b):
        return math("MULTIPLY", a, b)

    def norm(a, lo, hi):
        return math("MULTIPLY", math("SUBTRACT", a, lo), 1 / (hi - lo), True)

    def noise(scale, detail=4, distortion=0.0):
        v = node("VectorMath")
        v.operation = "MULTIPLY"
        feed(v, 0, coord)
        feed(v, 1, scale)
        n = node("TexNoise")
        feed(n, "Vector", v.outputs[0])
        feed(n, "Scale", 1)
        feed(n, "Detail", detail)
        feed(n, "Roughness", 0.61)
        feed(n, "Distortion", distortion)
        return n.outputs["Fac"]

    def mix(a, b, f, mode="MIX"):
        n = node("MixRGB")
        n.blend_type = mode
        feed(n, 0, f)
        feed(n, 1, a)
        feed(n, 2, b)
        return n.outputs[0]

    xyz = node("SeparateXYZ")
    feed(xyz, 0, coord)
    x, y, z = xyz.outputs
    # A rolling reflection on plate overlaps. Successive strakes are staggered.
    sheer = mul(0.000014, math("POWER", math("ABSOLUTE", y), 2.82))
    h = add(z, mul(sheer, -1))
    u = add(y, mul(0.57, math("ABSOLUTE", x)))
    row = mul(h, 0.752)
    col = add(mul(u, 0.159), mul(0.462, math("FLOOR", row)))
    p = node("CombineXYZ")
    feed(p, 0, math("FLOOR", col))
    feed(p, 1, math("FLOOR", row))
    random = node("TexWhiteNoise")
    feed(random, "Vector", p.outputs[0])
    panel = random.outputs[0]
    grain = noise((6.0, 5.0, 5.0), 3)
    leaf = noise((1.61, 1.32, 1.64), 5, 0.35)
    rain = noise((2.2, 2.85, 0.18), 4, 0.11)
    runs = noise((0.69, 0.68, 0.093), 4)
    patch = add(mul(0.75, leaf), mul(0.25, grain))
    pooled = norm(add(z, mul(1.37, patch)), 2.6, 0.64)
    # Eroded antifouling, a black slick of water and mineral deposits left above it.
    margin = norm(add(z, mul(1.63, patch)), 1.53, 0.95)
    barnacle = mul(margin, norm(patch, 0.49, 0.62))
    runoff = add(add(mul(0.46, rain), mul(0.37, runs)), mul(0.17, grain))
    runoff = add(runoff, mul(0.062, norm(z, 1.3, 5.3)))
    bloom = norm(runoff, 0.545, 0.711)
    peel = norm(add(mul(0.55, patch), mul(0.45, runoff)), 0.596, 0.661)
    body = mix(paint, add(0.66, mul(0.64, panel)), 1, "MULTIPLY")
    body = mix(body, (0.18, 0.23, 0.224, 1), mul(0.17, norm(rain, 0.46, 0.68)))
    body = mix(body, (0.011, 0.012, 0.011, 1), mul(0.67, bloom))
    oxide = mix((0.065, 0.02, 0.008, 1), (0.265, 0.096, 0.042, 1), norm(grain, 0.36, 0.64))
    body = mix(body, oxide, math("MAXIMUM", peel, mul(0.54, bloom)))
    body = mix(body, (0.009, 0.019, 0.016, 1), mul(0.31 if red else 0.695, pooled))
    body = mix(body, (0.192, 0.161, 0.093, 1), mul(0.21, barnacle))
    # Soft rolled plate joints. The bump includes shallow dish across panel centres.
    seam = norm(math("FRACT", row), 0.939, 1)
    butt = norm(math("FRACT", col), 0.989, 1)
    ridge = add(mul(0.124, butt), mul(0.23, seam))
    relief = add(add(mul(0.068, grain), mul(0.34, leaf)), add(ridge, mul(-0.14, peel)))
    dark = norm(ridge, 0.01, 0.41)
    body = mix(body, (0.009, 0.01, 0.012, 1), mul(0.52, dark))
    feed(bs, "Base Color", body)
    feed(bs, "Roughness", add(add(0.263, mul(0.29, rain)), add(mul(-0.207, pooled), mul(0.21, peel))))
    feed(bs, "Coat Weight", add(0.123, mul(0.47, pooled)))
    feed(bs, "Coat Roughness", add(0.13, mul(0.12, rain)))
    bump = next(n for n in tree.nodes if n.type == "BUMP")
    feed(bump, "Distance", 0.046)
    feed(bump, "Strength", 0.78)
    feed(bump, "Height", relief)


def _construct():
    verts, faces, ids, smooth, mats = [], [], [], [], []
    rnd = Random(1712)

    def mat(label, rgb, rough=0.63, metal=0.08, weather=0, emit=0):
        m = bpy.data.materials.new("Merchant • " + label)
        m.use_nodes = True
        m.diffuse_color = (*rgb, 1)
        nt = m.node_tree
        b = nt.nodes.get("Principled BSDF")
        b.inputs["Base Color"].default_value = (*rgb, 1)
        b.inputs["Roughness"].default_value = rough
        b.inputs["Metallic"].default_value = metal
        if emit:
            b.inputs["Emission Color"].default_value = (*rgb, 1)
            b.inputs["Emission Strength"].default_value = emit
        if weather:
            tex = nt.nodes.new("ShaderNodeTexCoord")
            n = nt.nodes.new("ShaderNodeTexNoise")
            n.inputs["Scale"].default_value = weather
            n.inputs["Detail"].default_value = 5
            n.inputs["Roughness"].default_value = 0.74
            ramp = nt.nodes.new("ShaderNodeValToRGB")
            for e, k, p in zip(ramp.color_ramp.elements, (0.43, 1.19), (0.27, 0.69)):
                e.position = p
                e.color = (*(v * k for v in rgb), 1)
            bump = nt.nodes.new("ShaderNodeBump")
            bump.inputs["Strength"].default_value = 0.22
            bump.inputs["Distance"].default_value = 0.025
            nt.links.new(tex.outputs["Object"], n.inputs["Vector"])
            nt.links.new(n.outputs["Fac"], ramp.inputs[0])
            nt.links.new(ramp.outputs[0], b.inputs["Base Color"])
            nt.links.new(n.outputs["Fac"], bump.inputs["Height"])
            nt.links.new(bump.outputs[0], b.inputs["Normal"])
        mats.append(m)
        return len(mats) - 1

    hull = mat("coal blue paint", (0.062, 0.085, 0.098), 0.52, 0.22, 0.53)
    shoe = mat("red oxide", (0.132, 0.035, 0.019), 0.64, 0.21, 1.2)
    _weathered_plates(mats[hull])
    _weathered_plates(mats[shoe], True)
    tar = mat("tar", (0.014, 0.019, 0.022), 0.64)
    iron = mat("wet iron", (0.079, 0.096, 0.094), 0.45, 0.42, 2.4)
    grey = mat("salt paint", (0.352, 0.365, 0.348), 0.61, 0.12, 1.28)
    cream = mat("warm ivory", (0.645, 0.59, 0.454), 0.58, 0.13, 1.7)
    ochre = mat("yellow ochre", (0.413, 0.208, 0.066), 0.56, 0.12, 1.7)
    brass = mat("brass", (0.43, 0.226, 0.069), 0.38, 0.66)
    stain = mat("oxide stains", (0.125, 0.066, 0.044), 0.72, 0.18)
    rust = mat("rust", (0.259, 0.086, 0.034), 0.72, 0.24)
    deck = mat("weathered deck", (0.219, 0.159, 0.11), 0.63, 0.1, 1.4)
    wood = mat("teak", (0.256, 0.109, 0.046), 0.53, 0.12, 1.7)
    cover = mat("oiled canvas", (0.15, 0.173, 0.136), 0.86, 0, 2)
    rope = mat("hemp", (0.41, 0.313, 0.184), 0.86)
    glass = mat("blue glazing", (0.018, 0.037, 0.045), 0.145, 0.70)
    slate = mat("reflected sea", (0.074, 0.124, 0.156), 0.175, 0.58)
    glow = mat("inner cabin", (0.45, 0.19, 0.055), 0.38, 0.16, 0, 0.31)
    lit = mat("incandescent", (0.872, 0.423, 0.151), 0.34, 0.05, 0, 0.67)
    fire = mat("lamp", (1.0, 0.46, 0.10), 0.27, 0.05, 0, 12)
    red = mat("lifering", (0.61, 0.115, 0.028), 0.56)
    # Long streaks of dirt and wash on painted and wooden surfaces.
    for idx, scale in [
        (grey, (1.65, 1.62, 0.416)),
        (cream, (1.94, 2.1, 0.52)),
        (ochre, (1.94, 2.28, 0.28)),
        (deck, (3.82, 0.27, 1.02)),
        (wood, (2.21, 0.61, 0.96)),
        (cover, (0.53, 1.96, 1.02)),
    ]:
        t = mats[idx].node_tree
        tc = next(n for n in t.nodes if n.type == "TEX_COORD")
        wave = next(n for n in t.nodes if n.type == "TEX_NOISE")
        v = t.nodes.new("ShaderNodeVectorMath")
        v.operation = "MULTIPLY"
        t.links.new(tc.outputs["Object"], v.inputs[0])
        v.inputs[1].default_value = scale
        t.links.new(v.outputs[0], wave.inputs["Vector"])

    def face(points, m, soft=False):
        i = len(verts)
        verts.extend(points)
        faces.append(tuple(range(i, i + len(points))))
        ids.append(m)
        if soft:
            smooth.append(len(faces) - 1)

    def between(a, b, m, soft=False, flip=False):
        for j in range(len(a)):
            q = (a[j - 1], a[j], b[j], b[j - 1])
            face(q[::-1] if flip else q, m, soft)

    def box(x, y, z, w, span, h, m):
        a = [
            (x + u * w / 2, y + v * span / 2, z - h / 2) for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))
        ]
        b = [(X, Y, z + h / 2) for X, Y, _ in a]
        face(a[::-1], m)
        face(b, m)
        between(a, b, m)

    def tube(a, b, r, m, n=8, r2=None):
        a, b = Vector(a), Vector(b)
        d = (b - a).normalized()
        u = d.orthogonal().normalized()
        v = d.cross(u)
        circ = [u * cos(TAU * i / n) + v * sin(TAU * i / n) for i in range(n)]
        A = [tuple(a + k * r) for k in circ]
        B = [tuple(b + k * (r if r2 is None else r2)) for k in circ]
        between(A, B, m, True)
        if r > 0.043:
            face(A[::-1], m)
            face(B, m)

    def cyl(x, y, z, r, h, m, n=12, r2=None):
        tube((x, y, z), (x, y, z + h), r, m, n, r2)

    def line(a, b, r=0.025, m=tar):
        tube(a, b, r, m, 5)

    def cable(a, b, sag=0.35, r=0.026, m=tar):
        prev = Vector(a)
        for i in range(1, 8):
            f = i / 7
            p = Vector(a).lerp(Vector(b), f)
            p.z -= 4 * f * (1 - f) * sag
            line(prev, p, r, m)
            prev = p

    def oval(x, y, z, w, span, h, m, n=20, slope=0):
        a = [(x + w * 0.5 * cos(i * TAU / n), y + span * 0.5 * sin(i * TAU / n), z) for i in range(n)]
        b = [(X, Y + slope, z + h) for X, Y, _ in a]
        between(a, b, m, True)
        face(b, m)
        face(a[::-1], m)

    def rail(a, b, hh=0.92, spacing=1.9, m=grey):
        A, B = Vector(a), Vector(b)
        n = max(1, round((B - A).length / spacing))
        for j in range(n + 1):
            p = A.lerp(B, j / n)
            cyl(*p, 0.037, hh, m, 5)
        for k in (0.48, 1):
            v = Vector((0, 0, hh * k))
            line(A + v, B + v, 0.029 if k < 1 else 0.04, m)

    # Fair the ends through the old stations with continuous tangents.
    stations = [
        (-55, 0.048),
        (-54.87, 1.04),
        (-54.5, 2.08),
        (-54, 2.88),
        (-52, 4.73),
        (-49, 6.07),
        (-45, 6.96),
        (-40, 7.36),
        (-32, 7.5),
        (23, 7.5),
        (30, 7.38),
        (36, 6.92),
        (41, 6.05),
        (46, 4.45),
        (51, 2.12),
        (55, 0.072),
    ]
    slopes = [(b[1] - a[1]) / (b[0] - a[0]) for a, b in itertools.pairwise(stations)]
    tangent = (
        [slopes[0]]
        + [2 * a * b / (a + b) if a * b > 0 else 0 for a, b in itertools.pairwise(slopes)]
        + [slopes[-1]]
    )

    def beam(y):
        for i, ((a, w), (b, v)) in enumerate(itertools.pairwise(stations)):
            if y <= b:
                t = (y - a) / (b - a)
                return (
                    w
                    + (v - w) * (3 - 2 * t) * t * t
                    + (b - a) * t * (1 - t) * ((1 - t) * tangent[i] - t * tangent[i + 1])
                )
        return 0.072

    def sheer(y):
        return 4.15 + 1.56 * (max(y, 0) / 55) ** 3 + 1.08 * (max(-y, 0) / 55) ** 3

    def rise(y):
        return 1.58 if y >= 41 else 1.32 if y <= -45 else 0

    def level(y):
        return sheer(y) + rise(y)

    def skin(s, y, z, out=0):
        # Fine forward water entry, bellied topsides, rounded overhanging stern.

        d = sheer(y) - z
        aft = max(0, -y / 55) ** 5
        fore = max(0, y / 55) ** 5
        rake = 0.333 * fore * (d + 2.15) - 0.722 * aft * max(d, 0.0)
        flare = 0.031 * fore * max(d + 1.55, 0) ** 1.31 + 0.009 * aft * max(d, 0.0) ** 2
        w = beam(y) * (1 - flare)
        return (s * (w + out), y - rake, z)

    def shell(s, y, k):
        h = sheer(y)
        z = (
            -6,
            -5.86,
            -5.39,
            -4.38,
            -2.48,
            -1.16,
            -0.21,
            0.13,
            0.61,
            1.44,
            2.24,
            3.17,
            h - 0.28,
            h,
            h + 0.82,
            h + rise(y),
        )[k]
        f = (0.04, 0.67, 0.856, 0.967, 0.991, 0.998, 1)[k] if k < 7 else 1
        x, Y, _ = skin(s, y, max(z, -2.48))
        return (x * f, Y, z)

    ys = sorted(
        set(
            [y for y, _ in stations]
            + list(range(-54, 55))
            + [i * 0.25 for i in range(-220, 221) if abs(i) > 150]
        )
    )
    for y, Y in itertools.pairwise(ys):
        step = rise((y + Y) / 2)
        for s in (-1, 1):
            for k in range(15 if step else 13):
                q = (shell(s, y, k), shell(s, Y, k), shell(s, Y, k + 1), shell(s, y, k + 1))
                face(q if s > 0 else q[::-1], shoe if k < 6 else hull, True)
        face([shell(-1, y, 0), shell(-1, Y, 0), shell(1, Y, 0), shell(1, y, 0)], shoe)
        face([skin(s, j, sheer(j) + step) for s, j in [(1, y), (1, Y), (-1, Y), (-1, y)]], deck)
        for s in (-1, 1):
            a, b = [skin(s, j, sheer(j) + step) for j in (y, Y)]
            if step or abs((y + Y) / 2) > 34:
                c, d = [skin(s, j, sheer(j) + step + 0.57) for j in (y, Y)]
                face([a, b, d, c][::s], hull, True)
                line(c, d, 0.064, iron)
                if step:
                    line(a, b, 0.048, iron)
            line(skin(s, y, sheer(y) - 0.23), skin(s, Y, sheer(Y) - 0.23), 0.067, iron)
    for s in (-1, 1):
        for a, b, step in [(-55, -45, 1.32), (-45, -34, 0), (-34, 34, 0), (34, 41, 0), (41, 55, 1.58)]:
            n = round((b - a) / 1.55)
            pts = []
            for i in range(n + 1):
                y = a + (b - a) * i / n
                z = sheer(y) + step
                point = Vector(skin(s, y, z, -0.09))
                cyl(*point, 0.034, 0.975, iron, 6)
                if step:
                    line(point + Vector((-s * 0.343, 0, 0)), point + Vector((0, 0, 0.58)), 0.043, iron)
                pts.append(point)
            for p, q in itertools.pairwise(pts):
                for h in (0.95,) if step or a != -34 else (0.46, 0.95):
                    v = Vector((0, 0, h))
                    line(p + v, q + v, 0.036 if h > 0.5 else 0.025, iron)
    for y in (-55, 55):
        for k in range(15):
            face(
                [shell(-1, y, k), shell(1, y, k), shell(1, y, k + 1), shell(-1, y, k + 1)],
                shoe if k < 6 else hull,
            )
            if y > 0:
                a, b = shell(1, y, k), shell(1, y, k + 1)
                tube((0, *a[1:]), (0, *b[1:]), 0.079, iron, 10)
        face(
            [
                skin(-1, y, level(y)),
                skin(1, y, level(y)),
                skin(1, y, level(y) + 0.57),
                skin(-1, y, level(y) + 0.57),
            ],
            hull,
        )
    line((0, *skin(1, 55, level(55))[1:]), (0, *skin(1, 55, level(55) + 0.57)[1:]), 0.08, iron)
    for y in (-45, 41):
        face(
            [skin(-1, y, sheer(y)), skin(1, y, sheer(y)), skin(1, y, level(y)), skin(-1, y, level(y))],
            grey,
        )
        rail(skin(-1, y, level(y)), skin(1, y, level(y)), 0.95, 1.65, iron)

    # Superstructure and wraparound bridge wings.
    def house(y, z, w, span, h, m, windows=True):
        box(0, y, z + h / 2, w, span, h, m)
        box(0, y, z + h, w + 0.42, span + 0.42, 0.18, grey)
        if windows:
            for s in (-1, 1):
                for j in range(int(span // 1.42)):
                    p = y - span / 2 + 1 + j * 1.42
                    tube(
                        (s * w / 2, p, z + h * 0.6),
                        (s * (w / 2 + 0.088), p, z + h * 0.6),
                        0.239,
                        iron,
                        10,
                    )
                    tube(
                        (s * (w / 2 + 0.089), p, z + h * 0.6),
                        (s * (w / 2 + 0.105), p, z + h * 0.6),
                        0.167,
                        lit if rnd.random() < 0.12 else glass,
                        10,
                    )
                box(s * (w / 2 + 0.07), y + span / 2 - 1, z + 0.94, 0.14, 0.8, 1.88, wood)
                box(s * (w / 2 + 0.15), y + span / 2 - 1, z + 1.49, 0.04, 0.48, 0.5, glass)

    house(-3.6, 4.04, 11.6, 16.4, 2.43, grey)
    house(-2.9, 6.51, 9.05, 14.35, 2.34, cream)
    box(0, 2.3, 8.94, 14.1, 5.33, 0.25, grey)
    house(2.55, 9.02, 9.68, 4.12, 2.33, cream, False)
    box(0, 2.55, 10.34, 9.9, 4.29, 1.02, wood)
    for j in range(11):
        x = (j - 5) * 0.87
        box(
            x,
            4.715,
            10.36,
            0.737,
            0.065,
            0.79,
            [glass, slate, glass, glow, lit, glow, glass, slate, glass, glass, slate][j],
        )
        box(x, 4.754, 10.545, 0.729, 0.022, 0.046, iron)
        box(x - 0.37, 4.755, 10.36, 0.046, 0.080, 0.871, wood)
        box(x, 4.755, 9.932, 0.85, 0.13, 0.07, wood)
        box(x, 4.79, 10.87, 0.83, 0.44, 0.066, cream)
    for s in (-1, 1):
        for j in range(4):
            box(s * 4.98, 1.03 + j * 0.976, 10.36, 0.065, 0.78, 0.78, [slate, glass, glow, glass][j])
        box(s * 5.98, 4.85, 9.54, 2.1, 0.15, 1, cream)
        box(s * 6.98, 2.61, 9.54, 0.13, 4.55, 1, cream)
        rail((s * 4.96, 0.04, 9.07), (s * 6.94, 0.04, 9.07))
        for j in range(3):
            cyl(s * 6.66, 0.42 + 2.1 * j, 4.16, 0.095, 4.67, grey)
        for zz, x, ya, yb in [
            (6.59, 5.91, -11.65, 4.67),
            (8.96, 4.65, -10.1, -0.36),
            (11.47, 4.92, 0.54, 4.58),
        ]:
            rail((s * x, ya, zz), (s * x, yb, zz))
        # Exterior stairs and side ladders.
        for z, x, y in [(4.21, 6.18, -6.8), (6.64, 5.08, -3.8)]:
            for j in range(11):
                box(s * x, y + j * 0.24, z + j * 0.214, 0.81, 0.27, 0.105, grey)
            for dx in (-0.38, 0.38):
                line((s * x + dx, y, z + 0.73), (s * x + dx, y + 2.64, z + 3.08), 0.04, cream)
        for x in (2.2, 3.0):
            cyl(s * x, 2.1, 11.47, 0.11, 0.6, brass)
        cyl(s * 3.77, 3.65, 11.47, 0.2, 0.62, grey)
        cyl(s * 3.77, 3.65, 12.09, 0.29, 0.18, iron)
    rail((-4.9, 4.62, 11.46), (4.9, 4.62, 11.46))
    rail((-4.9, 0.49, 11.46), (4.9, 0.49, 11.46))
    cyl(0, 2.4, 11.45, 0.102, 3.48, grey, 9, 0.057)
    cyl(0, 2.4, 14.93, 0.138, 0.24, fire)
    line((-1.89, 2.4, 13.78), (1.89, 2.4, 13.78), 0.062, grey)
    # Eyebrow over the wheelhouse and an open bridge-front catwalk.
    box(0, 4.85, 10.96, 10.27, 0.58, 0.085, wood)
    rail((-5.77, 4.76, 6.61), (5.77, 4.76, 6.61), 0.86, 1.4, cream)
    for j in range(-3, 4):
        x = j * 1.16
        tube((x, 4.28, 7.86), (x, 4.37, 7.86), 0.245, iron, 14)
        tube((x, 4.37, 7.86), (x, 4.4, 7.86), 0.18, glass, 14)
    for s in (-1, 1):
        for j in range(4):
            x = s * (1.42 + j * 1.12)
            tube((x, 4.6, 5.54), (x, 4.68, 5.54), 0.209, iron, 14)
            tube((x, 4.68, 5.54), (x, 4.7, 5.54), 0.147, glass, 14)
        box(s * 0.46, 4.68, 5.16, 0.82, 0.15, 1.92, wood)
        box(s * 0.46, 4.78, 5.56, 0.57, 0.055, 0.66, glass)
        for j in range(4):
            line((s * 4.43, 1.08 + j, 8.16), (s * 6.59, 1.08 + j, 8.89), 0.088, grey)
    # Aft-raked oval smokestack, band, rim and stays.
    for z, h, m, w in [
        (8.93, 0.68, iron, 3.28),
        (9.61, 4.32, ochre, 2.83),
        (13.93, 0.68, cream, 2.84),
        (14.61, 2.04, tar, 2.84),
        (16.65, 0.15, iron, 3.01),
    ]:
        oval(0, -6.5 + (16.8 - z) * 0.095, z, w, w * 1.19, h, m, 24, -h * 0.095)
    oval(0, -6.5, 16.8, 2.6, 3.07, 0.018, tar)
    for s in (-1, 1):
        for j in (-1, 1):
            line((s * 1.15, -6.24 + j * 0.88, 14.01), (s * 4.39, -5.85 + j * 3.95, 9.12), 0.029)
        cyl(s * 1.48, -6.64, 9.02, 0.092, 6.09, iron)

    def vent(x, y, z, h, r, s):
        cyl(x, y, z, r, h, cream)
        tube((x, y, z + h), (x, y + s * r * 2.25, z + h + 0.16), r * 1.18, cream, 14, r * 1.65)
        tube(
            (x, y + s * r * 2.24, z + h + 0.16), (x, y + s * r * 2.5, z + h + 0.16), r * 1.68, cream, 18
        )
        tube((x, y + s * r * 2.5, z + h + 0.16), (x, y + s * r * 2.53, z + h + 0.16), r * 1.46, rust, 18)
        tube((x, y + s * r * 2.53, z + h + 0.16), (x, y + s * r * 2.55, z + h + 0.16), r * 1.13, tar, 18)

    for s in (-1, 1):
        vent(s * 2.54, -3.55, 8.96, 2.54, 0.39, 1)
        vent(s * 2.44, -8.25, 8.96, 2.14, 0.35, -1)
        for y in (-15.5, 7.2, 36.3, -41):
            vent(s * 5.15, y, level(y), 1.89, 0.296, 1 if y > 0 else -1)
    # Shaded stern windows, deckhouse fittings and ladders through the walkways.
    for y, z, w, h in (
        (-11.8, 4.04, 11.6, 2.43),
        (-10.075, 6.51, 9.05, 2.34),
        (-51.51, 5.93, 6.55, 2.17),
    ):
        n = int((w - 2.6) / 1.23)
        for j in range(n):
            x = (j - (n - 1) * 0.5) * 1.23 - 0.63
            tube((x, y, z + h * 0.62), (x, y - 0.064, z + h * 0.62), 0.232, iron, 12)
            tube(
                (x, y - 0.064, z + h * 0.62),
                (x, y - 0.072, z + h * 0.62),
                0.159,
                glass if j != 2 else glow,
                12,
            )
        x = w * 0.5 - 0.985
        box(x, y - 0.069, z + 0.93, 0.94, 0.142, 1.92, iron)
        box(x, y - 0.146, z + 0.924, 0.792, 0.036, 1.769, wood)
        box(x, y - 0.168, z + 1.332, 0.492, 0.025, 0.537, glass)
        box(x + 0.233, y - 0.192, z + 0.872, 0.192, 0.066, 0.051, brass)
        for j in (-1, 1):
            line((x + j * 0.556, y - 0.112, z + 0.75), (x + j * 0.556, y - 0.112, z + 1.39), 0.031, grey)
        box(0, y - 0.039, z + h - 0.13, w, 0.068, 0.116, iron)
        for s in (-1, 1):
            cyl(s * (w * 0.5 - 0.126), y - 0.05, z + 0.046, 0.064, h - 0.11, grey)
    for x in (-3.15, -3.82):
        cyl(x, -10.39, 6.54, 0.044, 3.25, grey)
    for j in range(9):
        line((-3.15, -10.39, 6.76 + 0.277 * j), (-3.82, -10.39, 6.76 + 0.277 * j), 0.037, iron)
    rail((-2.94, -10.23, 8.95), (4.67, -10.23, 8.95))
    rail((-6.01, -11.92, 6.59), (6.01, -11.92, 6.59))
    for s in (-1, 1):
        # Thin caps and splashboard knees cast broken shadows onto the bridge walls.
        box(s * 5.99, 4.868, 10.057, 2.19, 0.221, 0.073, wood)
        box(s * 6.986, 2.64, 10.057, 0.223, 4.62, 0.073, wood)
        box(s * 5.98, 4.93, 9.069, 2.27, 0.155, 0.074, iron)
        for j in range(4):
            box(s * 7.045, 0.41 + j * 1.393, 9.526, 0.093, 0.056, 0.983, grey)
        for j in range(3):
            box(s * (5.07 + j * 0.88), 4.93, 9.533, 0.075, 0.049, 0.946, grey)
        for z, x, y in [(4.21, 6.18, -6.8), (6.64, 5.08, -3.8)]:
            for dx in (-0.38, 0.38):
                line((s * x + dx, y - 0.115, z - 0.093), (s * x + dx, y + 2.68, z + 2.397), 0.089, iron)
                for j in range(4):
                    cyl(s * x + dx, y + j * 0.81, z - 0.06 + j * 0.72, 0.034, 0.811, cream)
        box(s * 0.45, 4.795, 5.092, 0.731, 0.043, 0.077, iron)
        box(s * 0.184, 4.82, 5.032, 0.186, 0.072, 0.052, brass)
        for j in range(3):
            box(s * 0.84, 4.798, 4.47 + 0.638 * j, 0.101, 0.048, 0.129, iron)
        cyl(s * 4.279, 4.369, 6.638, 0.073, 2.18, cream)
        cyl(s * 5.582, 4.718, 4.166, 0.076, 2.178, cream)
        # Small shaded worklights, with a dull amber core.
        for x, y, z in ((s * 5.82, 3.09, 6.195), (s * 4.54, 2.53, 8.505), (s * 3.31, -47.97, 7.86)):
            box(x + s * 0.173, y, z, 0.411, 0.281, 0.084, iron)
            cyl(x + s * 0.287, y, z - 0.188, 0.084, 0.15, lit, 10)
        for x in (1.64, 1.95):
            cyl(s * x, -6.7, 9.02, 0.056, 4.29, iron)
    for z, w in [(9.95, 2.875), (11.49, 2.875), (13.89, 2.885), (14.64, 2.881), (16.34, 2.9)]:
        oval(0, -6.5 + (16.8 - z) * 0.095, z, w, w * 1.19, 0.065, iron if z < 13 else tar, 32, -0.0061)
    for x in (-0.267, 0.267):
        line((x, -7.63, 9.08), (x, -8.301, 16.44), 0.039, iron)
    for i in range(23):
        z = 9.23 + i * 0.321
        y = -8.3 + (16.44 - z) * 0.091
        line((-0.267, y, z), (0.267, y, z), 0.032, iron)
    # Carvel lifeboats, canvas covers and paired curved davits.
    for s in (-1, 1):
        x = s * 5.98

        def ring(z, w, span, x=x):
            return [
                (
                    x + cos(TAU * i / 24) * w,
                    -7.35 + sin(TAU * i / 24) * span,
                    z + 0.21 * sin(TAU * i / 24) ** 4,
                )
                for i in range(24)
            ]

        a = ring(6.83, 0.34, 2.23)
        b = ring(7.52, 1, 3.51)
        c = ring(7.74, 1.06, 3.63)
        between(a, b, cream)
        between(b, c, wood)
        face(c, cover)
        for dy in (-2.67, 2.67):
            yy = -7.35 + dy
            cyl(x + s * 0.94, yy, 6.06, 0.102, 2.51, grey)
            line((x + s * 0.94, yy, 8.57), (x + s * 0.56, yy, 9.29), 0.099, grey)
            line((x + s * 0.56, yy, 9.29), (x - 0.27 * s, yy, 9.4), 0.092, grey)
            line((x, yy, 9.34), (x, yy, 7.8), 0.047, rope)
        for dy in (-1.7, 0, 1.7):
            line((x - 0.81, -7.35 + dy, 7.88), (x + 0.81, -7.35 + dy, 7.88), 0.034, rope)
    # Hatch coamings, battened canvas, side passages and deck machinery.
    for i, (y, span, w) in enumerate(
        [(12.98, 9.75, 9.12), (29.9, 10.7, 9.33), (-19.62, 10.58, 9.18), (-36.1, 10.58, 8.97)]
    ):
        z = level(y)
        box(0, y, z + 0.22, w + 0.25, span + 0.25, 1.15, iron)
        box(0, y, z + 0.83, w + 0.32, span + 0.32, 0.2, rust if i == 1 else wood)
        box(0, y, z + 0.99, w, span, 0.18, cover if i != 2 else deck)
        for s in (-1, 1):
            box(s * (w * 0.5 - 0.12), y, z + 1.09, 0.15, span, 0.11, wood)
            for j in range(7):
                yy = y - span / 2 + 0.55 + j * (span - 1.1) / 6
                box(s * (w * 0.5 + 0.2), yy, z + 0.72, 0.135, 0.19, 0.5, iron)
        for j in range(6):
            yy = y - span * 0.5 + 0.34 + j * (span - 0.68) / 5
            box(0, yy, z + 1.11, w, 0.115, 0.069, rope if j in (1, 4) else iron)

    def winch(x, y, z):
        box(x, y, z + 0.13, 2.52, 1, 0.26, iron)
        for j in (-1, 1):
            tube((x + j * 0.28, y, z + 0.56), (x + j * 1.1, y, z + 0.56), 0.335, rope, 12)
            for d in (0.28, 0.98):
                tube((x + j * d, y, z + 0.56), (x + j * (d + 0.1), y, z + 0.56), 0.454, iron, 12)
        cyl(x, y, z + 0.25, 0.335, 0.98, grey)

    for y in (21.1, -27.82):
        z = level(y)
        box(0, y, z + 0.39, 7.52, 3.99, 0.99, grey)
        box(0, y, z + 0.9, 7.76, 4.14, 0.13, iron)
        cyl(0, y, z + 0.95, 0.51, 1.06, iron)
        cyl(0, y, z + 1.99, 0.334, 14.03, ochre, 14, 0.194)
        cyl(0, y, z + 16.02, 0.135, 2.15, grey, 10, 0.069)
        cyl(0, y, z + 18.17, 0.113, 0.15, fire)
        cyl(0, y, z + 13.67, 0.88, 0.155, iron)
        line((-3.1, y, z + 15.58), (3.1, y, z + 15.58), 0.082, grey)
        for s in (-1, 1):
            winch(s * 2.17, y, z + 0.97)
            for j in (-1, 1):
                p = (s * 0.36, y + j * 0.29, z + 2.03)
                q = (s * 4.09, y + j * 10.13, z + 5.66)
                tube(p, q, 0.185, ochre, 10, 0.127)
                tube(q, (q[0], q[1], q[2] + 0.38), 0.156, iron)
                line((s * 0.195, y, z + 13.84), q, 0.044)
                cable(q, (s * 5.89, y + j * 7.28, level(y + j * 7.28) + 0.39), 0.33, 0.03)
                line(
                    (s * 0.21, y, z + 14.99), (s * 6.71, y + j * 3.57, level(y + j * 3.57) + 0.05), 0.03
                )
            for dx in (0.36, 0.82):
                line((s * dx, y, z + 1), (s * dx, y, z + 13.65), 0.024, iron)
            for k in (-1, 1):
                a = (s * 0.235, y + k * 0.28, z + 13.7)
                b = (s * 4.09, y + k * 10.13, z + 5.66)
                cable(a, b, 0.157, 0.023, iron)
                c = (s * 3.09, y + k * 0.84, z + 1.47)
                cable(c, b, 0.233, 0.023, iron)
            for j in range(27):
                line((s * 0.36, y, z + 1.14 + j * 0.46), (s * 0.82, y, z + 1.14 + j * 0.46), 0.028, grey)
    cable((0, 21.1, 22.06), (0, -27.82, 22.24), 1.58, 0.028)
    cable((0, 21.1, 21.58), (0, 2.4, 14.76), 0.61, 0.022)
    cable((0, -27.82, 21.73), (0, -52.6, 10.63), 0.67, 0.026)
    cable((0, 21.1, 21.8), (0, 51.3, 7.22), 0.64, 0.035)
    # Raised stern house, mooring equipment, skylights, rope coils.
    house(-49.05, 5.93, 6.55, 4.92, 2.17, cream)
    cyl(0, -52.6, 6.5, 0.08, 4.24, grey)
    box(0, -49.26, 8.19, 3.4, 2, 0.22, wood)
    for j in range(5):
        box(-1.28 + 0.64 * j, -49.26, 8.35, 0.53, 1.76, 0.14, glass)
    for y in (46.14, -43.03):
        winch(0, y, level(y))
        for s in (-1, 1):
            line(
                (s * 0.75, y, level(y) + 0.47), (s * 1.41, y + 2.58, level(y + 2.58) + 0.14), 0.114, tar
            )
    for y in (43.18, 47.36, 50.11, -47.12, -52.44, 16.2, -21.48):
        for s in (-1, 1):
            x = s * (beam(y) - 1.02)
            z = level(y)
            box(x, y, z + 0.09, 0.69, 1.47, 0.19, iron)
            for j in (-1, 1):
                cyl(x, y + j * 0.39, z + 0.18, 0.183, 0.59, tar)
                cyl(x, y + j * 0.39, z + 0.77, 0.231, 0.084, iron)
    # Deck cargo: mixed rope-work, timber slings, canvas-clad cases on dunnage.
    rng = Random(622)
    timber = [
        mat(f"deal {j}", col, 0.74, 0.01, 1.9)
        for j, col in enumerate(
            ((0.294, 0.179, 0.094), (0.234, 0.135, 0.071), (0.373, 0.255, 0.156), (0.182, 0.087, 0.039))
        )
    ]
    canvas = mat("tarpaulin", (0.091, 0.134, 0.124), 0.82, 0.02, 2.9)
    burlap = mat("waxed duck", (0.287, 0.24, 0.15), 0.78, 0.04, 3.4)
    for x, y in (
        (-3.52, 42.26),
        (3.19, 44.37),
        (-5.79, 12.8),
        (5.72, -17.65),
        (-5.45, -36.05),
        (5.83, 24.55),
        (-5.7, -25.18),
        (-3.78, -51.17),
    ):
        p = None
        for j in range(101):
            t = j * TAU / 16
            f = 0.87 + 0.163 * sin(0.5 * t) + rng.uniform(-0.035, 0.035)
            u = x + 0.484 * cos(t) * f
            v = y + 0.718 * sin(t) * f
            q = (u, v, level(v) + 0.044 + 0.0039 * j)
            if p:
                line(p, q, 0.046, rope)
            p = q
        cable(p, (x + 0.46, y + 0.87, level(y + 0.87) + 0.062), 0.096, 0.044, rope)

    def crate(x, y, z, w, span, h):
        box(x, y, z + h * 0.5, w, span, h, timber[1])
        for j in range(6):
            box(
                x - w * 0.5 + (j + 0.5) * w / 6,
                y,
                z + h,
                w / 6 - 0.012,
                span,
                0.055,
                rng.choice(timber[:3]),
            )
        for s in (-1, 1):
            for t in (-1, 1):
                box(
                    x + s * (w * 0.5 - 0.05), y + t * span * 0.5, z + h * 0.5, 0.109, 0.102, h, timber[0]
                )
                box(
                    x + s * w * 0.5,
                    y + t * (span * 0.5 - 0.047),
                    z + h * 0.5,
                    0.095,
                    0.131,
                    h,
                    timber[0],
                )
            line(
                (x + s * (w * 0.5 + 0.018), y - span * 0.45, z + 0.063),
                (x + s * (w * 0.5 + 0.018), y + span * 0.45, z + h - 0.064),
                0.064,
                timber[2],
            )
            line(
                (x - w * 0.45, y + s * (span * 0.5 + 0.025), z + 0.04),
                (x + w * 0.45, y + s * (span * 0.5 + 0.025), z + h - 0.04),
                0.061,
                timber[0],
            )
            box(x, y + s * span * 0.39, z + h + 0.045, w, 0.122, 0.071, timber[2])

    def tarp(x, y, z, w, span, h, m):
        prev = None
        # Biased folds hang inward where the transverse lashings cinch the canvas.
        for j in range(31):
            t = j / 30
            f = 0.063 * sin(t * 7 * pi) ** 2
            corners = [
                (-0.53, 0.025),
                (-0.50, 0.14),
                (-0.49, 0.72),
                (-0.46, 0.95),
                (-0.39, 1),
                (-0.15, 1.027),
                (0.17, 1.018),
                (0.37, 1),
                (0.46, 0.93),
                (0.485, 0.8),
                (0.5, 0.134),
                (0.533, 0.024),
            ]
            row = []
            for k, (xx, zz) in enumerate(corners):
                e = 0.89 + 0.11 * min(1, min(j, 30 - j) / 2)
                row.append(
                    (
                        x + xx * (w + f + rng.uniform(-0.082, 0.083)) * e,
                        y + (t - 0.5) * span,
                        z + h * zz * e + rng.uniform(-0.033, 0.033) + f * 0.49,
                    )
                )
            if prev:
                for a in range(len(row) - 1):
                    face((prev[a], prev[a + 1], row[a + 1], row[a]), m, True)
            if j in (0, 30):
                face(row, m)
            if j in (4, 13, 22, 26):
                for a, b in itertools.pairwise(row):
                    line(a, b, 0.034, rope)
            prev = row

    def sling(x, y, z, w, span, rows):
        for i in range(rows):
            for j in range(7):
                box(
                    x + w * ((j + 0.5) / 7 - 0.5),
                    y + rng.uniform(-0.12, 0.12),
                    z + 0.141 * (i + 0.5),
                    w / 7 - 0.017,
                    span + rng.uniform(-0.12, 0.12),
                    0.133,
                    rng.choice(timber),
                )
        for u in (-0.43, -0.18, 0.18, 0.43):
            box(x, y + span * u, z + rows * 0.071, w + 0.024, 0.056, rows * 0.141 + 0.019, tar)

    def bind(x, y, z, w, span, h):
        for side in (-1, 1):
            for a in (-1, 1):
                p = (x + side * w * 0.5, y + a * span * 0.326, z + h)
                q = (side * 4.82, y + a * span * 0.43, z - 0.42)
                line(p, q, 0.036, rope)
                line(p, (x, y + a * span * 0.326, z + h - 0.054), 0.032, rope)

    for y, z in ((29.95, level(29.9) + 1.19), (-19.62, level(-19.62) + 1.19)):
        for i in range(6):
            box(0, y + (i - 2.5) * 1.12, z + 0.06, 7.74, 0.174, 0.129, timber[3])
        z += 0.13
        if y > 0:
            for x in (-2.43, 0, 2.43):
                sling(x, y, z, 2.28, 5.98, 5)
            tarp(-1.15, y, z + 0.717, 4.57, 5.9, 1.06, canvas)
            for j in range(3):
                crate(2.34, y + 1.91 * (j - 1), z + 0.717, 1.83, 1.79, 1.19 if j != 1 else 1.32)
            bind(0, y, z, 7.1, 5.76, 2.046)
        else:
            for i in range(3):
                for j in (-1, 0, 1):
                    crate(2.14 * j, y + 1.85 * (i - 1), z, 1.96, 1.73, 1.44)
            tarp(1.06, y, z + 1.47, 3.91, 5.61, 0.686, burlap)
            bind(0, y, z, 6.31, 5.27, 2.215)
    tarp(-2.2, 12.09, level(12.98) + 1.168, 3.1, 5.58, 0.91, burlap)
    for yy in (10.83, 13.37):
        z = level(12.98)
        line((-3.812, yy, z + 2.087), (-4.8, yy, z + 0.718), 0.032, rope)
        line((-3.812, yy, z + 2.087), (-0.551, yy, z + 2.087), 0.032, rope)
        line((-0.551, yy, z + 2.087), (4.78, yy, z + 0.716), 0.032, rope)
    sling(-1.49, -36.7, level(-36.1) + 1.18, 3.49, 7.48, 6)
    for x, y in ((-5.64, 15.24), (5.63, 9.29), (-5.73, -33.26), (5.82, -39.21)):
        crate(x, y, level(y), 1.15, 1.13, 0.89)
    # Small figures give the bridge wing and deck passage a human scale.
    navy = mat("wool pea coat", (0.022, 0.033, 0.047), 0.83, 0)
    wax = mat("oilskin", (0.47, 0.273, 0.081), 0.61, 0)
    skin_tone = mat("face", (0.33, 0.19, 0.127), 0.72, 0)

    def watch(x, y, z, coat, side):
        def p(dx, dy, dz):
            return (x + dx * side, y + dy, z + dz)

        for j in (-1, 1):
            tube(p(0.152 * j, 0.12 * j, 0.075), p(0.101 * j, 0, 0.88), 0.093, navy, 7, 0.128)
            tube(p(0.15 * j, 0.12 * j - 0.054, 0.071), p(0.15 * j, 0.12 * j + 0.16, 0.071), 0.08, tar)
            a, b, c = p(j * 0.217, 0.041, 1.392), p(j * 0.259, 0.137, 1.11), p(j * 0.155, 0.365, 1.077)
            tube(a, b, 0.097, coat, 8, 0.085)
            tube(b, c, 0.087, coat, 8, 0.068)
            tube(c, p(j * 0.14, 0.42, 1.073), 0.062, tar)
        tube(p(0, -0.034, 0.64), p(0, 0, 1.17), 0.254, coat, 9, 0.197)
        tube(p(0, 0, 1.11), p(0, 0.05, 1.396), 0.20, coat, 9, 0.237)
        tube(p(0, 0.05, 1.39), p(0, 0.093, 1.51), 0.235, coat, 9, 0.117)
        tube(p(0, 0.11, 1.47), p(0, 0.108, 1.699), 0.105, skin_tone, 9, 0.113)
        tube(p(0, 0.108, 1.63), p(0, 0.108, 1.77), 0.136, navy, 9, 0.087)
        tube(p(0, 0.142, 1.653), p(0, 0.142, 1.688), 0.151, tar)

    watch(6.31, 4.392, 9.07, navy, 1)
    watch(-5.68, 4.392, 9.07, wax, -1)
    watch(-6.58, -13.48, 4.16, navy, -1)
    for s in (-1, 1):
        for y in (8.24, 33.63, -31.24, -16.72):
            for j in range(2):
                yy = y + j * 0.87
                x = s * 5.98
                z = level(yy)
                cyl(x, yy, z, 0.322, 0.84, rust if rnd.random() > 0.55 else iron)
                for dz in (0.13, 0.66):
                    cyl(x, yy, z + dz, 0.335, 0.053, tar)
        for y in (-10.14, 4, -34.26, 28.3):
            x = s * (beam(y) - 0.17)
            z = level(y) + 0.57

            def pt(t, x=x, y=y, z=z):
                return (x, y + 0.37 * cos(t), z + 0.37 * sin(t))

            for j in range(16):
                line(pt(j * TAU / 16), pt((j + 1) * TAU / 16), 0.085, cream if j % 4 == 0 else red)

        # Chafed collars, dark recesses and runoff follow the compound curve of the shell.
        def collar(y, z, w, h, rim=iron, depth=0.098, s=s):
            def edge(t, scale, dist):
                return skin(s, y + w * scale * cos(t), z + h * scale * sin(t), dist)

            rings = [
                [edge(i * TAU / 24, scale, offset) for i in range(24)]
                for scale, offset in [
                    (1.04, 0.002),
                    (0.983, depth * 0.88),
                    (0.81, depth),
                    (0.773, 0.008),
                ]
            ]
            for a, b, c in zip(rings, rings[1:], (rim, rim, tar)):
                between(a, b, c, True)
            face(rings[-1], tar)

        def bleeds(y, z, w, length, s=s):
            for _ in range(14):
                a = y + rnd.uniform(-w, w)
                b = z - rnd.uniform(0, 0.05)
                span = length * rnd.uniform(0.16, 1.07)
                width = rnd.uniform(0.012, 0.081)
                prev = None
                m = rnd.choice((stain, stain, tar, rust, stain))
                off = rnd.uniform(0.008, 0.016)
                for j in range(6):
                    k = j * 0.2
                    r = width * (1.02 - k) * rnd.uniform(0.51, 1.0)
                    a += rnd.uniform(-0.031, 0.031)
                    pts = [skin(s, a + p * r, b - k * span, off) for p in (-1, 1)]
                    if prev and rnd.random() > 0.09:
                        face([*prev, *pts[::-1]], m)
                    prev = pts

        for y in range(-39, 40, 4):
            z = sheer(y) - 0.5
            collar(y, z, 0.28, 0.101)
            if rnd.random() < 0.61:
                bleeds(y, z - 0.075, 0.196, rnd.uniform(0.53, 1.83))
        for y in [
            -51.66,
            -50.14,
            -48.65,
            -47.22,
            -9.18,
            -7.39,
            -5.6,
            -3.81,
            -2.02,
            -0.23,
            1.56,
            3.35,
            42.32,
            44.25,
            46.18,
        ]:
            z = sheer(y) + (0.62 if rise(y) else -1.23)
            collar(y, z, 0.202, 0.202)
            if rnd.random() < 0.39:
                bleeds(y, z - 0.152, 0.096, 0.66)
        for y in (-52.5, -46.33, 43.05, 47.93, 51.42):
            collar(y, level(y) + 0.294, 0.462, 0.205)
            bleeds(y, level(y) + 0.144, 0.23, rnd.uniform(0.67, 2.68))
        y = 51.92
        z = sheer(y) - 0.746
        bleeds(y, z - 0.04, 0.59, 3.24)
        collar(y, z, 0.695, 0.582, iron, 0.179)
        # Dark stockless anchor against a broad, scoured hawse lip.
        a = Vector(skin(s, y, z, 0.09))
        b = Vector(skin(s, y - 0.23, z - 1.38, 0.24))
        tube(a, b, 0.157, tar, 8, 0.193)
        for j in (-1, 1):
            p = Vector(skin(s, y - 0.23 + j * 0.69, z - 1.34, 0.25))
            q = Vector(skin(s, y - 0.19 + j * 0.821, z - 0.76, 0.081))
            tube(b, p, 0.192, iron, 8, 0.126)
            tube(p, q, 0.24, tar, 6, 0.011)
        tube(b, b + Vector((s * 0.171, 0, 0)), 0.264, iron)
    # Include the round rail caps in the nominal 110 m envelope. Restrict the
    # adjustment (at most a few centimetres) to the very tips of the two ends.
    forward = max(y for x, y, z in verts)
    aft = -min(y for x, y, z in verts)

    def tip(y):
        if y > 52:
            return 52 + 3 * (y - 52) / (forward - 52)
        if y < -52:
            return -52 + 3 * (y + 52) / (aft - 52)
        return y

    verts = [(x, tip(y), z) for x, y, z in verts]
    mesh = bpy.data.meshes.new(_MESH)
    mesh.from_pydata(verts, [], faces)
    for m in mats:
        mesh.materials.append(m)
    mesh.polygons.foreach_set("material_index", ids)
    for i in smooth:
        mesh.polygons[i].use_smooth = True
    # Weld coincident corners for continuously shaded round sections.
    import bmesh

    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=0.0002)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    return mesh
