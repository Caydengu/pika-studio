"""Optional Blender 4.2 adapter for geometrically similar objects with fixed root scales.

Use in a new scene with the pilot's swell package. Local Y is forward, X across.
No existing episode imports this example.
"""

import math

import numpy as np


def dimensions(root, length, beam):
    for name, expected in (
        ("delta_scale", (1, 1, 1)),
        ("delta_location", (0, 0, 0)),
        ("delta_rotation_euler", (0, 0, 0)),
    ):
        if tuple(getattr(root, name)) != expected:
            raise ValueError("Apply delta transforms before fitting the waterline")
    if root.parent or root.rotation_mode != "XYZ" or root.constraints:
        raise ValueError("Use an unparented XYZ root without constraints")
    data = root.animation_data
    if data:
        if data.drivers or data.nla_tracks:
            raise ValueError("Check the root transform without drivers and NLA tracks")
        if data.action:
            if not hasattr(data.action, "fcurves"):
                raise ValueError("Check action compatibility with the Blender 4.2 example")
            if any(
                c.data_path in {"scale", "delta_scale", "delta_location", "delta_rotation_euler"}
                for c in data.action.fcurves
            ):
                raise ValueError("Use static scale and no keyed delta transforms")
    sx, sy, sz = root.scale
    if not all(math.isfinite(x) and x > 0 for x in (length, beam, sx, sy, sz, length * sy, beam * sx)):
        raise ValueError("Use positive finite dimensions")
    return length * sy, beam * sx


def check_surface(sea):
    """The original probe passes world XY directly to the local wave field."""
    identity = np.eye(4)
    if not (
        getattr(sea, "type", None) == "MESH"
        and sea.parent is None
        and not sea.constraints
        and not sea.modifiers
        and sea.animation_data is None
        and sea.data.animation_data is None
        and sea.data.shape_keys is None
        and all(
            np.allclose(np.asarray(m), identity, rtol=0, atol=1e-7)
            for m in (sea.matrix_basis, sea.matrix_world)
        )
    ):
        raise ValueError(
            "Use the live, untransformed sea mesh without parents, deformations or animation"
        )


def couple(sea, roots, *, length, beam, first=None, last=None, solver=None):
    """Run one legacy solve per distinct footprint and keep the caller's object order."""
    roots = list(roots)
    if not roots or len(set(roots)) != len(roots):
        raise ValueError("Use distinct roots")
    groups = {}
    for i, root in enumerate(roots):
        groups.setdefault(dimensions(root, length, beam), []).append(i)
    if solver is None:
        check_surface(sea)
        from swell.motion import _path, couple_ship
        import bpy

        scene = bpy.context.scene
        start = scene.frame_start if first is None else first
        end = scene.frame_end if last is None else last
        # Validate all channels before the first group touches a Blender action.
        for root in roots:
            _path(root, [start, end], start, end)
        solver = couple_ship
    keys = motion = None
    for (size, width), order in groups.items():
        frames, values = solver(
            sea, [roots[i] for i in order], length=size, beam=width, first=first, last=last
        )
        frames = np.asarray(frames)
        values = np.asarray(values)
        if (
            frames.ndim != 1
            or not frames.size
            or not np.isfinite(frames).all()
            or not np.all(np.diff(frames) > 0)
        ):
            raise ValueError("Expected a strictly increasing motion clock")
        if keys is None:
            keys = frames.copy()
            motion = np.empty((len(keys), len(roots), 3), dtype=float)
        elif not np.array_equal(keys, frames):
            raise ValueError("Inconsistent group clock")
        if values.shape != (len(keys), len(order), 3) or not np.isfinite(values).all():
            raise ValueError("Check motion values and object count")
        motion[:, order, :] = values
    return keys, motion
