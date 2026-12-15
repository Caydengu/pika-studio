"""Plain-base desk set. Millimetres, face towards -Y, origin on the desk."""

import itertools
from math import atan2, cos, radians, sin, tau

import bpy
from mathutils import Vector

ZERO = (0, 0, 0)


def finish(name, color, rough, metal=0, grain=0, coat=0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.diffuse_color = (*color, 1)
    nodes, link = m.node_tree.nodes, m.node_tree.links.new
    shader = nodes.get("Principled BSDF")
    for key, val in [
        ("Base Color", m.diffuse_color),
        ("Roughness", rough),
        ("Metallic", metal),
        ("Coat Weight", coat),
        ("Coat Roughness", rough * 0.71),
    ]:
        shader.inputs[key].default_value = val
    if grain:
        tex = nodes.new("ShaderNodeTexCoord")
        tex.location = (-950, 250)
        for i, scale in enumerate((0.11, 4.5)):
            noise = nodes.new("ShaderNodeTexNoise")
            noise.location = (-725, 350 - 420 * i)
            noise.inputs["Scale"].default_value = scale
            noise.inputs["Detail"].default_value = 3
            link(tex.outputs["Object"], noise.inputs[0])
            if i == 0:
                ramp = nodes.new("ShaderNodeMapRange")
                ramp.location = (-450, 350)
                ramp.inputs["To Min"].default_value = rough * 0.7
                ramp.inputs["To Max"].default_value = rough * 1.3
                link(noise.outputs[0], ramp.inputs[0])
                link(ramp.outputs[0], shader.inputs["Roughness"])
            else:
                bump = nodes.new("ShaderNodeBump")
                bump.location = (-450, -70)
                bump.inputs["Distance"].default_value = grain * 0.001
                link(noise.outputs[0], bump.inputs["Height"])
                link(bump.outputs[0], shader.inputs["Normal"])
    return m


def part(parent, name, xyz=ZERO, data=None, mat=None, pitch=0):
    o = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(o)
    o.parent = parent
    o.location = xyz
    o.rotation_euler.x = radians(pitch)
    if mat:
        data.materials.append(mat)
    if data is None:
        o.empty_display_size = 6
    return o


def mesh(parent, name, mat, verts, faces, xyz=ZERO, bevel=0, sub=0):
    data = bpy.data.meshes.new(name)
    data.from_pydata(verts, [], faces)
    data.update()
    o = part(parent, name, xyz, data, mat)
    data.polygons.foreach_set("use_smooth", [True] * len(faces))
    if bevel:
        b = o.modifiers.new("Dressed edges", "BEVEL")
        b.width = bevel
        b.segments = 3
        b.harden_normals = True
        o.modifiers.new("Face normals", "WEIGHTED_NORMAL")
    if sub:
        s = o.modifiers.new("Mould radii", "SUBSURF")
        s.levels = s.render_levels = sub
    return o


def loft(parent, name, mat, rings, xyz=ZERO, bevel=0, sub=0, closed=False):
    n = len(rings[0])
    count = n * len(rings)
    faces = []
    for i in range(0, count if closed else count - n, n):
        for a in range(n):
            b = (a + 1) % n
            faces.append((i + a, i + b, (i + n + b) % count, (i + n + a) % count))
    if not closed:
        faces.extend([tuple(reversed(range(n))), tuple(range(count - n, count))])
    return mesh(parent, name, mat, [v for row in rings for v in row], faces, xyz, bevel, sub)


def turned(parent, name, mat, profile, xyz=ZERO, closed=False, n=96):
    rings = [[(r * cos(tau * i / n), r * sin(tau * i / n), z) for i in range(n)] for r, z in profile]
    o = loft(parent, name, mat, rings, xyz, closed=closed)
    if not closed:
        for p in o.data.polygons[-2:]:
            p.use_smooth = False
    return o


def bead(p, mat, r, z, wire):
    turned(
        p,
        "Rolled lip",
        mat,
        [(r + wire * cos(i * tau / 12), z + wire * sin(i * tau / 12)) for i in range(12)],
        closed=True,
    )


def section(z, w, d, r, cy=0, cx=0):
    return [
        (
            cx + sx * (w - r) + r * cos(tau * (k + i / 8) / 4),
            cy + sy * (d - r) + r * sin(tau * (k + i / 8) / 4),
            z,
        )
        for k, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1)))
        for i in range(9)
    ]


