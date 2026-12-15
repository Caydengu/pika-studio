"""Contact water for the low merchant ship shot. Whole-frame native keys.

The sea handles distant wakes. This finer inset probes the displaced surface
on either side of the lead ship, folds a porous crest against its paint and
sheds short sprays. Independent of the frame order chosen for rendering.
"""

import bpy
import numpy as np
from scenic import Shader, linear, link


def _cap(x):
    return np.clip(x, 0.0, 1.0)


def _stock(name, faces, colour, rough, v, weight=None):
    mesh = bpy.data.meshes.new(name)
    mesh.vertices.add(v)
    mesh.loops.add(faces.size)
    mesh.loops.foreach_set("vertex_index", faces.astype("i").ravel())
    mesh.polygons.add(len(faces))
    mesh.polygons.foreach_set("loop_start", np.arange(0, faces.size, faces.shape[1], dtype="i"))
    mesh.polygons.foreach_set("use_smooth", np.ones(len(faces), dtype=bool))
    g = Shader(name, colour, rough)
    g.set("IOR", 1.338)
    if weight is not None:
        edge = mesh.attributes.new("coverage", "FLOAT", "POINT")
        edge.data.foreach_set("value", weight.astype("f").ravel())
        # Break the lip into open cells and leave room for dark water inside it.
        xy = g.shift(g.pos(), (0.63, 1.64, 0.48))
        grain = g.noise(xy, 7.1, 3.5, 0.63, 0.27)
        torn = g.noise(xy, 1.32, 3.4, 0.64, 0.27)
        wisps = g.add(g.mul(torn, 0.62), g.mul(grain, 0.38))
        pores = g.range(g.add(wisps, g.mul(g.attribute("coverage"), 0.39)), 0.59, 0.86, 0.0, 1.0)
        g.set("Base Color", g.mix((0.052, 0.112, 0.148), colour, g.range(wisps, 0.322, 0.59)))
        g.set("Alpha", pores)
        bump = g.node("Bump")
        g.feed(bump, "Height", grain)
        g.feed(bump, "Distance", 0.068)
        g.feed(bump, "Strength", 0.56)
        g.set("Normal", bump.outputs[0])
    g.set("Emission Color", (0.38, 0.56, 0.68))
    g.set("Emission Strength", 0.061)
    mesh.materials.append(g.finish())
    obj = link(name, mesh)
    obj.visible_shadow = False
    return obj


def _record(obj, steps):
    for f, values in enumerate(steps):
        co = np.ascontiguousarray(values, dtype="f").ravel()
        if f == 0:
            obj.data.vertices.foreach_set("co", co)
            obj.data.update(calc_edges=True)
        key = obj.shape_key_add(name="At %02d" % f, from_mix=False)
        keys = obj.data.shape_keys
        keys.use_relative = False
        key.interpolation = "KEY_LINEAR"
        key.data.foreach_set("co", co)
        if f in (0, len(steps) - 1):
            keys.eval_time = key.frame
            keys.keyframe_insert(data_path="eval_time", frame=f)
    linear(keys)


def _course(ship, station, f, z=0):
    # Interpolate the artist's corresponding offsets on the topsides.
    x = np.interp(
        station,
        [-43, -39, -32, 23, 30, 33, 36, 39, 41, 44, 46, 48, 51, 54, 55],
        [7.16, 7.39, 7.5, 7.5, 7.38, 7.2, 6.92, 6.46, 6.05, 5.19, 4.45, 3.61, 2.12, 0.59, 0.072],
    )
    front = np.maximum(station, 0) / 55
    aft = np.maximum(-station, 0) / 55
    dz = 4.15 + 1.56 * front**3 + 1.08 * aft**3 - z
    y = station - 0.333 * front**5 * (dz + 2.15) + 0.722 * aft**5 * dz
    x = x * (1 - 0.031 * front**5 * np.maximum(dz + 1.55, 0) ** 1.31 - 0.009 * aft**5 * dz**2)
    curve = ship.animation_data.action.fcurves
    pitch = curve.find("rotation_euler", index=0).evaluate(f)
    roll = curve.find("rotation_euler", index=1).evaluate(f)
    centre = curve.find("location", index=1).evaluate(f)
    lift = curve.find("location", index=2).evaluate(f)
    return x + roll * z, y + centre - pitch * z, lift + pitch * y - roll * x, centre


