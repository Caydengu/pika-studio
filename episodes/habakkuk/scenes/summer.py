"""Summer at Patricia Lake. Illustrative shoreline view, in metres.

The test model, mountain relief, lake, distant forest and CC0 summer sky
are shared with the lake reconstruction. The shore plants, near terrain fill, cloud shadow and viewpoint
are scenic interpretation. Wind and cloud motion are keyed.
"""

from math import cos, pi, sin
from random import Random

import bpy
import patricia as p
from mathutils import Vector as V

TAU = pi * 2
Z = V((0, 0, 1))
ORIGIN = V((15.77, -32.5, 2.67))
TARGET = V((-2.09, -5.7, 0.93))
FWD = V((TARGET.x - ORIGIN.x, TARGET.y - ORIGIN.y, 0)).normalized()
SIDE = FWD.cross(Z)
LENS = 55.0


def camera(sc):
    cam = bpy.data.cameras.new("From the bank")
    cam.sensor_fit = "VERTICAL"
    cam.sensor_height = 36
    cam.lens = LENS
    cam.clip_start = 0.08
    cam.clip_end = 12000
    cam.dof.use_dof = True
    cam.dof.aperture_fstop = 2.88
    cam.dof.aperture_blades = 9
    ob = p.link("Summer • lakeside dolly", cam)
    sc.camera = ob
    poses = []
    aims = []
    focal = []
    for k in range(13):
        t = k / 12 - 0.5
        pos = ORIGIN + t * (SIDE * 0.147 + FWD * 0.231 + Z * 0.066)
        aim = TARGET + t * SIDE * 0.408
        poses.append(pos)
        aims.append((aim - pos).to_track_quat("-Z", "Y").to_euler())
        focal.append((pos - V((-1, -5, 1.98))).length)
    p.keys(ob, "location", poses, sc.frame_end)
    p.keys(ob, "rotation_euler", aims, sc.frame_end)
    p.keys(cam.dof, "focus_distance", focal, sc.frame_end)
    p.linear(ob)
    p.linear(cam)


