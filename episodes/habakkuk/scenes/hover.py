"""Extend the dive at rest with live motion in five layers of silt."""

from math import sin

import bpy

import wreck


def build(shot):
    if shot != "linger":
        raise ValueError(shot)
    sc = bpy.context.scene
    count = sc.frame_end
    sc.frame_end = 115
    wreck.build("wreck")
    sc.frame_set(115)
    # The camera and torch have already stopped. Keep the focus and beam
    # evaluated at the end of their move even when the shot clock restarts.
    for ob in sc.objects:
        ob.animation_data_clear()
        if ob.type in {"LIGHT", "CAMERA"}:
            ob.data.animation_data_clear()
    sc.frame_end = count
    for layer in range(5):
        suffix = f".{layer:03d}" if layer else ""
        grains = bpy.data.objects["Suspended rock flour" + suffix]
        for f in range(count + 2):
            t = 1 + f / 114
            grains.location = (
                t * (0.041 + 0.024 * layer) + 0.011 * sin(t * 4.2 + layer),
                -0.036 * t,
                -t * (0.049 + 0.016 * layer),
            )
            grains.keyframe_insert("location", frame=f)
    sc.frame_set(1)
