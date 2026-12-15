"""Reveal a test of cooling beneath the protective roof on Patricia Lake.

The camera travels across an editorial section, informed by Susan Langley’s
1986 paper, figure 1 and plates 1–3. The pattern of the runs and position
of the machinery chamber follow the drawing. The proportions, number of
repetitions, fittings, materials and lighting are an artist’s interpretation.
The gold line marks the section. The roof did not slide open.
"""

from math import pi, cos, sin
from random import Random
import bpy
import numpy as np
from mathutils import Vector as V
import patricia as p
import coldroom


def reveal(k):
    """Delay the section until just before the narration reaches the roof."""
    return k + min(12, max(0, (k - 46) * 1.2))


def scope(sc):
    """Keep the arrival at water level, then rise and lean in over the boards."""
    ob = sc.camera
    cam = ob.data
    ob.animation_data_clear()
    cam.animation_data_clear()
    cam.dof.aperture_fstop = 3.82
    pose = []
    aim = []
    focus = []
    for k in range(sc.frame_end):
        u = k / (sc.frame_end - 1)
        z = max(0, min(1, (u - 0.302) / 0.754))
        t = z * z * (3 - 2 * z)
        start = V((2.37 - 4.95 * u, -45 + 3.6 * u, 1.64 + 0.68 * u))
        mid = V((-0.734, -10.36, 5.245))
        here = start.lerp(mid, t) + V((0.33, 0, 2.78)) * sin(pi * t)
        look = V((-1.18 + 0.27 * u, 0, 3 - 0.68 * u)).lerp(V((-1.831, -4.165, 1.773)), t)
        target = V((-1, -5, 1.98)).lerp(V((-1.919, -4.283, 1.826)), t)
        pose.append(here)
        aim.append((look - here).to_track_quat("-Z", "Y").to_euler())
        focus.append((target - here).length)
    p.keys(ob, "location", pose, sc.frame_end)
    p.keys(ob, "rotation_euler", aim, sc.frame_end)
    p.keys(cam.dof, "focus_distance", focus, sc.frame_end)
    p.linear(ob)
    p.linear(cam)