def afternoon(sc):
    p.sky(sc)
    sun = sc.objects["Last sun through the pass"]
    sun.name = "July sun"
    sun.rotation_euler = V((-0.81, 0.224, -0.56)).to_track_quat("-Z", "Y").to_euler()
    sun.data.energy = 7.47
    sun.data.angle = 0.018
    sun.data.color = (1, 0.798, 0.542)
    for n in sc.world.node_tree.nodes:
        if n.type == "BACKGROUND":
            n.inputs["Strength"].default_value = 0.42
        if n.type == "HUE_SAT":
            n.inputs["Saturation"].default_value = 1.38
        if n.type == "VECTOR_ROTATE":
            n.inputs["Angle"].default_value = 0.655
    p.lake(sc)
    g = bpy.data.materials["Patricia • capillary waves"]
    bs = next(n for n in g.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bs.inputs["Base Color"].default_value = (0.0041, 0.055, 0.067, 1.0)
    bs.inputs["Roughness"].default_value = 0.032


def screen(x, y, d):
    """Centre-of-move frustum, for laying out the foreground in metres."""
    f = (TARGET - ORIGIN).normalized()
    up = SIDE.cross(f)
    return ORIGIN + d * (f + 36 / LENS * (SIDE * (x - 0.5) * 9 / 16 + up * (0.5 - y)))


def ground_height(distance):
    return min(ORIGIN.z - 0.832, ORIGIN.z - 0.568 * distance)


def bank():
    # Taper below the field of view to the water. Grass roots sit on this slope.
    b = p.Batch()
    earth = p.basic("Wet earth", (0.097, 0.066, 0.036))
    rows = [-3, 1.46, 7.94]
    b.add(
        [ORIGIN + FWD * d + SIDE * x + Z * (ground_height(d) - ORIGIN.z) for d in rows for x in (-5, 5)],
        [(0, 1, 3, 2), (2, 3, 5, 4)],
        earth,
    )
    b.obj("Near bank")


def tissue(name, colour, scatter=0.39):
    # Thin petals and leaves light up against the lake in cross-light.
    g = p.Graph(name, colour, 0.54)
    trans = g.node("BsdfTranslucent")
    g.feed(trans, "Color", tuple(min(x * 1.46, 1) for x in colour))
    mix = g.node("MixShader")
    g.feed(mix, 0, scatter)
    g.feed(mix, 1, g.bs.outputs[0])
    g.feed(mix, 2, trans.outputs[0])
    g.feed(g.out, "Surface", mix.outputs[0])
    return g.finish()


def foliage():
    return [
        tissue("Willowherb • leaf", col)
        for col in (
            (0.048, 0.113, 0.008),
            (0.179, 0.253, 0.016),
            (0.218, 0.32, 0.021),
            (0.061, 0.18, 0.021),
            (0.128, 0.204, 0.011),
            (0.036, 0.086, 0.011),
        )
    ]


def blade(b, base, stem, across, lift, mat, profile):
    """V-shaped blades with a curved spine, in local coordinates."""
    verts = []
    faces = []
    for j, width in enumerate(profile):
        u = j / (len(profile) - 1)
        pos = base + u * stem + 4 * u * (1 - u) * lift
        d = width * across
        verts.extend((pos - d, pos + lift * (0.12 * width), pos + d))
        if j:
            k = 3 * j
            faces.extend(((k - 3, k - 2, k + 1, k), (k - 2, k - 1, k + 2, k + 1)))
    b.add(verts, faces, mat)


def sway(sc, ob, phase, amplitude):
    # Small asynchronous eddies over a common prevailing breeze.
    keys = []
    for j in range(20):
        t = j / 19 * (sc.frame_end - 1) / 24
        buffeting = 0.67 * sin(3.78 * t + phase * 0.3) + 0.31 * sin(5.94 * t + phase)
        keys.append(
            (
                amplitude * 0.54 * cos(5.5 * t + phase),
                amplitude * buffeting,
                0.016 * sin(3.3 * t + phase),
            )
        )
    p.keys(ob, "rotation_euler", keys, sc.frame_end)


def fireweed(sc, leaves):
    """Flowering spikes of rosebay willowherb, open below green-tipped buds."""
    r = Random(58)
    pinks = [
        tissue("Fireweed • petals", col, 0.48)
        for col in (
            (0.81, 0.033, 0.199),
            (0.90, 0.064, 0.246),
            (0.62, 0.014, 0.104),
            (0.82, 0.051, 0.291),
            (0.99, 0.116, 0.27),
        )
    ]
    stem = tissue("Ruddy stems", (0.264, 0.069, 0.026))
    sepals = tissue("Fireweed • sepals", (0.362, 0.013, 0.057))
    pollen = tissue("Fireweed • anthers", (0.92, 0.65, 0.415))
    cream = tissue("Fireweed • white styles", (0.945, 0.723, 0.66))

    def bloom(b, pt, direction, scale):
        f = (direction + Z * r.uniform(-0.16, 0.74)).normalized()
        u = f.cross(Z).normalized()
        v = u.cross(f)
        shift = r.uniform(-0.61, 0.61)
        petal = r.choice(pinks)
        for i in range(4):
            a = i * pi * 0.5 + 0.785 + r.uniform(-0.17, 0.17) + shift
            reach = scale * r.uniform(0.01, 0.015)
            d = u * cos(a) + v * sin(a)
            w = v * cos(a) - u * sin(a)
            blade(
                b,
                pt,
                reach * (d + f * r.uniform(0.02, 0.61)),
                w * reach * 0.48,
                -f * reach * 0.11,
                petal,
                (0.05, 0.4, 0.89, 1, 0.84, 0.19),
            )
            blade(
                b,
                pt,
                reach * (d * 0.6 + w * 0.6 - f * 0.32),
                w * reach * 0.17,
                -f * reach * 0.31,
                sepals,
                (0.3, 1, 0.03),
            )
        for i in range(6):
            a = TAU * i / 6
            tip = pt + scale * ((u * cos(a) + v * sin(a)) * 0.003 + f * 0.006 - v * 0.002)
            b.rod(pt, tip, 0.00022 * scale, cream, n=3)
            b.ball(tip, (0.00052, 0.00043, 0.00077), pollen, n=4)

    for x, y, dist, lean, size in [
        (0.894, 0.392, 3.49, -0.289, 1.21),
        (1.034, 0.617, 2.28, -0.14, 1.06),
        (0.953, 0.666, 3.27, -0.248, 1.13),
        (0.877, 0.888, 3.78, -0.12, 0.8),
        (0.982, 0.828, 2.78, -0.097, 0.91),
    ]:
        b = p.Batch()
        top = screen(x, y, dist)
        root = top - SIDE * lean - Z * 1.23 * size
        extra = ground_height((root - ORIGIN).dot(FWD)) - root.z
        if extra < 0:
            b.rod(V((0, 0, extra - 0.04)), V(), 0.0051, stem, 0.004, n=5)
        high = top - root
        lateral = SIDE * r.uniform(-0.064, 0.064) + FWD * r.uniform(-0.117, 0.117)

        def point(t, high=high, lateral=lateral):
            return high * t + lateral * (sin(pi * t) + 0.066 * sin(11 * t))

        for i in range(29):
            b.rod(point(i / 29), point((i + 1) / 29), size * (0.0041 - 0.003 * i / 29), stem, n=5)
        a = r.random() * TAU
        for i in range(34):
            t = 0.13 + i * 0.019
            a += 2.4 + r.uniform(-0.3, 0.3)
            d = V((cos(a), sin(a), 0))
            length = size * r.uniform(0.086, 0.17) * (1 - 0.72 * t**3)
            blade(
                b,
                point(t),
                (d + Z * r.uniform(-0.28, 0.56)) * length,
                (Z.cross(d) + Z * r.uniform(-0.6, 0.6)) * length * 0.105,
                Z * 0.26 * length,
                r.choice(leaves),
                (0.063, 0.73, 1, 0.81, 0.42, 0.04),
            )
        for i in range(47):
            f = i / 46
            t = 0.742 + 0.258 * (1 - (1 - f) ** 1.38)
            a += 2.4 + r.uniform(-0.2, 0.2)
            d = V((cos(a), sin(a), 0))
            h = size * r.uniform(0.87, 1.24)
            pt = point(t) + ((d * 0.022 + Z * 0.012) * (1 - f) + Z * 0.008) * h
            b.rod(point(t), pt, 0.00078 * h, sepals, n=4)
            if 0.12 < f < 0.706 and r.random() > 0.075:
                bloom(b, pt, d, h)
            else:
                small = (1.0 - 0.76 * f) * h
                tip = pt + (Z + d * 0.42) * 0.014 * small
                b.rod(pt, tip, 0.0036 * small, r.choice(pinks) if f < 0.88 else stem, 0.0008 * small)
        ob = b.obj("Fireweed • raceme", smooth=True)
        ob.location = root
        sway(sc, ob, r.uniform(0, 4), r.uniform(0.009, 0.015))


def meadow(sc, leaves):
    """Shore grass and a few seed panicles. Keep the centre open for the water."""
    r = Random(91)
    seed = [
        tissue("Flowering grass", c)
        for c in [(0.481, 0.289, 0.057), (0.744, 0.586, 0.167), (0.378, 0.212, 0.084)]
    ]
    dry = tissue("Straw • stems", (0.41, 0.32, 0.072))
    for k in range(66):
        b = p.Batch()
        x = r.uniform(-0.12, 1.16)
        d = r.uniform(1.58, 4.17)
        edge = max(0, 2 * x - 1) ** 2
        scale = (0.054 + 0.207 * min(1.17, edge)) * d * r.uniform(0.69, 1.21)
        loc = screen(x, r.uniform(1.012, 1.078), d)
        loc.z = ground_height((loc - ORIGIN).dot(FWD)) - 0.023
        for i in range(r.randint(9, 19)):
            a = r.random() * TAU
            v = V((cos(a), sin(a), 0))
            base = v * r.uniform(0.005, 0.071)
            stem = scale * (v * r.uniform(0.12, 0.56) + Z * r.uniform(0.263, 0.751))
            stem.z = min(0.199 * d, stem.z + 0.058 * d)
            width = r.uniform(0.004, 0.011)
            dr = (Z.cross(v) + Z * r.uniform(-0.5, 0.5)) * width
            blade(
                b,
                base,
                stem,
                dr,
                (Z - v) * r.uniform(0.018, 0.094),
                dry if r.random() < 0.087 else r.choice(leaves),
                (0.27, 0.71, 1, 0.82, 0.42, 0.015),
            )
        if r.random() > 0.5:
            end = Z * scale * r.uniform(0.56, 0.884) + SIDE * r.uniform(-0.132, 0.118)
            end.z = min(0.166 * d, end.z + 0.025 * d)
            direction = end.normalized()
            b.rod(V(), end, 0.0015, dry, 0.00084, n=4)
            for j in range(13):
                a = j * 2.39
                v = V((cos(a), sin(a), 0))
                start = end - direction * j * 0.0094
                tip = start + v * (0.005 + j * 0.0021) + direction * r.uniform(0.018, 0.046)
                b.rod(start, tip, 0.00045, dry, n=3)
                b.rod(
                    tip,
                    tip + direction * r.uniform(0.009, 0.016),
                    0.00187,
                    r.choice(seed),
                    0.00036,
                    n=4,
                )
        ob = b.obj("Grass on the bank", smooth=True)
        ob.location = loc
        sway(sc, ob, r.uniform(0, 6), r.uniform(0.011, 0.031))


def canopy(sc):
    """Loose clusters of aspen leaves on long, flexible petioles."""
    r = Random(478)
    bark = p.timber("Aspen • small bough", (0.168, 0.113, 0.065), 0)
    leaf = [
        tissue("Aspen • new leaves", c, 0.56)
        for c in [
            (0.183, 0.283, 0.022),
            (0.289, 0.395, 0.028),
            (0.274, 0.36, 0.037),
            (0.043, 0.108, 0.009),
            (0.109, 0.223, 0.021),
            (0.107, 0.161, 0.011),
        ]
    ]
    petiole = tissue("Aspen • stems", (0.18, 0.16, 0.034))
    trunk = p.Batch()
    base = ORIGIN + SIDE * 1.86 + FWD * 3.27
    base.z = ground_height(3.27) - 0.04
    fork = base + V((-0.12, 0.022, 2.27))
    trunk.rod(base, fork, 0.124, bark, 0.072)
    trunk.rod(fork, fork + Z * 2.7, 0.072, bark, 0.053)

    def leafy(b, pos, delta):
        anchor = len(b.verts)
        b.rod(pos, pos + delta, 0.0017, petiole, n=4)
        axis = (delta.normalized() + V((r.gauss(0, 0.49), r.gauss(0, 0.46), -1.48))).normalized()
        length = r.uniform(0.044, 0.094)
        width = length * r.uniform(0.37, 0.5)
        across = axis.cross(V((r.uniform(-1, 1), 1, r.uniform(-0.72, 0.81)))).normalized()
        curve = axis.cross(across) * r.uniform(-0.013, 0.021)
        blade(
            b,
            pos + delta,
            axis * length,
            across * width,
            curve,
            r.choice(leaf),
            (0.07, 0.79, 1, 0.93, 0.68, 0.29, 0.025),
        )

        ripples.append((anchor, len(b.verts), pos, axis, across.normalized()))

    def twig(b, pt, d, radius, depth):
        for i in range(4):
            adj = V((r.gauss(0, 0.011), r.gauss(0, 0.012), r.gauss(0, 0.013)))
            tip = pt + d / 4 + adj
            b.rod(pt, tip, radius * (1 - 0.16 * i), bark, radius * (0.84 - 0.16 * i), n=5)
            if depth:
                run = d * r.uniform(0.25, 0.42) + V(
                    (r.gauss(0, 0.064), r.gauss(0, 0.078), r.gauss(-0.023, 0.068))
                )
                twig(b, tip, run, radius * 0.38, depth - 1)
            else:
                for _ in range(r.randint(1, 3)):
                    a = r.uniform(0, TAU)
                    leafy(b, tip, V((0.023 * cos(a), 0.023 * sin(a), r.gauss(-0.009, 0.014))))
            pt = tip

    for x0, y0, x1, y1, d, deep in [
        (1.26, -0.104, 0.823, 0.032, 3.83, 2),
        (1.13, -0.063, 0.792, 0.004, 2.79, 2),
        (1.18, 0.044, 0.931, 0.071, 3.92, 2),
        (1.12, 0.108, 0.953, 0.214, 4.06, 1),
        (1.25, 0.017, 1.071, -0.024, 1.77, 1),
        (0.96, -0.14, 0.675, -0.031, 3.63, 2),
    ]:
        b = p.Batch()
        ripples = []
        if y0 < 0.1:
            x0 += 0.044
            x1 += 0.044
            y0 -= 0.026
            y1 -= 0.026
        loc = screen(x0, y0, d)
        join = fork + Z * max(0, loc.z - fork.z - 0.12)
        mid = (loc + join) / 2 + SIDE * 0.037 + Z * 0.076
        trunk.rod(join, mid, 0.032, bark, 0.022)
        trunk.rod(mid, loc, 0.022, bark, 0.014)
        twig(b, V(), screen(x1, y1, d) - loc, 0.014, deep)
        ob = b.obj("Aspen • over the shore", smooth=True)
        ob.location = loc
        sway(sc, ob, r.uniform(0, 6), r.uniform(0.012, 0.024))
        # Two out-of-phase, locally weighted bends. Blades sharing a twig
        # respond together. Each petiole remains attached to its branch.
        ob.shape_key_add(name="Rest")
        for offset in (0.0, pi * 0.5):
            key = ob.shape_key_add(name="Leaf curl")
            key.slider_min = -1
            for start, end, pivot, axis, across in ripples:
                w = 11 * pivot.x + 4 * pivot.y + 2 * pivot.z + offset
                for j in range(start, end):
                    delta = key.data[j].co - pivot
                    key.data[j].co += axis.cross(delta) * (0.115 * sin(w)) + across.cross(delta) * (
                        0.079 * cos(w)
                    )
            p.keys(
                key,
                "value",
                [
                    0.74 * sin(11.6 * k / 19 + offset) + 0.226 * cos(19.1 * k / 19 + offset)
                    for k in range(20)
                ],
                sc.frame_end,
            )

    trunk.obj("Aspen • supporting boughs")


def foothill_apron():
    """Blend the lower edge of the finite relief tile into the nearer foothills."""
    tile = bpy.data.objects["Jasper skyline • Pyramid Mountain"].data
    # Follow the first row of the survey mesh right to its outer corners.
    edge = []
    for v in tile.vertices:
        if v.co.y > tile.vertices[0].co.y:
            break
        edge.append(v.co.copy())
    b = p.Batch()
    verts = [v + V((0, -218, -187)) for v in edge] + edge
    n = len(edge)
    b.add(verts, [(i, i + 1, i + 1 + n, i + n) for i in range(n - 1)], tile.materials[0])
    b.obj("Near edge of relief", smooth=True)


def summer_air():
    # Preserve the shared mountain, with blue light scattered through the
    # extra distance to the far side of the valley.
    mat = bpy.data.materials["Pyramid • glacial ravines"]
    graph = mat.node_tree
    out = next(n for n in graph.nodes if n.type == "OUTPUT_MATERIAL")
    source = out.inputs["Surface"].links[0].from_socket
    haze = graph.nodes.new("ShaderNodeEmission")
    haze.inputs["Color"].default_value = (0.284, 0.392, 0.558, 1)
    mix = graph.nodes.new("ShaderNodeMixShader")
    mix.inputs[0].default_value = 0.146
    graph.links.new(source, mix.inputs[1])
    graph.links.new(haze.outputs[0], mix.inputs[2])
    graph.links.new(mix.outputs[0], out.inputs["Surface"])
    mix.location = (out.location.x, out.location.y)
    haze.location = (mix.location.x - 20, mix.location.y - 280)
    out.location.x += 280


def cloudbreak(sc):
    """A diffuse edge of cloud clears the near corner and then the long wall."""
    g = p.Graph("Thin cloud • transmitted sunlight")
    g.t.nodes.remove(g.bs)
    xy = g.node("TexCoord").outputs["Object"]
    _, y, _ = g.xyz(xy)
    edge = g.math("ADD", y, g.range(g.noise(xy, 0.14, 2), 0.23, 0.71, -2.1, 2.1))
    transmission = g.range(edge, -4.8, 4.8, 1, 0.23)
    shade = g.node("BsdfTransparent")
    g.feed(shade, "Color", transmission)
    g.feed(g.out, "Surface", shade.outputs[0])
    b = p.Batch()
    b.add([(-55, -36, 0), (55, -36, 0), (55, 72, 0), (-55, 72, 0)], [(0, 1, 2, 3)], g.finish())
    ob = b.obj("Cloud • shadow only")
    ob.visible_camera = ob.visible_glossy = ob.visible_diffuse = False
    ob.visible_transmission = ob.visible_volume_scatter = False
    p.keys(ob, "location", [(46, -28.5, 32), (46, -5.4, 32)], sc.frame_end)
    p.linear(ob)


def build(shot):
    if shot != "summer":
        raise ValueError(shot)
    sc = bpy.context.scene
    afternoon(sc)
    cloudbreak(sc)
    p.boathouse(sc, summer=True)
    camera(sc)
    p.mountain()
    foothill_apron()
    summer_air()
    p.woods(p.foothills())
    bank()
    leaves = foliage()
    fireweed(sc, leaves)
    meadow(sc, leaves)
    canopy(sc)
