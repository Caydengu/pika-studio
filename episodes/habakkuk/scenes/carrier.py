"""Study of an unbuilt floating airfield. Original scenic interpretation in metres.

The documentary image exposes frozen material beneath the edge cladding to make
the premise visible. All details above the water are speculative. See source/NOTES.md.
"""

from itertools import pairwise
from math import atan2, cos, pi, sin
from random import Random

from ramp import deck_shader
import apron
import bpy
import numpy as np
from mathutils import Vector as V
from scenic import Batch, Shader, basic, link, xyz_mesh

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
    # Build two bevels at the prepared stern. The shape should stay clear
    # in silhouette when the runway markings disappear in low cloud.
    seg((-w, -293.0), (-w + 2.7, -d + 5.9))
    seg((-w + 2.7, -d + 5.9), (-w + 13.4, -d))
    seg((-w + 13.4, -d), (w - 13.4, -d))
    seg((w - 13.4, -d), (w - 2.7, -d + 5.9))
    seg((w - 2.7, -d + 5.9), (w, -293.0))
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
    """Cloudy crust over narrow bands of blue ice and clear meltwater.

    Air in the fractured layer catches more white light. The horizontal
    strata still run through broken areas. These are interpretive cues, not
    a cross section of the proposed insulated structure.
    """
    g = Shader("Frozen section | air, frozen pulp, melt channels")
    p = g.pos()
    x, y, z = g.xyz(p)
    n = g.noise(g.vec("MULTIPLY", p, (0.51, 0.51, 0.76)), 0.47, 5, 0.56, 0.32)
    grain = g.noise(g.vec("MULTIPLY", p, (0.67, 0.67, 2.72)), 1.86, 4, 0.66, 0.2)
    frost = g.noise(p, 17.6, 3, 0.72, 0.35)
    stain = g.noise(g.vec("MULTIPLY", p, (0.485, 0.485, 0.55)), 0.133, 4.6, 0.71, 0.42)
    seam = g.attribute("clefts")
    beds = g.attribute("beds")
    lamina = g.attribute("inclusion")
    trickle = g.attribute("melt")
    rise = g.add(g.mul(g.sub(n, 0.47), 0.75), g.add(z, g.mul(g.sub(grain, 0.5), 0.21)))
    press = g.noise(g.combine(g.mul(x, 0.047), g.mul(y, 0.047), rise), 1.35, 3.3, 0.73, 0.37)
    powder = g.range(g.add(stain, g.mul(grain, 0.53)), 0.36, 1.18)
    layers = g.range(press, 0.52, 0.76, 0.0, 0.72)
    air = g.add(g.mul(g.sub(powder, 0.37), 1.11), g.mul(g.sub(frost, 0.51), 0.227))
    glass = g.add(g.mul(beds, 0.93), g.add(g.mul(seam, 0.94), g.mul(layers, 0.35)))
    wet = g.range(
        g.add(
            rise,
            g.add(g.mul(g.sub(stain, 0.57), 3.2), g.mul(g.sub(trickle, 0.48), 2.17)),
        ),
        0.63,
        4.0,
        1.0,
        0.0,
    )
    blue = g.range(g.add(g.mul(wet, 0.72), glass), 0.28, 1.37)
    chalk = g.mix((0.27, 0.542, 0.704), (0.883, 0.965, 0.98), g.range(air, -0.71, 0.337))
    core = g.mix(
        (0.037, 0.144, 0.237),
        (0.139, 0.501, 0.681),
        g.range(g.add(g.mul(trickle, 0.3), powder), 0.28, 1.05),
    )
    ice = g.mix(chalk, core, g.mul(blue, 0.567))
    ice = g.mix(ice, (0.067, 0.297, 0.46), g.range(seam, 0.086, 0.852, 0.0, 0.57))
    ice = g.mix(
        ice,
        (0.57, 0.807, 0.86),
        g.mul(g.range(press, 0.31, 0.074, 0.0, 0.46), g.sub(1.0, wet)),
    )
    # Irregular seams of trapped air follow a few major layers.
    ice = g.mix(
        ice,
        (0.066, 0.371, 0.702),
        g.mul(lamina, g.range(grain, 0.27, 0.68, 0.21, 0.67)),
    )
    # The slushy border has a dark, fluctuating wet line. Only the top
    # strata are dry enough for loose rime to persist in daylight.
    bite = g.range(g.add(rise, g.mul(g.sub(n, 0.43), 0.94)), 0.03, 1.28, 0.42, 0)
    ice = g.mix(ice, (0.018, 0.099, 0.156), bite)
    dirt = g.noise(g.vec("MULTIPLY", p, (0.706, 0.706, 0.054)), 1.7, 4, 0.64, 0.17)
    rusty = g.mul(
        g.range(z, 6.28, 13.42),
        g.range(g.add(dirt, g.mul(n, 0.31)), 0.83, 1.02, 0.0, 0.52),
    )
    ice = g.mix(ice, (0.225, 0.14, 0.116), rusty)
    wall = g.image(
        "rock_face_03_disp_2k.jpg",
        g.vec("MULTIPLY", p, (0.116, 0.116, 0.146)),
        True,
        True,
    )
    snow = g.image("snow_02_disp_2k.jpg", g.vec("MULTIPLY", p, (0.32, 0.32, 0.32)), True, True)
    clear = g.range(
        g.add(g.add(g.mul(trickle, 0.39), g.mul(blue, 0.79)), g.mul(wet, 0.85)),
        0.23,
        1.2,
    )
    # Warm bounce falls on the skin. The blue fill penetrates the fissures.
    crevice = g.range(seam, 0.1, 0.73)
    ledge = g.mul(g.range(rise, -0.48, 2.64, 1.0, 0), g.range(stain, 0.23, 0.72, 0.31, 1.0))
    light = g.add(g.mul(ledge, 0.53), g.add(g.mul(crevice, 0.305), 0.164))
    g.set("Emission Color", g.mix((0.061, 0.241, 0.424), (0.034, 0.298, 0.578), crevice))
    g.set("Emission Strength", g.mul(light, 0.138))
    # Blue absorbent core, with a mottled, reflective surface outside.
    line = g.range(g.attribute("chasm"), 0.0, 0.751)
    side = g.mix((0.045, 0.338, 0.525), (0.005, 0.112, 0.317), line)
    ice = g.mix(ice, side, g.range(line, 0.0, 0.84, 0.0, 0.81))
    fissile = g.range(g.add(g.mul(wall, 0.76), g.mul(snow, 0.4)), 0.441, 0.642, 0.74, 1.0)
    ice = g.mix((0.008, 0.038, 0.072), ice, fissile)
    # Small streaks in the film and fine layers are optically lighter.
    band = g.noise(g.combine(g.mul(x, 0.26), g.mul(y, 0.26), g.mul(rise, 7.7)), 1.56, 4, 0.688, 0.46)
    streak = g.noise(g.vec("MULTIPLY", p, (2.78, 3.2, 0.18)), 3.43, 3, 0.62, 0.25)
    silt = g.add(g.mul(band, 0.446), g.add(g.mul(streak, 0.23), g.mul(snow, 0.324)))
    relight = g.mul(g.range(air, -0.5, 0.6, 1.0, 0.37), g.range(silt, 0.523, 0.776, 0.0, 0.5))
    ice = g.mix(ice, (0.178, 0.437, 0.568), relight)
    g.set("Base Color", ice)
    g.set(
        "Roughness",
        g.range(g.add(clear, g.mul(g.sub(grain, 0.5), 0.57)), 0.0, 1.0, 0.465, 0.303),
    )
    g.set("IOR", 1.31)
    g.set("Subsurface Weight", 0.44)
    g.set("Subsurface Radius", (0.087, 0.294, 0.565))
    g.set("Subsurface Scale", 0.32)
    sheen = g.mul(
        g.range(clear, 0.15, 0.92, 0.048, 0.61),
        g.range(g.add(stain, g.mul(grain, 0.31)), 0.401, 0.833, 0.167, 1.0),
    )
    g.set("Coat Weight", sheen)
    g.set("Coat Roughness", g.range(dirt, 0.3, 0.68, 0.152, 0.321))
    g.set("Coat IOR", 1.33)
    g.bump(
        g.add(
            g.add(g.mul(wall, 0.14), g.mul(press, 0.122)),
            g.add(g.mul(snow, 0.173), g.add(g.mul(grain, 0.146), g.mul(frost, 0.083))),
        ),
        0.094,
        0.641,
    )
    mat = g.finish()
    mat.cycles.emission_sampling = "NONE"
    return mat


