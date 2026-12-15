"""Art-directed ship response to the rendered ocean, inspired by Kevin Ngo's
case study (00:48–01:16), https://x.com/kevin_t_ngo/status/2132492085748265166 .
The fit estimates an average waterplane. It does not simulate hull dynamics.
"""

import math

import numpy as np


def _footprint(length, beam):
    # Approximate the steamer's loaded waterplane, narrower at the raked stem
    # and counter stern. Each transverse row represents its share of area.
    stations = np.linspace(-0.91, 0.94, 25)
    radius = (
        0.5
        * beam
        * np.interp(stations, [-1, -0.88, -0.72, 0.43, 0.66, 0.84, 1], [0, 0.77, 0.98, 1, 0.91, 0.56, 0])
    )
    x = (radius[:, None] * np.linspace(-0.875, 0.875, 7)).ravel()
    y = np.repeat(stations * (0.5 * length), 7)
    weights = np.repeat(radius, 7)
    # For an XYZ Euler root, pitch around local +X lifts the bow and
    # positive roll around local +Y lowers the starboard side.
    basis = np.column_stack((np.ones_like(x), y, -x))
    fit = np.linalg.solve((basis.T * weights) @ basis, basis.T * weights)
    return np.column_stack((x, y)), fit


def _curve(root, path, index):
    data = root.animation_data
    if data and data.action:
        return data.action.fcurves.find(path, index=index)
    return None


_CHANNELS = (("location", 2), ("rotation_euler", 0), ("rotation_euler", 1))


def _path(root, frames, first, last):
    if root.parent or root.rotation_mode != "XYZ" or root.constraints:
        raise ValueError("Use an unparented XYZ ship root without constraints")
    if root.animation_data and (root.animation_data.drivers or root.animation_data.nla_tracks):
        raise ValueError("Use ordinary location and yaw keys for the ship root")
    if root.animation_data and root.animation_data.action and root.animation_data.action.users > 1:
        raise ValueError("Each ship needs its own animation action")
    for path, index in _CHANNELS:
        curve = _curve(root, path, index)
        if curve:
            if (
                curve.modifiers
                or curve.sampled_points
                or any(
                    max(abs(k.co.y), abs(k.handle_left.y), abs(k.handle_right.y)) > 1e-6
                    for k in curve.keyframe_points
                )
            ):
                raise ValueError("Ship heave and tilt must be unanimated before coupling")
        elif abs(getattr(root, path)[index]) > 1e-6:
            raise ValueError("Ship waterline must start at Z=0 with zero tilt")

    def channel(path, index):
        curve = _curve(root, path, index)
        if not curve:
            return np.full(len(frames), getattr(root, path)[index])
        # Extend the authored approach velocity through the filter handles
        # instead of stopping a moving ship just outside the camera interval.
        left = curve.evaluate(first)
        right = curve.evaluate(last)
        incoming = curve.evaluate(first + 1) - left
        outgoing = right - curve.evaluate(last - 1)
        return np.array(
            [
                left + (f - first) * incoming
                if f < first
                else right + (f - last) * outgoing
                if f > last
                else curve.evaluate(f)
                for f in frames
            ]
        )

    return np.column_stack(
        (channel("location", 0), channel("location", 1), channel("rotation_euler", 2))
    )


def _response(raw, dt, pad):
    # A broader kernel and longer lag in roll suggest a heavy loaded hull.
    # These response times are artistic controls, not calibrated coefficients.
    shifts = np.arange(-pad, pad + 1) * dt
    out = np.empty((len(raw) - 2 * pad, raw.shape[1], 3))
    for axis, (width, lag, gain) in enumerate(
        ((0.31, 0.20, 0.95), (0.38, 0.23, 0.94), (0.56, 0.34, 0.73))
    ):
        kernel = np.exp(-0.5 * ((shifts - lag) / width) ** 2)
        kernel *= gain / kernel.sum()
        for ship in range(raw.shape[1]):
            out[:, ship, axis] = np.convolve(raw[:, ship, axis], kernel, mode="valid")
    return out


def couple_ship(sea, ship, *, first=None, last=None, length=110.0, beam=15.0):
    """Bake heave, pitch and roll onto one ship root or a list of like ships.

    Call after build_sea and keying each unparented ship's XY and Z yaw.
    Local +Y is forward. Z=0 is the loaded waterline. Only the three initially
    flat channels are replaced. Use the same time range for ships sharing a
    solve. The saved Blender action plays without the wave solver. Returns the
    key frames and [frame, ship, (heave m, pitch rad, roll rad)] values.
    """
    import bpy

    scene = bpy.context.scene
    first = scene.frame_start if first is None else int(first)
    last = scene.frame_end if last is None else int(last)
    roots = list(ship) if isinstance(ship, (list, tuple)) else [ship]
    if not roots or len(set(roots)) != len(roots) or first > last:
        raise ValueError("Expected distinct ship roots and an ordered frame range")
    if not all(math.isfinite(a) and a > 0 for a in (length, beam)):
        raise ValueError("Ship dimensions must be positive")
    context = next(
        (
            h.swell
            for h in bpy.app.handlers.frame_change_pre
            if hasattr(h, "swell") and h.swell[0] == sea
        ),
        None,
    )
    if context is None:
        raise ValueError("Couple ships in the process that constructed this spectral ocean")
    _, surface, start_time = context
    fps = scene.render.fps / scene.render.fps_base
    step = max(1, round(fps / 5))
    dt = step / fps
    pad = math.ceil(2.2 / dt)
    frames = np.arange(first - (pad + 1) * step, last + (pad + 2) * step, step)
    paths = np.stack([_path(root, frames, first, last) for root in roots], axis=1)
    points, fit = _footprint(length, beam)
    raw = np.empty_like(paths)
    for i, frame in enumerate(frames):
        x, y, yaw = paths[i].T
        c, s = np.cos(yaw), np.sin(yaw)
        rotation = np.stack([c, s, -s, c], axis=-1).reshape(-1, 2, 2)
        probes = (points @ rotation) + paths[i, :, None, :2]
        z = surface.probe(start_time + (frame - 1) / fps, probes)
        raw[i] = z.reshape(len(roots), -1) @ fit.T
    motion = _response(raw, dt, pad)
    keys = frames[pad:-pad]
    for j, root in enumerate(roots):
        for axis, (path, index) in enumerate(_CHANNELS):
            curve = _curve(root, path, index)
            if curve:
                curve.keyframe_points.clear()
            else:
                root.keyframe_insert(data_path=path, index=index, frame=first)
                curve = _curve(root, path, index)
                curve.keyframe_points.clear()
            curve.keyframe_points.add(len(keys))
            for point, f, v in zip(curve.keyframe_points, keys, motion[:, j, axis]):
                point.co = float(f), float(v)
                point.interpolation = "BEZIER"
                point.handle_left_type = point.handle_right_type = "AUTO_CLAMPED"
            curve.update()
            getattr(root, path)[index] = curve.evaluate(scene.frame_current_final)
    bpy.context.view_layer.update()
    return keys, motion
