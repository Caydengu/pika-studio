"""Displace short bow waves and convey longer, lower-contrast wake shapes as one mesh field.

A per-vessel copy of a detailed bump graph exhausts Cycles shader registers. Calculate
the large features once per source mesh instead. Bind to the same frame update as
the spectral displacement. All trajectories use the animation's own subframe clock.
"""

import bpy
import numpy as np


def ship_wakes(sea, ships):
    source = next(
        h for h in bpy.app.handlers.frame_change_pre if hasattr(h, "swell") and h.swell[0] == sea
    )
    _, surface, t0 = source.swell
    vessels = []
    for ship in ships:
        data = ship.animation_data.action.fcurves
        vessels.append(
            (
                data.find("location", index=0),
                data.find("location", index=1),
                ship.rotation_euler.z,
                ship.scale.x,
            )
        )
    last = None

    def update(scene, depsgraph=None):
        nonlocal last
        if source not in bpy.app.handlers.frame_change_pre:
            bpy.app.handlers.frame_change_pre.remove(update)
            return
        f = scene.frame_current_final
        if f == last:
            return
        last = f
        xyz = surface.xyz
        points = xyz[:, :2]
        heights = xyz[:, 2].copy()
        foam = surface.foam.copy()
        for k, (cx, cy, angle, scale) in enumerate(vessels):
            ox, oy = cx.evaluate(f), cy.evaluate(f)
            # Small patches keep the cost proportional to the affected water area.
            low = (points[:, 1] > oy - 415.0 * scale) & (points[:, 1] < oy + 69.0 * scale)
            rows = np.flatnonzero(low & (np.abs(points[:, 0] - ox) < 135.0 * scale))
            if not len(rows):
                continue
            xp, yp = (points[rows].T - np.array([[ox], [oy]], dtype="f")) / scale
            a, b = np.cos(angle), np.sin(angle)
            x = np.abs(xp * a + yp * b)
            y = yp * a - xp * b
            aft = 54.0 - y
            behind = aft - 105.0
            s = t0 + (f - 1) * scene.render.fps_base / scene.render.fps
            edge = 2.48 + np.minimum(np.maximum(aft, 0), 16) * 0.327 + aft * 0.137
            jitter = np.sin(y * 0.29 + s * 1.34 + 1.46 * k) * 0.71 + np.sin(y * 0.071 + s * 0.91) * 2.41
            dst = x - edge - jitter * 0.51
            width = 1.85 + np.maximum(aft, 0) * 0.042
            reach = (
                np.clip((aft + 4.0) / 13.0, 0, 1)
                * np.exp(-np.maximum(aft - 12.0, 0) * 0.0101)
                * np.clip((443.0 - aft) / 119.0, 0.0, 1.0)
            )
            shoulders = np.exp(-np.square(dst / width)) * reach
            far = np.exp(-np.square((dst + 6.3) / width)) * reach
            high = 0.65 * shoulders - 0.14 * far
            heights[rows] += high * scale
            stern = np.maximum(0.0, behind)
            v = np.exp(-np.square((x + jitter) / (5.95 + stern * 0.031)))
            lace = np.exp(-np.square((x - 4.6 - stern * 0.061 + jitter) / (4.37 + stern * 0.019)))
            wash = np.clip((behind + 11.0) / 14.0, 0.0, 1.0) * np.clip(
                (352.0 - behind) / 213.0, 0.0, 1.0
            )
            strength = np.maximum(shoulders * 0.79, (v * 0.84 + lace * 0.43) * wash)
            foam[rows] = np.maximum(foam[rows], strength)
        co = xyz.copy()
        co[:, 2] = heights
        sea.data.vertices.foreach_set("co", co.ravel())
        sea.data.attributes["foam"].data.foreach_set("value", foam)
        sea.data.update()

    update(bpy.context.scene)
    bpy.app.handlers.frame_change_pre.append(update)
