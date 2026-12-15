"""A visual answer to the first Atlantic chart. The plane reaches the ship.

Deliberately schematic. The chart expresses a change of circumstance,
without identifying a particular convoy, aircraft or historical track.
"""

from math import radians, sin, cos

import bpy
from chart import build as atlas
from chart import key, point, simple, cutout


def build(shot_id):
    if shot_id != "reach":
        raise ValueError("Use the reach pickup")
    atlas("chart")
    scene = bpy.context.scene
    # The second piece and its relief belong only to the first chart.
    other = bpy.data.objects["East • ivory token"]
    for obj in [other, *other.children_recursive]:
        obj.hide_render = True
        obj.hide_viewport = True
    ship = bpy.data.objects["Convoy • pewter miniature"]
    ship.rotation_euler = (0, 0, 0.137)
    for f, x in [(-10, -0.282), (66, 0.389)]:
        key(ship, "location", f, (x, -0.32 + x * 0.137, 0.003))
    plane = bpy.data.objects["West • ivory token"]
    plane.animation_data_clear()
    # A small band of the red enamel on the plane that follows.
    red = simple("Tail • ember", (0.485, 0.035, 0.016), 0.21, 0.31)
    for side in [-1, 1]:
        border = [(0.048, 0.419), (0.192, 0.419), (0.181, 0.452), (0.052, 0.452)]
        part = cutout("Paint • tip", [[(x, side * y) for x, y in border]], 0.00065, [red, red])
        part.parent = plane
        part.location.z = 0.03542
    for f, x, y, yaw, h, bank in [
        (-6, -1.898, -0.163, 9, 0.144, 0.002),
        (8, -1.338, -0.069, 9, 0.15, 0.005),
        (24, -0.691, 0.092, 12, 0.192, 0.115),
        (35, -0.236, 0.158, 7, 0.194, -0.036),
        (46, 0.225, 0.223, 10, 0.166, -0.016),
        (61, 0.866, 0.432, 30, 0.15, 0.006),
    ]:
        key(plane, "location", f, (x, y, h))
        key(plane, "rotation_euler", f, (bank, 0.009, radians(yaw)))
    cam = scene.camera
    data = cam.data
    cam.animation_data_clear()
    data.animation_data_clear()
    for f, width, angle, yaw, roll, x, y, z, stop in [
        (-8, 5.52, 32, -4, -3, -0.12, -0.660, 0.0, 0.213),
        (11, 4.51, 27, 2, 2, -0.045, -0.568, 0.03, 0.224),
        (28, 3.35, 22, 3, 3, -0.060, -0.284, 0.063, 0.286),
        (42, 2.37, 21, 5, 4, 0.09, -0.044, 0.092, 0.462),
        (59, 1.343, 25, 5, -2, 0.704, 0.284, 0.137, 0.811),
    ]:
        inc = radians(angle)
        az = radians(yaw)
        distance = width * data.lens / data.sensor_width
        cam.location = (
            x + distance * sin(inc) * sin(az),
            y - distance * sin(inc) * cos(az),
            z + distance * cos(inc),
        )
        point(cam, (x, y, z), radians(roll))
        cam.keyframe_insert(data_path="location", frame=f)
        cam.keyframe_insert(data_path="rotation_euler", frame=f)
        key(data.dof, "focus_distance", f, distance + (-0.075 - y) * sin(inc) - 0.027)
        key(data.dof, "aperture_fstop", f, stop)
    scene.frame_set(1)
