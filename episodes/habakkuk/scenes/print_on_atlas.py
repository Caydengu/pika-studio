"""A facsimile on an illustrative atlas. No generative extension or moving ships.

The photograph retains the full width of the published scan. A caption strip
in the copy sits outside the emulsion. Curvature and lighting belong to a
newly modelled print, not the archival exposure.
"""

import json
from pathlib import Path
from math import cos, sin, radians

import bpy
from chart import ART, paper_shader, mesh, cutout, simple, key, point, lamp, add
from ledger import surface

FILE = Path(__file__).resolve().parents[1] / "assets" / "atlantic" / "G2411_troopship_convoy_1942.jpg"


def print_stock():
    image = bpy.data.images.load(str(FILE), check_existing=True)
    if tuple(image.size) != (740, 505):
        raise ValueError("Wrong photograph")
    paper = surface(
        "Print • satin baryta",
        (0.79, 0.756, 0.692),
        (0.865, 0.842, 0.789),
        grain=45,
        rough=0.53,
        bump=0.0027,
    )
    emulsion = surface("80-G-2411 • photograph", (0.8, 0.8, 0.8), rough=0.463, bump=0.0013)
    g = emulsion.node_tree
    io = g.nodes.new("ShaderNodeTexImage")
    io.image = image
    io.extension = "EXTEND"
    io.interpolation = "Cubic"
    io.label = "U.S. National Archives • 80-G-2411"
    p = g.nodes["Principled BSDF"]
    p.inputs["Specular IOR Level"].default_value = 0.29
    g.links.new(io.outputs["Color"], p.inputs["Base Color"])
    return paper, emulsion


def mount():
    paper, emulsion = print_stock()
    # One mesh for both the white margin and the print, including the curled
    # corners. Coordinates are in chart units. No synthetic pixels on the scan.
    w = 2.67
    h = w * 484 / 740
    margin = 0.058
    nx = 96
    ny = 66
    xs = [-margin / w] + [i / nx for i in range(nx + 1)] + [1 + margin / w]
    ys = [-margin / h] + [j / ny for j in range(ny + 1)] + [1 + margin / h]
    vertices = []
    faces = []
    uv = []
    photos = []
    for j, v in enumerate(ys):
        for i, u in enumerate(xs):
            curl = 0.031 * ((1 - u) ** 11 + 1.65 * u**14) * (0.26 + (v - 0.42) ** 2)
            crown = 0.079 * (max(0, 1 - u) ** 8 * max(0, v) ** 3.8)
            lift = 0.012 * (1 - v) ** 7 + 0.022 * v**11 + 0.0024 * sin(u * 11 - v * 7)
            vertices.append(((u - 0.5) * w, (v - 0.5) * h, 0.0102 + curl + crown + lift))
            uv.append((u, v * 484 / 505))
            if i and j:
                q = len(vertices) - 1
                faces.append((q - len(xs) - 1, q - len(xs), q, q - 1))
                photos.append(int(1 < i < len(xs) - 1 and 1 < j < len(ys) - 1))
    obj = mesh("Archive print • February 1942", vertices, faces, [paper, emulsion])
    ob = obj.data
    layer = ob.uv_layers.new(name="Print coordinates")
    for loop in ob.loops:
        layer.data[loop.index].uv = uv[loop.vertex_index]
    for face, slot in zip(ob.polygons, photos):
        face.material_index = slot
        face.use_smooth = True
    obj.rotation_euler.z = radians(5.7)
    obj.location.y = -0.12
    obj.modifiers.new("Baryta paper", "SOLIDIFY").thickness = 0.0052
    return obj


def build(shot_id):
    if shot_id != "brooklyn":
        raise ValueError(shot_id)
    sc = bpy.context.scene
    sc["source"] = "U.S. National Archives 80-G-2411 • official U.S. Navy photograph • February 1942"
    sc["intent"] = "The print, lighting and setting are an illustration. The photograph is archival."
    sc.world = bpy.data.worlds.new("Winter window")
    sc.world.color = (0.074, 0.086, 0.096)
    mesh(
        "Ocean • engraved linen",
        [(-6, -7, 0), (6, -7, 0), (6, 10, 0), (-6, 10, 0)],
        [(0, 1, 2, 3)],
        [paper_shader(False)],
    )
    cutout(
        "Land • azimuthal projection",
        json.loads((ART / "coast.json").read_text()),
        0.0023,
        [paper_shader(True), simple("Cut edge", (0.2, 0.082, 0.026), 0.22, 0.48)],
    )
    mount()
    lamp(
        "Western window",
        (-3.28, 1.132, 2.98),
        (0, -0.08, 0),
        259,
        (1.0, 0.779, 0.632),
        0.754,
        "RECTANGLE",
    )
    bpy.data.lights["Western window"].size_y = 2.51
    lamp("Cool side • daylight", (3.04, 2.48, 3.84), (0, -0.31, 0), 103, (0.475, 0.71, 1.0), 2.39)
    fill = lamp("Roof light", (1.57, -1.89, 3.78), (0, -0.23, 0.08), 59, (1.0, 0.939, 0.86), 1.89)
    fill.data.spread = radians(81)
    data = bpy.data.cameras.new("60 mm • silver")
    cam = sc.camera = add("Push past the coast", data)
    data.lens = 60
    data.sensor_fit = "HORIZONTAL"
    data.sensor_width = 24
    data.dof.use_dof = True
    data.dof.aperture_blades = 9
    for f, width, x, y, angle, yaw, roll, stop in [
        (-8, 3.67, 0.035, -0.627, 24, -11, -1.5, 0.287),
        (9, 3.26, 0.008, -0.491, 21, -8, -1.0, 0.385),
        (32, 2.91, -0.014, -0.362, 17, -4, 0.14, 0.512),
        (45, 2.71, -0.056, -0.301, 15, -1, 0.27, 0.568),
        (64, 2.19, -0.122, -0.243, 12, 2, 0.72, 0.64),
    ]:
        a = radians(angle)
        b = radians(yaw)
        d = width * data.lens / data.sensor_width
        cam.location = (x + d * sin(a) * sin(b), y - d * sin(a) * cos(b), 0.019 + d * cos(a))
        point(cam, (x, y, 0.019), radians(roll))
        cam.keyframe_insert(data_path="location", frame=f)
        cam.keyframe_insert(data_path="rotation_euler", frame=f)
        key(data.dof, "focus_distance", f, d + (-0.32 - y) * sin(a))
        key(data.dof, "aperture_fstop", f, stop)
    sc.frame_set(1)
