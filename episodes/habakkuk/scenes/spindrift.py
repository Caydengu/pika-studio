"""Optional animated spray along the exposed frozen wall in the Habakkuk scene.

Call ice(sea) once, after the sea and the fractured hull have been built.
The wave field supplies the triggers. The spray is ballistic set dressing,
without hydrodynamic feedback. A saved blend retains the selected instant.
"""

import math

import bpy
import numpy as np
from scenic import Shader, link


def _shore():
    from carrier import rim

    line = rim(0.68, 0.255)
    wall = bpy.data.objects["Visible frozen material • illustrative section"].data
    xyz = np.empty(3 * len(wall.vertices), dtype=np.float32)
    wall.vertices.foreach_get("co", xyz)
    rows = xyz.reshape(-1, len(line), 3)
    # Use the actual fractured profile near the wet line. A broader tangent
    # stops individual fissures from reversing the launch direction.
    edge = rows[np.argmin(abs(rows[:, :, 2].mean(axis=1) - 0.45)), :, :2]
    tangent = np.roll(line, -7, axis=0) - np.roll(line, 7, axis=0)
    tangent /= np.linalg.norm(tangent, axis=1, keepdims=True)
    normal = tangent[:, ::-1] * (1, -1)
    return edge, normal, tangent


def _impacts(sea, scene):
    context = next(
        (
            h.swell
            for h in bpy.app.handlers.frame_change_pre
            if hasattr(h, "swell") and h.swell[0] == sea
        ),
        None,
    )
    if context is None:
        raise ValueError("Attach ice spray in the process that built the spectral ocean")
    _, waves, epoch = context
    fps = scene.render.fps / scene.render.fps_base
    edge, normal, tangent = _shore()
    # Use absolute sampling times so a shot can be rendered out of order.
    stamps = np.arange(
        math.floor((epoch + (scene.frame_start - 1) / fps) * 6) - 16,
        math.ceil((epoch + (scene.frame_end - 1) / fps) * 6) + 5,
    )
    ix = np.arange(0, len(edge), 5)
    points = edge[ix] + normal[ix] * 0.34
    heights = np.stack([waves.probe(stamp / 6, points) for stamp in stamps])
    rise = np.gradient(heights, 1 / 6, axis=0)
    power = 0.75 * heights + rise
    peak = (power > 0.91) & (rise > 0.35)
    # A fast-rising crest creates a single burst, not a new jet every sample.
    for d in range(-2, 3):
        for j in range(-3, 4):
            if d or j:
                peak &= power > np.roll(power, (d, j), axis=(0, 1))
    peak[:3] = False
    peak[-3:] = False
    events = []
    for i, j in zip(*np.where(peak)):
        x, y = edge[ix[j]]
        # The hero cameras face the stern and the first stretch of the starboard wall.
        if not (y < -280 or (x > 18 and y < -60)):
            continue
        events.append((int(stamps[i]), int(ix[j]), heights[i, j], power[i, j]))
    return events, epoch, fps, edge, normal, tangent


def _burst(event, seed, edge, normal, tangent, count):
    stamp, idx, z, strength = event
    rng = np.random.default_rng([seed, stamp & 0xFFFFFFFF, idx])
    power = np.clip((strength - 0.91) / 1.85, 0, 1)
    # Several correlated tendrils in the same patch of breaking water.
    fingers = 16
    group = rng.integers(fingers, size=count)
    spread = rng.normal(0, 0.90 + 0.49 * power, fingers)[group]
    offset = spread + rng.normal(0, 0.16, count)
    anchor = (idx + np.round(offset / 0.255).astype(int)) % len(edge)
    start = stamp / 6 + spread * 0.044 + rng.normal(0.34, 0.155, count)
    pos = np.empty((count, 3))
    pos[:, :2] = edge[anchor] + normal[anchor] * rng.uniform(0.07, 0.56, (count, 1))
    pos[:, 2] = z + rng.normal(0.21, 0.155, count)
    vel = np.empty_like(pos)
    fine = rng.uniform(0, 1, count)
    scale = (5.25 + 2.38 * power) * rng.uniform(0.58, 1.25, fingers)[group]
    vel[:, 2] = scale * (0.60 + 0.56 * fine) + rng.normal(0, 0.40, count)
    out = rng.uniform(0.72, 2.5, fingers)[group] + rng.normal(0, 0.31, count)
    drift = spread * 0.61 + rng.normal(0, 0.82, count)
    vel[:, :2] = normal[anchor] * out[:, None] + tangent[anchor] * drift[:, None]
    # Fine droplets carry farther in the wind; dense clumps stay near the wall.
    vel[:, :2] += (fine * fine)[:, None] * (0.94, 0.56)
    radius = (0.016 + 0.084 * (1 - fine) ** 2) * rng.uniform(0.5, 1.45, count)
    # Larger, diffuse parcels of bubbly water cling to the foot of the jets.
    radius[::5] = rng.uniform(0.078, 0.226, len(radius[::5]))
    vel[::5, 2] *= 0.78
    vel[:, 2] = np.clip(vel[:, 2], 0, 8.15)
    duration = np.clip(2 * vel[:, 2] / 9.81 + 0.16, 0.20, 1.95)
    return start, pos, vel, radius, duration


