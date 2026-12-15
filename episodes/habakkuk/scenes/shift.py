"""A baggage transfer just outside the starboard wingtip."""

from math import radians

import bpy
from mathutils import Vector


def _chock(cart):
    """The detached cart has its rear wheels wedged against deck roll."""
    from scenic import Batch

    wood = bpy.data.materials["Portage / Rough crosscut 1"]
    wedges = Batch()
    # The 236 mm tyres flatten about 5 mm under the load. The base of
    # each wooden wedge shares that offset so it sits on the deck.
    section = ((0.079, 0.005), (0.25, 0.005), (0.25, 0.116), (0.217, 0.116))
    faces = [(3, 2, 1, 0), (4, 5, 6, 7)]
    faces.extend((i, (i + 1) % 4, 4 + (i + 1) % 4, i + 4) for i in range(4))
    for wheel in cart.children:
        if "rolling_radius" not in wheel or wheel.location.y > 0:
            continue
        x, y, _ = wheel.location
        for sign in (-1, 1):
            pts = [(x + sign * dx, y + sign * dy, z) for dx in (-0.105, 0.105) for dy, z in section]
            wedges.add(pts, faces, wood)
    wedges.obj("Rear wheel chocks", 0.005).parent = cart


def refine():
    """Stage the two existing loops together, with the same marks across the cut."""
    scene = bpy.context.scene
    guide = scene.objects.get("Apron worker 03")
    fitter = scene.objects.get("Apron worker 05")
    name = "Waiting baggage"
    if not guide or not fitter or name in scene.objects:
        return
    from portage import build_cart

    cart = build_cart(name)
    cart.location = guide.location + Vector((1.60, 1.23, -0.005))
    cart.rotation_euler.z = radians(-24)
    _chock(cart)

    # Cross the lighter wet strip broadside. Keep the tool bag clear
    # of the back leg and the figure clear of the guide's shadow.
    fitter.location.xy = (18.02, -225.36)
    fitter.rotation_euler.z = radians(-40)