def roof_plane(boat, sc):
    bank = {}
    lamp = sc.objects["Warm interior practical"].data
    for f, power in [(51, 61), (57, 44), (63, 0), (113, 0)]:
        lamp.energy = power
        lamp.keyframe_insert("energy", frame=reveal(f))
    sc.cycles.transparent_max_bounces = 58

    def section(source, base=False):
        key = source.name
        if key in bank:
            return bank[key]
        g = p.Graph.__new__(p.Graph)
        g.mat = source.copy()
        bank[key] = g.mat
        g.mat.name = "Roof • " + key
        g.t = g.mat.node_tree
        g.out = next(n for n in g.t.nodes if n.type == "OUTPUT_MATERIAL")
        old = g.out.inputs["Surface"].links[0].from_socket
        coord = g.node("TexCoord")
        coord.object = boat
        x, y, z = g.xyz(coord.outputs["Object"])
        edge = g.node("Value")
        edge.label = "Section plane in metres"
        for f, d in [
            (1, -11.32),
            (52, -11.32),
            (57, -10.59),
            (65, -8.18),
            (74, -3.13),
            (85, 3.61),
            (93, 4.2),
            (113, 4.2),
        ]:
            edge.outputs[0].default_value = d
            edge.outputs[0].keyframe_insert("default_value", frame=reveal(f))
        p.linear(g.t)
        where = edge.outputs[0]
        if base:
            # See beneath the floor as soon as we cross the wall.
            lead = g.node("Value")
            for frame, depth in [(57, 0), (62, 0), (65, 3.95), (71, 6.1), (81, 2.57), (88, 0)]:
                lead.outputs[0].default_value = depth
                lead.outputs[0].keyframe_insert("default_value", frame=reveal(frame))
            where = g.math("ADD", where, lead.outputs[0])
        # Bias the first few cuts across the gable. A planar section parallel
        # to the whole facade would remove every board on a single frame.
        bias = g.node("Value")
        for frame, amount in [(1, 1), (65, 1), (74, 0.5), (84, 0.26), (90, 0)]:
            bias.outputs[0].default_value = amount
            bias.outputs[0].keyframe_insert("default_value", frame=reveal(frame))
        skew = g.math(
            "ADD", g.math("MULTIPLY", x, 0.224), g.math("MULTIPLY", g.math("SUBTRACT", z, 2.25), 0.198)
        )
        coord = g.math("ADD", y, g.math("MULTIPLY", skew, bias.outputs[0]))
        cross = g.math("SUBTRACT", coord, where)
        high = g.math("GREATER_THAN", z, 0.084 if base else 1.294)
        show = g.math("MULTIPLY", high, g.math("LESS_THAN", cross, 0.0))
        window = g.node("BsdfTransparent")
        window.inputs[0].default_value = (1, 1, 1, 1)
        shade = g.node("MixShader")
        for i, v in enumerate([show, old, window.outputs[0]]):
            g.feed(shade, i, v)
        # Light on the saw plane is a graphic, kept out of the illumination.
        line = g.node("Emission")
        g.feed(line, "Color", (1, 0.46, 0.092, 1))
        g.feed(line, "Strength", 1.76)
        amount = g.math("MULTIPLY", high, g.math("LESS_THAN", g.math("ABSOLUTE", cross), 0.09))
        gate = g.node("Value")
        for frame, opacity in [(56, 0), (58, 0), (63, 1), (85, 1), (93, 0)]:
            gate.outputs[0].default_value = opacity
            gate.outputs[0].keyframe_insert("default_value", frame=reveal(frame))
        amount = g.math(
            "MULTIPLY",
            amount,
            gate.outputs[0] if key.startswith(("Raised seams", "Pressed zinc")) else 0,
        )
        layer = g.math("MULTIPLY", amount, g.node("LightPath").outputs["Is Camera Ray"])
        ruled = g.node("MixShader")
        for i, v in enumerate([layer, shade.outputs[0], line.outputs[0]]):
            g.feed(ruled, i, v)
        g.feed(g.out, "Surface", ruled.outputs[0])
        g.mat.cycles.emission_sampling = "NONE"
        return g.finish()

    for ob in boat.children:
        if ob.name.startswith(("Summer shiplap", "Rolled sheets", "Bolts •")):
            for i, mat in enumerate(ob.data.materials):
                if mat.name.startswith("Unlit recess"):
                    tr = p.Graph.__new__(p.Graph)
                    tr.t = mat.node_tree
                    link = next(n for n in tr.t.nodes if n.type == "OUTPUT_MATERIAL")
                    tr.feed(link, "Surface", tr.node("BsdfTransparent").outputs[0])
                else:
                    ob.data.materials[i] = section(mat, mat.name.startswith("Waterlogged timber"))


def freeze_texture(mat, boat):
    """Let the frost and ice move with the pontoon as it bobs at anchor."""
    tree = mat.node_tree
    ref = tree.nodes.new("ShaderNodeTexCoord")
    ref.object = boat
    for node in list(tree.nodes):
        if node.type == "NEW_GEOMETRY":
            ref.location = node.location + V((0, 500))
            for link in list(node.outputs["Position"].links):
                tree.links.new(ref.outputs["Object"], link.to_socket)


