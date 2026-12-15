"""Study of an unbuilt floating airfield. Original scenic interpretation in metres.

The documentary image exposes frozen material beneath the edge cladding to make
the premise visible. All details above the water are speculative. See source/NOTES.md.
"""

from math import pi, sin, cos, atan2
from random import Random
from itertools import pairwise

import bpy
import numpy as np
from mathutils import Vector as V

from scenic import Batch, Shader, basic, xyz_mesh, link
import apron

TOP = 15.80
W = 45.65
D = 305.0


def rim(inset=0.0, step=2.0):
    """A long straight runway with a short tapered nose and an eased square stern."""
    points = []

    def seg(a, b):
        m = max(1, round((V(a) - V(b)).length / step))
        for i in range(m):
            p = V(a).lerp(V(b), i / m)
            points.append((p.x, p.y))

    def arc(x, y, r, lo, hi):
        for angle in np.linspace(lo, hi, max(3, int(r * (hi - lo) / step)), endpoint=False):
            points.append((x + r * cos(angle), y + r * sin(angle)))

    w = W - inset
    d = D - inset
    seg((w, -293.0), (w, 236.0))
    # Smooth eased shoulder narrows in the last tenth of the flight deck.
    for v in np.linspace(0.0, 1.0, max(4, int(65 / step)), endpoint=False):
        points.append((w - 21 * v * v, 236.0 + v * (d - 246)))
    arc(w - 31, d - 10, 10.0, 0.0, pi * 0.5)
    seg((w - 31, d), (-w + 31, d))
    arc(-w + 31, d - 10, 10.0, pi * 0.5, pi)
    for v in np.linspace(1.0, 0.0, max(4, int(65 / step)), endpoint=False):
        points.append((-w + 21 * v * v, 236.0 + v * (d - 246)))
    seg((-w, 236.0), (-w, -293.0))
    arc(-W + 12, -293.0, 12.0 - inset, pi, 1.5 * pi)
    seg((-W + 12, -d), (W - 12, -d))
    arc(W - 12, -293.0, 12.0 - inset, 1.5 * pi, pi * 2.0)
    return np.asarray(points)


def slab(name, material, z1, z2, inset, bevel=0.025):
    xy = rim(inset, 2.5)
    n = len(xy)
    verts = [(x, y, z) for z in [z1, z2] for x, y in xy]
    faces = [tuple(reversed(range(n))), tuple(range(n, n * 2))]
    faces.extend((i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n))
    ob = xyz_mesh(name, verts, faces, material)
    if bevel:
        edge = ob.modifiers.new("Rounded weather edge", "BEVEL")
        edge.width = bevel
        edge.segments = 3
    return ob


def ice_shader():
    g = Shader("Cold mass | cloudy fragments and submerged blue")
    p = g.pos()
    x, y, z = g.xyz(p)
    grain = g.noise(g.vec("MULTIPLY", p, (0.68, 0.68, 1.7)), 1.27, 5, 0.64, 0.37)
    band = g.noise(g.vec("MULTIPLY", p, (0.042, 0.042, 0.83)), 0.93, 3, 0.39, 0.13)
    stain = g.noise(g.vec("MULTIPLY", p, (0.83, 0.83, 0.31)), 0.22, 5, 0.67, 0.37)
    structure = g.noise(g.vec("MULTIPLY", p, (0.18, 0.18, 0.49)), 0.45, 4, 0.6)
    ice = g.mix((0.18, 0.368, 0.442), (0.86, 0.94, 0.95), g.range(stain, 0.16, 0.74))
    ice = g.mix(
        ice, (0.91, 0.946, 0.935), g.range(g.add(structure, g.mul(grain, 0.31)), 0.54, 0.83, 0.0, 0.59)
    )
    ice = g.mix(ice, (0.24, 0.442, 0.48), g.range(band, 0.52, 0.74, 0.0, 0.32))
    icy = g.range(g.add(z, g.mul(g.sub(grain, 0.53), 1.4)), 0.46, 5.0, 0.61, 0.0)
    ice = g.mix(ice, (0.016, 0.169, 0.237), icy)
    # Crevices carry a denser colour than their surroundings.
    seam = g.attribute("clefts")
    ice = g.mix(ice, (0.026, 0.146, 0.203), g.mul(seam, 0.711))
    wet = g.range(g.add(z, g.mul(g.sub(stain, 0.47), 3)), 0.42, 3.1)
    ice = g.mix(ice, (0.013, 0.068, 0.088), g.range(wet, 0.01, 0.95, 0.43, 0.0))
    wall = g.image("rock_face_03_disp_2k.jpg", g.vec("MULTIPLY", p, (0.118, 0.118, 0.13)), True, True)
    grain2 = g.image("snow_02_disp_2k.jpg", g.vec("MULTIPLY", p, (0.39, 0.39, 0.39)), True, True)
    g.set("Base Color", ice)
    g.set("Roughness", g.add(g.range(grain, 0.22, 0.7, 0.14, 0.33), g.mul(wet, 0.21)))
    g.set("IOR", 1.31)
    # A little volume color under grazing sunlight, with a rough snow crust.
    g.set("Subsurface Weight", 0.094)
    g.set("Subsurface Radius", (0.07, 0.18, 0.28))
    g.set("Subsurface Scale", 0.93)
    g.bump(
        g.add(
            g.add(g.mul(wall, 1.12), g.mul(band, 0.27)), g.add(g.mul(grain2, 0.16), g.mul(grain, 0.77))
        ),
        0.39,
        0.71,
    )
    return g.finish()


