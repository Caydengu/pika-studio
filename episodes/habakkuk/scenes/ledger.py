"""Editorial still life. All paper, sketch and brassware is original.
Dimensions below are centimetres converted to SI in the geometry helpers.
"""

import random
from math import cos, pi, radians, sin, exp
from pathlib import Path

import bpy
from mathutils import Vector

ASSETS = Path(__file__).resolve().parents[1] / "assets" / "ledger"
C = 0.01
TAU = 2 * pi


def cm(v):
    return Vector(v) * C


def surface(name, a, b=None, metal=0, rough=0.52, grain=80, bump=0.002, texture=None, wood=False):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    n = m.node_tree.nodes
    link = m.node_tree.links.new
    p = n["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*a, 1)
    p.inputs["Metallic"].default_value = metal
    p.inputs["Roughness"].default_value = rough
    co = n.new("ShaderNodeTexCoord")
    uv = co.outputs["UV"]
    v = co.outputs["Object"]
    if wood:
        mult = n.new("ShaderNodeVectorMath")
        mult.operation = "MULTIPLY"
        mult.inputs[1].default_value = (0.14, 3, 2)
        link(v, mult.inputs[0])
        v = mult.outputs[0]

    def noise(scale):
        node = n.new("ShaderNodeTexNoise")
        node.inputs["Scale"].default_value = scale
        node.inputs["Detail"].default_value = 5
        node.inputs["Roughness"].default_value = 0.68
        link(v, node.inputs["Vector"])
        return node.outputs["Fac"]

    source = noise(grain)
    if b:
        ramp = n.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position = 0.28
        ramp.color_ramp.elements[1].position = 0.74
        ramp.color_ramp.elements[0].color = (*a, 1)
        ramp.color_ramp.elements[1].color = (*b, 1)
        link(source, ramp.inputs[0])
        link(ramp.outputs[0], p.inputs["Base Color"])
    if texture:
        node = n.new("ShaderNodeTexImage")
        node.image = bpy.data.images.load(str(ASSETS / texture), check_existing=True)
        link(uv, node.inputs["Vector"])
        link(node.outputs["Color"], p.inputs["Base Color"])
    if metal:
        vec = n.new("ShaderNodeVectorMath")
        vec.operation = "MULTIPLY"
        vec.inputs[1].default_value = (17, 19, 1.2)
        link(v, vec.inputs[0])
        scrape = n.new("ShaderNodeTexNoise")
        scrape.inputs["Scale"].default_value = 330
        scrape.inputs["Detail"].default_value = 2
        link(vec.outputs[0], scrape.inputs[0])
        sc = n.new("ShaderNodeBump")
        sc.inputs["Distance"].default_value = 0.000012
        sc.inputs["Strength"].default_value = 0.53
        link(scrape.outputs["Fac"], sc.inputs["Height"])
    fine = noise(4900 if not wood else 700)
    bn = n.new("ShaderNodeBump")
    bn.inputs["Distance"].default_value = bump * C
    bn.inputs["Strength"].default_value = 0.54
    link(fine, bn.inputs["Height"])
    if metal:
        link(sc.outputs[0], bn.inputs["Normal"])
    link(bn.outputs[0], p.inputs["Normal"])
    if metal:
        rv = n.new("ShaderNodeMapRange")
        rv.inputs["From Min"].default_value = 0.26
        rv.inputs["From Max"].default_value = 0.72
        rv.inputs["To Min"].default_value = rough - 0.08
        rv.inputs["To Max"].default_value = rough + 0.17
        link(source, rv.inputs[0])
        link(rv.outputs[0], p.inputs["Roughness"])
    return m


def finish(obj, m, bev=0):
    obj.data.materials.append(m)
    if bev:
        b = obj.modifiers.new("Rounded shoulders", "BEVEL")
        b.width = bev * C
        b.segments = 3
        b.harden_normals = True
        obj.modifiers.new("Even highlights", "WEIGHTED_NORMAL")
    return obj


def mesh(name, V, F, m, bev=0, uv=None):
    data = bpy.data.meshes.new(name)
    data.from_pydata([cm(v) for v in V], [], F)
    data.update()
    if uv:
        layer = data.uv_layers.new()
        for loop in data.loops:
            layer.data[loop.index].uv = uv[loop.vertex_index]
    o = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(o)
    return finish(o, m, bev)


def block(name, xyz, dims, m, bev=0, a=0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=cm(xyz))
    o = bpy.context.object
    o.name = name
    o.dimensions = cm(dims)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.rotation_euler.z = a
    return finish(o, m, bev)


def spindle(name, A, B, r, m, bev=0, r2=None, n=48):
    a = cm(A)
    b = cm(B)
    axis = b - a
    bpy.ops.mesh.primitive_cone_add(
        vertices=n,
        radius1=r * C,
        radius2=(r if r2 is None else r2) * C,
        depth=axis.length,
        location=(a + b) * 0.5,
    )
    o = bpy.context.object
    o.name = name
    o.rotation_euler = axis.to_track_quat("Z", "Y").to_euler()
    for poly in o.data.polygons:
        poly.use_smooth = abs(poly.normal.z) < 0.5 and n >= 12
    return finish(o, m, bev)


def disk(name, x, y, z, r, d, m, bev=0.012):
    return spindle(name, (x, y, z), (x, y, z + d), r, m, bev, n=96)


def ring(x, y, z, r, wire, m):
    bpy.ops.mesh.primitive_torus_add(
        major_segments=96,
        minor_segments=10,
        major_radius=r * C,
        minor_radius=wire * C,
        location=cm((x, y, z)),
    )
    o = bpy.context.object
    o.name = "Turned brass fillet"
    return finish(o, m)


def sheet(x, y, z, w, h, angle, m, bow=0.09):
    V = []
    F = []
    uv = []
    N = 126
    M = 90
    for j in range(M + 1):
        for i in range(N + 1):
            s, t = i / N, j / M
            a, b = (s - 0.5) * w, (t - 0.5) * h
            lift = bow * (
                (s**18 + (1 - s) ** 21) * (0.6 + 0.4 * sin(6 * t))
                + (t**22 + (1 - t) ** 16) * (0.47 + 0.32 * cos(s * 7))
            )
            k = len(V)
            curl = bow * (1.5 * (1 - s) ** 9 * t**2 + 0.61 * s**11 * (1 - t) ** 1.7 + 1.2 * t**13)
            # A softened old fold through the upper margin.
            fold = bow * 0.18 * exp(-abs(s - 0.34 + 0.04 * t) * 70) * t * t
            V.append(
                (
                    a + 0.004 * sin(140 * t + angle),
                    b + 0.005 * sin(s * 109 + y) - 0.17 * curl,
                    lift
                    + curl
                    + fold
                    + 0.016 * sin(t * 19 + s * 7) * sin(s * 24) * (1 - s)
                    + 0.007 * cos(t * 39 + s * 21),
                )
            )
            uv.append((s, t))
            if i * j:
                F.append((k - N - 2, k - N - 1, k, k - 1))
    o = mesh("Rag paper • loose folio", V, F, m, uv=uv)
    o.location = cm((x, y, z))
    o.rotation_euler.z = radians(angle)
    o.modifiers.new("Paper stock", "SOLIDIFY").thickness = 0.00014
    for face in o.data.polygons:
        face.use_smooth = True
    if bow > 0.4:
        o.shape_key_add(name="Rest")
        k = o.shape_key_add(name="Light draught across loose edge")
        for i, p in enumerate(k.data):
            s, t = uv[i]
            amount = ((1 - s) ** 9 * t**2 + 0.47 * t**13) * (0.78 + 0.24 * cos(t * 11))
            p.co.z += amount * 0.006
            p.co.y -= amount * 0.002
        for fr, value in [(1, 0.13), (27, 0.39), (47, 0.04), (59, 0.12), (83, 0.64), (96, 0.29)]:
            k.value = value
            k.keyframe_insert("value", frame=fr)
    return o


def build(shot):
    if shot != "cost":
        raise ValueError(shot)
    scene = bpy.context.scene
    R = random.Random(1943)
    u = R.uniform
    desk = surface(
        "Quarter-sawn walnut",
        (0.022, 0.006, 0.003),
        (0.27, 0.095, 0.036),
        rough=0.37,
        grain=44,
        bump=0.013,
        wood=True,
    )
    paper = surface(
        "Old cotton",
        (0.38, 0.275, 0.16),
        (0.73, 0.56, 0.34),
        rough=0.72,
        grain=130,
        bump=0.005,
    )
    ledger = surface(
        "Unlettered ruled sheet",
        (0.7, 0.5, 0.3),
        rough=0.78,
        texture="ruled.jpg",
        bump=0.006,
    )
    drawing = surface(
        "Illustration on vellum",
        (0.7, 0.5, 0.3),
        rough=0.79,
        texture="concept.jpg",
        bump=0.006,
    )
    brass = surface(
        "Patinated yellow brass",
        (0.155, 0.084, 0.025),
        (0.75, 0.525, 0.222),
        0.91,
        0.245,
        1080,
        0.0012,
    )
    gold = surface("Rubbed edges", (0.43, 0.198, 0.048), (0.96, 0.69, 0.31), 0.94, 0.2, 310, 0.001)
    ink = surface("Oxidised engraving", (0.021, 0.009, 0.004), metal=0.45)
    steel = surface(
        "Polished steel",
        (0.115, 0.13, 0.135),
        (0.45, 0.48, 0.51),
        0.96,
        0.24,
        115,
        0.0015,
    )
    # Light scattering through the curled tracing paper.
    tree = drawing.node_tree
    bs = tree.nodes["Principled BSDF"]
    trans = tree.nodes.new("ShaderNodeBsdfTranslucent")
    tree.links.new(bs.inputs["Base Color"].links[0].from_socket, trans.inputs[0])
    mix = tree.nodes.new("ShaderNodeMixShader")
    mix.inputs[0].default_value = 0.125
    tree.links.new(bs.outputs[0], mix.inputs[1])
    tree.links.new(trans.outputs[0], mix.inputs[2])
    tree.links.new(mix.outputs[0], tree.nodes["Material Output"].inputs[0])
    for i in range(-4, 5):
        block("Writing table", (0, i * 13, -1.9), (175, 12.98, 3.8), desk, 0.035)
    for i in range(9):
        sheet(
            -4 + u(-2.1, 2.4),
            -7 + u(-1, 1.5),
            0.02 + i * 0.018,
            31,
            22,
            u(-18, -7),
            ledger if i > 5 else paper,
            0.017,
        )
    for i in range(6):
        sheet(
            11 + u(-2.4, 2.2),
            -6.8 + u(-1.4, 1.1),
            0.19 + i * 0.02,
            26,
            21,
            u(9, 24),
            paper if i < 4 else ledger,
            0.03,
        )
    sheet(-0.65, 5.2, 0.325, 25, 17.4, 8, paper, 0.045)
    sheet(0.2, 5.3, 0.375, 24, 16.8, 15, drawing, 0.64)

    # Spring dividers at rest, the knurled adjuster spans the arms.
    x, y = 3.93, -5.72
    theta = radians(143)

    def local(t, d, h):
        return (x + t * cos(theta) - d * sin(theta), y + t * sin(theta) + d * cos(theta), h)

    def shank(name, A, B, r, m, bevel=0.008, r2=None, n=48):
        return spindle(name, local(*A), local(*B), r, m, bevel, r2, n)

    def boss(t, d, h, r, z, m, b=0.01):
        X, Y, _ = local(t, d, h)
        return disk("Pivot collar", X, Y, h, r, z, m, b)

    def turn(t, d, h, r, wire, m):
        X, Y, _ = local(t, d, h)
        ring(X, Y, h, r, wire, m)

    # Individual recessed brass knurl, with real crossed facets around the grip.
    def knurl(t0, t1, radius, along=True):
        V = []
        F = []
        N = 84
        M = 16
        for j in range(M + 1):
            t = t0 + (t1 - t0) * j / M
            for i in range(N):
                a = i * TAU / N
                r = radius + (0.026 if (j + i) % 2 else -0.023)
                V.append(
                    local(t, r * cos(a), 0.868 + r * sin(a))
                    if along
                    else local(4.87 + r * cos(a), t, 0.868 + r * sin(a))
                )
                if j:
                    k = (j - 1) * N + i
                    next_i = (j - 1) * N + (i + 1) % N
                    F.append((k, next_i, next_i + N, k + N) if along else (k, k + N, next_i + N, next_i))
        mesh("Cross cut knurl", V, F, brass)

    shank("Finger post", (-0.63, 0, 0.868), (-3.44, 0, 0.868), 0.208, brass, 0.026)
    for t0, t1, r, mat in [
        (-0.91, -0.74, 0.295, gold),
        (-1.06, -0.9, 0.25, ink),
        (-1.21, -1.01, 0.265, brass),
        (-1.54, -1.2, 0.25, brass),
        (-1.64, -1.49, 0.344, gold),
        (-3.31, -1.62, 0.312, brass),
        (-3.49, -3.27, 0.368, gold),
        (-3.57, -3.48, 0.286, brass),
    ]:
        shank("Finger post detail", (t0, 0, 0.868), (t1, 0, 0.868), r, mat, 0.018)
    knurl(-3.28, -1.63, 0.34)
    for t in [-1.33, -1.41, -3.34, -3.41]:
        shank("Cut in brass", (t, 0, 0.868), (t + 0.023, 0, 0.868), 0.255 if t > -2 else 0.371, ink)
    # Swept arms with a narrowing profile.
    for side in (-1, 1):
        stations = [
            (0.2, 0.19, 0.31, 0.33),
            (0.75, 0.38, 0.305, 0.344),
            (1.17, 0.629, 0.239, 0.301),
            (1.72, 0.866, 0.209, 0.252),
            (2.26, 1.044, 0.213, 0.235),
            (4.53, 1.74, 0.228, 0.221),
            (5.22, 1.96, 0.226, 0.22),
            (8.22, 2.91, 0.166, 0.186),
            (8.77, 3.08, 0.158, 0.159),
        ]
        V = []
        F = []
        for t, d, w, h in stations:
            z = 0.868 - 0.022 * t
            V.extend(
                [local(t, side * d + e * w, z + f * h) for e, f in [(-1, -1), (1, -1), (1, 1), (-1, 1)]]
            )
            if len(V) > 4:
                for j in range(4):
                    k = len(V) - 8 + j
                    next_i = len(V) - 8 + ((j + 1) % 4)
                    F.append((k, next_i, next_i + 4, k + 4))
        F.extend([(3, 2, 1, 0), tuple(range(len(V) - 4, len(V)))])
        mesh("Drop forged leg", V, F, brass, 0.07)
        for off in [-0.09, 0.09]:
            shank(
                "Scribed bevel",
                (2.3, side * 1.06 + off, 1.053),
                (4.38, side * 1.696 + off, 0.996),
                0.009,
                ink,
                0.001,
                n=8,
            )
        for start, end, r, mat in [
            (7.96, 8.22, 0.254, gold),
            (8.22, 8.86, 0.23, steel),
            (8.84, 8.93, 0.213, ink),
            (8.94, 9.04, 0.22, gold),
            (9.04, 9.24, 0.188, steel),
        ]:
            shank(
                "Collet",
                (start, side * (0.315 * start + 0.328), 0.68),
                (end, side * (0.315 * end + 0.328), 0.673),
                r,
                mat,
                0.013,
            )
        shank(
            "Steel point",
            (9.16, side * 3.216, 0.677),
            (12.47, side * 4.14, 0.404),
            0.165,
            steel,
            0.001,
            0.009,
        )
        boss(4.87, side * 1.85, 0.499, 0.315, 0.585, steel)
        boss(4.87, side * 1.85, 1.084, 0.247, 0.048, gold)
        boss(4.87, side * 1.85, 1.13, 0.147, 0.04, steel)
        block("Cut slot", local(4.87, side * 1.85, 1.171), (0.257, 0.037, 0.01), ink, 0.002, side * 0.36)
    shank("Fine steel screw", (4.87, -2.81, 0.868), (4.87, 2.57, 0.868), 0.091, steel)
    for i in range(89):
        d = -2.75 + i * 0.059
        shank(
            "Thread crest", (4.87, d, 0.868), (4.87, d + 0.028, 0.868), 0.12, steel, 0.002, 0.094, n=20
        )
    for start, end, r, mat in [
        (-0.35, 0.35, 0.418, brass),
        (-0.42, -0.32, 0.482, gold),
        (0.32, 0.42, 0.482, gold),
        (-0.49, -0.4, 0.323, brass),
        (0.40, 0.49, 0.323, brass),
        (-2.88, -2.72, 0.135, steel),
        (2.36, 2.6, 0.187, steel),
    ]:
        shank("Thumbwheel shoulder", (4.87, start, 0.868), (4.87, end, 0.868), r, mat, 0.012)
    knurl(-0.33, 0.33, 0.451, False)
    for h, r, z, m in [
        (0.287, 0.94, 0.964, brass),
        (1.24, 0.882, 0.068, gold),
        (1.304, 0.746, 0.028, ink),
        (1.32, 0.705, 0.064, brass),
        (1.374, 0.394, 0.046, ink),
        (1.41, 0.339, 0.073, steel),
    ]:
        boss(0, 0, h, r, z, m, 0.015)
    turn(0, 0, 1.376, 0.576, 0.013, ink)
    turn(0, 0, 1.381, 0.51, 0.013, gold)
    turn(0, 0, 1.304, 0.807, 0.011, brass)
    block("Slotted pin", (x, y, 1.486), (0.635, 0.072, 0.008), ink, 0.003, 0.81)
    for i in range(50):
        a = i * TAU / 50
        block(
            "Edge tooling",
            (x + 0.939 * cos(a), y + 0.939 * sin(a), 0.857),
            (0.024, 0.026, u(0.6, 0.78)),
            brass,
            0.004,
            a,
        )
    for _ in range(33):
        a = u(-1.9, 3.7)
        t = u(0.42, 0.71)
        start = (x + t * cos(a), y + t * sin(a), 1.384)
        v = (u(0.018, 0.147), u(-0.07, -0.035), 0)
        spindle(
            "Hairline",
            start,
            tuple(i + j for i, j in zip(start, v)),
            u(0.0009, 0.0028),
            gold if R.random() < 0.45 else ink,
            n=5,
        )
    # No denominations or documentary labels. Staggered bookkeeping pages.
    # Angular edge highlights and dull graphite dust on the ruled stock.
    for _ in range(74):
        X, Y = R.gauss(-2.2, 2.25), R.gauss(-9.4, 1.0)
        if X < 0.65:
            continue
        r = u(0.005, 0.034)
        V = [(X + cos(i * 1.256) * r * u(0.4, 2), Y + sin(i * 1.256) * r, 0.296) for i in range(5)]
        V.append((X, Y, 0.296 + r * 0.52))
        mesh("Graphite dust", V, [(i, (i + 1) % 5, 5) for i in range(5)], ink)
    # Distant desktop props.
    glass = surface("Oxblood glass", (0.036, 0.006, 0.003), rough=0.16)
    for x, y, r in [(-8.3, 19, 3.3)]:
        block("Ink well", (x, y, 2.28), (r * 2, r * 2, 4.5), glass, 0.7, 0.31)
        disk("Shoulder", x, y, 4.35, r * 0.62, 0.71, glass, 0.12)
        disk("Brass stopper", x, y, 5, r * 0.67, 0.65, brass, 0.09)
        for t in [5.1, 5.45]:
            ring(x, y, t, r * 0.672, 0.046, gold)
    # Rear of the workspace. Only the near rows of the adding machine
    # enter frame, thrown entirely out of focus. No glyphs or readings.
    enamel = surface(
        "Black wrinkle lacquer", (0.003, 0.004, 0.004), (0.027, 0.025, 0.022), 0.19, 0.3, 320, 0.008
    )
    ivory = surface("Aged keys", (0.28, 0.20, 0.1), (0.69, 0.54, 0.31), 0.14, 0.28, 141, 0.001)
    ebony = surface("Dark keys", (0.004, 0.003, 0.003), (0.028, 0.024, 0.018), 0.25, 0.24, 220, 0.001)
    x0, y0, b = 11.95, 31.5, radians(-13)

    def loc(x, y, h):
        return (x0 + x * cos(b) - y * sin(b), y0 + y * cos(b) + x * sin(b), h)

    for name, z, w, h, q, r, mat in [
        ("Cast base", 0.55, 21, 25, 1.08, 0.45, enamel),
        ("Base rim", 1.01, 20.8, 24.8, 0.12, 0.052, steel),
        ("Rounded case", 2.22, 20.4, 24.3, 2.4, 0.68, enamel),
        ("Key tray", 3.4, 17.8, 21, 0.17, 0.07, ebony),
    ]:
        block(name, loc(0, 0, z), (w, h, q), mat, r, b)
    for i in range(8):
        for j in range(6):
            x, y, z = loc((i - 3.5) * 2, -9.1 + j * 2.18, 4.14 + j * 0.26 + u(-0.08, 0.08))
            disk("Key stem", x, y, 3.42, 0.182, z - 3.42, steel)
            disk("Key bezel", x, y, z, 0.799, 0.299, steel, 0.085)
            disk("Key cup", x, y, z + 0.234, 0.733, 0.216, ivory if i in [2, 3, 4, 7] else ebony, 0.099)
    # A black edge binding at the foot of the estimate ledger.
    block("Blotter edge", (-5, -22, -0.12), (47, 6, 0.39), enamel, 0.17, 0.058)

    # A slender sash shadow catches the end of the folio.
    def light(name, loc, tgt, w, h, power, tint):
        data = bpy.data.lights.new(name, "AREA")
        data.energy = power
        data.color = tint
        data.shape = "RECTANGLE"
        data.size = w * C
        data.size_y = h * C
        o = bpy.data.objects.new(name, data)
        bpy.context.collection.objects.link(o)
        o.location = cm(loc)
        o.rotation_euler = (cm(tgt) - o.location).to_track_quat("-Z", "Y").to_euler()

    light("Low winter sun", (-74, 43, 27), (0, 0, 0), 2.2, 2.8, 20, (1, 0.695, 0.41))
    light("High cold sky", (29, 24, 26), (2, 0, 0), 45, 28, 0.85, (0.42, 0.685, 1))
    light("Window strip", (-4, 45, 21), (0, 0, 0), 26, 2, 0.39, (1, 0.88, 0.72))
    light("Long sky bounce", (-20, -8, 22), (3, -4, 0), 4, 22, 0.21, (0.61, 0.76, 1))
    for y, w in [(7.48, 20), (28.05, 5.64), (38, 19)]:
        block("Window joinery", (-37, y, 24), (2, w, 50), desk)
    scene.world = bpy.data.worlds.new("Winter study")
    scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes.get("Background")
    bg.inputs[0].default_value = (0.21, 0.29, 0.39, 1)
    bg.inputs[1].default_value = 0.096
    cam = bpy.data.cameras.new("Desk portrait")
    o = bpy.data.objects.new("Desk portrait", cam)
    bpy.context.collection.objects.link(o)
    scene.camera = o
    cam.lens = 62
    cam.clip_start = 0.01
    cam.dof.use_dof = True
    cam.dof.aperture_fstop = 4.2
    cam.dof.aperture_blades = 9
    for f, loc, point, focus in [
        (1, (-7, -43, 53), (0.05, 3.4, 0.5), (0, 4, 0.42)),
        (49, (2, -40, 31), (0.52, -0.22, 0.5), (0.65, -1.3, 0.85)),
        (96, (10, -31, 14), (2.7, -3.89, 0.7), (3.93, -5.72, 1.29)),
    ]:
        o.location = cm(loc)
        direction = (cm(point) - o.location).normalized()
        o.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        o.keyframe_insert("location", frame=f)
        o.keyframe_insert("rotation_euler", frame=f)
        cam.dof.focus_distance = (cm(focus) - o.location).dot(direction)
        cam.dof.keyframe_insert("focus_distance", frame=f)
    scene.frame_set(1)