def casting(p, name, mat, rows, xyz=ZERO):
    return loft(p, name, mat, [section(*row) for row in rows], xyz, sub=2)


def path(p, name, mat, pts, r):
    c = bpy.data.curves.new(name, "CURVE")
    c.dimensions = "3D"
    c.bevel_depth = r
    c.bevel_resolution = 3
    c.use_fill_caps = True
    points = c.splines.new("POLY").points
    points.add(len(pts) - 1)
    for a, pt in zip(points, pts):
        a.co = (*pt, 1)
    return part(p, name, ZERO, c, mat)


def label(p, mat, body, pos, size, spacing=1):
    c = bpy.data.curves.new("Transfer", "FONT")
    c.body = body
    c.align_x = c.align_y = "CENTER"
    c.size = size
    c.bevel_depth = 0.032 if body.isalpha() else 0.04
    c.bevel_resolution = 1
    c.space_character = spacing
    c.resolution_u = 6
    return part(p, body, pos, c, mat)


def polar(r, a, z):
    return (r * cos(radians(a)), r * sin(radians(a)), z)


def plate(p, mat):
    # Each cutout is stitched to an annular sector. Weld radial seams by position.
    verts, faces, ids = [], [], {}

    def index(v):
        key = tuple(round(t, 5) for t in v)
        if key not in ids:
            ids[key] = len(verts)
            verts.append(v)
        return ids[key]

    def bridge(a, b):
        for i in range(len(a)):
            faces.append((a[i - 1], a[i], b[i], b[i - 1]))

    def wall(a, b):
        for i in range(1, len(a)):
            faces.append((a[i - 1], a[i], b[i], b[i - 1]))

    for k in range(11):
        start = 13.5 + k * 27
        arc = 90 if k == 10 else 27
        n = 40 if k == 10 else 12
        outside, inside = [], []
        for z in [2.2, 4.9]:
            outer = [polar(49, start + arc * i / n, z) for i in range(n + 1)]
            inner = [polar(26, start + arc * i / n, z) for i in range(n + 1)]
            outside.append(list(map(index, outer)))
            inside.append(list(map(index, inner)))
            if k == 10:
                continue
            border = outer[:-1] + [polar(49 - 23 * i / n, start + arc, z) for i in range(n)]
            border += inner[:0:-1] + [polar(26 + 23 * i / n, start, z) for i in range(n)]
            x, y, _ = polar(37.8, start + arc / 2, z)
            hole = [atan2(v - y, u - x) for u, v, _ in border]
            rim = [index((x + 7.85 * cos(a), y + 7.85 * sin(a), z)) for a in hole]
            edge = list(map(index, border))
            if z < 3:
                bridge(rim, edge)
                bottom = rim
            else:
                bridge(edge, rim)
                bridge(rim, bottom)
        wall(*outside)
        wall(*reversed(inside))
        if k == 10:
            for j, z in enumerate((2.2, 4.9)):
                for i in range(1, n + 1):
                    f = [
                        outside[j][i - 1],
                        outside[j][i],
                        inside[j][i],
                        inside[j][i - 1],
                    ]
                    if i == 1:
                        f.extend(index(polar(26 + 23 * h / 12, start, z)) for h in range(1, 12))
                    if i == n:
                        f[2:2] = [index(polar(49 - 23 * h / 12, start + arc, z)) for h in range(1, 12)]
                    faces.append(f if j else f[::-1])
    return mesh(p, "Finger plate • at rest", mat, verts, faces, bevel=0.47)