def _surface(swell, t, x, y, centre):
    # Reapply the broad wash on top of the queried open sea. Only the first
    # steamer intersects these samples. Its course is straight along +Y.
    h = swell.probe(t, np.stack((x, y), axis=-1)).reshape(x.shape)
    ahead = y - centre
    d = 54.0 - ahead
    jitter = np.sin(ahead * 0.29 + t * 1.34) * 0.71 + np.sin(ahead * 0.071 + t * 0.91) * 2.41
    rim = 2.48 + np.clip(d, 0, 16) * 0.327 + d * 0.137
    width = 1.85 + np.maximum(d, 0) * 0.042
    dst = np.abs(x) - rim - jitter * 0.51
    reach = _cap((d + 4) / 13) * np.exp(-np.maximum(d - 12, 0) * 0.0101)
    return h + reach * (
        0.65 * np.exp(-((dst / width) ** 2)) - 0.14 * np.exp(-(((dst + 6.3) / width) ** 2))
    )


def _curtain(sc, ship, swell, t0):
    # Increase density at the water entry and on the side visible to camera.
    s = np.r_[np.linspace(-42, 24, 238, endpoint=False), np.linspace(24, 55, 332)]
    u = np.array(
        [
            -0.13,
            -0.031,
            0.009,
            0.033,
            0.067,
            0.128,
            0.21,
            0.315,
            0.43,
            0.55,
            0.675,
            0.795,
            0.90,
            1.0,
            1.14,
        ]
    )
    n, w = len(s), len(u)
    near = _cap((s - 11) / 33)
    lip = _cap((s + 43) / 15) * (0.35 + 0.65 * near)
    mesh = []
    edge = []
    origins = []
    for side in [1, -1]:
        path = []
        heights = []
        for frame in range(sc.frame_end + 2):
            t = t0 + (frame - 1) / sc.render.fps
            x, y, z, centre = _course(ship, s, frame)
            h = _surface(swell, t, side * x, y, centre)
            # Resolve the entry at the moving water height and angle.
            x, y, z, centre = _course(ship, s, frame, h - z)
            sweep = 0.432 * _cap((s - 32) / 22) ** 2.17
            along = s + 1.98 * t + 0.41 * np.cos(0.76 * s + 0.94 * t)
            scale = 1 + 0.15 * np.sin(along * 1.69 + t) + 0.1 * np.sin(along * 3.57 + t * 2.1)
            outward = u[None, :] * ((1.18 + 2.76 * near) * scale)[:, None]
            # Pinch the strip into the leading edge and let its two sides
            # meet as the stem dips through an oncoming crest.
            crown = _cap((s - 53.59) / 1.41) ** 2
            stem = crown[:, None] * (0.11 + 0.435 * _cap(7 * (u[None, :] + 0.029)))
            xx = side * (x[:, None] + outward)
            yy = y[:, None] + outward * sweep[:, None] + stem
            surface = _surface(swell, t, xx, yy, centre)
            heights.append(surface[:, 2] - z)
            path.append(np.stack([xx, yy, surface], axis=-1))
        path = np.asarray(path)
        heights = np.asarray(heights)
        approach = np.gradient(heights, 1 / sc.render.fps, axis=0)
        impact = _cap(0.45 + 0.34 * heights + 0.157 * approach)
        t = np.arange(len(path))[:, None, None] / sc.render.fps
        run = s[None, :, None] + 3.05 * t
        v = u[None, None, :]
        # Wind shears little stacks of foam. Warp their phase to keep
        # the creases from reading as equally spaced teeth.
        run = (
            run
            + 0.468 * np.cos(0.906 * run + 0.937 * t + 1.92 * v)
            + 0.11 * np.sin(3.2 * run + 5.12 * v + t)
        )
        roll = np.sin(1.64 * run - 2.11 * t + 3.05 * v)
        gust = (
            np.sin(run * 0.427 + 1.621 * t + side * 1.617) * 0.207
            + np.cos(run * 4.8 + 0.5 * t + 11 * v) * 0.141
        )
        curl = np.sin(run * 11.26 + 0.7 * t + 13 * v) + 0.75 * np.cos(run * 7.27 + v * 35 + t)
        drift = 1.04 + 0.183 * np.cos(run * 0.76 + 0.52 * t) - 0.146 * np.cos(run * 0.356 - 3.9 * t)
        power = lip[None, :, None] * (0.49 + impact[:, :, None] * 0.884) * drift
        arch = 0.64 * np.exp(-(((v - 0.051) / 0.179) ** 2)) + 0.312 * np.exp(
            -(((v - 0.424) / 0.209) ** 2)
        )
        heave = power * (arch * (1 + 0.209 * roll + gust) + curl * 0.086)
        path[:, :, :, 2] += heave + 0.037 - 0.35 * _cap((v - 0.71) / 0.37)
        origins.append(np.concatenate((path[:, :, 2, :], power[:, :, 2:3]), axis=-1))
        edge.append((0.46 + 0.54 * lip[:, None]) * (1 - _cap((u[None, :] - 0.12) / 0.84)))
        mesh.append(path)
    shapes = np.concatenate(mesh, axis=1)
    a = np.arange(n * w).reshape(n, w)[:-1, :-1].ravel()
    faces = np.stack([a, a + 1, a + w + 1, a + w], axis=-1)
    faces = np.vstack([faces, n * w + faces[:, ::-1]])
    foam = _stock(
        "Lace against paint", faces, (0.72, 0.846, 0.88), 0.42, n * w * 2, np.concatenate(edge)
    )
    _record(foam, shapes)
    return np.asarray(origins)


