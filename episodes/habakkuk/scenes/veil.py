"""Sea smoke and spume for high aerial views. World metres, seconds.
Requires the live swell handler. Each patch is a column-integrated thin veil
near the surface, not a ray-marched volume. A burst comes from the actual
surface at its launch time and evolves from then on without any history.
"""

import bpy
import numpy as np
from scenic import Shader, link

WIND = np.array([0.85749, 0.5145])
CROSS = np.array([-0.5145, 0.85749])


def ramp(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3.0 - 2.0 * x)


def veil_material(density, spray=False):
    g = Shader("Wind | crest spume" if spray else "Air | sea smoke")
    q = g.attribute("curl", "Vector")
    coat = g.attribute("mass")
    if spray:
        fleck = g.noise(q, 1.35, 4.7, 0.69, 0.62)
        filament = g.noise(g.vec("MULTIPLY", q, (1.4, 2.8, 1.0)), 2.3, 3.8, 0.64, 0.43)
        rag = g.range(g.add(g.mul(fleck, 0.68), g.mul(filament, 0.32)), 0.35, 0.68)
        colour = (0.81, 0.862, 0.895)
        depth = g.mul(g.mul(coat, density), g.mul(rag, rag))
    else:
        roll = g.noise(q, 0.046, 4.3, 0.57, 0.38)
        mist = g.noise(q, 0.16, 3.6, 0.65, 0.54)
        curl = g.noise(q, 0.36, 3.3, 0.6, 0.61)
        rag = g.range(
            g.add(g.add(g.mul(roll, 0.6), g.mul(mist, 0.26)), g.mul(curl, 0.14)),
            0.375,
            0.69,
        )
        colour = (0.478, 0.52, 0.56)
        depth = g.mul(g.mul(coat, density), g.mul(rag, rag))
    # Optically thin single-scatter approximation. Preserve the direct ray,
    # including its alpha and distance for the separate atmosphere composite.
    # Adjust for a warm low sun and forward-scattering angles.
    sun = next(
        (ob for ob in bpy.context.scene.objects if ob.type == "LIGHT" and ob.data.type == "SUN"),
        None,
    )
    if sun is not None:
        sunward = sun.rotation_euler.to_matrix().col[2]
        phase = g.node("VectorMath")
        phase.operation = "DOT_PRODUCT"
        g.feed(phase, 0, g.node("NewGeometry").outputs["Incoming"])
        g.feed(phase, 1, tuple(-sunward))
        forward = g.range(phase.outputs["Value"], -0.25, 0.9)
        gain = min(1.45, sun.data.energy / 2.56)
        colour = g.mix(
            tuple(0.73 * x for x in colour),
            tuple(x * (0.72 + gain * y) for x, y in zip(colour, (1.47, 0.87, 0.35))),
            g.mul(forward, forward),
        )

    tau = g.math("POWER", 2.7182818, g.mul(-1.0, depth))
    clear = g.node("BsdfTransparent")
    g.feed(clear, "Color", (1.0, 1.0, 1.0))
    light = g.node("Emission")
    g.feed(light, "Color", colour)
    g.feed(light, "Strength", g.sub(1.0, tau))
    combine = g.node("AddShader")
    g.feed(combine, 0, clear.outputs[0])
    g.feed(combine, 1, light.outputs[0])
    g.feed(g.out, "Surface", combine.outputs[0])
    mat = g.finish()
    mat.cycles.emission_sampling = "NONE"
    return mat


