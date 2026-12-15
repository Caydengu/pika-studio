"""Pocket timekeeper for illustrative scenes, Blender 4.2. Coordinates in mm.
Inspired by the materials and overall dimensions of SMG L2015-3341.
Exterior only. All profiles, dial lettering and engraved bands are procedural.
"""

import bpy
from math import sin, cos, pi, tau

DIAL = 19.5
SUB = 19.15
OFFSET = -11.7
APEX = 25.0


def _finish(name, light, dark, metal, roughness, grain, relief):
    """A little tarnish in the hollows, and a finely mottled surface."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes, link = mat.node_tree.nodes, mat.node_tree.links.new
    bsdf = nodes.get("Principled BSDF")
    bsdf.inputs["Metallic"].default_value = metal
    bsdf.inputs["Roughness"].default_value = roughness
    mat.diffuse_color = (*light, 1)

    def node(kind, x, y):
        n = nodes.new("ShaderNode" + kind)
        n.location = (x, y)
        return n

    coord = node("TexCoord", -1080, 180)
    for scale, y in ((0.52, 320), (grain, -140)):
        noise = node("TexNoise", -840, y)
        noise.inputs["Scale"].default_value = scale
        noise.inputs["Detail"].default_value = 4
        link(coord.outputs["Object"], noise.inputs["Vector"])
        if y > 0:
            color = node("ValToRGB", -565, y)
            for stop, val, rgb in zip(color.color_ramp.elements, (0.24, 0.61), (dark, light)):
                stop.position, stop.color = val, (*rgb, 1)
            link(noise.outputs[0], color.inputs[0])
            link(color.outputs[0], bsdf.inputs["Base Color"])
            r = node("MapRange", -275, 340)
            r.inputs["To Min"].default_value = roughness * 1.6
            r.inputs["To Max"].default_value = roughness * 0.43
            link(noise.outputs[0], r.inputs[0])
            link(r.outputs[0], bsdf.inputs["Roughness"])
        else:
            bump = node("Bump", -310, -100)
            bump.inputs["Distance"].default_value = relief * 0.001
            link(noise.outputs[0], bump.inputs["Height"])
            link(bump.outputs[0], bsdf.inputs["Normal"])
    return mat


def _crystal():
    # Thin crystal approximation keeps ink crisp at shallow depths of field.
    mat = bpy.data.materials.new("Crystal | edge reflections")
    mat.use_nodes = True
    nodes, link = mat.node_tree.nodes, mat.node_tree.links.new
    nodes.clear()

    def node(kind, x, y):
        n = nodes.new("ShaderNode" + kind)
        n.location = (x, y)
        return n

    fresnel = node("Fresnel", -640, 330)
    fresnel.inputs[0].default_value = 1.48
    gain = node("Math", -420, 330)
    gain.operation = "MULTIPLY"
    gain.inputs[1].default_value = 0.72
    link(fresnel.outputs[0], gain.inputs[0])
    through = node("BsdfTransparent", -420, 100)
    through.inputs[0].default_value = (0.991, 0.998, 1, 1)
    glint = node("BsdfAnisotropic", -420, -80)
    glint.inputs["Roughness"].default_value = 0.065
    mix = node("MixShader", -140, 160)
    for n, slot in zip((gain, through, glint), mix.inputs):
        link(n.outputs[0], slot)
    link(mix.outputs[0], node("OutputMaterial", 100, 160).inputs[0])
    return mat


def _object(name, data, parent, pos):
    ob = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(ob)
    ob.parent, ob.location = parent, pos
    return ob


def _mesh(name, parent, mat, verts, faces, pos=(0, 0, 0), smooth=True, bevel=0):
    data = bpy.data.meshes.new(name)
    data.from_pydata(verts, [], faces, shade_flat=not smooth)
    data.materials.append(mat)
    ob = _object(name, data, parent, pos)
    if bevel:
        b = ob.modifiers.new("Soft cut edge", "BEVEL")
        b.width, b.segments, b.harden_normals = bevel, 3, True
        ob.modifiers.new("Face normals", "WEIGHTED_NORMAL")
    return ob


def _turn(name, parent, mat, profile, pos=(0, 0, 0), steps=288):
    # Each meridian follows the surface from underside to top. Optional third
    # coordinate slides the centre of a ring, e.g. the eccentric seconds well.
    verts, faces, last = [], [], []
    angles = [(cos(tau * i / steps), sin(tau * i / steps)) for i in range(steps)]
    for radius, z, *shift in profile:
        y = shift[0] if shift else 0
        ring = []
        for c, s in angles if radius else [(0, 0)]:
            ring.append(len(verts))
            verts.append((radius * c, y + radius * s, z))
        if last:
            for i in range(steps):
                if len(last) == 1:
                    faces.append((last[0], ring[i], ring[i - 1]))
                elif len(ring) == 1:
                    faces.append((last[i - 1], last[i], ring[0]))
                else:
                    faces.append((last[i - 1], last[i], ring[i], ring[i - 1]))
        last = ring
    return _mesh(name, parent, mat, verts, faces, pos)


def _wire(name, parent, mat, paths, radius, pos=(0, 0, 0), closed=False):
    data = bpy.data.curves.new(name, "CURVE")
    data.dimensions = "3D"
    data.bevel_depth, data.bevel_resolution = radius, (6 if radius > 0.5 else 2)
    data.use_fill_caps = True
    for pts in paths:
        spline = data.splines.new("POLY")
        spline.points.add(len(pts) - 1)
        spline.points.foreach_set("co", [v for p in pts for v in (*p, 1.0)])
        spline.use_cyclic_u = closed
    data.materials.append(mat)
    return _object(name, data, parent, pos)


def _reed(name, root, mat, r, z, depth, y=0):
    _wire(
        name,
        root,
        mat,
        [[(r * cos(i * tau / 320), r * sin(i * tau / 320), 0) for i in range(320)]],
        depth,
        (0, y, z),
        True,
    )


def _case(root, silver, shade, trim):
    _turn(
        "Silver | dished back",
        root,
        silver,
        [
            (0, 0),
            (9, 0),
            (11, 0.035),
            (14, 0.22),
            (17, 0.55),
            (20, 1.1),
            (22, 1.7),
            (23.4, 2.35),
            (24.6, 3.15),
            (25.6, 4.2),
            (26.3, 5.4),
            (26.7, 6.45),
            (26.75, 6.88),
            (26.6, 7.05),
            (26.29, 7.18),
            (25, 7.2),
            (0, 7.2),
        ],
    )
    _turn(
        "Silver | case middle",
        root,
        silver,
        [
            (0, 7.31),
            (25, 7.31),
            (26.45, 7.32),
            (26.83, 7.49),
            (27.11, 7.83),
            (27.48, 8.59),
            (27.8, 9.62),
            (27.96, 10.77),
            (28, 11.53),
            (27.96, 12.16),
            (27.8, 13.35),
            (27.4, 14.56),
            (27, 15.31),
            (26.77, 15.59),
            (26.47, 15.7),
            (24, 15.7),
            (0, 15.7),
        ],
    )
    _turn(
        "Silver | raised bezel",
        root,
        silver,
        [
            (25, 15.85),
            (26.45, 15.85),
            (26.74, 15.94),
            (26.91, 16.14),
            (26.93, 16.45),
            (26.76, 16.94),
            (26.21, 18.05),
            (25.82, 18.58),
            (25.59, 18.74),
            (25.51, 18.9),
            (25.53, 19.1),
            (25.39, 19.52),
            (25.12, 19.93),
            (24.88, 20.10),
            (24.45, 20.28),
            (24.15, 20.3),
            (23.96, 20.24),
            (23.87, 20.12),
            (23.83, 19.89),
            (23.85, 19.6),
            (23.98, 19.35),
            (24.2, 19.22),
            (24.2, 15.85),
            (25, 15.85),
        ],
    )
    _turn(
        "Silver | inner case",
        root,
        shade,
        [(26.34, 6.95), (26.34, 7.5), (26.27, 15.43), (26.27, 16.16), (25, 18.5), (0, 18.5)],
    )
    for r, z, d, m in [
        (26.65, 6.95, 0.11, silver),
        (27.1, 7.94, 0.115, silver),
        (27.04, 15.22, 0.14, silver),
        (26.93, 16.42, 0.1, silver),
        (25.56, 18.9, 0.085, shade),
        (24.99, 20.03, 0.074, silver),
        (23.85, 19.77, 0.105, trim),
    ]:
        _reed("Bezel | milled edge", root, m, r, z, d)
    # Interlaced waves follow the slope of the bezel.
    lines = []
    for phase in (0, pi):
        wave = []
        for i in range(1920):
            a = tau * i / 1920
            t = sin(120 * a + phase)
            r = 26.49 - 0.28 * t - 0.039 * t * t
            wave.append((r * cos(a), r * sin(a), 17.59 + 0.52 * t))
        lines.append(wave)
    _wire("Bezel | rose engine waves", root, shade, lines, 0.044, closed=True)
    # Barrel hinge with relieved ends, below six.
    for x, span in [(-4.45, 2.28), (-2.09, 4.18), (2.17, 2.28)]:
        ob = _turn(
            "Hinge | knuckle",
            root,
            silver,
            [(0, 0), (0.68, 0), (0.78, 0.1), (0.78, span - 0.1), (0.68, span), (0, span)],
            (x, -26.91, 15.81),
            64,
        )
        ob.rotation_euler.y = pi / 2
    stem = _turn(
        "Pendant | turned shank",
        root,
        silver,
        [
            (3.5, 26.8),
            (3.5, 27.83),
            (3.43, 28.12),
            (3.18, 28.34),
            (2.85, 28.45),
            (2.67, 28.64),
            (2.44, 28.91),
            (2.18, 29.66),
            (2.11, 30.28),
            (2.13, 31.14),
            (2.32, 31.78),
            (2.65, 32.26),
            (2.9, 32.4),
            (2.97, 32.58),
            (2.88, 32.82),
            (2.57, 32.9),
            (2.6, 33.18),
            (2.9, 33.45),
            (3.12, 33.92),
            (3.12, 34.39),
            (2.94, 34.89),
            (2.46, 35.45),
            (1.79, 35.87),
            (0.94, 36.12),
            (0, 36.19),
        ],
        (0, 0, 11.6),
        96,
    )
    stem.rotation_euler.x = -pi / 2
    bow = []
    for i in range(256):
        a = i * tau / 256
        bow.append((8.45 * cos(a) * (1 + 0.12 * sin(a)), 41.59 + 7.39 * sin(a), 11.6))
    _wire("Pendant | silver bow", root, silver, [bow], 1.02, closed=True)
    for side in (-1, 1):
        cap = _turn(
            "Pendant | bow socket",
            root,
            silver,
            [(1.47, 2.42), (1.53, 2.79), (1.52, 3.05), (1.39, 3.21), (1.18, 3.31), (0.87, 3.3)],
            (0, 34.68, 11.6),
            72,
        )
        cap.rotation_euler.y = side * pi / 2


def _dial(root, enamel, ink, shadow):
    _turn(
        "Enamel | sunk seconds",
        root,
        enamel,
        [
            (24.5, 18.72),
            (24.35, 19.35),
            (24, 19.5),
            (23.5, DIAL),
            (8.0, DIAL, OFFSET),
            (7.68, DIAL, OFFSET),
            (7.57, 19.48, OFFSET),
            (7.45, 19.4, OFFSET),
            (7.34, 19.24, OFFSET),
            (7.17, 19.17, OFFSET),
            (7.05, SUB, OFFSET),
            (6.95, SUB, OFFSET),
            (0, SUB, OFFSET),
        ],
    )
    _reed("Seconds | well rim", root, shadow, 7.6, DIAL - 0.015, 0.034, OFFSET)
    for r, d, z, y in (
        (23, 0.031, DIAL, 0),
        (21.72, 0.037, DIAL, 0),
        (6.79, 0.034, SUB, OFFSET),
        (5.79, 0.027, SUB, OFFSET),
    ):
        _reed("Chapter ring", root, ink, r, z, d, y)

    # Print the dial as one painted surface. Local coordinates for each mark
    # have +y pointing outwards and +x in the clockwise direction.
    verts, faces = [], []

    def mark(points, depth=0.008):
        c, s = cos(a), sin(a)
        k = len(verts)
        verts.extend((x * c + y * s, shift - x * s + y * c, z + depth) for x, y in points)
        faces.append(tuple(range(k, k + len(points))))

    def stroke(x0, x1, y0, y1, w, depth=0.008):
        h = w / 2
        mark([(x0 - h, y0), (x0 + h, y0), (x1 + h, y1), (x1 - h, y1)], depth)

    for shift, z, r, span in [(0, DIAL, 23, 1.28), (OFFSET, SUB, 6.79, 1)]:
        for minute in range(60):
            a = tau * minute / 60
            big = minute % 5 == 0
            w = (0.26 if big else 0.102) if not shift else (0.122 if big else 0.06)
            stroke(0, 0, r - span * (1 if big or not shift else 0.64), r, w)
            if big and not shift:
                mark(
                    [
                        (0.259 * cos(tau * j / 28), r - span - 0.39 + 0.259 * sin(tau * j / 28))
                        for j in range(28)
                    ]
                )
    shift, z = 0, DIAL
    bottom, top = 15.85, 20.71
    for hour, text in enumerate("XII I II III IIII V . VII VIII IX X XI".split()):
        if text == ".":
            continue
        widths = {"I": 1.1, "X": 2.55, "V": 2.51}
        x = -sum(widths[c] for c in text) / 2
        for ch in text:
            w = widths[ch]
            a = hour * tau / 12 + (x + w / 2) / 18.28
            x += w

            def serif(cx, h, half):
                stroke(cx, cx, h - 0.063, h + 0.063, half * 2, 0.012)

            if ch == "I":
                stroke(0, 0, bottom, top, 0.432)
                for h in (bottom, top):
                    serif(0, h, 0.464)
            elif ch == "V":
                stroke(0.08, -0.97, bottom, top, 0.43)
                stroke(0.19, 1.075, bottom, top, 0.127, 0.01)
                for cx in (-0.96, 1.03):
                    serif(cx, top, 0.403)
            else:
                stroke(1.01, -1.01, bottom, top, 0.49)
                stroke(-1.04, 1.04, bottom, top, 0.14, 0.01)
                for h in (bottom, top):
                    for cx in (-1.02, 1.02):
                        serif(cx, h, 0.368)
    _mesh("Kiln black | hours and divisions", root, ink, verts, faces, smooth=False)
    _figures(root, ink)


def _figures(root, ink):
    # Fine pen figures, with the baselines following the seconds circle.
    paths = []
    oval = [(0.325 * cos(tau * i / 32), 0.628 * sin(tau * i / 32)) for i in range(33)]
    shapes = {
        "0": [oval],
        "1": [[(-0.23, 0.41), (0.02, 0.63), (0.02, -0.61)], [(-0.23, -0.61), (0.26, -0.61)]],
        "2": [
            [
                (-0.31, 0.36),
                (-0.26, 0.53),
                (-0.13, 0.62),
                (0.1, 0.62),
                (0.27, 0.5),
                (0.31, 0.29),
                (0.24, 0.09),
                (-0.32, -0.58),
                (0.27, -0.58),
                (0.35, -0.42),
            ]
        ],
        "3": [
            [
                (-0.31, 0.42),
                (-0.19, 0.57),
                (0.03, 0.63),
                (0.23, 0.52),
                (0.29, 0.35),
                (0.24, 0.15),
                (0.01, 0.03),
                (-0.12, 0.02),
                (0.1, 0.02),
                (0.26, -0.1),
                (0.31, -0.28),
                (0.26, -0.48),
                (0.1, -0.61),
                (-0.1, -0.62),
                (-0.28, -0.51),
                (-0.33, -0.35),
            ]
        ],
        "4": [[(0.16, -0.63), (0.16, 0.62), (-0.38, -0.24), (0.39, -0.24)]],
        "5": [
            [
                (0.29, 0.6),
                (-0.24, 0.6),
                (-0.29, 0.06),
                (-0.1, 0.14),
                (0.1, 0.13),
                (0.26, 0.02),
                (0.32, -0.24),
                (0.26, -0.47),
                (0.11, -0.61),
                (-0.12, -0.61),
                (-0.3, -0.48),
                (-0.33, -0.35),
            ]
        ],
        "6": [
            [
                (0.26, 0.62),
                (0.05, 0.57),
                (-0.13, 0.42),
                (-0.27, 0.17),
                (-0.32, -0.18),
                (-0.27, -0.43),
                (-0.15, -0.59),
                (0.07, -0.62),
                (0.25, -0.53),
                (0.32, -0.3),
                (0.29, -0.06),
                (0.16, 0.09),
                (-0.06, 0.13),
                (-0.23, 0.04),
                (-0.31, -0.11),
            ]
        ],
    }
    for i in range(6):
        for j, ch in enumerate(str(i or 6) + "0"):
            a = tau * i / 6 + (j - 0.5) * 0.2
            for path in shapes[ch]:
                if ch in "2356":
                    # Round curved strokes, keeping the terminals square.
                    for _ in range(2):
                        soft = [path[0]]
                        for u, v, t in zip(path, path[1:], path[2:]):
                            if (v[0] - u[0]) * (t[0] - v[0]) + (v[1] - u[1]) * (t[1] - v[1]) < 0:
                                soft.append(v)
                            else:
                                soft.extend(
                                    tuple(0.25 * x + 0.75 * y for x, y in zip(pt, v)) for pt in (u, t)
                                )
                        path = soft + [path[-1]]
                paths.append(
                    [
                        (x * cos(a) + (4.69 + y) * sin(a), -x * sin(a) + (4.69 + y) * cos(a), 0)
                        for x, y in path
                    ]
                )
    _wire("Seconds | fired figures", root, ink, paths, 0.057, (0, OFFSET, SUB + 0.007))


def _hand(root, name, metal, pos, side, depth, edge, period, elapsed, duration):
    # One side from tail to tip, mirror it and bevel the knife edges.
    border = side + [(-x, y) for x, y in reversed(side) if x > 0]
    n = len(border)
    verts = [(x, y, h) for h in (0, depth) for x, y in border]
    faces = [tuple(reversed(range(n))), tuple(range(n, 2 * n))]
    faces.extend((j, (j + 1) % n, n + (j + 1) % n, n + j) for j in range(n))
    ob = _mesh(name, root, metal, verts, faces, pos, False, edge)
    for frame, seconds in duration:
        ob.rotation_euler.z = -tau * (elapsed + seconds) / period
        ob.keyframe_insert(data_path="rotation_euler", index=2, frame=frame)
    for curve in ob.animation_data.action.fcurves:
        curve.extrapolation = "LINEAR"
        for point in curve.keyframe_points:
            point.interpolation = "LINEAR"
    ob.rotation_euler.z = curve.evaluate(bpy.context.scene.frame_current_final)
    return ob


def _hands(root, gold, rose, steel, elapsed, duration):
    _hand(
        root,
        "Hours | spade",
        gold,
        (0, 0, 20.09),
        [
            (0.5, -0.6),
            (0.53, 0.93),
            (0.3, 2.09),
            (0.24, 7.8),
            (0.32, 8.51),
            (0.49, 8.95),
            (0.88, 9.5),
            (1.11, 9.97),
            (1.18, 10.46),
            (1.15, 10.78),
            (1.03, 11.13),
            (0.7, 11.68),
            (0.47, 12.16),
            (0.28, 12.75),
            (0.13, 13.49),
            (0, 15.71),
        ],
        0.228,
        0.091,
        43200,
        elapsed,
        duration,
    )
    _hand(
        root,
        "Minutes | lance",
        rose,
        (0, 0, 20.38),
        [
            (0.37, -0.56),
            (0.37, 1.12),
            (0.18, 2.25),
            (0.152, 15.28),
            (0.21, 15.91),
            (0.39, 16.51),
            (0.52, 16.95),
            (0.54, 17.29),
            (0.43, 17.81),
            (0.24, 18.53),
            (0.13, 19.27),
            (0, 22.74),
        ],
        0.19,
        0.078,
        3600,
        elapsed,
        duration,
    )
    _hand(
        root,
        "Seconds | counterpoised",
        gold,
        (0, OFFSET, 19.72),
        [
            (0, -2.7),
            (0.17, -2.64),
            (0.26, -2.44),
            (0.25, -2.2),
            (0.12, -1.91),
            (0.09, -0.77),
            (0.146, -0.23),
            (0.136, 0.47),
            (0.094, 4.91),
            (0.037, 6.73),
            (0, 6.8),
        ],
        0.148,
        0.04,
        60,
        elapsed,
        duration,
    )
    for label, y, z, r in [("Center", 0, 20.58, 1), ("Seconds", OFFSET, 19.89, 0.43)]:
        _turn(label + " | arbor", root, gold, [(0.39 * r, 19.05), (0.39 * r, z + 0.12)], (0, y, 0), 64)
        _turn(
            label + " | collet",
            root,
            gold,
            [
                (r * x, r * h)
                for x, h in [
                    (0, -0.36),
                    (1, -0.36),
                    (1, 0.07),
                    (0.96, 0.13),
                    (0.83, 0.215),
                    (0.7, 0.227),
                    (0.63, 0.192),
                    (0.48, 0.18),
                    (0, 0.17),
                ]
            ],
            (0, y, z),
            96,
        )
        _turn(
            label + " | blued pin",
            root,
            steel,
            [
                (r * x, r * h)
                for x, h in [(0.52, 0.14), (0.52, 0.24), (0.46, 0.3), (0.34, 0.34), (0, 0.365)]
            ],
            (0, y, z),
            80,
        )


def build_watch(frame_count, fps, start_seconds=0):
    """Return an unparented watch. Frame 1 is 11:59:49 + start_seconds."""
    if frame_count < 1 or fps <= 0:
        raise ValueError("Expected positive frame count and frame rate")
    root = _object("Pocket timekeeper | millimetres", None, None, (0, 0, 0))
    root.empty_display_size = 4
    silver = _finish("Worn sterling", (0.91, 0.91, 0.898), (0.49, 0.46, 0.417), 0.98, 0.195, 31, 0.0027)
    shade = _finish("Oxidized cut", (0.31, 0.25, 0.19), (0.065, 0.045, 0.031), 0.92, 0.33, 19, 0.004)
    gold = _finish(
        "Gold | dial furniture", (0.98, 0.636, 0.22), (0.61, 0.255, 0.052), 0.91, 0.232, 42, 0.0016
    )
    rose = _finish("Gold | minute", (0.92, 0.425, 0.1), (0.49, 0.17, 0.029), 0.94, 0.211, 37, 0.0013)
    steel = _finish("Blued steel", (0.084, 0.118, 0.16), (0.023, 0.03, 0.04), 0.89, 0.18, 16, 0.001)
    ink = _finish("Lampblack", (0.018, 0.015, 0.014), (0.009, 0.007, 0.005), 0, 0.57, 42, 0.001)
    enamel = _finish("Old enamel", (0.915, 0.88, 0.807), (0.854, 0.805, 0.715), 0, 0.235, 8, 0.0009)
    _case(root, silver, shade, gold)
    _dial(root, enamel, ink, shade)
    end = max(2, frame_count)
    _hands(root, gold, rose, steel, start_seconds - 11, [(1, 0), (end, (end - 1) / fps)])
    _turn(
        "Crystal | domed glass",
        root,
        _crystal(),
        [
            (23.98 * i / 64, APEX - 4.96 * (i / 64) ** 2 - 0.15 * (i / 64) ** 10)
            for i in range(64, -1, -1)
        ],
        steps=384,
    )
    return root
