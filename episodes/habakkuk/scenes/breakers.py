"""Local breaking swell, run-up, spray, surface wash and drainage.

Call ice(sea) after water.atlantic() and carrier.build(), instead of the
lighter spindrift pass for this view. The outgoing swell and the actual wall
geometry determine contact. The incoming crossing wave and breaking response
are art directed, not a pressure or fluid-dynamics simulation. Metres, seconds.

The ocean owns its original sample buffers. This handler starts from those
values on every subframe and writes the combined surface to Blender. Shader
layers are built on shot-local material copies. Saved files retain the current
geometry. Rebuild the shot in the render process to play the animated meshes.
"""

import bpy
import numpy as np
from scenic import Shader, link

_WALL = "Visible frozen material • illustrative section"


def bell(x):
    return np.exp(-np.square(x))


def ease(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def grid_mesh(root, name, n, m, mat, attrs=()):
    idx = np.arange(n * m, dtype=np.int32).reshape(n, m)
    faces = np.stack((idx[:-1, :-1], idx[:-1, 1:], idx[1:, 1:], idx[1:, :-1]), axis=-1)
    mesh = bpy.data.meshes.new(name)
    mesh.vertices.add(n * m)
    mesh.loops.add(faces.size)
    mesh.polygons.add(faces.size // 4)
    mesh.loops.foreach_set("vertex_index", faces.ravel())
    mesh.polygons.foreach_set("loop_start", np.arange(0, faces.size, 4, dtype=np.int32))
    mesh.polygons.foreach_set("use_smooth", np.ones(faces.size // 4, bool))
    mesh.materials.append(mat)
    for attr in attrs:
        mesh.attributes.new(attr, "FLOAT", "POINT")
    ob = link(name, mesh)
    ob.parent = root
    return ob


def set_mesh(ob, xyz, init=False, **attrs):
    me = ob.data
    me.attributes["position"].data.foreach_set("vector", np.asarray(xyz, dtype=np.float32).ravel())
    for key, val in attrs.items():
        me.attributes[key].data.foreach_set("value", np.asarray(val, dtype=np.float32).ravel())
    me.update(calc_edges=init)


class Wall:
    def __init__(self, y0):
        from carrier import rim

        obj = bpy.data.objects[_WALL]
        nv = obj.get("curve_count") or len(rim(0.68, 0.255))
        buf = np.empty(len(obj.data.vertices) * 3, dtype=np.float32)
        obj.data.vertices.foreach_get("co", buf)
        grid = buf.reshape(-1, nv, 3)
        yh = grid[-1, :, 1]
        # Use the last row as the rim: the finely sampled straight section is
        # separate from the rounded stern at the far end of the cyclic array.
        cols = np.where((grid[-1, :, 0] > 32) & (yh > -292.98) & (yh < 235.99) & (abs(yh - y0) < 35))[0]
        if not len(cols) or not yh[cols[0]] <= y0 <= yh[cols[-1]]:
            raise ValueError("The impact center must be on the straight starboard wall")
        a, b = cols.min(), cols.max() + 1
        heights = grid[:, :, 2].mean(axis=1)
        rows = np.where((heights < 8) & (heights > -3.7))[0]
        self.nv = nv
        self.a, self.b = a, b
        self.raw = np.ascontiguousarray(grid[rows.min() : rows.max() + 1, a:b])
        self.y = np.linspace(yh[a], yh[b - 1], b - a)
        self.h = self.raw[:, :, 2].mean(axis=1)
        # Bilinear contact lookup in the wall's own vertical and longitudinal coordinates.
        self.ys = np.linspace(max(yh[a], y0 - 25), min(yh[b - 1], y0 + 25), 691)
        index = np.interp(self.ys, self.y, np.arange(len(self.y)))
        self.left = np.minimum(index.astype(int), len(self.y) - 2)
        self.weight = index - self.left

    def x(self, z):
        u = (z - self.h[0]) * ((len(self.h) - 1) / (self.h[-1] - self.h[0]))
        j = np.clip(u.astype(int), 0, len(self.h) - 2)

        def column(i):
            a = self.raw[j, i]
            b = self.raw[j + 1, i]
            w = (z - a[..., 2]) / np.maximum(0.025, b[..., 2] - a[..., 2])
            return a[..., 0] + w * (b[..., 0] - a[..., 0])

        return column(self.left) * (1 - self.weight) + column(self.left + 1) * self.weight


def line_time(q):
    return q * 0.034 + 0.082 * np.sin(q * 0.62) + 0.039 * np.sin(1.48 * q) + 0.017 * np.sin(q * 3.81)


def impact_strength(q):
    return bell(q / 11.8) * (
        0.88 + 0.231 * np.sin(0.76 * q) + 0.125 * np.sin(1.73 * q - 0.45) + 0.089 * np.sin(3.8 * q)
    )


def aeration(q):
    # The crest does not entrain air evenly along the wall. Leave wet
    # saddles between the near finger, the primary hit and the far plume.
    near = bell((q + 3.46) / 1.64)
    far = bell((q - 6.12) / 1.64)
    return 1.0 - 0.88 * near - 0.94 * far


def secondary(q):
    # A smaller tongue overturns just after contact on the far shoulder.
    return bell((q - 9.14) / 1.92)


def launch(q):
    return line_time(q) + 0.138 * secondary(q)


def jet_strength(q):
    # The incoming face strikes squarely at the centre. Its shoulders
    # peel sideways and lose lift, leaving a smaller late splash.
    energy = 0.72 + 0.77 * bell((q - 1.06) / 2.61) + 0.43 * secondary(q)
    return impact_strength(q) * aeration(q) * energy


def displacement(q, d, dt):
    # Incoming crest, compensating troughs and a lower, spreading reflected front.
    width = 2.12 + 0.25 * np.cos(q * 0.61)
    eta = dt - line_time(q)
    reach = impact_strength(q)
    incoming = d + 6.7 * eta + 0.53 * np.sin(q * 0.91 + d * 0.36) + 0.22 * np.sin(q * 1.63 - d * 0.53)
    outgoing = d - 5.1 * eta + 0.46 * np.sin(q * 1.15 - d * 0.73)
    face = bell(incoming / width)
    tail = bell((incoming - 4.7) / 3.85)
    front = bell((incoming + 4.85) / 4.4)
    back = (
        bell(outgoing / (2.2 + 0.55 * np.maximum(eta, 0)))
        * ease((eta + 0.24) / 0.42)
        * np.exp(-np.maximum(eta, 0) * 0.48)
    )
    crest = reach * (1.82 * face - 0.34 * tail - 0.29 * front + 0.83 * back)
    pockets = (
        0.68
        + 0.17 * np.sin(1.55 * q - incoming * 1.32)
        + 0.13 * np.cos(2.51 * q - 0.73 * d)
        + 0.11 * np.sin(d * 3.7 + q * 0.68)
    )
    broken = face * ease((eta + 1.05) / 1.4) + 0.87 * back
    boil = (
        ease((eta + 0.16) / 0.35)
        * bell(d / (2.3 + 3.0 * np.clip(eta, 0, 2)))
        * np.exp(-np.maximum(0, eta) * 0.7)
    )
    foam = np.clip(reach * pockets * (0.46 * broken + 0.52 * boil), 0, 1)
    # Keep the arriving lip intact. Only the return flow opens up.
    foam *= 1 - (1 - aeration(q - 0.57 * eta - 0.18 * d)) * ease(eta / 0.37)
    # Carry a bank of water up under the thrown sheet before it drains.
    # Draw down its seaward side as the reflected wave moves clear.
    push = ease(eta / 0.37) * ease((1.06 - eta) / 0.68)
    toe = d - 0.29 - 0.9 * eta - 0.23 * np.sin(q * 1.19 - eta * 3.7)
    crest += push * jet_strength(q) * (0.65 * bell(toe / 1.44) - 0.2 * bell((toe - 2.6) / 2.42))
    # Churn and short, reflected wavelets after impact.
    ripple = 0.13 * np.sin(d * 2.9 - q * 0.8 - 4.0 * eta + 0.41 * np.sin(q * 1.3)) + 0.086 * np.sin(
        d * 1.75 + q * 2.24 - 5.61 * eta
    )
    ripple += 0.052 * np.cos(d * 4.1 + q * 1.73 - 7.1 * eta)
    return crest + reach * (boil + 0.24 * face + 0.32 * back) * ripple, foam


def jet_material():
    g = Shader("Cold breaker | aerated face")
    p = g.pos()
    drift = g.shift(p, (0.82, 1.53, 0.95))
    coarse = g.noise(drift, 0.99, 4, 0.59, 0.46)
    cells = g.noise(g.vec("MULTIPLY", drift, (0.89, 1, 0.91)), 4.7, 3.7, 0.64, 0.29)
    grain = g.noise(p, 25, 3, 0.55, 0.42)
    # Short-lived capillary webs travel upward, breaking around clear holes.
    _, along, high = g.xyz(drift)
    field = g.combine(along, g.mul(high, 0.44), 0.0)
    swirl = g.node("TexNoise")
    g.feed(swirl, "Vector", field)
    g.feed(swirl, "Scale", 1.45)
    g.feed(swirl, "Detail", 3.6)
    g.feed(swirl, "Roughness", 0.54)
    g.feed(swirl, "Distortion", 0.25)
    bent = g.vec("ADD", field, g.vec("MULTIPLY", swirl.outputs["Color"], (1.29, 1.48, 0)))
    cell = g.node("TexVoronoi")
    cell.voronoi_dimensions = "2D"
    cell.feature = "DISTANCE_TO_EDGE"
    g.feed(cell, "Scale", 5.18)
    g.feed(cell, "Vector", bent)
    web = g.range(cell.outputs["Distance"], 0.023, 0.172, 1, 0)
    lace = g.add(g.mul(coarse, 0.57), g.add(g.mul(cells, 0.38), g.mul(web, 0.055)))
    bubbles = g.attribute("froth")
    foam = g.range(g.add(g.mul(g.sub(lace, 0.5), 2.65), bubbles), 0.08, 1.04)
    color = g.mix((0.023, 0.102, 0.13), (0.64, 0.79, 0.82), foam)
    g.set("Base Color", color)
    g.set("Roughness", g.add(0.107, g.mul(foam, 0.39)))
    g.set("IOR", 1.337)
    g.set("Emission Color", (0.41, 0.51, 0.53))
    g.set("Emission Strength", g.add(0.094, g.mul(foam, 0.225)))
    porous(
        g,
        g.mul(
            g.range(g.attribute("veil"), 0, 0.18),
            g.range(g.add(g.attribute("veil"), g.mul(g.sub(lace, 0.53), 2.04)), 0.04, 0.95),
        ),
    )
    g.bump(g.add(g.mul(coarse, 2.1), g.add(cells, g.mul(grain, 0.42))), 0.086, 0.71)
    mat = g.finish()
    mat.cycles.emission_sampling = "NONE"
    return mat


def porous(g, opacity):
    mix = g.node("MixShader")
    g.feed(mix, 0, opacity)
    g.feed(mix, 1, g.node("BsdfTransparent").outputs[0])
    g.feed(mix, 2, g.bs.outputs[0])
    g.feed(g.out, "Surface", mix.outputs[0])


def froth_shader(aerosol):
    g = Shader("Suspended spray" if aerosol else "Entrained bubbles", (0.65, 0.77, 0.80), 0.48)
    g.set("IOR", 1.337)
    g.set("Emission Color", (0.78, 0.85, 0.85))
    g.set("Emission Strength", 0.12 if aerosol else 0.09)
    if aerosol:
        p = g.shift(g.pos(), (1.0, 1.6, 1.85))
        noise = g.noise(p, 7.4, 3.7, 0.61, 0.53)
        soft = g.range(g.node("LayerWeight").outputs["Facing"], 0, 0.81, 0.84, 0.014)
        porous(g, g.mul(g.range(noise, 0.3, 0.7, 0.035, 0.37), soft))
    mat = g.finish()
    mat.cycles.emission_sampling = "NONE"
    return mat


def drops_mesh(root, n, nclear):
    faces = np.array(
        (
            (0, 2, 4),
            (2, 1, 4),
            (1, 3, 4),
            (3, 0, 4),
            (2, 0, 5),
            (1, 2, 5),
            (3, 1, 5),
            (0, 3, 5),
        ),
        np.int32,
    )
    tris = faces + np.arange(n, dtype=np.int32)[:, None, None] * 6
    m = bpy.data.meshes.new("Thrown foam and spume")
    m.vertices.add(n * 6)
    m.loops.add(tris.size)
    m.polygons.add(n * 8)
    m.loops.foreach_set("vertex_index", tris.ravel())
    m.polygons.foreach_set("loop_start", np.arange(0, tris.size, 3, dtype=np.int32))
    m.polygons.foreach_set("use_smooth", np.ones(n * 8, bool))
    for clear in (False, True):
        m.materials.append(froth_shader(clear))
    m.polygons.foreach_set("material_index", (np.arange(n * 8) >= (n - nclear) * 8).astype(np.int32))
    ob = link("Wind | jets and spindrift", m)
    ob.parent = root
    ob.visible_shadow = False
    return ob


class Blowoff:
    """Optically thin drifting mist carried away from the wet face."""

    def __init__(self, root, packet):
        # One scattering layer avoids the dark core caused by overlapping
        # transparent droplets exceeding the camera's transparency budget.
        g = Shader("Wind | suspended mist")
        p = g.shift(g.pos(), (1.85, 1.63, 2.21))
        billow = g.noise(g.vec("MULTIPLY", p, (0.71, 1.18, 0.81)), 1.38, 4.3, 0.59, 0.42)
        fine = g.noise(g.vec("MULTIPLY", p, (1.28, 1.72, 0.88)), 6.9, 3.1, 0.62, 0.53)
        # Entrained droplets in the rising fan, broken up
        # successively by the larger eddies and the finest capillary spray.
        # Disturb the streaks with a broader curl before the finer breakup.
        eddy = g.node("TexNoise")
        g.feed(eddy, "Vector", p)
        g.feed(eddy, "Scale", 0.96)
        g.feed(eddy, "Detail", 3.8)
        g.feed(eddy, "Roughness", 0.54)
        g.feed(eddy, "Distortion", 0.48)
        bend = g.vec("MULTIPLY", eddy.outputs["Color"], (0.82, 0.58, 1.26))
        bundle = g.vec("MULTIPLY", g.vec("ADD", p, bend), (0.78, 1.24, 0.82))
        tangled = g.noise(bundle, 2.36, 3.8, 0.56, 0.53)
        lace = g.add(g.mul(tangled, 0.58), g.mul(fine, 0.42))
        rag = g.range(g.add(g.mul(billow, 0.63), g.mul(lace, 0.37)), 0.35, 0.74)
        threads = g.range(lace, 0.39, 0.65, 0.25, 1.18)
        # Cycles treats the name "density" as a volume channel. It would
        # suppress the mesh mask despite valid data on the animated points.
        mass = g.mul(g.attribute("mist_coat"), g.mul(rag, threads))
        # Integrate extinction and in-scatter on the same camera ray.
        transmit = g.math("POWER", 2.7182818, g.mul(-1.24, mass))
        clear = g.node("BsdfTransparent")
        g.feed(clear, "Color", g.combine(transmit, transmit, transmit))
        fog = g.node("Emission")
        g.feed(fog, "Color", (0.78, 0.88, 0.93))
        g.feed(fog, "Strength", g.sub(1, transmit))
        blend = g.node("AddShader")
        g.feed(blend, 0, clear.outputs[0])
        g.feed(blend, 1, fog.outputs[0])
        g.feed(g.out, "Surface", blend.outputs[0])
        mat = g.finish()
        mat.cycles.emission_sampling = "NONE"
        self.v = np.linspace(0, 1, 29)[:, None]
        self.q = packet.q[::2]
        self.obj = grid_mesh(root, "Mist | drifting fan", len(self.v), len(self.q), mat, ("mist_coat",))
        self.obj.visible_shadow = self.obj.visible_diffuse = self.obj.visible_glossy = False
        # Airborne mist integrates over a broader footprint than the jet.
        # Resolve the launch against the wet wall, then smooth the carrier
        # mesh so it does not retain a vertical fold at every cleft.
        kernel = bell(np.arange(-13, 14) / 5.2)
        self.weights = kernel / kernel.sum()
        self.x = self.smooth(packet.wall.x(packet.z0)[::2])
        self.y = packet.y[::2]
        self.z = self.smooth(packet.z0[::2])
        self.delay = self.smooth(launch(self.q))
        self.reach = self.smooth(jet_strength(self.q))

    def smooth(self, values):
        radius = len(self.weights) // 2
        return np.convolve(np.pad(values, radius, mode="edge"), self.weights, mode="valid")

    def update(self, t, base, init):
        q = self.q
        dt = t - self.delay
        age = np.clip(dt + 0.09, 0, 1.4)
        water = self.smooth(base[::2])
        # Keep the sampling surface open even where the rising mist tears.
        # Encode plume height in optical coverage. Driving the patch tips
        # directly with each tendril could fold one column across its neighbour.
        h = 8.1 * self.v
        z = water - 0.84 + h
        curl = 0.63 * np.sin(1.36 * q - 1.64 * age + 0.56 * h)
        curl += 0.37 * np.cos(q * 2.53 + 0.74 * h - 1.5 * age)
        lift = (6.51 + 1.07 * curl) * np.sqrt(self.reach) * age - 3.91 * age**2
        height = np.maximum(0.2, 1.14 + self.z - water + lift)
        u = np.clip(h / height, 0, 1)
        x = self.x + 0.62 + age * (1.13 + 0.17 * h + 0.07 * curl) + 0.58 * age**2
        y = self.y + age * (0.53 + 0.42 * h + 0.1 * curl)
        density = ease((dt + 0.02) / 0.41) * ease((1.31 - dt) / 0.78) * self.reach
        envelope = ease((1 - u) / 0.61) * ease(u / 0.33) * ease((1 - self.v) / 0.16)
        gust = np.sin(3.28 * q + 0.92 * u - 2.12 * age) * np.cos(2.68 * q + 6.22 * u)
        mass = density * envelope * (1.22 + 0.88 * curl + 0.34 * gust)
        set_mesh(self.obj, np.stack((x, y, z), axis=-1), init, mist_coat=mass)


class Spray:
    def __init__(self, root, packet, seed):
        rng = np.random.default_rng(seed)
        n = 37300
        fog = 640
        self.obj = drops_mesh(root, n, fog)
        # Correlated water fingers concentrated at impact, with secondary
        # disintegration at finer scales and faster drift on smaller drops.
        jets = 142
        finger = rng.integers(jets, size=n)
        spread = rng.normal(0.51, 6.04, jets)[finger]
        q = np.clip(spread + rng.normal(0, 0.184, n), -19, 20)
        q[-fog:] = np.clip(q[-fog:] + rng.normal(0, 0.28, fog), -19, 20)
        q = np.clip(q, packet.q.min(), packet.q.max())
        gate = np.clip(jet_strength(q), 0.02, 1.64)
        self.start = launch(q) + rng.normal(0.023, 0.062, jets)[finger] + rng.normal(0, 0.098, n)

        def profile(v):
            return np.interp(q, packet.q, v)

        self.pos = np.empty((n, 3), dtype=np.float32)
        self.pos[:, 0] = profile(packet.wall.x(packet.z0)) + rng.uniform(0.04, 0.53, n)
        self.pos[:, 1] = packet.center + q
        self.pos[:, 2] = profile(packet.z0) + rng.normal(-0.12, 0.14, n)
        self.vel = np.zeros_like(self.pos)
        fine = rng.uniform(0, 1, n)
        speed = rng.uniform(3.45, 7.74, jets)[finger]
        self.vel[:, 2] = np.minimum(
            8.44,
            np.sqrt(gate) * (speed * (0.61 + 0.54 * fine) + rng.normal(0.11, 0.63, n)),
        )
        self.vel[:, 0] = np.maximum(
            0.12, rng.uniform(0.77, 2.91, jets)[finger] + rng.normal(0.15, 0.60, n)
        )
        self.vel[:, 1] = rng.normal(0.93, 1.42, jets)[finger] + rng.normal(0, 0.63, n) + 0.072 * q
        self.wind = fine * fine
        self.r = (0.0041 + 0.022 * (1 - fine) ** 2.31) * rng.uniform(0.52, 1.33, n) * gate**0.37
        self.r[-fog:] = rng.uniform(0.016, 0.053, fog) * gate[-fog:] ** 0.6
        # The mist fraction has a wider distribution and drifts downwind.
        self.wind[-fog:] += rng.uniform(0.4, 1.0, fog)
        self.vel[-fog:, 1] += rng.normal(0.92, 0.5, fog)
        self.vel[-fog:, 2] += rng.normal(0.31, 0.52, fog)
        self.fingers = rng.uniform(0.34, 1.78, n)
        self.fingers[-fog:] = rng.uniform(0.42, 1.11, fog)
        # Leave only a few coherent, fast fingers aloft. The rest
        # disintegrate into the optically integrated plume above.
        clumps = rng.beta(1.13, 2.15, jets)[finger]
        self.r *= (0.23 + 0.68 * clumps) * rng.uniform(0.54, 1.15, n)
        self.tearing = rng.uniform(0.08, 0.26, n) + 0.11 * clumps
        # Fragments with more inertia stay low and land sooner. The finest
        # spume can detach and drift, only in sparse fingers that clear the lip.
        scatter = rng.beta(1.46, 2.41, jets)[finger]
        self.vel[:, 2] *= 0.44 + 0.37 * scatter + 0.31 * fine
        self.vel[:, 0] *= 0.67 + 0.58 * scatter
        self.vel[:, 1] += 0.63 * np.sin(q * 1.72)
        self.duration = np.clip(0.22 + self.vel[:, 2] * 2 / 9.81, 0.36, 2.1)
        self.shape = np.array(
            ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)),
            dtype=np.float32,
        )
        self.xyz = np.empty((n, 6, 3), np.float32)

    def update(self, t, init):
        dt = np.clip(t - self.start, 0, self.duration)
        release = dt**2
        center = self.pos + self.vel * dt[:, None]
        center[:, 0] += 0.88 * self.wind * release
        center[:, 1] += 0.47 * self.wind * release
        center[:, 2] -= 4.905 * release
        size = (
            self.r * ease(dt / 0.062) * ease((self.duration - dt) / 0.3) * (1 - 0.3 * dt / self.duration)
        )
        size *= np.exp(-(np.maximum(0, dt - self.vel[:, 2] / 9.81 - 0.045) ** 1.8) / 0.242)
        size *= 1 - 0.72 * ease((dt - self.tearing) / 0.29)
        # Tear the aerated fingers along their own instantaneous motion.
        # Velocity becomes continuous through the apex and points down in the fall.
        axis = self.vel.copy()
        axis[:, 0] += 1.76 * self.wind * dt
        axis[:, 1] += 0.94 * self.wind * dt
        axis[:, 2] -= 9.81 * dt
        speed = np.linalg.norm(axis, axis=1)
        axis /= np.maximum(speed[:, None], 1e-6)
        stretch = self.fingers * np.minimum(speed / 3.84, 1.3)
        projection = axis[:, (0, 0, 1, 1, 2, 2)] * (1, -1, 1, -1, 1, -1)
        self.xyz[:] = center[:, None, :] + size[:, None, None] * (
            self.shape + (stretch[:, None] * projection)[:, :, None] * axis[:, None, :]
        )
        set_mesh(self.obj, self.xyz, init)


class ContactShader(Shader):
    """Build on a shot-local copy of the existing material to preserve its lighting."""

    def __init__(self, obj, name):
        self.mat = obj.data.materials[0].copy()
        self.mat.name = name
        self.t = self.mat.node_tree
        if self.t.animation_data and self.t.animation_data.action:
            self.t.animation_data.action = self.t.animation_data.action.copy()
        self.out = next(x for x in self.t.nodes if x.type == "OUTPUT_MATERIAL" and x.is_active_output)
        self.bs = next(x for x in self.t.nodes if x.type == "BSDF_PRINCIPLED")
        obj.data.materials[0] = self.mat

    def original(self, key):
        s = self.bs.inputs[key]
        return s.links[0].from_socket if s.is_linked else s.default_value

    def coat(self, amount, color, roughness):
        self.set("Base Color", self.mix(self.original("Base Color"), color, amount))
        self.set("Roughness", self.mix(self.original("Roughness"), roughness, amount))
        self.finish()


def wall_shader(obj, packet):
    g = ContactShader(obj, "Wet tracks | breaker contact")
    coord = g.attribute("surge_front", "Vector")
    delay, velocity, datum = g.xyz(coord)
    scene = bpy.context.scene
    clock = g.node("Value")
    for f in (1, scene.frame_end):
        clock.outputs[0].default_value = (f - packet.frame) / packet.fps
        clock.outputs[0].keyframe_insert("default_value", frame=f)
    fcurve = g.t.animation_data.action.fcurves.find(clock.outputs[0].path_from_id("default_value"))
    for k in fcurve.keyframe_points:
        k.interpolation = "LINEAR"
    dt = g.sub(clock.outputs[0], delay)
    z = g.xyz(g.pos())[2]
    top = g.mul(velocity, 1 / 9.81)
    up = g.mn(g.mx(0, dt), top)
    head = g.add(datum, g.mul(up, g.sub(velocity, g.mul(4.905, up))))
    fall = g.mx(0, g.sub(dt, top))
    trail = g.sub(g.sub(head, g.mul(g.mul(fall, fall), 8.63)), z)
    alive = g.mul(g.range(velocity, 1.1, 3.3), g.range(dt, -0.11, 0.22))
    upwet = g.mul(alive, g.range(g.sub(head, z), -0.24, 0.38))
    wet = g.mul(upwet, g.range(fall, 0.04, 1.765, 1.0, 0.0))
    water = g.mul(wet, g.mul(g.range(trail, -0.09, 0.43), g.range(dt, 0.22, 0.57)))
    flow = g.shift(g.pos(), (0.018, 0.032, -3.25))
    micro = g.noise(g.vec("MULTIPLY", flow, (0.27, 2.85, 0.75)), 2.7, 4, 0.63, 0.61)
    runoff = g.noise(g.vec("MULTIPLY", flow, (0.33, 1.53, 0.36)), 1.53, 3, 0.59, 0.58)
    lines = g.noise(g.vec("MULTIPLY", g.pos(), (0.19, 2.36, 0.18)), 1.4, 3, 0.65, 0.17)
    streak = g.add(g.mul(runoff, 0.48), g.add(g.mul(micro, 0.29), g.mul(lines, 0.23)))
    gravity = g.noise(g.vec("MULTIPLY", flow, (0.134, 0.398, 0.42)), 1.32, 3, 0.68, 0.33)
    crest = g.range(gravity, 0.35, 0.61, 0.11, 1.0)
    beads = g.mul(g.mul(crest, water), g.range(streak, 0.457, 0.567))
    alpha = g.mul(wet, g.range(lines, 0.36, 0.62, 0.07, 0.50))
    damp = g.mix((0.014, 0.054, 0.071), (0.76, 0.89, 0.91), beads)
    g.coat(g.mx(alpha, beads), damp, g.add(0.274, g.mul(0.18, beads)))


def bind_drainage(packet):
    wall = packet.wall
    obj = bpy.data.objects[_WALL]
    field = np.zeros((len(obj.data.vertices), 3), np.float32)
    q = wall.y - packet.center
    speed = (
        6.46
        * np.sqrt(impact_strength(q))
        * (1 + 0.157 * np.sin(q * 1.31) + 0.12 * np.sin(q * 3.68 + 0.29))
    )
    samples = np.column_stack((line_time(q), speed, np.interp(q, packet.q, packet.z0)))
    field.reshape(-1, wall.nv, 3)[:, wall.a : wall.b, :] = samples
    layer = obj.data.attributes.new("surge_front", "FLOAT_VECTOR", "POINT")
    layer.data.foreach_set("vector", field.ravel())
    wall_shader(obj, packet)


def foam_shader(obj):
    g = ContactShader(obj, "Aerated sea | returning breaker")
    if bpy.context.scene.name == "island":
        # In water.waves the white tint is driven by the porous edge
        # of max(spectral foam, general ice wash). Keep the spectral
        # field intact. Only thin the general wash where the close
        # breaker is already contributing its own moving sheet.
        tint = g.original("Base Color").node
        porous_edge = tint.inputs[0].links[0].from_node
        flecks = porous_edge.inputs[0].links[0].from_node
        coverage = flecks.inputs[0].links[0].from_node
        if coverage.type != "MATH" or coverage.operation != "MAXIMUM":
            raise ValueError("Expected the Atlantic foam and wash mixer")
        wash = coverage.inputs[1].links[0].from_socket
        height = g.xyz(g.pos())[2]
        retained = g.range(height, 0.21, 1.67, 0.14, 0.43)
        g.feed(coverage, 1, g.mul(wash, retained))
    flow, lateral, coat = g.xyz(g.attribute("surge_swash", "Vector"))
    uv = g.combine(flow, lateral, 0.0)
    turbulence = g.node("TexNoise")
    g.feed(turbulence, "Vector", uv)
    g.feed(turbulence, "Scale", 0.66)
    g.feed(turbulence, "Detail", 4.0)
    g.feed(turbulence, "Roughness", 0.56)
    g.feed(turbulence, "Distortion", 0.42)
    st = g.vec("ADD", uv, g.vec("MULTIPLY", turbulence.outputs["Color"], (1.95, 1.51, 0)))
    cells = g.node("TexVoronoi")
    cells.voronoi_dimensions = "2D"
    cells.feature = "DISTANCE_TO_EDGE"
    g.feed(cells, "Scale", 1.72)
    g.feed(cells, "Vector", st)
    edge = g.range(cells.outputs["Distance"], 0.018, 0.147, 1.0, 0.0)
    granules = g.noise(st, 6.7, 3.7, 0.61, 0.43)
    whirl = g.noise(st, 1.34, 3.5, 0.67, 0.41)
    lace = g.add(
        g.mul(turbulence.outputs["Fac"], 0.45),
        g.add(g.mul(whirl, 0.36), g.mul(granules, 0.19)),
    )
    pockets = g.add(g.mul(g.sub(lace, 0.5), 2.37), g.mul(edge, 0.107))
    opacity = g.mul(g.range(g.add(pockets, coat), 0.261, 0.92), g.range(coat, 0.015, 0.36, 0.0, 0.97))
    white = g.mix(
        (0.21, 0.43, 0.49),
        (0.81, 0.89, 0.91),
        g.range(g.add(lace, g.mul(edge, 0.12)), 0.26, 0.69),
    )
    g.set("Emission Color", g.mix((0, 0, 0), (0.59, 0.76, 0.78), opacity))
    g.set("Emission Strength", 0.166)
    # Whitewater emission stands in for scattered daylight. Keep it out
    # of the direct-light sampler, as in the parent ocean material.
    g.mat.cycles.emission_sampling = "NONE"
    g.coat(g.mul(opacity, 0.887), white, g.range(granules, 0.28, 0.68, 0.23, 0.51))


class Swash:
    def __init__(self, packet):
        self.r = packet.rows
        self.obj = packet.sea
        self.field = np.zeros_like(packet.xy)
        self.obj.data.attributes.new("surge_swash", "FLOAT_VECTOR", "POINT")
        foam_shader(self.obj)
        self.center = packet.center

    def update(self, xy, t):
        x, y, _ = xy[self.r].T
        d = x - 45.3
        q = y - self.center
        a = t - line_time(q)
        reach = impact_strength(q)
        # Incoming and reflected flow joined by a region of churning water.
        flow = d + np.minimum(a, 0) * 5.6 - np.maximum(a, 0) * 2.71
        lateral = q - 0.8 * a
        bend = 0.6 * np.sin(1.6 * lateral + 0.4 * flow) + 0.45 * np.sin(2.1 * flow - 0.7 * lateral)
        breakline = d + 6.65 * a + 0.42 * bend
        after = d - 4.7 * np.maximum(a, 0) + 0.65 * bend
        front = 0.63 * bell((breakline - 0.38) / 1.58) * ease((a + 1.12) / 1.3)
        back = 0.68 * bell(after / (1.33 + 1.61 * np.maximum(a, 0)))
        boiling = 0.78 * bell((d - 0.38 + 1.4 * bend) / (2.51 + np.clip(a, 0, 2) * 3.89))
        boiling *= (
            0.86
            + 0.17 * np.sin(q * 1.14 - 2.74 * a + flow * 0.95)
            + 0.19 * np.sin(q * 0.56 + 2.94 * d - a * 3.36)
        )
        age = ease((a + 0.14) / 0.39) * np.exp(-0.49 * np.maximum(a - 0.59, 0))
        coat = reach * ((1 - 0.81 * age) * front + (back + boiling) * age) * ease((d + 5.0) / 2.0)
        coat *= ease((34.0 - abs(q)) / 7.0) * ease((44.0 - d) / 10.0)
        # Eddies break into a few islands of returning water.
        gap = bell((lateral - 1.52 + 0.74 * bend - 0.46 * flow) / 1.42)
        coat *= np.maximum(0.08, 1.0 - gap * 0.93 * age)
        # Catch the falling sheet with a low shelf of entrained bubbles.
        coat += 0.74 * age * reach * bell((d - 0.8 + 0.89 * bend) / 1.24)
        coat += (
            0.462
            * bell((q + 10.21 + d * 0.211 + 0.57 * bend) / 3.32)
            * bell((after - 0.68) / 2.23)
            * age
        )
        # Stretch the unbroken patches across the return current.
        bubbles = aeration(lateral + 0.95 * bend - 0.41 * flow)
        coat *= 1 - (1 - bubbles) * ease((a + 0.05) / 0.35)
        self.field[self.r] = np.column_stack((flow, lateral, coat))
        self.obj.data.attributes["surge_swash"].data.foreach_set("vector", self.field.ravel())


class Packet:
    def __init__(self, root, source, y, frame, seed):
        sea = source.swell[0]
        self.sea = sea
        self.center = y
        self.frame = frame
        self.wall = Wall(y)
        self.y = self.wall.ys
        self.q = self.y - y
        self.reach = impact_strength(self.q)
        self.delay = line_time(self.q)
        self.origin = self.wall.x(np.zeros_like(self.y))
        self.source = source
        _, self.surface, self.epoch = self.source.swell
        scene = bpy.context.scene
        self.fps = scene.render.fps / scene.render.fps_base
        self.last = None
        self.v = np.linspace(0, 1, 57)[:, None]
        self.jet = grid_mesh(
            root,
            "Wall | cast white water",
            len(self.v),
            len(self.q),
            jet_material(),
            ("froth", "veil"),
        )
        # Establish local launch elevations on the underlying displaced triangles.
        times = np.arange(-1.6, 1.65, 0.2)
        points = np.column_stack((self.origin + 0.34, self.y))
        zs = np.stack(
            [self.surface.probe(self.epoch + (frame - 1) / self.fps + t, points) for t in times]
        )
        self.z0 = np.array([np.interp(t, times, zs[:, j]) for j, t in enumerate(self.delay)])
        self.z0 += displacement(self.q, self.origin + 0.34 - 45.2, self.delay)[0]
        # Small active rectangle, indexed on the undisplaced topology.
        xyz = self.surface.xyz
        bind_drainage(self)
        self.spray = Spray(root, self, seed)
        self.mist = Blowoff(root, self)
        self.surface.motion_meshes.extend((self.jet, self.spray.obj, self.mist.obj))
        self.jet.visible_shadow = False
        self.rows = np.flatnonzero((xyz[:, 0] > 30) & (xyz[:, 0] < 93) & (abs(xyz[:, 1] - y) < 39))
        self.xy = xyz.copy()
        self.foam = self.surface.foam.copy()
        self.swash = Swash(self)

    def ocean(self, t):
        self.xy[:] = self.surface.xyz
        self.foam[:] = self.surface.foam
        r = self.rows
        x, y, _ = self.xy[r].T
        q = y - self.center
        d = x - 45.2
        dz, f = displacement(q, d, t)
        w = ease((35.0 - abs(q)) / 6.0) * ease((45.0 - d) / 10.0) * ease((d + 11.0) / 6.0)
        self.xy[r, 2] += dz * w
        self.foam[r] = np.maximum(self.foam[r], w * f)
        self.swash.update(self.xy, t)
        me = self.sea.data
        me.attributes["position"].data.foreach_set("vector", self.xy.ravel())
        me.attributes["foam"].data.foreach_set("value", self.foam)
        me.update()
        # Interpolate the current contact height, averaging over a one-metre footprint.
        mask = (d > -4) & (d < 5) & (abs(q) < 27)
        xs, ys, zs = self.xy[r[mask]].T
        weight = bell((xs - 0.35 - np.interp(ys, self.y, self.origin)) / 1.05)
        j = np.clip(
            np.round((ys - self.y[0]) / (self.y[-1] - self.y[0]) * (len(self.y) - 1)).astype(int),
            0,
            len(self.y) - 1,
        )

        def smooth(val):
            return np.convolve(
                np.bincount(j, weights=val, minlength=len(self.y)),
                bell(np.arange(-41, 42) / 16),
                mode="same",
            )

        return smooth(weight * zs) / np.maximum(1e-6, smooth(weight))

    def sheet(self, t, base, init):
        q = self.q
        dt = t - launch(q)
        v = self.v
        speed = (
            5.15
            * np.sqrt(jet_strength(q))
            * (1.0 + 0.07 * np.sin(q * 1.33) + 0.072 * np.sin(q * 3.18 + 0.4))
        )
        time = np.maximum(dt, 0)
        run = speed * time - 5.49 * time * time
        activate = ease((dt + 0.12) / 0.22) * ease((self.reach - 0.08) / 0.25)
        want = np.maximum(run + 0.44 * (self.z0 - base), 0) * activate
        height = np.maximum(0, want + 0.084 * np.sin(q * 13.2 + dt * 4) * activate)
        z = base - 0.95 + v * (height + 1.02)
        z += 0.043 * np.sin(11.3 * q + v * 2.3 - 3.7 * dt) * activate * v
        contour = self.wall.x(z)
        # The rising film bridges narrow cracks instead of stretching
        # across every jagged recess as it separates from the wall.
        padded = np.pad(contour, ((0, 0), (2, 2)), mode="edge")
        bridged = (
            padded[:, :-4] + 4 * padded[:, 1:-3] + 6 * contour + 4 * padded[:, 3:-1] + padded[:, 4:]
        ) / 16
        # Once detached, the spray no longer inherits the fine ridges
        # of the ice. Average across half a metre of the rolling lip.
        spread = bell(np.arange(-12, 13) / 5.8)
        envelope = np.apply_along_axis(np.convolve, 1, bridged, spread / spread.sum(), "same")
        contour += (bridged - contour) * ease(v / 0.54)
        contour += (envelope - contour) * ease((v - 0.16) / 0.58) * ease((24 - abs(q)) / 2)
        surf = ease(height / 1.01)
        fold = 0.21 * np.sin(1.72 * q + 2.4 * v + 0.4 * dt) + 0.15 * np.cos(
            3.35 * q - 3.8 * v + 3.4 * dt
        )
        fold += 0.088 * np.sin(10 * q - 7.4 * v + 8.6 * dt) + 0.029 * np.cos(
            q * 22.4 + 18.2 * v - 13.3 * dt
        )
        thick = 2.13 * np.square(1 - v) + 0.29 + 0.17 * bell((v - 0.73) / 0.24) + 0.55 * fold
        curl = ease((v - 0.3) / 0.68) * surf
        shear = np.sin(q * 3.77 + v * 8.5 - dt * 4.73) * np.cos(q * 2.31 - v * 10.1)
        x = contour + surf * (thick + 0.18 * shear) + curl * (1.07 + 0.22 * np.sin(q * 2.11 + dt * 3.31))
        x -= 0.76 * (1 - ease(height / 0.51))
        # The thrown edge slips along the wall. The foot remains pinned.
        fan = 1.15 + 0.71 * np.tanh((q - 1.32) / 1.55)
        drift = ease(time / 0.93) * (fan + 0.28 * np.sin(q * 0.86 + v * 2.8 - 1.9 * time))
        y = self.y + 0.052 * np.sin(q * 8.4 + v * 7 - 4.97 * dt) * surf + curl * drift
        # The lobes roll out as their ascent slows and open up as
        # they fall back through the foam. Let the foot die last.
        turn = ease((time - speed / 10.98 + 0.16) / 0.57)
        x += curl * turn * (1.03 + 0.32 * np.sin(1.69 * q - 4.3 * time))
        # Let thinner stretched portions break apart. Feather the foot
        # where an outgoing trough might expose the submerged edge.
        slope = np.gradient(x, q, axis=1)
        film = ease(v / 0.28) / np.sqrt(1 + 0.082 * slope**2)
        # Thin the lobes that lead the roll. Spray carried beyond
        # these lobes separates from a denser foot in the trough.
        tear = 0.52 + 0.24 * np.cos(q * 3.08 - 1.7 * dt + v * 6.7)
        tear += 0.22 * np.sin(q * 6.23 + 2.9 * dt - 8.4 * v)
        film *= 1 - 0.57 * tear * ease((v - 0.38) / 0.43)
        coverage = (
            0.53
            + 0.43 * ease((v - 0.29) / 0.51)
            + fold * 0.4
            + 0.13 * np.sin(q * 1.4 - v * 8 + dt * 3.1)
        )
        set_mesh(
            self.jet,
            np.stack((x, y, z), axis=2),
            init,
            froth=coverage,
            veil=film
            * (1 - 0.68 * turn * v)
            * (1.0 - ease((v - 0.56) / 0.44))
            * ease(height / 0.84)
            * (1.07 + 0.46 * fold + 0.23 * shear),
        )

    def update(self, scene, depsgraph=None):
        if self.source not in bpy.app.handlers.frame_change_pre:
            bpy.app.handlers.frame_change_pre.remove(self.update)
            return
        f = scene.frame_current_final
        if self.last == f or self.surface.prop_sample(scene):
            return
        t = (f - self.frame) / self.fps
        base = self.ocean(t)
        self.sheet(t, base, self.last is None)
        self.spray.update(t, self.last is None)
        self.mist.update(t, base, self.last is None)
        self.last = f


def ice(sea, *, y=-244.0, frame=46, seed=47):
    """Attach one breaker to the untransformed spectral ocean and ice wall.

    y is the impact center in world metres. frame is the local frame for
    the main hit. The oblique crest reaches the near side first. The return
    value is the root of the splash meshes with editorial cue properties.
    """
    scene = bpy.context.scene
    if sea.data.attributes.get("surge_swash"):
        raise ValueError("The ocean already has an attached breaker")
    source = next(
        (h for h in bpy.app.handlers.frame_change_pre if hasattr(h, "swell") and h.swell[0] == sea),
        None,
    )
    if source is None:
        raise ValueError("Build the spectral ocean in this process before attaching a breaker")
    if scene.name == "island":
        import glaze

        glaze.shore()
    root = link("Breaker | oblique crest", None)
    fx = Packet(root, source, y, frame, seed)
    root["impact_frame"] = float(frame)
    root["impact_y"] = float(y)
    root["impact_master_seconds"] = (scene.get("start_in_master", 0) + frame - 1) / fx.fps
    fx.update(scene)
    bpy.app.handlers.frame_change_pre.append(fx.update)
    return root