class Sheet:
    def __init__(self, root, name, num, nx, ny, material):
        mesh = bpy.data.meshes.new(name)
        ob = link(name, mesh)
        ob.parent = root
        ob.visible_shadow = ob.visible_diffuse = ob.visible_glossy = False
        ob.visible_transmission = ob.visible_volume_scatter = False
        mesh.materials.append(material)
        count = num * ny * nx
        mesh.vertices.add(count)
        grid = np.arange(count, dtype=np.int32).reshape(num, ny, nx)
        loops = np.stack(
            [grid[:, :-1, :-1], grid[:, :-1, 1:], grid[:, 1:, 1:], grid[:, 1:, :-1]],
            axis=-1,
        )
        mesh.loops.add(loops.size)
        mesh.polygons.add(loops.size // 4)
        mesh.loops.foreach_set("vertex_index", loops.ravel())
        mesh.polygons.foreach_set("loop_start", np.arange(0, loops.size, 4, dtype=np.int32))
        mesh.attributes.new("curl", "FLOAT_VECTOR", "POINT")
        mesh.attributes.new("mass", "FLOAT", "POINT")
        self.obj = ob
        self.mesh = mesh
        self.first = True
        self.x = np.linspace(0.0, 1.0, nx)[None, None, :]
        self.y = np.linspace(-1.0, 1.0, ny)[None, :, None]

    def submit(self, xy, z, mass, q):
        co = np.column_stack((xy.reshape(-1, 2), z.ravel())).astype(np.float32)
        self.mesh.vertices.foreach_set("co", co.ravel())
        self.mesh.attributes["curl"].data.foreach_set("vector", np.asarray(q, np.float32).ravel())
        self.mesh.attributes["mass"].data.foreach_set("value", np.asarray(mass, np.float32).ravel())
        self.mesh.update(calc_edges=self.first)
        self.first = False


class Smoke(Sheet):
    # (x,y, half-length,half-width, lift, optical depth coefficient)
    patches = (
        (-32, -386, 105, 28, 2.6, 0.40),
        (14, -410, 70, 17, 1.75, 0.23),
        (105, -345, 68, 22, 1.73, 0.33),
        (-117, -116, 110, 31, 4.4, 0.29),
        (-159, -32, 106, 25, 2.9, 0.28),
        (-178, 126, 164, 41, 4.6, 0.27),
        (-170, 332, 192, 53, 6.32, 0.29),
        (-330, 351, 181, 56, 3.28, 0.28),
        (118, -61, 94, 26, 3.65, 0.34),
        (156, -214, 91, 22, 2.4, 0.35),
        (58, 538, 179, 43, 5.1, 0.34),
        (-225, 670, 295, 61, 5.9, 0.21),
    )

    def __init__(self, root, density):
        super().__init__(root, "Air | sea smoke", len(self.patches), 65, 25, veil_material(density))
        x, y, self.length, self.width, self.z, self.coat = np.array(self.patches).T[:, :, None, None]
        self.center = np.stack((x, y), axis=-1)

    def update(self, t):
        u, v = self.x * 2.0 - 1, self.y
        along = u * self.length
        across = v * self.width
        seed = 0.53 * self.center[..., 0]
        phase = seed + 0.094 * along - 0.19 * across - 0.45 * t
        puff = np.sin(phase) + 0.56 * np.sin(phase * 1.42 + 0.37 * across - 0.42 * t)
        roll = 0.72 * np.sin(seed + along * 0.114 - 0.55 * t) + 0.28 * puff
        x = along + t * (7.21 + 0.4 * roll) + 1.23 * puff
        y = across + 1.37 * roll + 0.19 * self.width * np.sin(seed + 3.4 * u + 0.6 * t)
        xy = self.center + x[..., None] * WIND + y[..., None] * CROSS
        z = self.z * (0.93 + 0.23 * puff + 0.21 * roll)
        shelter = ramp(np.maximum(abs(xy[..., 0]) - 52, abs(xy[..., 1]) - 315) / 30)
        mass = (
            self.coat
            * (0.91 + 0.27 * roll + 0.1 * puff)
            * shelter
            * ramp((1.0 - abs(u)) / 0.66)
            * ramp((1.0 - abs(v)) / 0.76)
        )
        q = np.stack(
            (
                along * 0.75 + 0.31 * t + 0.4 * puff,
                across * 1.32 + seed + roll * 0.6,
                seed + z + 0.78 * t,
            ),
            axis=-1,
        )
        self.submit(xy, z, mass, q)


def events(surf, epoch, now, duration):
    # Prefer peaks of both height and wave compression. Suppress adjacent
    # duplicates so one long breaker doesn't get an unbroken line of spray.
    result = []
    bands = [
        (-44, 43, -417, -320),
        (43, 112, -417, -320),
        (-175, -68, -231, 116),
        (68, 131, -306, -78),
        (-260, -86, 116, 408),
    ]
    try:
        for time in np.arange(-0.25, duration, 0.41):
            surf.sample(epoch + time)
            x, y, z = surf.xyz.T
            ii = np.flatnonzero((surf.foam > 0.53) & (z > 0.66))
            xx, yy, zz = x[ii], y[ii], z[ii]
            score = surf.foam[ii] * zz
            for xmin, xmax, ymin, ymax in bands:
                choices = np.flatnonzero((xx > xmin) & (xx < xmax) & (yy > ymin) & (yy < ymax))
                if len(choices) < 3:
                    continue
                for cx, cy, _, _, _, _ in result:
                    choices = choices[(xx[choices] - cx) ** 2 + (yy[choices] - cy) ** 2 > 18**2]
                if not len(choices):
                    continue
                i = choices[np.argmax(score[choices])]
                if score[i] < 0.85:
                    continue
                centre = np.array([xx[i], yy[i]])
                delta = np.stack([xx, yy], -1) - centre
                near = np.sum(delta**2, axis=1) < 7**2
                if np.count_nonzero(near) < 4:
                    continue
                fit = delta[near]
                cov = (fit.T * score[near] ** 2) @ fit / np.sum(score[near] ** 2)
                vals, axes = np.linalg.eigh(cov)
                axis = axes[:, 1]
                if np.dot(axis, CROSS) < 0:
                    axis = -axis
                axis = 0.58 * axis + 0.42 * CROSS
                axis /= np.linalg.norm(axis)
                half = np.clip(np.sqrt(vals[1]) * 1.89, 3.12, 8.4)
                result.append((float(xx[i]), float(yy[i]), float(zz[i]), time, axis, half))
    finally:
        surf.sample(now)
    return result


class Spume(Sheet):
    def __init__(self, root, peaks, strength, rng):
        super().__init__(
            root,
            "Wind | crest flags",
            len(peaks),
            19,
            39,
            veil_material(strength, True),
        )
        self.origin = np.array([p[:2] for p in peaks])[:, None, None, :]
        self.axis = np.array([p[4] for p in peaks])[:, None, None, :]
        self.z, self.t0, self.half = np.array([[p[i] for i in (2, 3, 5)] for p in peaks]).T[
            :, :, None, None
        ]
        self.seed = rng.uniform(0.0, 30.0, self.z.shape)
        self.speed = rng.uniform(8.7, 11.8, self.z.shape)
        self.t0 += rng.uniform(-0.155, 0.155, self.z.shape)
        self.scale = rng.uniform(0.57, 1.27, self.z.shape)
        self.scale *= np.where(self.origin[..., 1] > -245, 0.5, 1.0)

    def update(self, t):
        s, v = self.x, self.y
        delay = 0.126 * np.sin(v * 3 + self.seed) + 0.19 * v
        age = t - self.t0 - delay
        # A short-lived source feeds a spray arc which drifts downwind and thins.
        tear = (
            0.49 * np.cos(v * 6.2 + self.seed - 0.83 * age)
            + 0.31 * np.sin(v * 16.2 - self.seed + 1.57 * age)
            + 0.2 * np.cos(v * 27.0 + self.seed)
        )
        tip = 1.06 + 0.16 * tear
        flight = s * tip
        along = self.speed * flight + 1.9 * (age - flight) + 0.16 * tear
        across = v * (self.half + 1.36 * flight) + 0.11 * np.cos(v * 6.8 + self.seed + 1.7 * s) * s
        xy = self.origin + along[..., None] * WIND + across[..., None] * self.axis
        z = self.z - 0.49 * v * v + 0.09 * tear + (4.44 + tear * 0.57) * flight - 4.41 * flight**2
        envelope = ramp((age - flight + 0.34) / 0.52) * ramp((flight + 0.73 - age) / 0.61)
        strength = np.clip(self.z / 1.55, 0.63, 1.2)
        mass = (
            3.14
            * self.scale
            * strength
            * envelope
            * ramp((1.0 - abs(v)) / 0.69)
            * ramp((1.0 - s) / 0.91)
            * ramp(s / 0.14)
            * (0.92 + 0.52 * tear)
        )
        q = np.stack(
            (
                along * 0.59 - 2.14 * age,
                across + 0.32 * tear,
                self.seed + 0.42 * z + 0.65 * age,
            ),
            axis=-1,
        )
        self.submit(xy, z, mass, q)


class Runup(Sheet):
    """Trace a winding crest up the actual stern, leaving quiet water between hits."""

    def __init__(self, root, source, duration, wall, spray):
        # Use the undisplaced top row for stationing. Read the irregular toe
        # from the same columns, so cutbacks in the wall stay in register.
        self.sea, self.surf, epoch = source.swell
        vertices = np.empty((len(wall.data.vertices), 3), np.float32)
        wall.data.vertices.foreach_get("co", vertices.ravel())
        grid = vertices.reshape(-1, wall["curve_count"], 3)
        rim = grid[-1, :, :2]
        i = np.argmin(rim[:, 0] + abs(rim[:, 1] + 167))
        j = np.argmin(-rim[:, 0] + abs(rim[:, 1] + 167))
        ids = np.arange(i, j + len(rim) + 1) % len(rim)
        arc = np.r_[0, np.cumsum(np.linalg.norm(np.diff(rim[ids], axis=0), axis=1))]
        n = round(arc[-1] / 0.32)
        self.s = np.linspace(0, arc[-1], n)[:, None]
        index = np.interp(self.s[:, 0], arc, np.arange(len(ids)))
        row = np.argmin(abs(grid[:, :, 2].mean(axis=1) - 0.68))
        toe = grid[row - 2 : row + 3, ids, :2].mean(axis=0)

        def sample(path):
            return np.stack([np.interp(index, np.arange(len(ids)), c) for c in path.T], axis=-1)

        self.toe = sample(toe)
        guide = sample(rim[ids])
        tangent = np.gradient(guide, axis=0)
        tangent /= np.linalg.norm(tangent, axis=1, keepdims=True)
        self.normal = tangent[:, (1, 0)] * (1, -1)
        # Gather a compact strip of spectral history once. The vertical
        # velocity tests the rising face, with no dependence on playback order.
        self.dt = 0.125
        times = np.arange(-3.75, duration + 0.42, self.dt)
        at = self.toe + 0.49 * self.normal
        self.z = np.array([self.surf.probe(epoch + t, at) for t in times])
        self.t0 = times[0]
        up = np.gradient(self.z, self.dt, axis=0)
        self.force = ramp((self.z - 0.09) / 0.52) * ramp((up - 0.13) / 0.90)
        self.station = np.arange(n)[:, None]
        super().__init__(root, "Wind | ice run-up", 1, 15, n, veil_material(spray, True))

        # A sparse band of the sea mesh samples delayed return waves from
        # its nearest point on the nominal rim. Freeze indices across the take.
        x, y, _ = self.surf.xyz.T
        self.rows = np.flatnonzero(
            (abs(x) < 71) & (y < -142) & (y > -332) & ((abs(x) > 28) | (y < -284))
        )
        points = self.surf.xyz[self.rows, :2]
        self.closest = (
            np.concatenate(
                [
                    np.argmin(np.sum((block[:, None] - guide[None, ::3]) ** 2, axis=2), axis=1)
                    for block in np.array_split(points, 16)
                ]
            )
            * 3
        )

    def rebound(self, t):
        # Art-directed low, spreading impulse. Stagger the return to leave
        # some white water behind after a crest slides along the wall.
        r = self.rows
        k = self.closest
        x, y = self.surf.xyz[r, :2].T
        d = np.linalg.norm(self.surf.xyz[r, :2] - self.toe[k], axis=1)
        eddy = np.sin(0.92 * x + 0.53 * y - t) + 0.72 * np.cos(1.68 * y - 1.1 * x - 2.51 * t)
        age = np.maximum(d + 0.48 * eddy - 0.73, 0) / 4.65
        when = (t - self.t0 - age) / self.dt
        i = np.clip(when.astype(int), 0, len(self.z) - 2)
        u = np.clip(when - i, 0, 1)
        hit = self.force[i, k] * (1 - u) + self.force[i + 1, k] * u
        decay = np.exp(-0.116 * d) * ramp((14 - d) / 4) * ramp((1 - abs(self.y[0, k, 0])) * 9)
        crest = hit * decay * (1.0 + 0.23 * eddy)
        co = self.surf.xyz.copy()
        co[r, 2] += 0.79 * crest
        foam = self.surf.foam.copy()
        foam[r] = np.maximum(foam[r], np.minimum(1, crest * 2.36))
        mesh = self.sea.data
        mesh.attributes["position"].data.foreach_set("vector", co.ravel())
        mesh.attributes["foam"].data.foreach_set("value", foam)
        mesh.update()

    def update(self, t):
        self.rebound(t)
        v, s = self.x[0], self.s
        split = 0.54 * np.sin(s * 1.51 - 4.1 * t) + 0.46 * np.cos(s * 4.4 + 3.3 * t)
        age = v * (1.06 + 0.13 * split)
        when = (t - age - self.t0) / self.dt
        i = np.clip(when.astype(int), 0, len(self.z) - 2)
        u = np.clip(when - i, 0, 1)

        def history(a):
            return a[i, self.station] * (1 - u) + a[i + 1, self.station] * u

        force = history(self.force)
        speed = (3.3 + 2.74 * np.sqrt(force)) * (0.92 + 0.24 * split)
        z = history(self.z) + 0.39 * force - 0.21 + (speed - 4.905 * age) * age
        dist = 0.36 + (1.75 + 0.7 * split) * age
        wind = age * age * (1.55 + 0.44 * split)
        xy = self.toe[:, None] + self.normal[:, None] * dist[..., None] + WIND * wind[..., None]
        mass = 0.42 * force * ramp((1 - v) / 0.88) * ramp(v / 0.09) * ramp((1 - abs(self.y[0])) * 9)
        uvw = np.stack((z * 0.66, s + 0.71 * age, age + t * 0.54), axis=-1)
        self.submit(xy, z, mass, uvw)


def build(sea, *, density=0.86, spray=0.86, seed=61):
    """Add to the aerial establishing shot after lighting and ocean creation.

    Set density (sea smoke) or spray (crest flags) to zero to omit either.
    Use the same seed for every frame. Effects move in world coordinates,
    so an adjusted lens or camera path keeps the same wind. The return value
    is an empty parenting the atmospheric meshes. Frame handlers require a live script.
    """
    source = next(
        (h for h in bpy.app.handlers.frame_change_pre if hasattr(h, "swell") and h.swell[0] == sea),
        None,
    )
    if source is None:
        raise ValueError("Build the spectral ocean before calling veil.build()")
    _, surf, epoch = source.swell
    root = link("Air | wind over water", None)
    sc = bpy.context.scene
    fps = sc.render.fps / sc.render.fps_base
    layers = []
    if density > 0:
        layers.append(Smoke(root, density))
    if spray > 0:
        peaks = events(surf, epoch, epoch + (sc.frame_current_final - 1) / fps, sc.frame_end / fps)
        if peaks:
            layers.append(Spume(root, peaks, spray, np.random.default_rng(seed)))

        wall = bpy.data.objects.get("Visible frozen material • illustrative section")
        if wall and wall.get("curve_count"):
            runup = Runup(root, source, sc.frame_end / fps, wall, spray)
            layers.append(runup)

    surf.motion_meshes.extend(layer.obj for layer in layers)

    def update(scene, depsgraph=None):
        if source not in bpy.app.handlers.frame_change_pre:
            bpy.app.handlers.frame_change_pre.remove(update)
            return
        if surf.prop_sample(scene):
            return
        t = (scene.frame_current_final - 1) / fps
        for layer in layers:
            layer.update(t)

    update(sc)
    bpy.app.handlers.frame_change_pre.append(update)
    return root