def dial(root, shell, edge, nickel, ink):
    d = part(root, "Dial • 27° divisions", (0, -48, 54), pitch=47)
    enamel = finish("Vitreous enamel", (0.78, 0.70, 0.52), 0.29)
    card = finish("Buff subscriber slip", (0.74, 0.606, 0.39), 0.6, grain=0.018, coat=0.18)
    # Tanning beneath the clear cover varies slightly across the paper.
    nodes, link = card.node_tree.nodes, card.node_tree.links.new
    mottling = nodes.new("ShaderNodeValToRGB")
    mottling.location = (-420, 635)
    low, high = mottling.color_ramp.elements
    low.position, low.color = 0.2, (0.62, 0.466, 0.264, 1)
    high.position, high.color = 0.8, (0.81, 0.696, 0.486, 1)
    link(nodes.get("Noise Texture").outputs[0], mottling.inputs[0])
    link(mottling.outputs[0], nodes.get("Principled BSDF").inputs["Base Color"])
    red = finish("Oxblood", (0.35, 0.028, 0.012), 0.36)
    wheel = finish("Finger-polished black enamel", (0.017, 0.014, 0.012), 0.28, 0.19, 0.004, 0.14)
    turned(
        d,
        "Dial housing",
        shell,
        [(48, -21), (52, -12), (52, -5), (51.7, -3), (51, -2.5), (49, -2), (48, -1)],
        n=144,
    )
    bead(d, edge, 50.35, -2, 0.59)
    turned(d, "Number ring", enamel, [(47, -2), (47, -0.4), (46.8, -0.1), (46, 0)], n=144)
    for i, letters in enumerate(["", "ABC", "DEF", "GHI", "JKL", "MN", "PRS", "TUV", "WXY", "O"]):
        x, y, z = polar(37.8, (i + 1) * 27, 0.045)
        if letters:
            label(d, ink, letters, (x, y + 2.17, z), 5.35, spacing=0.95)
        label(d, red, str((i + 1) % 10), (x, y - 2.55 if letters else y, z), 6.65)
    # Fingers burnish a broad annulus. Keep clouding in the highlights.
    nodes, link = wheel.node_tree.nodes, wheel.node_tree.links.new
    radial = nodes.new("ShaderNodeVectorMath")
    radial.operation = "LENGTH"
    radial.location = (-700, 630)
    link(nodes.get("Texture Coordinate").outputs["Object"], radial.inputs[0])
    polish = nodes.new("ShaderNodeMapRange")
    polish.location = (-450, 690)
    for index, value in enumerate((31, 45, 1.14, 0.74), 1):
        polish.inputs[index].default_value = value
    link(radial.outputs["Value"], polish.inputs[0])
    wear = nodes.new("ShaderNodeMath")
    wear.operation = "MULTIPLY"
    wear.location = (-210, 480)
    link(polish.outputs[0], wear.inputs[0])
    link(nodes.get("Map Range").outputs[0], wear.inputs[1])
    link(wear.outputs[0], nodes.get("Principled BSDF").inputs["Roughness"])
    plate(d, wheel)
    turned(
        d,
        "Card holder",
        edge,
        [
            (25, -1),
            (26.4, 1),
            (26.4, 4.8),
            (26, 5.8),
            (25, 6.5),
            (24, 6.75),
            (23, 6.4),
            (22.7, 6),
            (22, 5.8),
        ],
    )
    bead(d, nickel, 23.35, 6.37, 0.32)
    bead(d, wheel, 25.65, 5.96, 0.44)
    turned(d, "Directory card", card, [(22.9, 5.85), (22.9, 6.02)])
    for y in [-8.6, 8.6]:
        path(d, "Printer’s rule", ink, [(-21, y, 6.06), (21, y, 6.06)], 0.12)
    bead(d, ink, 21.8, 6.05, 0.105)
    bead(d, ink, 21.2, 6.05, 0.07)
    for y in (-9.7, 9.7):
        path(d, "Hairline", ink, [(-19, y, 6.06), (19, y, 6.06)], 0.055)
    stop = part(d, "Finger stop")
    stop.rotation_euler.z = radians(23)
    # A pressed strip, rolled around the edge of the number ring.
    rings = []
    for y, z, width, bend in [
        (-50.9, -5, 7, 90),
        (-50.9, -4, 7, 90),
        (-50.9, 6.5, 7, 90),
        (-50.8, 7.4, 7, 66),
        (-50.1, 8.2, 7, 38),
        (-49.2, 8.5, 7, 8),
        (-46, 8.8, 6.5, 4),
        (-41, 9.2, 4.2, 6),
        (-36, 10, 3.1, 15),
        (-33, 11, 2.8, 24),
        (-31, 12.5, 2.6, 36),
        (-30.2, 13.1, 2.2, 36),
        (-30, 13.3, 1, 36),
    ]:
        a = radians(bend)
        rings.append([(x, y - v * sin(a), z + v * cos(a)) for x, v, _ in section(0, width, 0.95, 0.48)])
    loft(stop, "Pressed nickel finger stop", nickel, rings[::-1], sub=2)
    for x in (-4.25, 4.25):
        stud = part(stop, "Stop fastener", (x, -47.75, 9.36), pitch=5)
        turned(stud, "Rivet", edge, [(1.06, -0.3), (1.06, 0.14), (0.88, 0.32), (0.51, 0.39)], n=32)


