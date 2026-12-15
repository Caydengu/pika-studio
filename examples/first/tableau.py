"""A four-second table model. Copy to episodes/newfilm/scenes/tableau.py."""

from math import cos, pi, sin
import bpy
from mathutils import Vector


def paint(label, rgb, sheen=0):
    mat = bpy.data.materials.new(label)
    mat.diffuse_color = (*rgb, 1)
    mat.metallic = sheen
    mat.roughness = 0.42
    return mat


def set_down(obj, parent, title, finish, radius=0.008):
    obj.parent = parent
    obj.name = title
    obj.data.materials.append(finish)
    if radius:
        fillet = obj.modifiers.new("Soft edge", "BEVEL")
        fillet.width, fillet.segments = radius, 3
        fillet.harden_normals = True
    return obj


def block(parent, name, center, size, finish, *, edge=0.008, slope=0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=center)
    box = bpy.context.object
    box.dimensions = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    box.rotation_euler.x = slope
    return set_down(box, parent, name, finish, edge)


def tower(x, y, dark, ivory, amber):
    bpy.ops.object.empty_add(location=(x, y, 0))
    root = bpy.context.object
    root.name = "Cape Hatteras · tower"

    def ring(title, bottom, top, z, height, finish, sides=48):
        bpy.ops.mesh.primitive_cone_add(
            vertices=sides, radius1=bottom, radius2=top, depth=height, location=(0, 0, z + height / 2)
        )
        set_down(bpy.context.object, root, title, finish)

    ring("Plinth", 0.46, 0.46, 0, 0.1, dark, 8)
    ring("Base", 0.396, 0.38, 0.10, 0.20, ivory, 8)
    ring("Lip", 0.385, 0.38, 0.3, 0.055, dark, 8)
    # Two dark ribbons twist with the taper. The bands share edges.
    n, rows = 64, 48
    vertices, faces = [], []
    for j in range(rows + 1):
        t = j / rows
        radius = 0.345 - 0.161 * t
        for i in range(n):
            a = (i / n + 0.54 * t) * 2 * pi
            vertices.append((radius * cos(a), radius * sin(a), 0.35 + 1.96 * t))
            if j < rows:
                k, following = j * n + i, j * n + (i + 1) % n
                faces.append((k, following, following + n, k + n))
    mesh = bpy.data.meshes.new("Helix")
    mesh.from_pydata(vertices, [], faces)
    mast = bpy.data.objects.new("Painted shaft", mesh)
    bpy.context.collection.objects.link(mast)
    set_down(mast, root, mast.name, dark, 0)
    mesh.materials.append(ivory)
    for face in mesh.polygons:
        face.use_smooth = True
        face.material_index = (face.index // (n // 4)) % 2
    ring("Cornice", 0.188, 0.25, 2.30, 0.1, dark)
    ring("Walkway", 0.275, 0.275, 2.4, 0.038, dark)
    ring("Lantern", 0.145, 0.145, 2.438, 0.23, amber, 12)
    for i in range(12):
        a = 2 * pi * i / 12
        block(
            root,
            "Mullion",
            (0.145 * cos(a), 0.145 * sin(a), 2.553),
            (0.014, 0.014, 0.23),
            dark,
            edge=0.002,
        )
    ring("Cap", 0.208, 0.035, 2.668, 0.14, dark, 12)
    ring("Finial", 0.035, 0.019, 2.808, 0.085, amber)


def quarters(dark, ivory, red, amber):
    bpy.ops.object.empty_add()
    root = bpy.context.object
    root.name = "Keeper’s quarters · move this"
    block(root, "Skid", (0, 0, 0.07), (1.05, 0.66, 0.07), amber)
    block(root, "House", (0, 0, 0.355), (0.93, 0.545, 0.50), ivory)
    for i in range(20):
        # Receding courses close off both gables.
        block(root, "Gable", (0, 0, 0.61 + i * 0.01), (0.91, 0.54 - i * 0.027, 0.012), ivory, edge=0.001)
    for sign in (-1, 1):
        block(root, "Roof", (0, sign * 0.17, 0.685), (1.035, 0.435, 0.051), red, slope=-sign * 0.625)
        for z in (0.244, 0.489):
            block(root, "Window", (sign * 0.316, -0.277, z), (0.106, 0.018, 0.144), dark, edge=0.004)
            block(
                root, "Sill", (sign * 0.316, -0.29, z - 0.077), (0.136, 0.04, 0.017), ivory, edge=0.003
            )
        block(root, "Chimney", (sign * 0.359, 0.045, 0.802), (0.092, 0.106, 0.246), red)
    block(root, "Door", (0, -0.277, 0.231), (0.142, 0.028, 0.25), dark)
    block(root, "Transom", (0, -0.277, 0.488), (0.106, 0.018, 0.144), dark)
    for frame, x in ((9, 0.34), (55, -0.82)):
        root.location = (x, -0.69, 0)
        root.keyframe_insert(data_path="location", frame=frame)


def build(shot_id):
    if shot_id != "first":
        raise ValueError("Stage the new shot in tableau.py")
    sc = bpy.context.scene
    dark = paint("Lampblack", (0.012, 0.02, 0.03))
    ivory = paint("Bone", (0.86, 0.80, 0.675))
    red = paint("Oxide", (0.60, 0.075, 0.028))
    amber = paint("Brass", (0.88, 0.46, 0.106), 0.72)
    slate = paint("Marine chart", (0.045, 0.118, 0.121))
    block(None, "Board", (0, 0, -0.075), (400, 400, 0.15), slate)
    for y in (-0.925, -0.455):
        block(None, "Route", (-0.23, y, 0.017), (3.42, 0.044, 0.034), amber, edge=0.005)
    tower(0.30, 0.48, dark, ivory, amber)
    quarters(dark, ivory, red, amber)

    sc.world = bpy.data.worlds.new("Window fill")
    sc.world.color = (0.38, 0.455, 0.595)
    bpy.ops.object.light_add(type="AREA", location=(-3, -1.5, 4.2))
    key = bpy.context.object
    key.name = "West window"
    key.data.energy, key.data.size, key.data.color = 480, 2.1, (1, 0.78, 0.55)
    key.rotation_euler = (Vector((0, 0, 1)) - key.location).to_track_quat("-Z", "Y").to_euler()
    bpy.ops.object.camera_add()
    sc.camera = cam = bpy.context.object
    cam.data.lens = 47.5
    cam.data.clip_end = 500
    for frame, pos in ((1, (3.2, -9, 4.8)), (sc.frame_end, (2.3, -8.3, 4.44))):
        cam.location = pos
        cam.rotation_euler = (
            (Vector((-0.09, 0, 0.54)) - cam.location).to_track_quat("-Z", "Y").to_euler()
        )
        cam.keyframe_insert(data_path="location", frame=frame)
        cam.keyframe_insert(data_path="rotation_euler", frame=frame)