def _shedding(sc, sites):
    # Correlated packets of droplets inherit part of the ship's forward
    # motion. Their centres use ballistic arcs. They shrink on re-entry.
    rng = np.random.default_rng(9742)
    groups = 860
    parent = np.repeat(np.arange(groups), rng.integers(10, 32, groups))
    count = len(parent)
    n = sites.shape[2]
    side = (rng.random(groups) > 0.778).astype(int)[parent]
    source = (n - 1 - n * rng.random(groups) ** 2.12).astype(int)[parent]
    u = np.clip(source + rng.normal(0, 1.9, count), 0, n - 1).astype(int)
    birth = rng.uniform(-0.92, sc.frame_end / sc.render.fps, groups)[parent] + rng.normal(
        0, 0.031, count
    )
    when = np.clip((birth * sc.render.fps + 1).round().astype(int), 0, sites.shape[1] - 1)
    base = sites[side, when, u]
    power = base[:, 3]
    scatter = rng.random(groups)[parent]
    outward = (1 - 2 * side) * (1.12 + 1.47 * scatter + rng.normal(0, 0.51, count)) * (power + 0.27)
    along = 1.47 + 1.08 * scatter + rng.normal(0, 0.65, count)
    up = (0.76 + 2.94 * scatter + rng.normal(0, 0.61, count)) * (0.56 + 0.69 * power)
    size = (0.009 + 0.036 * rng.random(count) ** 2.27) * (0.42 + 0.61 * power)
    life = np.clip(up * 0.164 + 0.173, 0.255, 1.12)
    dirs = np.concatenate([np.eye(3), -np.eye(3)])
    tri = np.array(
        [[0, 1, 2], [1, 3, 2], [3, 4, 2], [4, 0, 2], [1, 0, 5], [3, 1, 5], [4, 3, 5], [0, 4, 5]]
    )
    tris = (tri[None, :, :] + np.arange(count)[:, None, None] * 6).reshape(-1, 3)
    beads = _stock("Short windward spray", tris, (0.745, 0.833, 0.858), 0.274, 6 * count)
    shapes = []
    for f in range(sc.frame_end + 2):
        age = np.clip((f - 1) / sc.render.fps - birth, 0, life)
        p = base[:, :3].copy()
        p[:, 0] += age * (outward + age * 0.94)
        p[:, 1] += age * along
        p[:, 2] += age * (up - 4.905 * age)
        r = size * _cap(age / 0.066) * _cap((life - age) / 0.18)
        shape = dirs[None, :, :] * r[:, None, None]
        shape[:, :, 2] *= 1.62
        shapes.append((p[:, None, :] + shape).astype("f"))
    _record(beads, shapes)


def build(kind):
    import ocean

    if kind != "convoy":
        raise ValueError(kind)
    sc = bpy.context.scene
    ocean.convoy(sc)
    if ocean.sea_backend() != "swell":
        return
    _, swell, t0 = next(h.swell for h in bpy.app.handlers.frame_change_pre if hasattr(h, "swell"))
    lead = sc.objects["Steamship 01"]
    sites = _curtain(sc, lead, swell, t0)
    _shedding(sc, sites)