def body(p, shell, edge, ink, nickel):
    for x in (-84, 84):
        for y in (-61, 61):
            turned(p, "Felt pad", ink, [(10, 0), (10.7, 0.6), (10.7, 3.5)], (x, y, 0), n=32)
    casting(
        p,
        "Plain plinth",
        edge,
        [
            (2.7, 101, 78, 7),
            (2.7, 104, 81, 8),
            (3.4, 105, 82, 8),
            (5, 105, 82, 8),
            (14, 103, 80, 7),
            (16, 102.6, 79.6, 7),
            (16.5, 102, 79, 7),
            (16.5, 98, 75, 7),
        ],
    )
    casting(
        p,
        "Parting line",
        ink,
        [(16, 100, 77, 7), (16.5, 100, 77, 7), (17.8, 99.5, 76.5, 7), (18, 98, 74, 7)],
    )
    casting(
        p,
        "Pyramid",
        shell,
        [
            (17.5, 96, 73, 6),
            (17.5, 99, 76, 6),
            (18.6, 100, 77, 7),
            (21, 100, 77, 7),
            (24, 98, 75, 8),
            (26, 94, 72, 9),
            (30, 82, 66, 10, 1.3),
            (44, 62, 53, 11, 3.8),
            (63, 47, 40, 10, 7.2),
            (83, 39, 29, 9, 12.8),
            (90, 38, 26, 8, 15),
            (93, 36, 24, 7, 16),
            (95, 33, 22, 7, 17),
            (97, 30, 21, 6, 18),
            (100, 29, 21, 5, 18),
            (104, 29, 21, 5, 18),
            (105, 28, 20, 5, 18),
        ],
    )
    c = part(p, "Saddle", (0, 18, 0))
    casting(
        c,
        "Cradle apron",
        edge,
        [
            (102, 28, 20, 4),
            (103, 31, 22, 5),
            (105, 32, 23, 5),
            (108, 36, 23, 5),
            (111, 42, 22, 5),
            (114, 47, 21, 4),
            (116, 48, 20, 4),
            (118, 46, 19, 4),
            (118, 41, 18, 3),
        ],
    )
    casting(
        c,
        "Hook switch",
        shell,
        [
            (117, 33, 17, 3),
            (118, 35, 18, 4),
            (122, 36, 19, 4),
            (125, 36, 19, 4),
            (126, 34, 17, 3),
        ],
    )
    for sign in (-1, 1):
        for side in (-1, 1):
            rows = [
                (z, w, d, 2.2, y * side, x * sign)
                for z, w, d, x, y in [
                    (108, 7, 6, 34, 15),
                    (111, 8, 7, 40, 15),
                    (112, 9, 7, 46, 16),
                    (113, 9, 6, 48, 17),
                    (116, 9, 5, 49, 19),
                    (125, 8.5, 3.4, 49, 22),
                    (135, 8, 3.5, 49, 24),
                    (140, 8, 3.8, 49, 26),
                    (142, 8, 3.8, 49, 27),
                    (143, 7, 3, 49, 27),
                    (143, 6, 2.5, 49, 27),
                ]
            ]
            casting(c, "Cradle horn", shell, rows)
        turned(
            c,
            "Plunger",
            nickel,
            [(4, 115), (4, 125), (3, 126)],
            (sign * 30, 0, 0),
            n=32,
        )


