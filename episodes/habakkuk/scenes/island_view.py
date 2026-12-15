"""Follow a worker and the propeller farther into the first crest.

Keep the proposed design, wave simulation and established eyeline. The flight
starts with the lower framing and flattens as the camera approaches the wall.
"""

import bpy
import framing
from mathutils import Euler, Vector
from scenic import move, linear


def build(kind):
    framing.build(kind)
    if kind != "island":
        return
    # Distant water loses contrast against the air at the lower angle.
    import offing

    offing.fog(284, 582, 1.19)
    sc = bpy.context.scene
    cam = sc.camera
    frames = range(1, sc.frame_end + 1)
    channels = cam.animation_data.action.fcurves
    distance = cam.data.animation_data.action.fcurves.find("dof.focus_distance")
    poses, views, focus = [], [], []

    def value(prop, frame):
        return [channels.find(prop, index=i).evaluate(frame) for i in range(3)]

    for f in frames:
        point = Vector(value("location", f))
        q = Euler(value("rotation_euler", f)).to_quaternion()
        forward = q @ Vector((0, 0, -1))
        subject = point + forward * distance.evaluate(f)
        t = max(0, (f - 27) / (sc.frame_end - 27))
        up = t * t * (2 - t)
        point.z += 7.1 * up
        ray = subject - point
        pose = forward.rotation_difference(ray.normalized()) @ q
        poses.append(point)
        views.append(pose.to_euler("XYZ", views[-1]) if views else pose.to_euler("XYZ"))
        focus.append(ray.length)

    move(cam, "location", poses)
    move(cam, "rotation_euler", views)
    for f, d in zip(frames, focus):
        cam.data.dof.focus_distance = d
        cam.data.dof.keyframe_insert("focus_distance", frame=f)
    linear(cam.data)