def contents(boat):
    """Stage the refrigerated material below the visible timber line."""
    rnd = Random(610)
    blocks = coldroom.ice_material()
    # Damp and blotchy, seen through evening skylight.
    g = p.Graph.__new__(p.Graph)
    g.t = blocks.node_tree
    shader = next(n for n in g.t.nodes if n.type == "BSDF_PRINCIPLED")
    tint = shader.inputs["Base Color"].links[0].from_socket
    rndval = g.node("ObjectInfo").outputs["Random"]
    variation = g.math("MULTIPLY_ADD", rndval, 0.34)
    g.feed(variation.node, 2, 0.53)
    mixed = g.node("MixRGB")
    mixed.blend_type = "MULTIPLY"
    for i, v in enumerate([1, tint, variation]):
        g.feed(mixed, i, v)
    g.feed(shader, "Base Color", mixed.outputs[0])
    e = shader.inputs["Emission Strength"].links[0].from_socket
    g.feed(shader, "Emission Strength", g.math("MULTIPLY", e, 1.03))
    # A thin wet film on the cut ice picks up the opening in the roof.
    g.feed(shader, "Coat Weight", 0.19)
    g.feed(shader, "Coat Roughness", 0.147)
    g.feed(shader, "Coat IOR", 1.333)
    steel = coldroom.duct_material()
    for mat in (blocks, steel):
        freeze_texture(mat, boat)
    gasket = p.basic("Flange recess", (0.037, 0.039, 0.035), 0.56, 0.23)
    roll = p.basic("Rolled zinc bands", (0.57, 0.627, 0.656), 0.33, 0.69)
    join = p.timber("Chamber • timber in section", (0.226, 0.134, 0.065), 0)
    support = p.Batch()
    support.box(
        (0, -1.66, 0.408), (8.7, 13.88, 0.63), p.basic("Submerged ice", (0.057, 0.16, 0.216), 0.42)
    )
    for x in [-4.29, 4.29]:
        support.box((x, -1.691, 0.704), (0.268, 14.35, 1.23), join)
    for y in (-8.81, 4.116):
        support.box((0, y, 0.719), (8.52, 0.31, 1.24), join)
    rows = [(-3.113, 2.062), (-1.034, 2.067), (1.034, 2.067), (3.113, 2.062)]
    for center, span in rows:
        bounds = (
            [-8.58] + [-8.58 + 0.834 * i + rnd.uniform(-0.224, 0.224) for i in range(1, 15)] + [3.89]
        )
        for low, high in zip(bounds, bounds[1:]):
            length = high - low
            y = (low + high) / 2
            divisions = 2 if rnd.random() < 0.56 else 3
            joints = (
                [0]
                + [span / divisions * n + rnd.uniform(-0.12, 0.12) for n in range(1, divisions)]
                + [span]
            )
            for a, b in zip(joints, joints[1:]):
                dx = b - a
                x = center - span / 2 + (a + b) / 2
                b = coldroom.block(
                    (x, y, 1.006 + rnd.uniform(-0.055, 0.041)),
                    (dx - 0.011, length - 0.01, 0.598 + rnd.random() * 0.188),
                    blocks,
                    rnd,
                    11.0,
                    rnd.random() < 0.37,
                )
                b.parent = boat

    # The far end retains the roof, insulation and some of its frame.
    for y in (4.24, 6.31, 7.97):
        support.box((0, y, 1.69), (8.97, 0.165, 0.159), join)
        for sign in (-1, 1):
            support.rod((sign * 4.39, y, 1.669), (0, y, 4.208), 0.1, join, n=4)
            support.rod((0, y, 1.701), (sign * 2.04, y, 3.054), 0.092, join, n=4)
        support.rod((0, y, 1.63), (0, y, 4.2), 0.09, join, n=4)

    # The drawing in Langley, figure 1, shows a central machinery room,
    # transverse floor runs and pipes fanning to the walls at both ends.
    # The view omits the upper insulation and most repeated runs.
    cabin = p.Batch()
    duct = p.Batch()
    cold = coldroom.Scatter(621)
    grains = coldroom.grains()
    grain = Random(821)
    planks = [
        p.timber("Chamber • lining " + str(i), (0.21 * g, 0.118 * g, 0.047 * g), 0)
        for i, g in enumerate((0.58, 0.75, 1, 0.84))
    ]
    cap = p.timber("Asphalt skin", (0.045, 0.038, 0.028), 1)
    cross_cap = p.timber("Edge straw", (0.281, 0.17, 0.077), 1)
    shavings = p.timber("Wood fibres", (0.429, 0.307, 0.157), 1)
    # Porous insulation, crushed against the outside line of planks.
    for ssign in [-1, 1]:
        for ix in range(2):
            x = ssign * (4.286 - ix * 0.291)
            cabin.box((x, -2.2, 1.634), (0.136, 12.46, 0.631), cross_cap if ix else cap)
        for k in range(19):
            y = -8.182 + k * 0.678
            cabin.box((ssign * 4.131, y, 1.704), (0.267, 0.66, 0.414), grain.choice(planks))
            cabin.box((ssign * 4.391, y, 1.583), (0.088, 0.119, 0.859), planks[0])
        for k in range(610):
            a = grain.uniform(-8.197, 3.78)
            x = ssign * (4.151 + grain.uniform(-0.088, 0.088))
            cabin.box(
                (x, a, 1.936 + grain.uniform(-0.031, 0.031)),
                (0.044, grain.uniform(0.121, 0.211), 0.043),
                shavings if grain.random() < 0.31 else grain.choice(planks),
                (grain.uniform(-0.41, 0.52), 0, grain.uniform(-1.2, 1.2)),
            )
    for z in (1.264, 1.462, 1.664, 1.866):
        cabin.box((0, -8.596, z), (8.709, 0.143, 0.194), grain.choice(planks))
    for k in range(491):
        x = grain.uniform(-4.17, 4.17)
        cabin.box(
            (x, -8.409 + grain.uniform(-0.118, 0.128), 1.938 + grain.uniform(-0.025, 0.015)),
            (0.048, grain.uniform(0.064, 0.191), 0.035),
            shavings if grain.random() < 0.32 else grain.choice(planks),
            (grain.uniform(-0.47, 0.48), 0, grain.uniform(-1.57, 1.57)),
        )
    for ssign in [-1, 1]:
        for k in range(4):
            x = ssign * (1.623 + k * 0.084)
            for j in range(2):
                cabin.box(
                    (x, -0.26, 1.963 + ssign * j * 0.076), (0.079, 7.879, 0.121), grain.choice(planks)
                )
    for k in range(11):
        x = -1.367 + 0.278 * k
        cabin.box(
            (x, -4.344, 2.044),
            (0.257, 0.367, 0.09),
            grain.choice(planks),
            (0, 0.026 + 0.01 * sin(k), 0.013),
        )
        cabin.rod((x, -4.417, 2.087), (x, -4.417, 2.115), 0.014, gasket, n=6)
    cabin.box((0, 0.06, 1.433), (3.24, 8.875, 0.31), cap)
    for x in (-1.558, 1.558):
        cabin.box((x, 0.02, 1.788), (0.185, 8.94, 0.565), join)
    for y in (-4.303, 4.362):
        cabin.box((0, y, 1.788), (3.26, 0.187, 0.565), join)
    for sign in (-1, 1):
        for k in range(24):
            y = -4.211 + k * 0.365
            cabin.box((sign * 1.574, y, 1.99), (0.211, 0.354, 0.269), planks[grain.randrange(4)])
    for k in range(48):
        cabin.box((0, -4.105 + k * 0.176, 1.622), (2.938, 0.167, 0.133), planks[grain.randrange(4)])
    for k in range(8):
        y = -4.38 + k * 0.667
        for side in (-1, 1):
            cabin.box((side * 1.443, y, 1.915), (0.111, 0.111, 0.61), join)
            cabin.box((side * 1.44, y, 2.197), (0.133, 0.112, 0.062), planks[0])
            cabin.rod((side * 1.445, y, 2.187), (side * 1.445, y, 2.245), 0.019, gasket, n=6)

    # A small amount of machinery is visible through the editorial section.
    # Belts, housings, cables and a shaft give the chamber body and shadow.
    lead = p.basic("Painted pump casings", (0.053, 0.079, 0.076), 0.445, 0.56)
    paint = p.basic("Old equipment enamel", (0.084, 0.112, 0.104), 0.389, 0.24)
    brass = p.basic("Brass fittings", (0.393, 0.235, 0.067), 0.32, 0.63)
    for mat, tint in [
        (paint, (0.113, 0.15, 0.131)),
        (lead, (0.076, 0.106, 0.09)),
        (brass, (0.383, 0.236, 0.086)),
        (gasket, (0.055, 0.051, 0.044)),
    ]:
        finish = coldroom.Surface.__new__(coldroom.Surface)
        finish.t = mat.node_tree
        bs = next(n for n in finish.t.nodes if n.type == "BSDF_PRINCIPLED")
        co = finish.node("TexCoord").outputs["Object"]
        layer = finish.noise(co, 7.71, 6, 0.65, 0.3)
        dot = finish.noise(co, 171, 3, 0.56, 0.742)
        stain = finish.op("ADD", layer, finish.op("MULTIPLY", dot, 0.44))
        shade = finish.mix(
            tuple(q * 0.44 for q in tint),
            tuple(q * 1.34 for q in tint),
            finish.ramp(stain, 0.372, 0.921),
        )
        finish.feed(bs, "Base Color", shade)
        finish.feed(bs, "Roughness", finish.ramp(layer, 0.29, 0.703, 0.216, 0.65))

    for x, y in [(-0.698, -2.452), (0.429, -0.136), (-0.528, 2.362)]:
        # The rotary housings are scenic silhouettes. Their size and form
        # are chosen for readability at the distance of the camera.
        ctr = V((x, y - 0.71, 2.094))
        for k in range(21):
            a = 2 * pi * k / 21
            u = V((cos(a), 0, sin(a)))
            for size in (0.24, 0.175):
                pt = ctr + u * size
                cabin.rod(
                    pt,
                    ctr + V((cos(a + 0.31), 0, sin(a + 0.31))) * size,
                    0.012,
                    brass if k % 3 else lead,
                    n=8,
                )
            cabin.rod(ctr + u * 0.034, ctr + u * 0.236, 0.007, lead, n=6)
        cabin.rod(ctr, ctr + V((0, -0.062, 0)), 0.047, roll, n=18)
        for z in (1.888, 2.219):
            cabin.rod((x - 0.36, y - 0.648, z), (x + 0.334, y - 0.648, z), 0.016, brass, n=8)
        for j in (1, 2):
            cabin.rod(
                (x + 0.118 * j, y + 0.625, 1.882), (x + 0.118 * j, y + 0.625, 2.487), 0.052, cap, n=20
            )
            cabin.rod(
                (x + 0.118 * j, y + 0.625, 2.457), (x + 0.118 * j, y + 0.625, 2.495), 0.072, brass, n=20
            )
        cabin.box((x, y, 1.747), (1.16, 1.61, 0.109), lead)
        cabin.box((x, y - 0.523, 1.995), (0.616, 0.394, 0.415), paint)
        cabin.rod((x, y - 0.32, 2.055), (x, y + 0.566, 2.055), 0.301, lead, n=36)
        for i in range(19):
            q = y + i * 0.044 - 0.283
            cabin.rod((x, q, 2.055), (x, q + 0.021, 2.055), 0.312, paint, n=32)
        for i in range(4):
            cabin.rod(
                (x - 0.316, y - 0.47 + i * 0.22, 2.115),
                (x - 0.437, y - 0.47 + i * 0.22, 2.115),
                0.081,
                brass,
                n=20,
            )
        cabin.rod((x + 0.421, y - 0.236, 1.795), (x + 0.421, y - 0.236, 2.399), 0.095, gasket, n=24)
        for j in range(3):
            cabin.box((x + j * 0.135 - 0.216, y - 0.549, 2.236), (0.057, 0.28, 0.115), brass)
        # Ragged pressure line, two fittings and the belt receding into shadow.
        cabin.rod(ctr + V((0, -0.071, 0)), ctr + V((0, -0.086, 0)), 0.056, cap, n=8)
        for shift in [-0.174, 0.185]:
            cabin.rod(
                ctr + V((-0.164, -0.005, shift)),
                ctr + V((-0.592, -0.006, shift - 0.085)),
                0.014,
                gasket,
                n=9,
            )
        for side in (-1, 1):
            xx = x + 0.212 * side
            cabin.rod((xx, y - 0.25, 2.12), (xx, y - 0.25, 2.56), 0.027, brass, n=20)
            cabin.rod((xx, y - 0.31, 2.535), (xx, y - 0.214, 2.535), 0.093, gasket, n=24)
            cabin.rod((xx, y - 0.32, 2.535), (xx, y - 0.31, 2.535), 0.081, shavings, n=24)
            cabin.rod((xx, y - 0.325, 2.536), (xx - 0.039 * side, y - 0.325, 2.578), 0.006, gasket, n=7)
            for k in range(5):
                cabin.rod(
                    (xx, y + 0.215, 2.34 + k * 0.036),
                    (xx, y + 0.215, 2.361 + k * 0.036),
                    0.096,
                    roll,
                    n=18,
                )
            poly = []
            for u in np.linspace(0, 1, 26):
                poly.append(
                    (xx + 0.13 * side * sin(pi * u), y + 0.215 - u * 0.465, 2.39 + sin(pi * u) * 0.22)
                )
            cabin.line(poly, 0.025, brass, 10)
        for k in range(7):
            cabin.box((x, y - 0.51, 2.202 + 0.032 * k), (0.455, 0.251, 0.014), lead, (0.034, 0, 0.04))
        for side in (-1, 1):
            xx = x + 0.32 * side
            path = []
            for u in np.linspace(0, 1, 29):
                path.append(
                    V(
                        (
                            xx + (1.264 - xx) * u + 0.165 * sin(pi * u),
                            y - 0.215 - 0.55 * sin(pi * 0.75 * u),
                            2.204 - 0.509 * u - 0.227 * sin(pi * u),
                        )
                    )
                )
            cabin.line(path, 0.016 if side < 0 else 0.021, cap, 9)
    for i in range(5):
        for k in (-3.94, -2.22, -0.507, 0.216, 1.633, 3.74):
            cabin.rod(
                (1.26 - i * 0.11, k - 0.063, 1.771), (1.26 - i * 0.11, k, 1.771), 0.058, gasket, n=16
            )
        cabin.rod(
            (1.26 - i * 0.11, -4.23, 1.771),
            (1.26 - i * 0.11, 4.4, 1.771),
            0.047,
            lead if i % 2 else roll,
            n=12,
        )
    for k in range(22):
        y = -3.92 + k * 0.352
        for ssign in (-1, 1):
            x = ssign * 1.39
            cabin.box((x, y, 2.026), (0.14, 0.044, 0.207), cap)
            cabin.rod((x, y, 1.993), (x - ssign * 0.108, y, 1.993), 0.017, brass, n=9)
    cabin.obj("Section • central machinery chamber", 0.0057).parent = boat

    # Short seams and frost collect at the rolled joints, as in coldroom.pipe.
    plating = {}
    crystals = Random(1099)

    def circuit(a, b):
        # Outer elbow joins the longitudinal band, then dives through the
        # exposed floor course and returns at the machinery-room edge.
        a, b = V((*a, 0)), V((*b, 0))
        d = (b - a).normalized()
        up = V((0, 0, 1))
        side = d.cross(up).normalized()
        r = 0.099 + grain.uniform(-0.002, 0.002)
        h = 0.219
        low = 1.274 + grain.uniform(-0.01, 0.01)
        high = 1.773
        path = [a - d * 0.261 + up * high]
        path.extend(
            a + d * (h * sin(q)) + up * (high - h * (1 - cos(q))) for q in np.linspace(0, pi / 2, 14)
        )
        path.extend(
            a + d * (h + h * (1 - cos(q))) + up * (low + h - h * sin(q))
            for q in np.linspace(0, pi / 2, 14)
        )
        # Sample the straight run so the riming can vary along its length.
        end = b - d * (2 * h) + up * low
        start = path[-1]
        path.extend(start.lerp(end, u) for u in np.linspace(0, 1, 39)[1:-1])
        path.extend(
            b - d * (2 * h - h * sin(q)) + up * (low + h * (1 - cos(q)))
            for q in np.linspace(0, pi / 2, 14)
        )
        path.extend(
            b - d * (h * cos(q)) + up * (high - h + h * sin(q)) for q in np.linspace(0, pi / 2, 14)
        )
        path.append(b + d * 0.29 + up * high)
        # Halfway round each upper elbow, sample the curve more densely
        # for the two raised hems and the narrow line of asphalt between.
        # Preserve the endpoints and the original radii of both elbows.
        details = {}
        first = 7 + crystals.choice((-1, 0, 0, 0, 1))
        last = len(path) - 9 + crystals.choice((-1, 0, 0, 1))
        for knot in (last, first):
            left, right = path[knot], path[knot + 1]
            insert = [left.lerp(right, u) for u in (0.22, 0.5, 0.78)]
            path[knot + 1 : knot + 1] = insert
        for knot in (first + 2, last + 5):
            for step, lift, pitch, frost in [
                (0, 0.002, 0.92, 0.21),
                (1, 0.003, 0.67, 0.39),
                (2, 0.005, 0.21, 0.98),
                (3, 0.001, 0.02, 0.916),
            ]:
                for sign in (-1, 1):
                    details[knot + sign * step] = (lift, pitch, frost)
        pts, faces = [], []
        n = 36
        for i, c in enumerate(path):
            along = (path[min(i + 1, len(path) - 1)] - path[max(0, i - 1)]).normalized()
            nr = side.cross(along).normalized()
            for k in range(n):
                q = 2 * pi * k / n
                m = side * cos(q) + nr * sin(q)
                lift, tar, deposit = details.get(i, (0, 0, None))
                pos = c + m * (r + lift + 0.0016 * sin(3 * q + 1.7 * c.y))
                if deposit is not None:
                    plating[len(duct.verts) + len(pts)] = (tar, deposit)
                    if deposit > 0.96 and m.z > -0.28 and crystals.random() < 0.42:
                        radius = crystals.uniform(0.0013, 0.0047)
                        cold.shard(pos + m * (0.26 * radius), radius, crystals.choice((0, 0, 2)))
                pts.append(pos)
                ii = i * n + k
                jj = i * n + (k + 1) % n
                if i:
                    # The angular coordinate runs clockwise about the path.
                    # Present the galvanized outside of the sheet to the lens.
                    faces.append((ii - n, ii, jj, jj - n))
                if i > 1 and m.z > 0.21 and grain.random() < 0.088:
                    cold.shard(pos, 0.0009 + grain.random() * 0.0035, grain.choice((0, 0, 2)))
        duct.add(pts, faces, steel)
        for org in [a - d * 0.092, b + d * 0.075]:
            t = org + up * high
            duct.rod(t - d * 0.027, t + d * 0.027, r + 0.008, gasket, n=28)
            duct.rod(t - d * 0.034, t - d * 0.026, r + 0.012, roll, n=28)
            duct.rod(t + d * 0.026, t + d * 0.034, r + 0.012, roll, n=28)
        # Short timber caps and dark return lining hide both tube ends.
        duct.box((a - d * 0.276 + up * high), (0.261, 0.26, 0.272), cap)

    for k in range(-5, 6):
        circuit((k * 0.744, -8.155), (k * 0.294, -4.589))
    for sign in (-1, 1):
        for k in range(11):
            y = -3.924 + 0.722 * k
            circuit((sign * 3.943, y * 1.02 - 0.08), (sign * 1.814, y))
    # Longitudinal feed under the machinery. A layer of insulation is
    # left at the perimeter, around the parts not exposed by the cut.
    for sign in (-1, 1):
        duct.box((sign * 4.122, -2.284, 1.484), (0.317, 12.22, 0.847), cap)
    duct.box((0, -8.391, 1.513), (8.55, 0.38, 0.833), cap)
    cold.finish("White bloom at the turn", grains).parent = boat
    tubes = duct.obj("Circulation • illustrative walls and floor", 0.0023)
    steel_slot = duct.mats.index(steel)
    for poly in tubes.data.polygons:
        if poly.material_index == steel_slot:
            poly.use_smooth = True
    tubes.parent = boat
    # White encrustation catches on the top seam. Match the close lens.
    deposit = [0.413 + 0.32 * sin(x * 6.9 + y * 8.41) + 0.129 * cos(y * 14.01) for x, y, z in duct.verts]
    pitch = [0.0] * len(duct.verts)
    for index, (tar, amount) in plating.items():
        deposit[index] = amount
        pitch[index] = tar
    for name, values in (("hoarfrost", deposit), ("pitch", pitch), ("rim", pitch)):
        attr = tubes.data.attributes.new(name, "FLOAT", "POINT")
        attr.data.foreach_set("value", values)
    support.obj("Roof and sides in section", 0.016).parent = boat
    braces = p.Batch()
    for y in (-6.66, -4.085, -1.53, 1.23):
        braces.box((0, y, 1.69), (8.97, 0.114, 0.126), join)
        for sign in (-1, 1):
            braces.rod((sign * 4.39, y, 1.669), (0, y, 4.208), 0.085, join, n=4)
            braces.rod((sign * 0.01, y, 1.701), (sign * 2.04, y, 3.054), 0.081, join, n=4)
        braces.rod((0, y, 1.63), (0, y, 4.2), 0.077, join, n=4)
    truss = braces.obj("Summer shiplap • over the ducts", 0.012)
    truss.parent = boat
    light = p.light(
        "Softbox through the opening",
        "AREA",
        (0, 3.75, 2.916),
        109,
        (1, 0.67, 0.327),
        (-1.4, 1.73, -1),
        1.75,
    )
    light.parent = boat
    light.visible_glossy = False
    bounce = p.light(
        "Daylight on the cut section",
        "AREA",
        (-1.36, -4.78, 4.891),
        145,
        (0.87, 0.923, 1),
        (-0.58, -4.704, 0.042),
        3.77,
    )
    bounce.parent = boat
    bounce.visible_glossy = False
    for frame, energy in [(1, 0), (75, 0), (86, 127), (101, 171)]:
        bounce.data.energy = energy
        bounce.data.keyframe_insert("energy", frame=frame)
    # Keep the interior from lighting the roof until the section reaches it.
    for frame, energy, y in (
        (1, 0, -7.13),
        (60, 0, -7.13),
        (65, 155, -6.93),
        (72, 221, -3.44),
        (82, 167, 1.43),
        (91, 104, 3.71),
        (113, 104, 3.71),
    ):
        light.location.y = y
        light.keyframe_insert("location", frame=reveal(frame))
        light.data.energy = energy
        light.data.keyframe_insert("energy", frame=reveal(frame))
    for edge in [-1, 1]:
        batch = p.Batch()
        for j in range(235):
            x = edge * rnd.uniform(4.106, 4.42)
            y = rnd.uniform(-8.57, 3.82)
            z = 1.339 + 0.032 * sin(y * 5.4) + rnd.uniform(-0.012, 0.042)
            length = rnd.uniform(0.06, 0.21)
            batch.box(
                (x, y, z),
                (0.051, length, 0.031),
                join,
                (0, rnd.uniform(-0.44, 0.67), rnd.uniform(-1.57, 1.57)),
            )
        batch.obj("Loose insulation", 0.005).parent = boat


def build(shot):
    if shot != "lake":
        raise ValueError(shot)
    sc = bpy.context.scene
    p.build(shot)
    scope(sc)
    boat = sc.objects["The test model"]
    contents(boat)
    layer = bpy.context.view_layer
    layer.update()
    roof_plane(boat, sc)
    sc.render.motion_blur_shutter = 0.334
