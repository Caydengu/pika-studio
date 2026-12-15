"""The same two working figures, luggage and passenger aircraft in both opening shots."""

from math import radians

import cabin_wear
import directed_pose
import wave_sampling
import luggage
import surface_wear
import wardrobe


def refine(scene):
    """Run after shift.refine has blocked the cart and the people beside it."""
    scene.objects["Apron worker 03"].rotation_euler.z = radians(106)
    wardrobe.refine()
    luggage.refine()
    cabin_wear.refine()
    surface_wear.refine()
    directed_pose.refine(scene)


def build(kind):
    """Carry the marks through the side view in the next shot."""
    import bpy
    import island_view

    island_view.build(kind)
    if kind == "island":
        refine(bpy.context.scene)
        wave_sampling.sample(bpy.context.scene, kind)