def fractured_face():
    # Preserve sample density where the travelling camera looks over
    # the rim. Spend fewer subdivisions on the lee face hundreds of metres away.
    pts = rim(0.62, 0.061)
    detailed = (pts[:, 1] < -159.0) & (pts[:, 0] > -46.0)
    pts = pts[detailed | (np.arange(len(pts)) % 6 == 0)]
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
    n = 233
    t = np.linspace(-4.4, 14.02, n)[:, None] + rng.uniform(-0.025, 0.025, (n, m))
    tangent = rng.uniform(-0.019, 0.019, (n, m))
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
    tilt = noise(U, t, 32.0, 34.0) + 0.13 * noise(U, t, 7.8, 5.7)
    warp = (
        0.395 * noise(U, t, 5.0, 2.9) + 0.189 * noise(U, t, 1.3, 0.91) + 0.06 * noise(U, t, 0.29, 0.18)
    )
    rise = t + 0.49 * noise(U, t, 19.0, 8.6) + 0.1 * noise(U, t, 3.4, 1.1)
    X = U + warp + 0.26 * noise(U, t, 11.0, 7.6)
    cracks = np.zeros_like(U)
    depth = np.zeros_like(U)
    facets = np.zeros_like(U)
    for interval, amp, lean in [
        (17.1, 1.84, 0.49),
        (6.2, 0.675, -0.63),
        (2.6, 0.32, 0.66),
        (1.45, 0.125, -0.46),
    ]:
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
            gate = np.clip(
                0.56 + orientation[ix] * (rise - stop[ix] + 0.68 * dist) * 0.27,
                0.003,
                1.0,
            )
            gap = np.clip(1.0 - np.abs(dist) / (a * width * 1.19 + 0.059), 0.0, 1.0)
            spall = np.minimum(1.0, np.maximum(0.0, 1.01 - np.abs(dist) / (a * width * 4.31 + 0.93)))
            bite = np.minimum(np.clip(0.7 + gate * 0.5, 0.0, 1.0), gap) * gate
            depth = np.maximum(depth, bite * a)
            facets = np.maximum(facets, spall * gate * a * 0.265)
            cracks = np.maximum(cracks, gap**1.04 * gate * np.minimum(1.0, a * 1.30))
    # Wind scours ledges across brittle surfaces, at a different scale and
    # inclination to the deep joints. Expose the translucent core selectively.
    bed = rise + 0.44 * noise(X, rise, 16.0, 28.0) + 0.036 * noise(X, rise, 0.6, 0.29)
    slip = 0.14 * np.tanh(4.5 * noise(X, bed, 6.6, 0.86)) + 0.066 * np.tanh(
        9.5 * noise(X, bed, 5.1, 0.33)
    )
    chip = np.clip(0.59 + 0.91 * noise(X, bed, 6.1, 3.4), 0.10, 1.0)
    stream = np.clip((0.52 - noise(U + 0.11 * warp, t, 0.68, 7.11)) * 0.96, 0, 1)
    spall = chip * slip + stream * (0.079 * noise(U, bed, 1.21, 0.29) - 0.073)
    ledges = np.clip(
        0.50 + 0.55 * noise(U, t, 14.0, 1.5) + 0.42 * noise(X, bed, 10.7, 0.375),
        0.21,
        1,
    )
    ledges *= np.clip(1.0 - 0.072 * t, 0, 1)
    ridge = 0.68 * noise(X, rise, 18.8, 15.0) + 0.171 * noise(X, rise, 6.3, 3.9)
    strength = np.clip(0.39 + 0.76 * noise(X, rise, 13.0, 6.2) + facets, 0.12, 1.0)
    scratches = (
        0.132 * noise(X, rise, 1.7, 1.1)
        + 0.072 * noise(X, rise, 0.84, 0.56)
        + rng.uniform(-0.021, 0.021, (n, m))
    )
    undercut = np.exp(-(((rise - 1.48) / 0.98) ** 2)) * (0.47 + 0.45 * noise(X, t, 10.8, 8.4))
    foot = np.exp(-(((rise - 0.27) / 0.59) ** 2)) * (0.39 + 0.36 * noise(X, t, 12.0, 2.8))
    scuff = 0.19 * noise(X, rise, 4.0, 0.62) * np.clip(1.6 - (rise - 1.5) * 0.55, 0.0, 1.0)
    # Bedding survives across neighboring panels. A small fault displaces the
    # layers on one side of a fissure. The local lip casts real occlusion.
    stretch = noise(U, t, 41.0, 19.0)
    mass = np.clip(0.42 + 0.86 * noise(U, t, 22.5, 30.0), 0.04, 1.0)
    slab = t + 0.29 * stretch + 0.325 * np.tanh(5.58 * tilt) + 0.047 * noise(X, t, 5.32, 0.97)
    density = np.zeros_like(t)
    rimlight = np.zeros_like(t)
    for h, wgt, hw, lean in [
        (2.1, 0.65, 0.22, -0.3),
        (4.3, 0.37, 0.075, 0.22),
        (4.64, 0.32, 0.144, -0.1),
        (7.02, 0.61, 0.14, 0.28),
        (9.79, 0.54, 0.21, -0.26),
        (10.05, 0.39, 0.12, -0.32),
        (12.51, 0.55, 0.108, 0.06),
    ]:
        mark = slab - h + lean * stretch + 0.09 * np.tanh(noise(U, t, 7.2, 3.2))
        middle = np.clip(0.48 + 0.86 * noise(U, t, 17.1, 39.0), 0.006, 1.0)
        stripe = wgt * middle * np.exp(-np.square(mark / hw))
        density += stripe * 1.51
        rimlight += stripe * np.clip(0.06 + mark * 0.88, -0.12, 0.19)
    undercut *= 0.32 + 1.07 * mass
    amplitude = (
        ridge
        + scratches * strength
        + spall * (0.2 + 0.68 * mass)
        + scuff
        + foot
        - depth
        - facets
        - undercut
        - rimlight
    )
    # Several adjacent bays are the hero section. A few large planar
    # spalls interrupt a much smoother mass, as with a tabular ice face.
    # Perimeter arclength makes this stable in world space at every frame.
    mask = np.clip(np.minimum((U - 13.0) / 8.0, (99.0 - U) / 11.0), 0.0, 1.0)
    cut = (
        U
        + 0.26 * noise(U, t, 1.09, 1.74)
        + 0.054 * noise(U, t, 0.321, 0.441)
        + 0.354 * noise(U, t, 11.0, 5.6)
    )
    height = t + 0.172 * noise(U, t, 4.7, 1.12) + 0.082 * noise(U, t, 1.46, 0.672)
    quiet = 0.21 * tilt + 0.09 * noise(U, t, 8.6, 26.0) + 0.026 * noise(U, t, 3.18, 1.66)
    shade = np.zeros_like(U)
    removal = np.zeros_like(U)
    for mid, datum, slant, left, right, up, down, gouge, ramp in (
        (24.1, 6.0, 0.3, 3.46, 1.84, 10.0, 6.0, 0.93, 0.21),
        (33.5, 11.0, -0.18, 0.87, 3.94, 4.64, 12.5, 1.28, -0.33),
        (41.35, 7.9, 0.31, 0.48, 0.21, 5.12, 9.15, 0.7, 0.12),
        (45.62, 11.1, -0.16, 1.07, 6.57, 4.89, 10.3, 0.96, -0.185),
        (51.4, 2.2, 0.12, 4.1, 1.1, 3.54, 2.6, 0.91, 0.251),
        (56.18, 8.0, -0.11, 1.9, 0.36, 8.0, 10.9, 1.46, 0.115),
        (59.92, 2.8, 0.495, 1.8, 2.8, 4.13, 6.0, 0.62, -0.11),
        (64.18, 11.22, -0.105, 0.41, 0.42, 7.02, 10.1, 0.91, -0.435),
        (70.7, 6.1, -0.122, 2.3, 5.7, 10.0, 10.0, 0.97, 0.148),
        (82, 11.0, 0.05, 3.69, 0.99, 6.45, 6.15, 1.17, 0.229),
    ):
        b = height - datum
        a = cut - mid + slant * b
        ua = np.minimum((a + left - 0.12 * b) * 1.12, (right - a + 0.024 * b) * 1.31)
        ub = np.minimum((up - b - a * 0.21) * 0.861, (b + down - a * 0.27) * 0.556)
        uc = np.minimum((left + 0.21 + a + 0.48 * b) * 0.718, (right + 1.21 - a - 0.673 * b) * 0.614)
        extent = np.minimum(ua, np.minimum(ub, uc))
        main = gouge - 0.038 * b + 0.34 * ramp * a
        slice_a = main - 0.648 * np.maximum(0, -a - 0.17 * b - left * 0.51)
        slice_b = slice_a - 0.419 * np.maximum(0, a - 0.32 * b - right * 0.37)
        void = np.maximum(0.0, np.minimum(slice_b, extent))
        lip = np.clip((extent + 0.37) * 2.86, 0, 1) * (1.0 - np.clip(extent / 0.265, 0, 1))
        removal = np.maximum(removal, void) - 0.078 * lip
        shade = np.maximum(shade, np.clip(void**1.17 * 0.558 + 0.32 * lip, 0.0, 1.0))
    narrow = np.abs(cut - 56.5 - 0.118 * (height - 8.0) + 0.027 * warp)
    opening = np.clip(1.0 - narrow / (0.235 + 0.094 * noise(U, t, 1.8, 2.9)), 0.0, 1.0)
    rift = np.maximum(opening, 0.42 * cracks)
    drainage = (0.22 + 0.47 * noise(U, t, 13.1, 2.31)) * np.exp(-np.square((rise - 1.39) / 1.01))
    sculpt = quiet - 0.674 * removal - 0.794 * opening + 0.066 * scratches - 0.48 * rimlight
    sculpt += 0.265 * amplitude + 0.244 * spall + (0.175 + 0.34 * shade) * scratches
    # Chips where intersecting creases dislodge grains from a weathered lip.
    chips = np.clip(0.72 + 0.62 * noise(U, t, 4.68, 1.52), 0.0, 1.0)
    sculpt += (
        (0.014 + 0.062 * shade) * chips * (noise(U, t, 0.305, 0.238) + 0.53 * noise(U, t, 0.81, 0.19))
    )
    lower = np.clip(1.46 - 0.537 * t, 0.0, 1.0)
    sculpt += 0.254 * foot - 0.72 * undercut * lower - 1.0 * drainage + scuff * 0.54
    sculpt += 0.033 * np.clip(t - 10.0, 0.0, 3.0) * noise(U, t, 1.3, 4.64)
    sculpt += 0.031 * noise(U, t, 1.05, 0.29) * np.clip(t - 10.0, 0.0, 2.0)
    # Scallop the lip along the tide line. On the higher face alternating
    # hard and eroded layers form little ledges in the larger fractures.
    brow = t - 1.42 - 0.325 * noise(U, t, 3.6, 4.2)
    cant = np.clip(0.36 + 0.84 * noise(U, t, 9.1, 5.75), 0.0, 1.0)
    sculpt -= np.exp(-np.square(brow / 0.435)) * (0.139 + 0.263 * cant)
    sculpt += 0.067 * np.exp(-np.square((brow - 0.74) / 0.15))
    cracking = np.clip((shade * 0.71 + cant * 0.55 + np.abs(scratches) * 0.87) - 0.161, 0.0, 1.0)
    fracture = noise(U + 0.42 * stretch, bed, 2.63, 0.59) + 0.33 * noise(U, t, 0.83, 0.36)
    sculpt -= cracking * 0.168 * np.clip((fracture - 0.165) * 4.3, 0.0, 1.0)
    sculpt += 0.02 * cracking * np.tanh(noise(U, bed, 1.3, 0.782) * 7.0)
    # Exposed corners detach in broad chips. Leave some of the upper
    # lifts calm so the manufactured perimeter still reads at altitude.
    exposure = np.clip((mass * 0.75 + 0.46 - rise * 0.031) + 0.29 * stretch, 0.088, 1.32)
    frac = noise(X, slab, 3.81, 1.84)
    shelf = np.maximum(0.0, np.tanh((frac + 0.55 * mass - 0.29) * 5.1))
    ledge_lip = np.exp(-np.square((rise - 2.6 - 0.62 * tilt) / 0.42))
    amplitude -= exposure * (0.55 * shelf + 0.28 * ledge_lip + 0.49 * depth + 0.25 * facets)
    amplitude += exposure * (0.47 * scuff + 0.58 * foot + 0.17 * mass)
    cracks *= np.clip(0.39 + 0.29 * frac + 0.19 * chip, 0.34, 0.69)
    amplitude = amplitude * (1.0 - mask) + sculpt * mask
    cracks = cracks * (1.0 - mask) + mask * (0.57 * shade + 0.70 * rift + 0.2 * cracking)
    # A stronger colour band crosses more than one face, with its level
    # interrupted by the split. Finer air lines run roughly parallel to it.
    reach = np.clip((68.0 - U) * 0.068, 0, 1)
    row = height - 0.038 * (cut - 46.0) + 0.276 * np.tanh((cut - 56.4 - 0.101 * t) * 4.15)
    blue_bed = np.exp(-np.square((row - 3.92) / 0.197)) + 0.32 * np.exp(-np.square((row - 3.58) / 0.112))
    blue_bed += 0.38 * np.exp(-np.square((row - 7.04 - 0.08 * noise(U, t, 5.42, 0.57)) / 0.115))
    blue_bed *= np.clip(0.682 + 0.346 * noise(U, t, 5.0, 0.82), 0.0, 1.0)
    blue_bed *= 0.51 + 0.46 * reach
    density = np.clip(density + mask * blue_bed * 1.67, 0.0, 1.4)
    # Hard breaks in a cloudy face. Bedding bends at the joints while
    # vertical runnels follow gravity. Keep broad, unbroken plates in between.
    zone = np.minimum(U, span - U)
    front = np.clip((145.0 - zone) / 6.4, 0, 1)
    inland = np.where(U > span * 0.5, U - span, U)
    hard = np.zeros_like(U)
    chasm = np.zeros_like(U)
    small = 0.015 * noise(U, t, 0.31, 0.296) + 0.008 * noise(U, t, 0.15, 0.118)
    fine = small + 0.033 * noise(U, t, 1.3, 1.5)
    scar = np.zeros_like(U)
    # Each profile terminates independently. The cold blue of a deep
    # opening is confined to a sliver between two displaced facets.
    for loc, center, dy, rake, width, gain, sense in (
        (30.1, 8.2, 4.2, -0.18, 0.26, 0.74, 1),
        (41.6, 5.4, 4.45, 0.176, 0.31, 0.87, -1),
        (51.8, 7.56, 3.25, -0.034, 0.073, 0.46, 1),
        (56.84, 6.45, 6.89, 0.125, 0.403, 1.32, 1),
        (62.69, 11.35, 2.77, -0.243, 0.207, 0.932, -1),
        (66.5, 6.7, 3.4, -0.117, 0.152, 0.41, -1),
        (72.73, 4.66, 4.06, 0.23, 0.59, 1.1, 1),
        (-6.1, 5.8, 6.9, -0.08, 0.95, 1.31, 1),
        (-21.23, 3.76, 6.66, 0.24, 0.93, 1.87, -1),
        (-25.9, 10.21, 4.33, 0.183, 0.358, 0.923, -1),
        (-42.1, 3.4, 2.6, 0.09, 0.39, 0.528, 1),
        (-55.86, 8.3, 6.68, -0.21, 1.15, 2.15, -1),
        (-83.9, 7.0, 5.92, -0.16, 0.79, 1.56, 1),
    ):
        # Work only in the visible neighbourhood of the fissure.
        sl = np.s_[:, np.abs(inland[0] - loc) < 9]
        zz = t[sl] - center
        reach = np.clip(1.0 - np.abs((zz + 0.125 * warp[sl]) / dy) ** 1.75, 0.0, 1.0)
        step = 0.144 * np.clip((zz - 0.36) * 2.4, -1, 1) + np.maximum(zz, 0.0) * rake * 0.32
        d = (inland[sl] - loc - zz * rake + step + fine[sl] + 0.077 * warp[sl]) * sense
        lip = width * 0.655 * (1.0 + 0.214 * noise(inland[sl], t[sl], 2.62, 1.06)) * reach
        opening1 = np.minimum(d + lip * 0.55, lip * 1.00 - d)
        k = np.clip(opening1 / (0.096 + lip * 0.125), 0, 1)
        held = np.clip((opening1 + 0.125) * 2.0, 0, 1)
        spall = np.maximum(0.0, np.minimum(1.0 - d * 0.75, 0.57 + (d + 0.046 * zz) * 8.56))
        wedge = np.clip((1.0 - d * 0.7) * (0.62 + 0.41 * tilt[sl]), 0.0, 1.0) * np.clip(d * 7.2, 0, 1)
        chasm[sl] = np.maximum(
            chasm[sl], (k * 0.73 + 0.114 * held) * np.power(reach, 0.51) * (0.59 if loc < 0 else 0.786)
        )
        hard[sl] += gain * (0.453 * k + 0.126 * spall + 0.347 * wedge) * np.sqrt(reach)
        scar[sl] += gain * (0.13 * np.clip(1 - np.abs(d + lip * 0.66) * 8.4, 0.0, 1.0)) * reach
    # A family of pale horizontal spalls and broken, half-detached shells.
    strata = 0.27 * stretch + 0.19 * tilt + fine + t
    split = noise(inland + fine, strata, 4.3, 0.49)
    fissure = np.clip((split + 0.30 * chip - 0.37) * 9.5, 0, 1)
    edge = np.clip((0.34 + 0.81 * noise(U, t, 8.16, 4.01)) - 0.063 * t, 0.1, 1.0)
    ledge = np.clip((noise(X, strata, 2.23, 0.845) + noise(U, t, 8.04, 5.45) * 0.52 - 0.32) * 5.75, 0, 1)
    shelf = (-0.060 * fissure - 0.182 * ledge) * edge
    plumb = noise(U + 0.16 * warp, t, 0.32, 3.79)
    sheet = 0.079 * np.maximum(0.0, plumb) ** 1.63 * np.clip((t - 1) * 0.31, 0, 1)
    chip_rim = noise(inland, t, 0.21, 0.179) + 0.45 * np.tanh(5 * noise(U, t, 0.46, 0.22))
    erode = 0.0061 + 0.017 * hard + 0.035 * ledge + 0.019 * (1.0 - np.clip((t + 0.41) * 0.33, 0, 1))
    # Shallow vertical steps and streaks from trapped melt on planar facets.
    planes = np.minimum(0.6, np.maximum(0.0, 0.55 + noise(U, t, 13.7, 16.4))) * front
    slip2 = noise(inland + 0.15 * tilt, t, 3.8, 16.5)
    relief = np.clip(0.09 + 1.84 * slip2, 0, 1) * (0.76 + 0.37 * noise(U, t, 11.9, 7.9))
    reject = np.clip((slip2 - 0.24) * 7.0, 0, 1)
    amplitude *= 1.0 - planes * 0.45
    amplitude += front * (
        scar - hard - 0.408 * relief - 0.102 * reject + shelf + 0.72 * sheet + erode * chip_rim
    )
    # Separate broad planes before the tide line.
    rise_band = np.clip((t - 1.1) / 3.3, 0, 1)
    clean = np.clip(0.16 + 0.75 * noise(U, t, 14.1, 8.7), 0, 1) * rise_band
    amplitude -= np.maximum(0.0, (clean - 0.4) * 0.24) * np.maximum(0.0, 0.911 - tilt)
    amplitude += planes * (0.055 * noise(U, strata, 6.8, 0.47) + 0.042 * noise(U, strata, 3.859, 0.287))
    amplitude -= 0.65 * (1.0 - mask) * front * relief
    amplitude += front * noise(U, strata, 4.74, 3.64) * 0.29 * (1.0 - mask)
    cracks = np.clip(
        cracks * 0.715 + chasm * 0.68 + front * (0.215 * ledge * edge + 0.093 * fissure), 0.0, 1.0
    )
    ledges *= 0.76
    density *= np.clip(0.36 + 0.51 * noise(U, t, 6.15, 2.66), 0.055, 0.71)
    # Deep weathering is directional. Wind lifts individual shelves of snow off
    # colder blue joints, and repeated wave impact cuts a dull notch below.
    angle = 0.027 * np.clip(inland, -155, 155) + 0.4 * stretch
    broad = np.clip(0.675 + 1.15 * noise(U, t, 14.2, 12.05), 0.03, 1.0)
    under = t - 0.56 * stretch + fine * 0.9 + angle
    wall = noise(U, t, 1.2, 3.9)
    glaze = np.clip(0.64 + wall * 0.66, 0.1, 0.85)
    layer = noise(U, under, 9.6, 0.72)
    hat = noise(U, under, 5.2, 2.27)
    weather = np.clip(noise(U, under, 2.1, 0.31) + layer * 0.66 - 0.33, 0.0, 1.0)
    flake = np.clip((noise(U, under, 3.1, 0.88) + 0.56 * hat - 0.35) * 3.4, 0.0, 1.0)
    spade = np.clip((0.2 + layer + 0.33 * chip_rim + 0.23 * tilt) * 2.9, 0.0, 1.0)
    eff = broad * (0.40 - 0.28 * glaze)
    amplitude -= front * eff * (0.074 * weather + 0.27 * flake + 0.039 * spade)
    wet_edge = t + 0.79 * wall + 0.25 * tilt + 0.15 * chip_rim
    tide = np.clip(1.0 - (wet_edge - 1.31) * 0.54, 0.0, 1.0)
    drowning = np.clip((hat + 0.91 * layer - 0.044) * 2.0 + tide, 0.0, 1.0)
    amplitude -= front * (0.478 * wall + 0.201 * drowning) * tide
    amplitude -= front * (0.23 * glaze + 0.13 * wall + 0.09 * noise(U, t, 0.83, 1.75))
    amplitude += front * 0.106 * tide * noise(U, t, 0.38, 0.47)
    amplitude += front * (0.0151 + 0.061 * flake * eff + 0.021 * tide) * chip_rim
    amplitude += front * (0.014 * noise(U, t, 0.51, 1.51) + 0.024 * weather)
    cracks = np.clip(
        cracks + front * (0.21 * weather * eff + 0.21 * flake * eff + 0.34 * tide * drowning), 0, 1
    )
    density += 0.599 * front * eff * spade * (0.36 + 0.73 * flake)
    # A few white shelves. Only the projecting lip catches the sun.
    varnish = noise(U + tilt, t, 6.6, 6.6)
    level = np.clip((t - 0.4) * 0.85, 0, 1) * np.clip((13.72 - t) * 0.82, 0.0, 1.0)
    shelves = np.clip((varnish - 0.02 + 0.31 * glaze) * 1.28, 0.0, 1.0) * level
    plates = np.clip(
        noise(U, under - 0.37 * varnish, 9.45, 1.34)
        + 0.24 * noise(U, under, 2.1, 0.4)
        + 0.62 * hat
        - 0.33,
        0.0,
        1.0,
    )
    crust = np.clip(plates * 5.0, 0.0, 1.0) * shelves
    plateau = np.clip(1.0 - np.abs(plates - 0.29) * 10.6, 0.0, 1.0) * shelves
    amplitude -= front * (0.209 * crust - 0.082 * plateau)
    amplitude += 0.026 * front * weather * noise(U, t, 0.2, 0.2)
    # Leave large near-planar facets on the bright side of the divide.
    calm = front * level * np.clip(0.24 + 0.84 * varnish, 0.065, 0.53)
    amplitude = (amplitude + hard * 0.61) * (1.0 - calm) - 0.61 * hard
    cracks *= 1.0 - 0.396 * calm
    density += 0.268 * crust
    # Some of the water's edge has broken off in plates. Keep the
    # notch shallow in shelter and sharply undercut at the next corner.
    surf = np.clip((2.77 + 0.67 * wall - t) * 1.28, 0.0, 1.0) * front
    raking = np.clip(0.57 + noise(U, t, 5.25, 3.74), 0.0, 1.0)
    loose = np.clip((0.21 + noise(U + 0.48 * wall, t, 2.27, 1.81) + 0.135 * chip_rim) * 4.5, 0.0, 1.0)
    sheet = np.clip(
        (0.14 + noise(U + 0.31 * stretch, t, 0.73, 0.717) + 0.122 * chip_rim) * 5.87, 0.0, 1.0
    )
    amplitude -= surf * (0.34 * loose + 0.129 * sheet) * raking
    amplitude += surf * (0.034 * chip_rim + 0.13 * noise(U, t, 0.87, 0.521))
    amplitude += 0.114 * front * sheet * crust * weather
    cracks += 0.062 * surf * loose * raking
    ledges += np.clip(1.1 - t, 0.0, 1.0) * 0.18
    # The breaking surface undercuts whole sections of the lip. Use
    # connected planes for flaked slabs instead of a row of scallops.
    bay = np.clip(np.minimum((inland - 9.8) / 4.01, (94 - inland) / 7.3), 0.0, 1.0)
    roof = t - 1.97 + 0.27 * stretch + 0.46 * wall + 0.053 * chip_rim + 0.326 * varnish
    slope = np.clip(1.3 - roof * 0.56, 0.0, 1.0)
    bank = np.clip(0.51 + 1.04 * noise(U, t, 17.26, 9.76) + 0.21 * tilt, 0.0, 1.0) * slope
    slice_front = np.zeros_like(t)
    for at, point, run, pitch, drop, width in (
        (23.7, 0.85, 3.05, 0.45, 0.924, 0.79),
        (38.5, 1.57, 4.0, 0.12, 1.21, 0.92),
        (42.1, 1.96, 1.61, -0.34, 0.673, 0.56),
        (53.8, 1.91, 4.27, -0.113, 1.12, 0.89),
        (59.24, 0.91, 4.42, 0.208, 1.14, 1.03),
        (65.5, 2.14, 2.53, -0.247, 0.64, 0.826),
        (72.4, 1.6, 4.39, -0.152, 1.1, 0.873),
    ):
        h = t - point + 0.185 * wall + 0.053 * chip_rim + 0.081 * warp
        ax = inland - at + h * 0.23 + 0.15 * wall + fine
        wall_a = (run - np.abs(ax)) * 0.943
        wall_b = (width - np.abs(h - ax * pitch + 0.166 * tilt + fine * 1.47)) * 1.91
        plane = np.minimum(wall_a, wall_b)
        limit = np.minimum(plane, drop + 0.19 * h + 0.086 * ax)
        slice_front = np.maximum(slice_front, np.maximum(0.0, limit))
    remade = 0.25 * amplitude + 0.08 * varnish + 0.153 * stretch + 0.039 * chip_rim + 0.082 * sheet
    remade -= slice_front * 0.81 + np.clip(0.42 - roof * 0.24, 0.0, 0.834)
    # A streak of worn pale ice peels off into spray.
    remade += 0.169 * np.clip((roof + 0.49) * 4.73, 0.0, 1.0) * np.clip(0.36 + tilt * 1.74, 0.0, 1.0)
    weather = np.clip((0.41 + 0.701 * noise(U, t, 17.53, 15.42)) + 0.46 * bank, 0.11, 1.0)
    weather = bay * weather * slope
    amplitude += (remade - amplitude) * weather
    density += weather * np.clip(0.72 - 0.69 * roof, 0.0, 0.425)
    cracks *= 1.0 - 0.441 * weather
    # Pale vertical runnels and the dark recess at an older joint.
    joint = np.abs(inland - 60.185 - (t - 1.0) * 0.276 + fine * 1.37 + 0.12 * tilt)
    chisel = np.maximum(0.0, np.minimum(1.0 - joint / 0.22, (4.53 - t) / 1.53))
    amplitude -= 0.43 * chisel * level
    chasm += chisel * 0.65
    stripe = np.clip((noise(U, t, 0.273, 5.02) + 0.64 * wall - 0.63) * 5.84, 0.0, 1.0)
    ledges *= 1.0 - 0.31 * glaze
    cracks += 0.199 * stripe * level * glaze
    amplitude += 0.036 * stripe * level
    density += 0.184 * noise(U, t, 1.32, 6.62) * level
    density = np.clip(density, 0.0, 1.0)
    amp = amplitude * np.clip((14.02 - t) / 0.91, 0.0, 1.0)
    x = pts[None, :, 0] + amp * nx[None, :] - tangent * ny[None, :]
    y = pts[None, :, 1] + amp * ny[None, :] + tangent * nx[None, :]
    verts = np.stack((x, y, t), axis=-1).astype("f")
    base = np.arange(n * m, dtype="i").reshape(n, m)
    faces = np.stack(
        [
            base[:-1],
            np.roll(base[:-1], -1, axis=1),
            np.roll(base[1:], -1, axis=1),
            base[1:],
        ],
        -1,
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
    me.attributes.new("chasm", "FLOAT", "POINT").data.foreach_set("value", chasm.astype("f").ravel())
    me.attributes.new("clefts", "FLOAT", "POINT").data.foreach_set("value", cracks.astype("f").ravel())
    me.attributes.new("beds", "FLOAT", "POINT").data.foreach_set("value", ledges.astype("f").ravel())
    me.attributes.new("melt", "FLOAT", "POINT").data.foreach_set("value", stream.astype("f").ravel())
    me.attributes.new("inclusion", "FLOAT", "POINT").data.foreach_set(
        "value", density.astype("f").ravel()
    )
    me.update(calc_edges=True)
    me.materials.append(ice_shader())
    face = link(name, me)
    face["curve_count"] = m
    return face


def cladding():
    g = Shader("Weathered blue-black | a wet coaming", metal=0.61)
    p = g.pos()
    n = g.noise(g.vec("MULTIPLY", p, (0.76, 0.76, 0.24)), 1.3, 5, 0.62, 0.4)
    patina = g.image(
        "rusty_painted_metal_diff_1k.jpg",
        g.vec("MULTIPLY", p, (0.19, 0.19, 0.18)),
        box=True,
    )
    rough = g.image(
        "rusty_painted_metal_rough_1k.jpg",
        g.vec("MULTIPLY", p, (0.19, 0.19, 0.18)),
        True,
        True,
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
        tin = g.mix(
            tuple(v * 0.56 for v in base),
            tuple(v * 1.22 for v in base),
            g.range(n, 0.29, 0.71),
        )
        g.set(
            "Base Color",
            g.mix(
                tin,
                (0.19, 0.058, 0.021),
                g.range(g.add(n, g.mul(s, 0.44)), 0.87, 0.98, 0.0, 0.37),
            ),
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
                    face(
                        0.135,
                        size + 0.21,
                        0.28,
                        0.063,
                        "edge",
                        height - 0.5 * window_h - 0.08,
                    )
                    face(0.104, 0.036, 0.048, window_h, "iron", height)
                    if glass:
                        face(0.105, size, 0.054, 0.041, "iron", height + 0.33 * window_h)
                    else:
                        face(
                            0.109,
                            1.2,
                            0.36,
                            0.071,
                            "lead0",
                            height + 0.5 * window_h + 0.12,
                        )
                if not glass:
                    for ty in (-1, 1):
                        h = ty * (width * 0.5 - 0.19)
                        dep = sign * (along * 0.5 + 0.09)
                        drum(
                            x + (dep if axis else h),
                            y + (h if axis else dep),
                            z,
                            0.093,
                            dz,
                            "edge",
                            n=9,
                        )

    def balcony(x, y, z, w, d):
        box(x, y, z - 0.10, w, d, 0.20, "panel")
        for j in [-1, 1]:
            box(x + j * w * 0.5, y, z, w * 0.003, d, 0.16, "edge")
            guard(
                b,
                (x + j * w * 0.5, y - d * 0.5, z),
                (x + j * w * 0.5, y + d * 0.5, z),
                p,
            )
            guard(
                b,
                (x - w * 0.5, y + j * d * 0.5, z),
                (x + w * 0.5, y + j * d * 0.5, z),
                p,
            )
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
    for a in [
        (31.8, 19.0, 7.53),
        (45.2, 23.0, 7.53),
        (40.0, 77.0, 4.11),
        (37.0, -0.51, 0.2),
    ]:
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
        b.box((x + s * 0.092, -27.0, 13.354), (0.36, 525.6, 0.263), p["shade"])
        b.box((x + s * 0.118, -27.0, 12.773), (0.192, 525.6, 0.135), p["iron"])
        for i in range(43):
            y = -285.0 + 12.26 * i
            if i % 5 == 1:
                a = 2.3 + rnd.random() * 0.69
                b.box((x + a * s, y, 14.38), (3.1, 9.4, 0.25), p["panel"])
                guard(
                    b,
                    (x + s * (a + 1.52), y - 4.7, 14.48),
                    (x + s * (a + 1.52), y + 4.7, 14.48),
                    p,
                )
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
                    b.box(
                        (x + s * 0.28, y - 1.08, 12.0 + j * 0.29),
                        (0.31, 0.51, 0.061),
                        p["edge"],
                    )
            else:
                guard(
                    b,
                    (x + s * 1.76, y - 5.91, 14.61),
                    (x + s * 1.76, y + 5.91, 14.61),
                    p,
                    6,
                    0.91,
                )
            # Each dark diagonal meets a visible hanging steel post, with
            # a pale gusset under it. An unanchored shadow looks like a broken
            # railing, especially when the camera drops below the landing.
            if i % 5 == 1:
                for q in (-1, 1):
                    b.box(
                        (x + s * 0.035, y + q * 4.36, 12.84),
                        (0.33, 0.52, 2.46),
                        p["iron"],
                    )
                    b.box(
                        (x + s * 0.11, y + q * 4.36, 11.83),
                        (0.42, 0.72, 0.61),
                        p["lead0"],
                    )
                for q in (-1, 1):
                    b.box(
                        (x + s * 0.218, y - 1.08 + q * 0.22, 13.09),
                        (0.118, 0.069, 2.9),
                        p["iron"],
                    )
            for dy in (-4.6, -1.46, 1.59, 4.6):
                b.box((x + s * 0.231, y + dy, 14.41), (0.25, 0.18, 2.43), p["iron"])
                b.box((x + s * 0.984, y + dy, 14.23), (1.88, 0.179, 0.22), p["edge"])
                b.box((x + s * 0.074, y + dy, 12.98), (0.194, 0.31, 1.58), p["iron"])
                b.box((x + s * 0.13, y + dy, 12.55), (0.37, 0.53, 0.49), p["lead0"])
                b.rod(
                    (x + s * 0.105, y + dy, 12.55),
                    (x + s * 1.695, y + dy, 14.225),
                    0.116,
                    p["iron"],
                    n=8,
                )
                b.rod(
                    (x + s * 0.07, y + dy, 12.58),
                    (x + s * 0.42, y + dy, 12.58),
                    0.072,
                    p["edge"],
                    n=8,
                )
                b.box((x + s * 0.013, y + dy, 13.246), (0.30, 0.673, 0.327), p["shade"])
            for dy in [-4, 4]:
                b.box((x + s * 0.235, y + dy, 15.01), (0.1, 1.21, 0.274), p["shade"])
            b.box((x - s * 1.4, y, TOP + 0.12), (0.49, 0.31, 0.22), p["iron"])
            b.box(
                (x - s * 1.4, y, TOP + 0.26),
                (0.29, 0.21, 0.104),
                p["lit" if i % 4 else "amber"],
            )
            if i % 3 == 0:
                b.rod(
                    (x - s * 0.04, y + 1.1, 13.47),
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
                    mid + outside * 0.14 + V((0, 0, 15.5)),
                    (0.67, 0.51, 0.245),
                    p["steel"],
                    (0, 0, phi),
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
    # Offset the row so the low tracking lens never crosses a lamp.
    for y in np.arange(-272.35, 270.0, 9.4):
        for s in [-1, 1]:
            if y > 241.0:
                continue
            b.box((s * 29.21, y, TOP + 0.042), (0.34, 0.68, 0.082), p["iron"])
            b.box((s * 29.21, y, TOP + 0.105), (0.229, 0.46, 0.049), p["lit"])
    return b.obj("Catwalks | louvres, service bays, safety lights")


def weathering(p):
    """Wear on the walk at the edge of the deck.

    The sheltered underframe stays dark. Exposed edges and a few
    downpipes hold thin rime left by wind and receding spray.
    """
    b = Batch()
    rnd = Random(39629)
    rime = Shader("Walkway | rime along the windward lip")
    coord = rime.pos()
    air = rime.noise(coord, 9, 3, 0.59, 0.33)
    rime.set("Base Color", rime.mix((0.154, 0.267, 0.293), (0.801, 0.852, 0.814), air))
    rime.set("IOR", 1.32)
    rime.set("Roughness", rime.range(air, 0.24, 0.74, 0.218, 0.512))
    rime.set("Coat Weight", 0.29)
    rime.bump(air, 0.055, 0.46)
    frost = rime.finish()
    for sign in (-1.0, 1.0):

        def loc(x, y, z):
            return (sign * (W + x), y, z)

        # Individual stringers with dark seams and thin spots of paint.
        for k in range(43):
            y = -285.0 + 12.26 * k
            local = sign > 0.0 and -283 < y < -184
            steel = rnd.choice(("lead0", "lead0", "lead2", "iron", "panel"))
            if k % 5 != 1:
                b.box(loc(1.818, y, 14.44), (0.044, 12.20, 0.237), p[steel])
                b.box(loc(1.847, y + 5.785, 14.44), (0.039, 0.206, 0.303), p["iron"])
                for q in (-1, 1):
                    if rnd.random() < 0.465:
                        b.box(loc(1.843, y + q * 5.34, 14.44), (0.03, 0.31, 0.226), p["gold"])
                if local:
                    for i in range(27):
                        b.rod(
                            loc(1.838, y - 5.4 + 0.412 * i, 14.444),
                            loc(1.87, y - 5.4 + 0.412 * i, 14.444),
                            0.033,
                            p["edge"],
                            n=5,
                        )
                if rnd.random() < 0.44:
                    # A muted band of old canvas lashed to the lower rail.
                    x1 = y + rnd.uniform(-4.7, 1.66)
                    x2 = min(y + 5.65, x1 + rnd.uniform(2.88, 7.24))
                    b.box(
                        loc(1.792, (x1 + x2) * 0.5, 14.875),
                        (0.059, x2 - x1, 0.429),
                        p[rnd.choice(("can", "lead0", "shade", "lead2"))],
                    )
                    for u in np.arange(x1 + 0.084, x2, 0.65):
                        b.rod(
                            loc(1.823, u, 14.661), loc(1.823, u + 0.058, 15.102), 0.02, p["cable"], n=5
                        )
            if k % 5 != 1 and (k in {2, 3, 4, 7, 10} or rnd.random() < 0.24):
                # The downward bow and the vibration-free short lash indicate
                # scale even at a distance. Vary the length across the frame.
                a = y + rnd.uniform(-5.77, -2.9)
                c = a + rnd.uniform(4.66, 8.33)
                scale = rnd.uniform(0.45, 1.12)
                cable(b, loc(1.69, a, 14.39), loc(1.7, c, 14.4), scale, p, 0.038)
                if rnd.random() < 0.68:
                    cable(
                        b,
                        loc(1.68, a, 14.38),
                        loc(1.66, c + 0.2, 14.4),
                        scale * rnd.uniform(0.74, 0.87),
                        p,
                        0.025,
                    )
                b.box(loc(1.71, a, 14.26), (0.137, 0.112, 0.281), p["edge"])
                b.box(loc(1.71, c, 14.26), (0.137, 0.112, 0.281), p["edge"])
            if not local:
                continue
            for _ in range(rnd.randrange(2, 6)):
                q = y + rnd.uniform(-5.94, 5.24)
                x = 1.792 if rnd.random() < 0.54 else 1.083
                floor = 14.355 if x > 1.7 else 14.31
                w = rnd.uniform(0.38, 3.5)
                theta = rnd.uniform(-0.016, 0.016)
                limit = rnd.uniform(0.12, 0.5)
                for j in range(int(17 * w)):
                    off = j / 17
                    am = sin(pi * off / w) * (0.54 + 0.23 * sin(off * 7.4) + rnd.uniform(-0.28, 0.27))
                    if am < 0.16:
                        continue
                    root = loc(
                        x + rnd.uniform(-0.027, 0.027), q + off, floor + rnd.uniform(-0.045, 0.018)
                    )
                    end = loc(
                        x + 0.024, q + off + theta, root[2] - (0.174 + limit * rnd.random() ** 2) * am
                    )
                    rad = rnd.uniform(0.057, 0.115) * am
                    b.rod(root, end, rad, frost, 0.004, 6)
                    if x > 1.7:
                        b.ball(root, (rad * 0.94, rad * 2.15, 0.138 * am), frost, n=6)
            if k % 3 == 0:
                x, y0, z = 1.0, y + 1.1, 12.89
                for j in range(11):
                    a = 3.47 + j * 0.246
                    bottom = loc(x + (j % 3) * 0.063, y0 + 0.257 * cos(a), z + 0.254 * sin(a))
                    b.rod(
                        bottom,
                        (bottom[0] + 0.055, bottom[1] + 0.004, bottom[2] - rnd.uniform(0.214, 0.725)),
                        0.061,
                        frost,
                        0.012,
                        6,
                    )
    return b.obj("Walkway | worn panels and ice along the edges")


def build(clock=0.0, workers=True):
    build_base()
    p = finish()
    tower(p)
    edge_detail(p)
    weathering(p)
    return apron.populate(p, TOP, clock, workers)