def handset(p, shell, edge, ink):
    rec = part(p, "Handset", (0, 18, 0))
    grip = [
        (0, 18, 15, 139),
        (22, 18, 15, 138.5),
        (52, 17, 14, 137),
        (72, 16, 13.5, 135),
        (80, 17, 13.8, 133),
        (86, 20, 13.5, 130),
        (93, 24, 12, 126.5),
        (102, 26, 11, 123),
        (112, 22, 9, 121),
        (121, 12, 6, 119),
    ]
    rows = [(-x, w, h, z) for x, w, h, z in grip[:0:-1]] + grip
    rings = [[(x, y, z + v) for y, v, _ in section(0, w, h, h * 0.87)] for x, w, h, z in rows]
    handle = loft(rec, "Bowed grip", shell, rings, sub=2)
    # Blend the earpieces into the handle as a single compression moulding.
    for sign in (-1, 1):
        cup = part(rec, "Receiver" if sign == 1 else "Transmitter", (sign * 99, 0, 122))
        cup.rotation_euler.y = radians(10 * sign)
        bell = turned(
            cup,
            "Cup",
            shell,
            [
                (25, -22),
                (29, -21),
                (29.4, -19),
                (28.8, -9),
                (28.5, -6),
                (27.7, -3),
                (26, -1),
                (23, 1),
                (17, 3),
                (10, 3.5),
                (3, 3.6),
            ],
        )
        boolean = handle.modifiers.new("Continuous shoulder", "BOOLEAN")
        boolean.operation = "UNION"
        boolean.object = bell
        boolean.solver = "FAST"
        bell.hide_render = True
        bell.hide_set(True)
        turned(
            cup,
            "Ferrule",
            edge,
            [(28, -24), (31, -23), (31, -19), (30.8, -17.8), (29.7, -17), (27, -17)],
        )
        bead(cup, shell, 30.1, -17.65, 0.43)
        bead(cup, ink, 30.3, -23.4, 0.6)
        if sign == 1:
            turned(
                cup,
                "Receiver cap",
                shell,
                [
                    (3, -39),
                    (14, -39.5),
                    (23, -42),
                    (28, -42.5),
                    (31, -41.5),
                    (33, -39),
                    (33.5, -35),
                    (32, -25),
                    (31.5, -24),
                    (31, -23.9),
                    (27, -23.9),
                ],
            )
            for i in range(7):
                pos = polar(6 if i else 0, i * 60, -39.6)
                turned(
                    cup,
                    "Acoustic port",
                    ink,
                    [(1, 0), (1.18, 0.25), (1.18, 1.3)],
                    pos,
                    n=20,
                )
            bead(cup, edge, 32.5, -28, 0.25)
        else:
            turned(
                cup,
                "Microphone collar",
                shell,
                [
                    (14, -41),
                    (25, -40),
                    (31, -39),
                    (33, -37.5),
                    (34, -36),
                    (34, -34),
                    (32, -25),
                    (31.5, -24),
                    (30, -23.9),
                    (28, -23.9),
                ],
            )
            bead(cup, edge, 33.85, -34, 0.4)
            # Oblique, open mouthpiece.
            rings = []
            for r, z, tilt, offset in [
                (8, -39, 0, 0),
                (24, -38, 0, 0),
                (26, -40, 3, 0),
                (25, -44, 9, 0),
                (22, -51, 18, 1.5),
                (19, -59, 28, 3),
                (17, -66, 35, 6),
                (16.5, -68, 36, 7),
                (15, -69, 36, 7),
                (13.5, -68, 36, 7),
                (13, -66, 35, 6),
                (12, -58, 24, 4),
                (8, -52, 15, 2),
            ]:
                a = radians(tilt)
                rings.append(
                    [
                        (
                            offset + r * cos(tau * i / 64) * cos(a),
                            r * sin(tau * i / 64),
                            z + r * cos(tau * i / 64) * sin(a),
                        )
                        for i in range(64)
                    ]
                )
            loft(cup, "Speaking trumpet", shell, rings[::-1], sub=2)
    remesh = handle.modifiers.new("Mould", "REMESH")
    remesh.mode = "VOXEL"
    remesh.voxel_size = 0.69
    smooth = handle.modifiers.new("Fillets", "SMOOTH")
    smooth.factor = 1
    smooth.iterations = 18
    # Bake this single piece so that it has no hidden operands.
    bpy.context.view_layer.update()
    evaluated = handle.evaluated_get(bpy.context.evaluated_depsgraph_get())
    data = bpy.data.meshes.new_from_object(evaluated)
    handle.modifiers.clear()
    old = handle.data
    handle.data = data
    bpy.data.meshes.remove(old)
    for o in list(rec.children_recursive):
        if o.hide_render:
            operand = o.data
            bpy.data.objects.remove(o, do_unlink=True)
            bpy.data.meshes.remove(operand)
    data.polygons.foreach_set("use_smooth", [True] * len(data.polygons))
    plug = part(rec, "Cord bushing", (-123, 0, 113))
    plug.rotation_euler.y = radians(-87)
    turned(
        plug,
        "Retaining nut",
        edge,
        [(6, 0), (6, 5), (5.5, 6), (4, 6.7), (3.5, 11)],
        n=48,
    )
    for i in range(3):
        bead(plug, ink, 3.9 - i * 0.27, 7 + i * 1.6, 0.48)