def fractured_face():
    pts = rim(0.68, 0.255)
    m = len(pts)
    # Randomness is spatial, so frost and fracture geometry cannot crawl between frames.
    rng = np.random.default_rng(23777)
    dif = np.roll(pts, -1, axis=0) - np.roll(pts, 1, axis=0)
    nx, ny = np.column_stack((dif[:, 1], -dif[:, 0])).T
    unit = np.hypot(nx, ny)
    nx = nx / unit
    ny = ny / unit
    u = np.cumsum(np.linalg.norm(np.roll(pts, -1, axis=0) - pts, axis=1))
    span = u[-1]
    u -= u[0]
    n = 78
    t = np.linspace(-4.4, 14.02, n)[:, None] + rng.uniform(-0.063, 0.063, (n, m))
    tangent = rng.uniform(-0.078, 0.078, (n, m))
    U = np.broadcast_to(u, (n, m)) + tangent

    def noise(U, Z, du, dv):
        w = max(3, round(span / du))
        X = U * w / span
        Y = (Z + 9.0) / dv
        fl = np.floor(X)
        fy = np.floor(Y)
        ix = fl.astype("i") % w
        iy = fy.astype("i")
        dx = X - fl
        dy = Y - fy
        random = rng.uniform(-1.0, 1.0, (int(np.max(iy)) + 2, w))
        a = random[iy, ix] * (1 - dx) + random[iy, (ix + 1) % w] * dx
        b = random[iy + 1, ix] * (1 - dx) + random[iy + 1, (ix + 1) % w] * dx
        return (1 - dy) * a + dy * b

    # Long rifts and broad facets. The displaced joints thin out in the lee of a fold.
    # Use the same field at all distances. Noise alone makes a regular dimpled wall.
    tilt = noise(U, t, 32.0, 34.0)
    warp = 0.37 * noise(U, t, 5.0, 2.9) + 0.17 * noise(U, t, 1.3, 0.91)
    rise = t + 0.77 * noise(U, t, 19.0, 8.6) + 0.1 * noise(U, t, 3.4, 1.1)
    X = U + warp + 0.26 * noise(U, t, 11.0, 7.6)
    cracks = np.zeros_like(U)
    depth = np.zeros_like(U)
    facets = np.zeros_like(U)
    for interval, amp, lean in [(19.7, 2.12, 0.68), (7.5, 1.04, -0.65), (3.3, 0.54, 0.74)]:
        w = round(span / interval)
        locations = (np.arange(w) + rng.uniform(0.07, 0.86, w)) * span / w
        offsets = rng.uniform(-0.43, 0.43, w)
        heights = rng.uniform(0.02, 1.0, w)
        sides = rng.uniform(0.05, 0.88, w)
        stop = rng.uniform(-3.0, 16.0, w)
        orientation = rng.choice([-1.0, 1.0], w)
        under = X + (lean * tilt + 0.061) * (rise - 6.0)
        whole = under * w / span
        for j in (-1, 0, 1):
            ix = (np.floor(whole).astype("i") + j) % w
            dist = (under - locations[ix] + span * 0.5) % span - span * 0.5 + offsets[ix] * (rise - 6.0)
            a = amp * (0.22 + 0.783 * heights[ix])
            width = np.where(dist > 0, sides[ix], 1.0 - sides[ix])
            gate = np.clip(0.52 + orientation[ix] * (rise - stop[ix]) * 0.79, 0.04, 1.0)
            gap = np.clip(1.0 - np.abs(dist) / (a * width * 2.43 + 0.075), 0.0, 1.0)
            spall = np.minimum(1.0, np.maximum(0.0, 1.01 - np.abs(dist) / (a * width * 4.31 + 0.93)))
            bite = np.minimum(np.clip(0.7 + gate * 0.5, 0.0, 1.0), gap) * gate
            depth = np.maximum(depth, bite * a)
            facets = np.maximum(facets, spall * gate * a * 0.39)
            cracks = np.maximum(cracks, gap**1.7 * gate * np.minimum(1.0, a * 0.80))
    ridge = 0.68 * noise(X, rise, 18.8, 15.0) + 0.377 * noise(X, rise, 6.3, 3.9)
    strength = np.clip(0.39 + 0.76 * noise(X, rise, 13.0, 6.2) + facets, 0.12, 1.0)
    scratches = (
        0.226 * noise(X, rise, 1.7, 1.1)
        + 0.085 * noise(X, rise, 0.84, 0.56)
        + rng.uniform(-0.021, 0.021, (n, m))
    )
    undercut = np.exp(-(((rise - 1.67) / 1.11) ** 2)) * (0.32 + 0.42 * noise(X, t, 10.8, 8.4))
    foot = np.exp(-(((rise - 0.27) / 0.59) ** 2)) * (0.50 + 0.28 * noise(X, t, 12.0, 2.8))
    scuff = 0.19 * noise(X, rise, 4.0, 0.62) * np.clip(1.6 - (rise - 1.5) * 0.55, 0.0, 1.0)
    amp = (ridge + scratches * strength + scuff + foot - depth - facets - undercut) * np.clip(
        (14.02 - t) / 0.91, 0.0, 1.0
    )
    x = pts[None, :, 0] + amp * nx[None, :] - tangent * ny[None, :]
    y = pts[None, :, 1] + amp * ny[None, :] + tangent * nx[None, :]
    verts = np.stack((x, y, t), axis=-1).astype("f")
    base = np.arange(n * m, dtype="i").reshape(n, m)
    faces = np.stack(
        [base[:-1], np.roll(base[:-1], -1, axis=1), np.roll(base[1:], -1, axis=1), base[1:]], -1
    )
    name = "Visible frozen material • illustrative section"
    me = bpy.data.meshes.new(name)
    me.vertices.add(n * m)
    me.vertices.foreach_set("co", verts.ravel())
    me.loops.add(faces.size)
    me.polygons.add(faces.size // 4)
    me.loops.foreach_set("vertex_index", faces.ravel())
    me.polygons.foreach_set("loop_start", np.arange(0, faces.size, 4, dtype="i"))
    me.polygons.foreach_set("use_smooth", np.ones(faces.size // 4, bool))
    me.attributes.new("clefts", "FLOAT", "POINT").data.foreach_set("value", cracks.astype("f").ravel())
    me.update(calc_edges=True)
    me.materials.append(ice_shader())
    return link(name, me)


def deck_shader():
    g = Shader("Wet field | worn centreline, drainage, frost")
    pos = g.pos()
    x, y, z = g.xyz(pos)
    X = g.ab(x)
    Y = g.ab(y)

    def repeat(t, period):
        return g.ab(g.sub(g.math("FLOORED_MODULO", g.add(t, period * 0.5), period), period * 0.5))

    def below(t, n, s=0.042):
        return g.range(t, n - s, n + s, 1.0, 0.0)

    grit = g.noise(pos, 4.45, 4, 0.73, 0.11)
    gravel = g.image("asphalt_02_diff_2k.jpg", g.vec("MULTIPLY", pos, (0.075, 0.075, 0.075)))
    rough = g.image("asphalt_02_rough_2k.jpg", g.vec("MULTIPLY", pos, (0.075, 0.075, 0.075)), True)
    erosion = g.noise(g.vec("MULTIPLY", pos, (1.4, 0.22, 1.0)), 0.5, 6, 0.7, 0.32)
    oil = g.noise(g.vec("MULTIPLY", pos, (0.53, 0.29, 0.35)), 0.13, 6, 0.65, 0.37)
    wet = g.range(g.add(g.add(oil, g.mul(erosion, 0.41)), g.mul(grit, 0.14)), 0.786, 0.874)
    base = g.mix((0.034, 0.044, 0.055), (0.153, 0.172, 0.189), g.range(erosion, 0.19, 0.76))
    base = g.mix(base, gravel, 0.7, "MULTIPLY")
    base = g.mix(base, (0.012, 0.018, 0.024), g.mul(wet, 0.46))
    seams = g.mx(below(repeat(x, 4.65), 0.041, 0.027), below(repeat(y, 12.5), 0.057, 0.031))
    shoulder = g.range(X, 30.0, 30.13)
    base = g.mix(base, (0.194, 0.168, 0.139), g.mul(shoulder, 0.56))
    base = g.mix(base, (0.022, 0.028, 0.029), g.mul(seams, 1.0))
    weather = g.add(g.mul(grit, 0.55), g.mul(erosion, 0.45))
    # These are broad illustrative paint marks. No false unit IDs, numerals or flags.
    dash = g.mul(below(X, 0.54), below(repeat(y, 23), 6.4))
    border = below(g.ab(g.sub(X, 28.1)), 0.325)
    threshold = below(g.ab(g.sub(Y, 275.0)), 1.05)
    bar = g.mul(
        below(g.ab(g.sub(Y, 261.0)), 7.85), g.mul(below(repeat(X, 4.6), 1.12), g.range(X, 2.5, 2.6))
    )
    marking = g.mx(g.mx(dash, border), g.mx(threshold, bar))
    marking = g.mul(marking, g.mul(below(Y, 277.0), below(X, 28.4)))
    chipped = g.range(weather, 0.29, 0.58, 0.01, 0.895)
    paint = g.mix((0.44, 0.435, 0.39), (0.83, 0.802, 0.68), weather)
    base = g.mix(base, paint, g.mul(marking, chipped))
    # Wheels leave two long asymmetric groups of tracks beside the paint.
    tracks = g.mul(g.range(g.ab(g.sub(X, 3.86)), 0.2, 3.6, 0.76, 0), g.range(erosion, 0.24, 0.79))
    base = g.mix(base, (0.011, 0.014, 0.019), tracks)
    safety = below(g.ab(g.sub(X, 36.84)), 0.165, 0.025)
    base = g.mix(base, (0.616, 0.337, 0.068), g.mul(safety, chipped))
    drift = g.add(g.mul(g.sub(oil, 0.55), 18.0), g.mul(g.sub(erosion, 0.5), 5.5))
    snow = g.range(g.add(g.mx(X, g.sub(Y, 257.5)), drift), 41.85, 43.58)
    ice_grain = g.image("snow_02_diff_2k.jpg", g.vec("MULTIPLY", pos, (0.08, 0.08, 0.08)))
    base = g.mix(base, ice_grain, snow)
    wet_rough = g.range(wet, 0.0, 1.0, 0.456, 0.08)
    g.set("Base Color", base)
    g.set("Roughness", g.add(g.add(g.mul(rough, 0.142), wet_rough), g.mul(snow, 0.36)))
    g.set("Coat Weight", g.mul(wet, 0.29))
    g.set("Coat Roughness", 0.145)
    chips = g.image("asphalt_02_nor_gl_2k.jpg", g.vec("MULTIPLY", pos, (0.075, 0.075, 0.075)), True)
    normals = g.node("NormalMap")
    normals.space = "OBJECT"
    g.feed(
        normals,
        "Strength",
        g.mul(g.range(wet, 0.0, 1.0, 0.23, 0.024), g.range(snow, 0.0, 1.0, 1.0, 0.0)),
    )
    g.feed(normals, "Color", chips)
    bump = g.bump(g.sub(g.add(rough, g.mul(grit, 0.18)), g.mul(seams, 0.32)), 0.022, 0.52)
    g.feed(bump, "Normal", normals.outputs[0])
    return g.finish()


def cladding():
    g = Shader("Weathered blue-black | a wet coaming", metal=0.61)
    p = g.pos()
    n = g.noise(g.vec("MULTIPLY", p, (0.76, 0.76, 0.24)), 1.3, 5, 0.62, 0.4)
    patina = g.image(
        "rusty_painted_metal_diff_1k.jpg", g.vec("MULTIPLY", p, (0.19, 0.19, 0.18)), box=True
    )
    rough = g.image(
        "rusty_painted_metal_rough_1k.jpg", g.vec("MULTIPLY", p, (0.19, 0.19, 0.18)), True, True
    )
    surf = g.mix((0.021, 0.034, 0.047), (0.079, 0.106, 0.122), n)
    g.set("Base Color", g.mix(surf, patina, g.range(n, 0.43, 0.76, 0.03, 0.47)))
    g.set("Roughness", g.range(rough, 0.19, 0.77, 0.236, 0.530))
    g.bump(n, 0.055, 0.27)
    return g.finish()


def build_base():
    fractured_face()
    slab("Outer cladding • illustrative", cladding(), 13.36, 15.69, -0.14, 0.12)
    slab("Runway • 600 m class concept", deck_shader(), 15.66, TOP, 0.00, 0.08)


def finish():
    p = {}
    p["iron"] = basic("Blackened angles", (0.039, 0.05, 0.054), 0.41, 0.78)
    p["steel"] = basic("Worked aluminium", (0.375, 0.386, 0.372), 0.38, 0.73)
    p["panel"] = basic("Green grey enamel", (0.19, 0.224, 0.211), 0.46, 0.37)
    p["shade"] = basic("Underframe", (0.011, 0.018, 0.023), 0.57, 0.38)
    p["edge"] = basic("Abraded edges", (0.242, 0.255, 0.262), 0.28, 0.78)
    p["gold"] = basic("Ochre paint rubbed to metal", (0.46, 0.203, 0.037), 0.43, 0.49)
    p["red"] = basic("Oxide paint", (0.28, 0.045, 0.022), 0.56, 0.26)
    p["white"] = basic("Chalk and oil", (0.677, 0.645, 0.533), 0.48, 0.19)
    p["cable"] = basic("Oiled rope", (0.024, 0.026, 0.024), 0.52, 0.31)
    p["warm"] = basic("Warm cabin spill", (0.638, 0.27, 0.094), 0.14, 0.47, 1.24)
    p["lit"] = basic("Pilot light", (1.0, 0.425, 0.11), 0.20, 0.12, 6.4)
    p["amber"] = basic("Amber lens", (1.0, 0.17, 0.039), 0.26, 0.12, 3.9)
    p["redlight"] = basic("Ruby glass", (0.945, 0.022, 0.008), 0.23, 0.15, 6.0)
    p["rubber"] = basic("Tyre", (0.017, 0.017, 0.015), 0.69)
    p["wood"] = basic("Weathered packing timber", (0.156, 0.092, 0.043), 0.72)
    p["wood2"] = basic("Rough pale pine", (0.276, 0.192, 0.103), 0.68)
    p["can"] = basic("Olive canvas", (0.109, 0.105, 0.059), 0.76)
    for i, col in enumerate([(0.024, 0.055, 0.066), (0.039, 0.082, 0.085), (0.043, 0.096, 0.101)]):
        g = Shader("Observation glass • %d" % i, col, 0.108, 0.72)
        g.set("Coat Weight", 0.84)
        g.set("Coat Roughness", 0.071)
        p["glass%d" % i] = g.finish()
    for i, (name, base) in enumerate(
        [
            ("Slate enamel", (0.15, 0.188, 0.201)),
            ("Pale grey lead", (0.42, 0.43, 0.39)),
            ("Ageing vent", (0.21, 0.185, 0.146)),
        ]
    ):
        g = Shader(name, metal=0.23 + i * 0.12)
        q = g.pos()
        n = g.noise(g.vec("MULTIPLY", q, (1.35, 1.35, 0.26)), 1.3, 5, 0.55, 0.29)
        s = g.noise(q, 8.0, 3, 0.73)
        tin = g.mix(tuple(v * 0.56 for v in base), tuple(v * 1.22 for v in base), g.range(n, 0.29, 0.71))
        g.set(
            "Base Color",
            g.mix(tin, (0.19, 0.058, 0.021), g.range(g.add(n, g.mul(s, 0.44)), 0.87, 0.98, 0.0, 0.37)),
        )
        g.set("Roughness", g.range(g.add(n, g.mul(s, 0.48)), 0.49, 1.0, 0.28, 0.61))
        g.bump(s, 0.016, 0.34)
        p["lead%d" % i] = g.finish()
    return p


def guard(b, a, end, p, posts=0, tall=1.02):
    a = V(a)
    end = V(end)
    posts = posts or max(1, round((a - end).length / 2.1))
    for i in range(posts + 1):
        at = a.lerp(end, i / posts)
        b.rod(at, at + V((0, 0, tall)), 0.033, p["iron"], n=5)
    for h in [0.42 * tall, tall]:
        b.rod(
            a + V((0, 0, h)),
            end + V((0, 0, h)),
            0.022 if h < tall else 0.035,
            p["edge"] if h == tall else p["iron"],
            n=5,
        )


def cable(b, a, end, drop, p, w=0.023):
    a = V(a)
    end = V(end)
    b.line(
        [a.lerp(end, float(t)) - V((0, 0, drop * 4 * t * (1 - t))) for t in np.linspace(0.0, 1.0, 13)],
        w,
        p["cable"],
        5,
    )


def tower(p):
    """A civilian harbour lookout translated into a single starboard silhouette."""
    b = Batch()
    rnd = Random(661)

    def box(x, y, z, w, d, h, key, rot=None):
        b.box((x, y, z), (w, d, h), p[key], rot)

    def drum(x, y, z, r, h, key, r2=None, n=20):
        b.rod((x, y, z), (x, y, z + h), r, p[key], r2=r2, n=n)

    def cabin(x, y, z, dx, dy, dz, level, glass=False):
        # Service houses with covered galleries and individual mullions.
        box(x, y, z + dz / 2, dx, dy, dz, "lead" + str(level))
        box(x, y, z + dz + 0.063, dx + 0.51, dy + 0.55, 0.13, "iron")
        box(x, y, z + dz + 0.144, dx + 0.63, dy + 0.63, 0.074, "edge")
        box(x, y, z + 0.18, dx + 0.05, dy + 0.05, 0.33, "iron")
        window_h = 1.48 if glass else 0.73
        height = z + dz - 0.53 - window_h * 0.45
        for axis in [0, 1]:
            width = [dx, dy][axis]
            along = [dy, dx][axis]
            count = max(1, round(width / (1.36 if glass else 2.43)))
            spacing = (width - 0.76) / count
            for sign in [-1, 1]:
                for i in range(count):
                    h = -width / 2 + 0.38 + (i + 0.5) * spacing
                    outer = sign * (along * 0.5 + 0.015)
                    xx, yy = (x + outer, y + h) if axis else (x + h, y + outer)

                    def face(dep, span, d, high, key, zz):
                        if axis:
                            box(xx + dep * sign, yy, zz, d, span, high, key)
                        else:
                            box(xx, yy + dep * sign, zz, span, d, high, key)

                    if not glass and i % 5 == 2:
                        face(0.04, 1.08, 0.091, 2.16, "shade", z + 1.17)
                        face(0.107, 0.97, 0.06, 2.07, "panel", z + 1.17)
                        face(0.147, 0.50, 0.05, 0.47, "glass0", z + 1.76)
                        face(0.19, 0.24, 0.052, 0.035, "steel", z + 0.97)
                        face(0.15, 1.27, 0.34, 0.063, "edge", z + 2.27)
                        continue
                    size = spacing - 0.155 if glass else 0.87
                    face(0.02, size + 0.14, 0.093, window_h + 0.16, "iron", height)
                    face(
                        0.088,
                        size,
                        0.043,
                        window_h,
                        "warm"
                        if rnd.random() < (0.17 if glass else 0.071)
                        else "glass%d" % rnd.randrange(3),
                        height,
                    )
                    face(0.135, size + 0.21, 0.28, 0.063, "edge", height - 0.5 * window_h - 0.08)
                    face(0.104, 0.036, 0.048, window_h, "iron", height)
                    if glass:
                        face(0.105, size, 0.054, 0.041, "iron", height + 0.33 * window_h)
                    else:
                        face(0.109, 1.2, 0.36, 0.071, "lead0", height + 0.5 * window_h + 0.12)
                if not glass:
                    for ty in (-1, 1):
                        h = ty * (width * 0.5 - 0.19)
                        dep = sign * (along * 0.5 + 0.09)
                        drum(
                            x + (dep if axis else h), y + (h if axis else dep), z, 0.093, dz, "edge", n=9
                        )

    def balcony(x, y, z, w, d):
        box(x, y, z - 0.10, w, d, 0.20, "panel")
        for j in [-1, 1]:
            box(x + j * w * 0.5, y, z, w * 0.003, d, 0.16, "edge")
            guard(b, (x + j * w * 0.5, y - d * 0.5, z), (x + j * w * 0.5, y + d * 0.5, z), p)
            guard(b, (x - w * 0.5, y + j * d * 0.5, z), (x + w * 0.5, y + j * d * 0.5, z), p)
            for dy in np.arange(-d * 0.45, d * 0.46, 3.85):
                b.rod(
                    (x + j * (w * 0.5 - 1.56), y + dy, z - 1.44),
                    (x + j * (w * 0.5 - 0.07), y + dy, z - 0.14),
                    0.067,
                    p["iron"],
                    n=6,
                )

    # Long low base extends well beyond the glass lookout.
    box(37.88, 47.0, 0.30, 14.75, 75.4, 0.60, "iron")
    cabin(37.85, 47.0, 0.63, 13.1, 72.0, 3.2, 0)
    balcony(37.78, 47.0, 4.04, 15.8, 74.0)
    cabin(38.36, 46.0, 4.04, 11.7, 51.5, 3.28, 1)
    balcony(38.25, 46.0, 7.5, 14.25, 54.0)
    cabin(38.37, 34.2, 7.53, 10.9, 24.2, 3.11, 0)
    balcony(38.37, 34.2, 10.84, 13.85, 26.28)
    cabin(38.25, 32.0, 10.84, 9.84, 15.7, 3.05, 1, True)
    balcony(38.24, 32.0, 14.15, 12.0, 17.35)
    cabin(38.22, 29.6, 14.16, 7.51, 9.7, 2.91, 1, True)
    balcony(38.18, 29.4, 17.32, 8.8, 10.74)
    # Paired tapered vents, cowl bases, painted collars and steam flues.
    for y, x, h in [(55.0, 38.7, 7.5), (62.0, 38.7, 5.94)]:
        drum(x, y, 7.5, 2.83, h, "lead2", 2.39, n=28)
        for q, r, th, m in [
            (0.0, 2.96, 0.16, "iron"),
            (h * 0.31, 2.76, 0.13, "edge"),
            (h * 0.6, 2.62, 0.65, "white"),
            (h * 0.72, 2.56, 0.21, "red"),
            (h * 0.82, 2.55, 1.92, "shade"),
            (h * 0.82 + 1.91, 2.64, 0.22, "iron"),
        ]:
            drum(x, y, 7.51 + q, r, th, m, n=28)
        for dx in [-1, 1]:
            drum(x + 2.9 * dx, y, 7.5, 0.25, h - 1.13, "lead2")
            drum(x + 2.9 * dx, y, 7.54 + h - 1.13, 0.44, 0.31, "iron")
    for row in [14.0, 19.0, 72.0, 76.0, 80.0]:
        for x in [34.8, 41.35]:
            drum(x, row, 4.14, 0.87, 1.4, "lead1")
            drum(x, row, 5.5, 1.05, 0.26, "iron", 0.93)
            for k in range(4):
                drum(x, row, 4.84 + 0.145 * k, 0.91, 0.054, "edge")
    # Latticed weather mast. Every rung is modelled so it holds against the sky.
    base = 17.35
    for side in [-1, 1]:
        for sign in [-1, 1]:
            b.rod(
                (38.27 + side * 1.23, 30.0 + 1.16 * sign, base),
                (38.27 + side * 0.24, 30.0 + 0.24 * sign, base + 12.6),
                0.127,
                p["iron"],
                r2=0.075,
                n=9,
            )
        for k in range(8):
            h = base + 1.54 * k
            w = 1.23 - k * 0.124
            for dy in (-1, 1):
                b.rod(
                    (38.27 + side * w, 30.0 + w * dy, h),
                    (38.27 - side * (w - 0.12), 30.0 + (w - 0.12) * dy, h + 1.54),
                    0.038,
                    p["edge"],
                    n=5,
                )
            b.rod(
                (38.27 + side * w, 30.0 - w, h),
                (38.27 + side * (w - 0.12), 30.0 + (w - 0.12), h + 1.54),
                0.066,
                p["iron"],
                n=6,
            )
    for z, w in [(20.42, 4.6), (25.15, 7.2), (29.52, 3.47)]:
        b.rod((38.24 - w, 30.0, z), (38.24 + w, 30.0, z), 0.091, p["edge"], n=7)
        for j in (-1, 1):
            b.rod((38.24 + j * w, 30.0, z), (38.24, 30.0, z - 1.55), 0.053, p["iron"], n=6)
            drum(38.24 + j * w, 30, z, 0.042, 1.12, "edge", n=6)
            drum(38.24 + j * w, 30, z + 1.12, 0.093, 0.107, "amber", n=7)
            cable(b, (38.27, 30.0, 31.4), (38.24 + j * w, 30.0, z), 0.24, p, 0.021)
    drum(38.27, 30.0, 28, 0.15, 6.8, "iron", 0.058)
    drum(38.27, 30.0, 34.8, 0.11, 0.21, "redlight")
    for a in [(31.8, 19.0, 7.53), (45.2, 23.0, 7.53), (40.0, 77.0, 4.11), (37.0, -0.51, 0.2)]:
        cable(b, (38.27, 30.0, 31.36), a, 1.01, p)
    for x, y, z, h in [
        (36.0, 74.0, 4.2, 12.8),
        (39.0, 47.4, 7.58, 12.0),
        (43.0, 80.0, 4.12, 7.6),
        (36.0, 14.0, 4.13, 4.44),
    ]:
        drum(x, y, z, 0.138, h, "steel", 0.071, n=9)
        drum(x, y, z + h, 0.100, 0.19, "lit", n=8)
        cable(b, (x, y, z + h - 0.21), (38.0, 30.0, 24.75), 2.14, p)
    # Stepped external stairs, lockers and four circular air intakes.
    for sx, y, z in [(36.3, 4.0, 0.24), (38.5, 13.2, 4.18), (39.1, 15.0, 7.53)]:
        for i in range(16):
            box(sx, y + i * 0.34, z + i * 0.205, 1.87, 0.355, 0.12, "steel")
        for dx in [-0.91, 0.91]:
            guard(b, (sx + dx, y, z), (sx + dx, y + 5.24, z + 3.12), p, 6)
    for i in range(22):
        y = 13.9 + 3.07 * i
        b.rod((44.36, y, 1.36), (44.65, y, 1.36), 0.315, p["edge"], n=12)
        b.rod((44.65, y, 1.36), (44.68, y, 1.36), 0.237, p["glass1"], n=12)
    ob = b.obj("Watch house | galleries, glazing and met mast", 0.018)
    ob.location.z = TOP
    return ob


def edge_detail(p):
    b = Batch()
    rnd = Random(4412)
    for s in [-1.0, 1.0]:
        # Windbreak and underhung inspection walk. Use smaller refuges every third bay.
        x = s * W
        b.box((x + s * 0.89, -27.0, 14.36), (1.68, 525.6, 0.19), p["iron"])
        b.box((x + s * 1.74, -27.0, 14.52), (0.14, 525.6, 0.34), p["edge"])
        b.box((x + s * 0.12, -27.0, 15.52), (0.28, 525.6, 0.21), p["shade"])
        for i in range(43):
            y = -285.0 + 12.26 * i
            if i % 5 == 1:
                a = 2.3 + rnd.random() * 0.69
                b.box((x + a * s, y, 14.38), (3.1, 9.4, 0.25), p["panel"])
                guard(b, (x + s * (a + 1.52), y - 4.7, 14.48), (x + s * (a + 1.52), y + 4.7, 14.48), p)
                for q in [-1, 1]:
                    guard(
                        b,
                        (x + s * 1.74, y + q * 4.69, 14.48),
                        (x + s * (a + 1.52), y + q * 4.69, 14.48),
                        p,
                    )
                    b.rod(
                        (x - s * 0.05, y + q * 4.36, 11.86),
                        (x + s * (a + 1.42), y + q * 4.36, 14.28),
                        0.163,
                        p["iron"],
                        n=6,
                    )
                b.rod(
                    (x + s * (a + 0.57), y, 14.49),
                    (x + s * (a + 0.57), y, 15.97),
                    0.109,
                    p["steel"],
                    n=8,
                )
                b.box((x + s * (a + 0.54), y, 16.05), (0.48, 0.6, 0.37), p["iron"])
                b.box((x + s * (a + 0.81), y, 16.08), (0.067, 0.42, 0.22), p["lit"])
                for j in range(8):
                    b.box((x + s * 0.28, y - 1.08, 12.0 + j * 0.29), (0.31, 0.51, 0.061), p["edge"])
            else:
                guard(b, (x + s * 1.76, y - 5.91, 14.61), (x + s * 1.76, y + 5.91, 14.61), p, 6, 0.91)
            for dy in (-4.6, -1.46, 1.59, 4.6):
                b.box((x + s * 0.231, y + dy, 14.41), (0.25, 0.18, 2.43), p["iron"])
                b.box((x + s * 0.984, y + dy, 14.23), (1.88, 0.179, 0.22), p["edge"])
                b.rod(
                    (x - s * 0.14, y + dy, 12.48), (x + s * 1.71, y + dy, 14.18), 0.121, p["iron"], n=6
                )
            for dy in [-4, 4]:
                b.box((x + s * 0.235, y + dy, 15.01), (0.1, 1.21, 0.274), p["shade"])
            b.box((x - s * 1.4, y, TOP + 0.12), (0.49, 0.31, 0.22), p["iron"])
            b.box((x - s * 1.4, y, TOP + 0.26), (0.29, 0.21, 0.104), p["lit" if i % 4 else "amber"])
            if i % 3 == 0:
                b.rod(
                    (x + s * 0.29, y + 1.1, 13.24),
                    (x + 1.07 * s, y + 1.10, 12.89),
                    0.29,
                    p["lead0"],
                    n=10,
                )
                b.rod(
                    (x + s * 1.07, y + 1.1, 12.89),
                    (x + 1.18 * s, y + 1.1, 12.85),
                    0.241,
                    p["shade"],
                    n=10,
                )
    # Edge hardware prevents the stern reading like a painted cube.
    pts = rim(-0.29, 0.83)
    stern = [(x, y) for x, y in pts if y < -293.0]
    for section in (stern, [(x, y) for x, y in pts if y > 236.0]):
        for i, ((ax, ay), (bx, by)) in enumerate(pairwise(section)):
            mid = V(((ax + bx) * 0.5, (ay + by) * 0.5, 0.0))
            delta = V((bx - ax, by - ay, 0))
            phi = atan2(delta.y, delta.x)
            outside = V((sin(phi), -cos(phi), 0.0))
            if i % 3 == 1:
                b.box(mid + V((0, 0, 14.47)), (0.161, 0.34, 2.42), p["iron"], (0, 0, phi))
                b.rod(
                    mid + outside * 0.17 + V((0, 0, 14.34)),
                    mid + outside * 1.16 + V((0, 0, 15.34)),
                    0.097,
                    p["iron"],
                    n=6,
                )
            if i % 5 == 0:
                b.box(
                    mid + outside * 0.14 + V((0, 0, 15.5)), (0.67, 0.51, 0.245), p["steel"], (0, 0, phi)
                )
                b.box(
                    mid + outside * 0.41 + V((0, 0, 15.53)),
                    (0.35, 0.072, 0.131),
                    p["amber"] if ay < 0 else p["lit"],
                    (0, 0, phi),
                )
            b.box(
                mid + outside * 0.41 + V((0, 0, 15.54)),
                (delta.length + 0.068, 1.13, 0.149),
                p["iron"],
                (0, 0, phi),
            )
            b.box(
                mid + outside * 0.03 + V((0, 0, 13.57)),
                (delta.length + 0.03, 0.13, 0.118),
                p["edge"],
                (0, 0, phi),
            )
    for y in np.arange(-276, 270.0, 9.4):
        for s in [-1, 1]:
            if y > 241.0:
                continue
            b.box((s * 29.21, y, TOP + 0.042), (0.34, 0.68, 0.082), p["iron"])
            b.box((s * 29.21, y, TOP + 0.105), (0.229, 0.46, 0.049), p["lit"])
    return b.obj("Catwalks | louvres, service bays, safety lights")


def build(clock=0.0, workers=True):
    build_base()
    p = finish()
    tower(p)
    edge_detail(p)
    return apron.populate(p, TOP, clock, workers)