def _mesh(count):
    faces = np.array(
        [(0, 2, 4), (2, 1, 4), (1, 3, 4), (3, 0, 4), (2, 0, 5), (1, 2, 5), (3, 1, 5), (0, 3, 5)],
        dtype=np.int32,
    )
    tris = faces + np.arange(count, dtype=np.int32)[:, None, None] * 6
    m = bpy.data.meshes.new("Spray • drifting salt foam")
    m.vertices.add(count * 6)
    m.loops.add(tris.size)
    m.polygons.add(count * 8)
    m.loops.foreach_set("vertex_index", tris.ravel())
    m.polygons.foreach_set("loop_start", np.arange(0, tris.size, 3, dtype=np.int32))
    m.polygons.foreach_set("use_smooth", np.ones(count * 8, dtype=bool))
    g = Shader("Backlit aerated water", (0.68, 0.80, 0.84), 0.31)
    g.set("IOR", 1.338)
    g.set("Emission Color", (0.42, 0.58, 0.68))
    g.set("Emission Strength", 0.109)
    m.materials.append(g.finish())
    mist = Shader("Aerated spindrift • breaking veils", (0.74, 0.83, 0.87), 0.55)
    mist.set("Emission Color", (0.41, 0.54, 0.62))
    mist.set("Emission Strength", 0.075)
    flow = mist.shift(mist.pos(), (0.66, 0.43, 0.61))
    pores = mist.noise(flow, 5.2, 3.7, 0.64, 0.55)
    face = mist.node("LayerWeight").outputs["Facing"]
    opacity = mist.mul(mist.range(pores, 0.35, 0.72, 0.035, 0.51), mist.range(face, 0, 0.84, 1.0, 0.04))
    mix = mist.node("MixShader")
    mist.feed(mix, 0, opacity)
    mist.feed(mix, 1, mist.node("BsdfTransparent").outputs[0])
    mist.feed(mix, 2, mist.bs.outputs[0])
    mist.feed(mist.out, "Surface", mix.outputs[0])
    m.materials.append(mist.finish())
    m.polygons.foreach_set("material_index", np.repeat((np.arange(count) % 5 == 0).astype("i"), 8))
    ob = link("Wind • wall spray", m)
    ob.visible_shadow = False
    return ob


def ice(sea, *, seed=1283):
    """Add stern and near-starboard spray, or return None for a calm interval.

    Build after carrier.build() in the same scene as the untransformed
    spectral ocean. Set the shot frame range and fps before calling.
    """
    scene = bpy.context.scene
    events, epoch, fps, edge, normal, tangent = _impacts(sea, scene)
    if not events:
        return None
    # Reuse slots only when all droplets from a previous burst have settled.
    # This keeps topology fixed for subframes without storing a mesh per frame.
    count = 875
    slots, bursts = [], []
    for event in events:
        arrays = _burst(event, seed, edge, normal, tangent, count)
        start, _, _, _, duration = arrays
        slot = next((i for i, end in enumerate(slots) if end + 0.22 < start.min()), len(slots))
        if slot == len(slots):
            slots.append(0)
        slots[slot] = (start + duration).max()
        bursts.append((start.min(), slots[slot], slot, arrays))

    obj = _mesh(count * len(slots))
    obj["bursts"] = len(bursts)
    xyz = np.zeros((len(slots), count, 6, 3), dtype=np.float32)
    shape = np.array(((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)))
    last = None

    def animate(sc, depsgraph=None):
        nonlocal last
        try:
            mesh = obj.data
        except ReferenceError:
            bpy.app.handlers.frame_change_pre.remove(animate)
            return
        now = epoch + (sc.frame_current_final - 1) / fps
        if now == last:
            return
        # Park each collapsed slot on location for the shutter handles
        # before and after its active span. Avoid streaks from the origin.
        xyz.fill(0)
        for lo, hi, slot, (start, pos, vel, radius, duration) in bursts:
            if not lo - 0.10 <= now <= hi + 0.10:
                continue
            t = np.clip(now - start, 0, duration)
            center = pos + vel * t[:, None]
            center[:, 2] -= 4.905 * t * t
            fade = np.minimum(1, np.minimum(t / 0.048, (duration - t) / 0.19))
            size = radius * fade * (1 - 0.39 * t / duration)
            block = xyz[slot]
            block[:] = center[:, None, :] + size[:, None, None] * shape
            elongation = size * (vel[:, 2] - 9.81 * t) * 0.125
            block[:, 4, 2] += abs(elongation)
            block[:, 5, 2] -= abs(elongation)
        mesh.vertices.foreach_set("co", xyz.ravel())
        mesh.update(calc_edges=last is None)
        last = now

    animate(scene)
    bpy.app.handlers.frame_change_pre.append(animate)
    return obj


def approach(amount=1.0, width=1.0, moving=False, *, spume=None, return_flow=None):
    """Add the short impacts during the two-second approach, using the swell clock."""
    from crest_marks import Crests

    crests = Crests(amount, width)
    # The thin mist and the dense droplets share a take and a clock.
    # Each effect registers its mesh for the native animation bake, even
    # when it has zero opacity during the sampling frames.
    layers = [(crests.obj, crests.update)]
    if spume is not None:
        layers.append(spume())
    if moving:
        source = next(h for h in bpy.app.handlers.frame_change_pre if hasattr(h, "swell"))
        _, surface, epoch = source.swell
        if abs(epoch - 3.2) > 0.001:
            raise ValueError("Retime the crest marks for this ocean take")
        surface.motion_meshes.extend(obj for obj, _ in layers)

        def update(scene, depsgraph=None):
            if source not in bpy.app.handlers.frame_change_pre:
                bpy.app.handlers.frame_change_pre.remove(update)
            elif not surface.prop_sample(scene):
                elapsed = (scene.frame_current_final - 1) * scene.render.fps_base / scene.render.fps
                for _, draw in layers:
                    draw(elapsed)
                if return_flow is not None:
                    return_flow(elapsed)

        bpy.app.handlers.frame_change_pre.append(update)
    return crests.obj
