"""The released approach and the adjacent cut to deck height.

Retain the steeper camera as an alternate in the artist file. Contact water
and surface scale are shot-specific. The two crew actions share one clock.
"""

from math import pi, radians, sin
import bpy
import ocean
from scenic import V, dolly


def approach(scene):
    path, looks, bank = [], [], []
    last = scene.frame_end - 1
    for frame in range(scene.frame_end):
        t = frame / last
        h = sin(pi * t)
        eye = V((73, -550, 193)).lerp(V((26, -481, 110)), t)
        aim = V((-2, -156, 12)).lerp(V((0.4, -201, 16)), t)
        path.append(eye + V((1.7, -0.83, 1.14)) * h)
        looks.append(aim + V((0.07, -1.66, 2.5)) * h)
        bank.append(radians(-0.5 + 1.95 * t + 0.421 * h + 0.046 * sin(4.65 * pi * t)))
    return dolly(
        "Atlantic | lower approach", path, looks, 38.84, 5.6, bank=bank, offset=(-0.022, -0.132)
    )


def build(kind):
    import shift

    scene = bpy.context.scene
    ocean.proposal(scene, kind)
    shift.refine()
    if kind == "threshold":
        import floe
        import offing

        approach(scene)
        floe.refine()
        offing.fog(671, 693, 1.23)
        offing.wind(1.18, 1.115)
        if ocean.sea_backend() == "swell":
            import spindrift

            spindrift.approach(0.89, 1.27, moving=True)
            for obj in scene.objects:
                if obj.name.startswith("Wind | crest flags"):
                    obj.hide_render = True
        scene.view_settings.exposure = -0.15
    elif kind == "island":
        import glaze

        glaze.refine()