def braid(p, mat, knots):
    # Parallel-transport a frame down a cubic path, then wind three cloth leads.
    from mathutils.geometry import interpolate_bezier

    points = []
    for k in range(0, len(knots) - 1, 3):
        q = list(map(Vector, knots[k : k + 4]))
        samples = int(sum((v - u).length for u, v in itertools.pairwise(q)) * 1.35) + 3
        points.extend(interpolate_bezier(*q, samples)[:-1])
    strands = [[], [], []]
    u = Vector((0, 0, 1))
    phase = 0
    for a, b in itertools.pairwise(points):
        tangent = (b - a).normalized()
        v = tangent.cross(u).normalized()
        u = v.cross(tangent)
        for j, strand in enumerate(strands):
            angle = phase + j * tau / 3
            strand.append(a + 1.36 * (cos(angle) * u + sin(angle) * v))
        phase += tau * (b - a).length / 22
    for strand in strands:
        path(p, "Cloth strand", mat, strand, 1.21)


def cords(p, edge):
    twill = finish("Woven umber cotton", (0.042, 0.021, 0.012), 0.78, grain=0.07)
    twill.node_tree.nodes.get("Principled BSDF").inputs["Sheen Weight"].default_value = 0.21
    for x in (-18, 18):
        jack = part(p, "Rear grommet", (x, 76, 11), pitch=-90)
        turned(jack, "Lead out", edge, [(6, -3), (6, 5), (5.2, 6.5), (3.5, 10)], n=40)
    braid(
        p,
        twill,
        [
            (-132, 18, 113),
            (-180, 20, 112),
            (-139, -84, 2.57),
            (-161, -98, 2.57),
            (-216, -133, 2.57),
            (-225, -12, 2.57),
            (-167, 24, 2.57),
            (-134, 44, 2.57),
            (-135, 114, 2.57),
            (-91, 116, 2.57),
            (-41, 118, 2.57),
            (-18, 115, 11),
            (-18, 82, 11),
        ],
    )
    braid(
        p,
        twill,
        [
            (18, 82, 11),
            (18, 126, 11),
            (96, 108, 2.57),
            (126, 137, 2.57),
            (165, 174, 2.57),
            (127, 206, 2.57),
            (167, 270, 2.57),
        ],
    )


def build_phone():
    """Link a static desk set to the active collection and return its root Empty."""
    root = part(None, "Plain-base desk telephone")
    shell = finish("Black phenolic", (0.010, 0.008, 0.006), 0.247, grain=0.003, coat=0.28)
    edge = finish("Polished rim", (0.015, 0.013, 0.011), 0.203, 0.12, 0.004, 0.28)
    ink = finish("Lampblack", (0.005, 0.004, 0.003), 0.52)
    nickel = finish("Worn nickel", (0.49, 0.423, 0.31), 0.28, 0.92, 0.005)
    body(root, shell, edge, ink, nickel)
    handset(root, shell, edge, ink)
    dial(root, shell, edge, nickel, ink)
    cords(root, edge)
    return root
