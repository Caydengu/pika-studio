"""Window, ledger, watch and telephone. Build one practical set for four lenses.

The two object studies use millimetres, the camera and lights work in metres.
All motion is native. The hands keep time through the cuts.
"""

from math import pi, sin, radians

import bpy
from mathutils import Euler, Vector

from telephone import build_phone, off_hook, return_wheel
from timepiece import build_watch


def _m(v):
    return Vector(v) * 0.001


def _surface(name, a, b, scales, roughness, depth, grain, metal=0):
    """Pigment on a broad scale, fine grain in the reflection."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = (*b, 1)
    nodes = mat.node_tree.nodes
    link = mat.node_tree.links.new
    bs = nodes.get("Principled BSDF")
    bs.inputs["Metallic"].default_value = metal
    bs.inputs["Roughness"].default_value = roughness

    def node(kind, x, y):
        n = nodes.new("ShaderNode" + kind)
        n.location = (x, y)
        return n

    p = node("TexCoord", -1190, 20)
    shape = node("VectorMath", -965, 130)
    shape.operation = "MULTIPLY"
    shape.inputs[1].default_value = scales
    link(p.outputs["Object"], shape.inputs[0])
    field = node("TexNoise", -725, 280)
    field.inputs["Scale"].default_value = 1.0
    field.inputs["Detail"].default_value = 4.7
    field.inputs["Roughness"].default_value = 0.61
    field.inputs["Distortion"].default_value = 0.36
    link(shape.outputs[0], field.inputs["Vector"])
    value = node("ValToRGB", -421, 260)
    for key, x, rgb in zip(value.color_ramp.elements, (0.276, 0.685), (a, b)):
        key.position = x
        key.color = (*rgb, 1)
    link(field.outputs["Fac"], value.inputs[0])
    link(value.outputs[0], bs.inputs["Base Color"])
    relief = node("TexNoise", -719, -124)
    relief.inputs["Scale"].default_value = grain
    relief.inputs["Detail"].default_value = 3.25
    relief.inputs["Roughness"].default_value = 0.57
    link(p.outputs["Object"], relief.inputs["Vector"])
    bump = node("Bump", -364, -166)
    bump.inputs["Distance"].default_value = depth
    bump.inputs["Strength"].default_value = 0.58
    link(relief.outputs[0], bump.inputs["Height"])
    link(bump.outputs[0], bs.inputs["Normal"])
    return mat


def _block(name, pos, size, mat, r=0, yaw=0):
    # Mesh coordinates in mm, then a single uniform object scale. This
    # keeps the pore size independent of the dimensions of the block.
    bpy.ops.mesh.primitive_cube_add(size=1, location=_m(pos))
    o = bpy.context.object
    o.name = name
    for point in o.data.vertices:
        point.co = Vector([v * x for v, x in zip(point.co, size)])
    o.rotation_euler.z = radians(yaw)
    o.scale = (0.001,) * 3
    o.data.materials.append(mat)
    if r:
        edge = o.modifiers.new("Softened corners", "BEVEL")
        edge.width = r
        edge.segments = 4
        edge.harden_normals = True
    return o


def _table():
    walnut = _surface(
        "Oiled walnut",
        (0.022, 0.006, 0.002),
        (0.224, 0.078, 0.022),
        (0.008, 0.43, 0.37),
        0.333,
        0.00018,
        1.1,
    )
    pad = _surface(
        "Worn green skiver",
        (0.007, 0.023, 0.018),
        (0.029, 0.079, 0.061),
        (0.026, 0.035, 0.05),
        0.485,
        0.00037,
        2.9,
    )
    tan = _surface(
        "Ochre page edges",
        (0.219, 0.117, 0.044),
        (0.546, 0.365, 0.178),
        (0.067, 0.044, 3.65),
        0.62,
        0.00014,
        3.1,
    )
    vellum = _surface(
        "Cream laid stock",
        (0.433, 0.347, 0.221),
        (0.705, 0.622, 0.4),
        (0.18, 0.23, 0.31),
        0.74,
        0.00013,
        6.1,
    )
    thread = _surface(
        "Amber thread", (0.11, 0.052, 0.025), (0.323, 0.169, 0.061), (0.7, 0.7, 0.7), 0.53, 0.00011, 4.1
    )
    ink = _surface(
        "Faded blue rule",
        (0.047, 0.081, 0.086),
        (0.193, 0.196, 0.142),
        (0.26, 0.12, 0.2),
        0.61,
        0.00013,
        2.8,
    )
    _block("Desk", (0, -56, -25), (1395, 855, 50), walnut, 8)
    _block("Leather inlay", (-111, -186, 0.892), (298, 189, 1.82), pad, 0.83, -6)
    centre = Vector((-111, -186, 0))
    mat = Euler((0, 0, radians(-6))).to_matrix()
    for side in (-1, 1):
        for off in (0, 1.15):
            _block(
                "Blind rule",
                centre + mat @ Vector((side * (144 - off), 0, 1.83)),
                (0.23, 180, 0.08),
                thread,
                0.036,
                -6,
            )
            _block(
                "Blind rule",
                centre + mat @ Vector((0, side * (90 - off), 1.83)),
                (288, 0.23, 0.08),
                thread,
                0.036,
                -6,
            )
    # The visible page is unused. No miniature fake names or document text.
    _block("Ledger | cloth", (159, -210, 7.36), (172, 225, 14.7), pad, 2.7, 9)
    _block("Ledger | page block", (157, -210, 9.2), (168, 220, 14.6), tan, 1.27, 9)
    ledger = Vector((157, -210, 16.7))
    page = Euler((0, 0, radians(9))).to_matrix()
    _block("Ledger | top leaf", ledger, (167, 218, 0.398), vellum, 0.186, 9)
    for j in range(-10, 11):
        _block(
            "Ledger | blue rule",
            ledger + page @ Vector((0, j * 9, 0.202)),
            (155, 0.123, 0.012),
            ink,
            0,
            9,
        )
    for x in (-58, 46, 57, 68):
        _block("Ledger | margin", ledger + page @ Vector((x, 0, 0.202)), (0.189, 181, 0.012), ink, 0, 9)
    _block("Far wall", (0, 443, 283), (2000, 5, 1300), pad)
    _block("Window frame", (-478, 100, 322), (11, 35, 866), walnut, 1.1)
    for y in (-166, -43, 127, 287):
        _block("Sash bar", (-252, y, 169), (16, 23, 500), walnut, 1).visible_camera = False
    for z in (103, 248):
        _block("Cross bar", (-252, 0, z), (15, 760, 22), walnut, 1).visible_camera = False
    for x in range(-365, 380, 124):
        _block("Fluting", (x, 435, 250), (6, 14, 886), walnut, 1.9)


def _point(o, a, b):
    o.location = _m(a)
    o.rotation_euler = (_m(b) - o.location).to_track_quat("-Z", "Y").to_euler()


def _light(name, pos, target, size, power, colour):
    lamp = bpy.data.lights.new(name, "AREA")
    lamp.shape = "RECTANGLE"
    lamp.energy = power
    lamp.color = colour
    lamp.size, lamp.size_y = [x * 0.001 for x in size]
    ob = bpy.data.objects.new(name, lamp)
    bpy.context.scene.collection.objects.link(ob)
    _point(ob, pos, target)


def _light_set(sc):
    sc.world = bpy.data.worlds.new("Morning beyond the window")
    sc.world.color = (0.04, 0.061, 0.087)
    sc.view_settings.exposure = -1.19
    # Three panes with dark mullions. The silver case reflects the
    # division of the window even in the closest view.
    for i in range(-1, 2):
        _light(
            "West window",
            (-510, -109 + i * 145, 290),
            (-52, -146, 35),
            (134, 351),
            2.26,
            (0.8, 0.878, 1.0),
        )
    _light("Skylight", (260, 80, 333), (0, -50, 36), (175, 415), 2.42, (0.724, 0.847, 1))
    _light("Door left ajar", (48, -486, 121), (0, -26, 0), (93, 328), 1.18, (1, 0.756, 0.50))
    _light("Handset edge", (108, 70, 367), (0, 12, 95), (187, 34), 3.85, (0.84, 0.866, 1))
    _light("Low winter sun", (-461, 51, 296), (-8, -155, 12), (29, 33), 17.83, (1, 0.67, 0.38))


# Eye and point of interest, in mm. Keep one lens per move.
SHOTS = {
    "seconds": ((9, -226, 68), (-18, -222, 91), (-12.8, -174, 21.39), (-13.61, -173.6, 21.47), 69, 14.6),
    "rounds": ((50, -316, 146), (-43, -251, 242), (-9, -169, 17), (-8, -174, 19), 57, 9.8),
    "dial": ((-8, -220, 225), (174, -819, 371), (0, -45, 59), (7, -24, 54), 54, 4.74),
    "noon": ((-57, -319, 182), (-18, -202, 132), (-8, -166, 19), (-10.5, -175, 21), 53, 11.8),
}


def _camera(sc, kind):
    a, b, c, d, lens, aperture = SHOTS[kind]
    cam = bpy.data.cameras.new(kind)
    cam.lens = lens
    cam.sensor_fit = "VERTICAL"
    cam.sensor_height = 36
    cam.clip_start = 0.001
    cam.clip_end = 26
    cam.dof.use_dof = True
    cam.dof.aperture_fstop = aperture
    cam.dof.aperture_blades = 9
    eye = bpy.data.objects.new(kind, cam)
    sc.collection.objects.link(eye)
    sc.camera = eye
    for f in range(1, sc.frame_end + 1):
        u = (f - 1) / (sc.frame_end - 1)
        t = u + 0.323 * u * (1 - u) * (2 * u - 1)
        here = Vector(a).lerp(Vector(b), t) + Vector((0, -2.25, 4.02)) * sin(t * pi)
        there = Vector(c).lerp(Vector(d), t)
        _point(eye, here, there)
        eye.rotation_euler.z += radians(0.19) * sin(pi * t)
        eye.keyframe_insert(data_path="location", frame=f)
        eye.keyframe_insert(data_path="rotation_euler", frame=f)
        cam.dof.focus_distance = (_m(there) - eye.location).length
        cam.keyframe_insert(data_path="dof.focus_distance", frame=f)


def build(kind):
    sc = bpy.context.scene
    _table()
    phone = build_phone()
    if kind == "dial":
        off_hook()
        return_wheel(sc["beat_phone"], sc["beat_dial_stop"])
    phone.scale = (0.001,) * 3
    # The display's 11:59:49 origin puts noon eleven seconds later.
    time = sc["start_in_master"] / sc.render.fps + 11 - 361 / sc.render.fps
    watch = build_watch(sc.frame_end, sc.render.fps, time)
    watch.scale = (0.001,) * 3
    watch.rotation_euler.z = radians(-14)
    watch.location = _m((-8, -161, 1.81))
    _light_set(sc)
    _camera(sc, kind)
