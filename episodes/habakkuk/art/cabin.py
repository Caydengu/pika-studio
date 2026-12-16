"""Close view in the transport window. A fictional adult civilian pilot."""

import argparse
import json
import sys
from math import cos, sin, exp, pi, sqrt
from pathlib import Path

import bpy
import bmesh
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "studio"))
from still_cameras import TAG, _GUIDE, _METADATA, _check, _digest, _inspect, _paths, _switch, _camera


def pane_light(mesh, side, reflection):
    # The outer pane catches the broken sky. Reflection is evaluated
    # in the ray direction. Water residue follows the plane itself.
    old_index = mesh.materials.find("Transport • Cabin glass 0")
    _check(old_index >= 0, "Missing cabin glass")
    old = mesh.materials[old_index]
    pane = old.copy()
    pane.name = "Cabin | " + ("near pane" if side > 0 else "opposite pane")
    mesh.materials.append(pane)
    glass_id = len(mesh.materials) - 1
    touched = 0
    for p in mesh.polygons:
        if p.material_index == old_index and side * p.center.x > 0.7 and p.center.y > 6.44:
            p.material_index = glass_id
            touched += 1
    if touched != 84:
        raise ValueError("This is not the glass layout of the release airliner")
    tree = pane.node_tree

    def add(type, x, y):
        node = tree.nodes.new("ShaderNode" + type)
        node.location = (x, y)
        return node

    def calc(op, a, b, x, y):
        n = add("Math", x, y)
        n.operation = op
        for i, v in enumerate((a, b)):
            if isinstance(v, (float, int)):
                n.inputs[i].default_value = v
            else:
                tree.links.new(v, n.inputs[i])
        return n.outputs[0]

    tex = add("TexCoord", -1550, -360)
    channels = add("SeparateXYZ", -1300, -650)
    tree.links.new(tex.outputs["Object"], channels.inputs[0])
    slope = calc(
        "ADD",
        channels.outputs["Z"],
        calc("MULTIPLY", channels.outputs["Y"], -0.14, -1100, -645),
        -920,
        -645,
    )
    cloud = add("VectorMath", -1340, -375)
    cloud.operation = "MULTIPLY"
    tree.links.new(tex.outputs["Reflection"], cloud.inputs[0])
    cloud.inputs[1].default_value = (5.5, 7.5, 15.5) if side > 0 else (4, 6, 16)
    sky = add("TexNoise", -1100, -300)
    tree.links.new(cloud.outputs[0], sky.inputs[0])
    sky.inputs["Scale"].default_value = 1.6
    sky.inputs["Detail"].default_value = 5
    sky.inputs["Roughness"].default_value = 0.63
    sky.inputs["Distortion"].default_value = 0.48 if side > 0 else 0.38
    shape = add("MapRange", -825, -312)
    tree.links.new(sky.outputs[0], shape.inputs[0])
    for j, v in enumerate((0.27, 0.68, 0.1, 1.0) if side > 0 else (0.31, 0.63, 0.06, 1.0), 1):
        shape.inputs[j].default_value = v
    haze = add("MapRange", -690, -666)
    tree.links.new(slope, haze.inputs[0])
    for j, v in enumerate((-0.64, -0.18, 0.13, 1.0), 1):
        haze.inputs[j].default_value = v
    salt = add("TexNoise", -1200, -945)
    tree.links.new(tex.outputs["Object"], salt.inputs[0])
    salt.inputs["Scale"].default_value = 247.0
    salt.inputs["Detail"].default_value = 2.0
    spots = add("MapRange", -925, -975)
    tree.links.new(salt.outputs[0], spots.inputs[0])
    for j, v in enumerate((0.62, 0.765, 0.032, 0.52), 1):
        spots.inputs[j].default_value = v
    amount = calc("ADD", spots.outputs[0], shape.outputs[0], -440, -471)
    sun = calc("MULTIPLY", amount, haze.outputs[0], -330, -690)
    light = calc("MULTIPLY", sun, reflection, -126, -435)
    coat = tree.nodes.get("Principled BSDF")
    coat.inputs["Emission Color"].default_value = (0.55, 0.69, 0.82, 1)
    tree.links.new(light, coat.inputs["Emission Strength"])
    rough = calc("ADD", 0.047, calc("MULTIPLY", spots.outputs[0], 0.39, -621, -990), -372, -996)
    tree.links.new(rough, coat.inputs["Roughness"])


def run(scene, window, key=1.72, level=0.4, yaw=0.048, pitch=-0.15, reflection=0.61):
    scenes = Path(__file__).resolve().parents[1] / "scenes"
    if not scenes.is_dir():
        raise ValueError("Run this study from a complete Pika Studio checkout")
    sys.path.insert(0, str(scenes))
    from airliner import _Batch, _interp, _surface

    # Retain the original clothing, hands and seat. Make a fresh mesh even
    # when the artist linked the glazing into several parked transports.
    mesh = window.data.copy()
    verts = bmesh.new()
    verts.from_mesh(mesh)
    replace = {"Transport • Pilot warmth", "Transport • Pilot hair", "Transport • Earphones"}
    masks = {j for j, m in enumerate(mesh.materials) if m and m.name in replace}
    obsolete = {
        v for face in verts.faces if face.material_index in masks for v in face.verts if v.co.z > 0.435
    }
    if not obsolete:
        raise ValueError("Could not locate the original figure")
    bmesh.ops.delete(verts, geom=list(obsolete), context="VERTS")
    verts.to_mesh(mesh)
    verts.free()
    window.data = mesh
    pane_light(mesh, 1, reflection)
    pane_light(mesh, -1, 1.45)
    # Light the linen by bounce from the front windows.
    linen = _surface("Window shirt", (0.44, 0.357, 0.238), rough=0.78, grain=True)
    slot = mesh.materials.find("Transport • Pilot linen")
    _check(slot >= 0, "Missing cabin textile")
    mesh.materials[slot] = linen
    skin = _surface("Cheek", (0.415, 0.198, 0.115), rough=0.54, grain=True)
    lip = _surface("Lip", (0.306, 0.112, 0.08), rough=0.39)
    crease = _surface("Crease", (0.041, 0.011, 0.009), rough=0.65)
    dark = _surface("Pupil", (0.025, 0.016, 0.01), rough=0.19)
    lash = _surface("Brows", (0.036, 0.016, 0.009), rough=0.61)
    sclera = _surface("Eye in shade", (0.295, 0.253, 0.214), rough=0.24)
    hair = _surface("Crown", (0.033, 0.017, 0.011), rough=0.46)
    bakelite = _surface("Bakelite", (0.009, 0.009, 0.01), rough=0.32)
    leather = _surface("Ear pad", (0.043, 0.023, 0.013), rough=0.58)
    steel = _surface("Clip", (0.28, 0.215, 0.162), metal=0.78, rough=0.42)
    navy = _surface("Seat webbing", (0.028, 0.038, 0.044), rough=0.83)

    part = _Batch()
    head = Vector((-0.541, 6.956, 0.628))
    rot = Matrix.Rotation(yaw, 3, "Z") @ Matrix.Rotation(pitch, 3, "X")

    def pt(x, y, z):
        return head + rot @ (Vector((x, y, z)) * 0.001)

    def lens(c, r, mat, n=16):
        a, b, d = c
        u, v, w = r
        part.net(
            [
                [
                    pt(a + u * cos(t) * cos(q), b + v * sin(t) * cos(q), d + w * sin(q))
                    for t in [2 * pi * j / n for j in range(n)]
                ]
                for q in [-1.53 + 3.06 * i / 12 for i in range(13)]
            ],
            mat,
            caps=True,
        )

    def line(points, width, mat):
        part.pipe([pt(*p) for p in points], 0.001 * width, mat, 9)

    part.rod((-0.512, 6.926, 0.447), pt(0, -23, -22), 0.065, skin, 28, 0.056)

    # In millimetres. Across each horizontal contour, move the surface to
    # shape the brow, eye socket, cheekbone, bridge and lips on one skin.
    profile = [
        (-113, 8, 45, 69),
        (-110, 22, 22, 87),
        (-100, 38, -2, 99),
        (-93, 45, -18, 99),
        (-84, 53, -26, 95),
        (-78, 57, -34, 92),
        (-70, 60, -39, 94),
        (-66, 62, -42, 93),
        (-62, 63, -48, 95),
        (-49, 65, -61, 93),
        (-40, 68, -72, 93),
        (-23, 73, -86, 93),
        (-12, 76, -94, 95),
        (3, 76, -98, 93),
        (14, 76, -99, 96),
        (24, 76, -99, 98),
        (46, 75, -96, 96),
        (68, 73, -90, 89),
        (84, 65, -81, 76),
        (99, 52, -69, 54),
        (110, 32, -52, 32),
        (115, 16, -37, 13),
        (117, 5, -23, -10),
    ]

    def bell(x, w):
        return exp(-((x / w) ** 2))

    def face(t, z):
        w, back, front = _interp(profile, z)
        co, si = cos(t), sin(t)
        x = co * w
        y = (front + back) * 0.5 + si * (front - back) * 0.5
        if si > 0:
            a = abs(x)
            y += si * (
                10 * bell(a - 48, 23) * bell(z + 27, 39)
                - 4 * bell(a - 30, 17) * bell(z, 13)
                + 6 * bell(a - 31, 19) * bell(z - 16, 10)
                + 2.6 * bell(a - 18, 23) * bell(z + 59, 16)
                + bell(x, 11) * (12 * bell(z + 12, 26) + 15 * bell(z + 29, 11))
                + 7 * bell(a - 11, 7) * bell(z + 33, 8)
                + 2 * bell(x, 22) * bell(z + 66, 9)
            )
        return (x, y, z)

    rows = [[pt(*face(2 * pi * j / 100, z)) for j in range(100)] for z in range(-111, 118, 2)]
    part.net(rows, skin, caps=True)
    for s in (-1, 1):
        lens((s * 11, 102, -34), (8, 9, 6), skin)
        lens((s * 9, 108, -37), (4, 4, 2), crease)
        lens((s * 31, 79, 0), (13, 8, 5), sclera)
        lens((s * 29, 86, 0), (4, 2, 4), dark)
        line([(s * 17, 91, 2), (s * 27, 88, 4), (s * 34, 86, 5), (s * 43, 81, 2)], 2.1, lash)
        line(
            [(s * 12, 99, 14), (s * 22, 101, 16), (s * 34, 95, 17), (s * 42, 89, 15), (s * 50, 81, 10)],
            2.15,
            lash,
        )
        lens((s * 74, -10, -10), (10, 18, 31), skin)
    lens((0, 97, -61), (20, 5, 3), lip)
    lens((0, 97, -68), (20, 4, 3), lip)
    line([(-21, 94, -67), (-12, 98, -65), (0, 101, -64), (13, 98, -65), (21, 94, -67)], 1.25, crease)

    def crop(t, k):
        # Low at the nape, with a short side part and uneven temples.
        edge = (
            -61
            + 72 * (1 + sin(t)) ** 0.94
            + 9 * cos(3 * t + 0.6)
            - 9 * bell(cos(t) - 0.52, 0.17)
            - 12 * bell(cos(t) + 0.7, 0.19)
            + 1.8 * sin(t * 26)
        )
        z = edge + (117 - edge) * k
        x, y, z = face(t, z)
        amt = 0.9 + 4 * sin(0.5 * pi * k) ** 0.5 + 0.74 * sin(53 * t + 6 * k) * sin(pi * k)
        return (x + amt * cos(t), y + amt * sin(t), z + 8 * k + 9 * sin(t - 0.5) * sin(k * pi))

    part.net(
        [[pt(*crop(2 * pi * j / 128, k / 26)) for j in range(128)] for k in range(27)], hair, caps=True
    )
    for s in (-1, 1):
        line([(s * 78, 13, 25), (s * 76, 12, 0), (s * 75, 10, -9)], 7, hair)
        axis = (rot @ Vector((s, 0, 0))).normalized()
        centre = pt(0, -10, -7)
        for mat, profile_ring in (
            (leather, [(74, 28), (79, 38), (90, 40), (96, 37), (97, 33)]),
            (bakelite, [(94, 35), (99, 36), (105, 31), (108, 22), (109, 16)]),
            (steel, [(99, 36.5), (101, 36.6), (102, 34)]),
            (bakelite, [(108, 12), (111, 10), (112, 5)]),
        ):
            part.lathe(centre, axis, [(u * 0.001, v * 0.001) for u, v in profile_ring], mat, n=42)
        line([(s * 98, -32, -6), (s * 101, -20, 26), (s * 94, -13, 54), (s * 88, -14, 65)], 3.5, steel)
        line(
            [
                (s * 105, -14, -22),
                (s * 108, -15, -38),
                (s * 106, -12, -54),
                (s * 102, -4, -72),
                (s * 104, -3, -90),
                (s * 109, -11, -106),
                (s * 111, -20, -128),
                (s * 114, -28, -155),
                (s * 110, -26, -180),
                (s * 102, -18, -263),
            ],
            2.4,
            bakelite,
        )
    for side in (-7, 7):
        line(
            [(116 * cos(i * pi / 30), -14 + side, 12 + 126 * sin(i * pi / 30)) for i in range(31)],
            4.3,
            leather,
        )
    # A soft wool service cap with an upturned lacquered peak.
    cap = _surface("Wool crown", (0.045, 0.046, 0.041), rough=0.71, grain=True)
    band = _surface("Crown band", (0.013, 0.015, 0.018), rough=0.62)
    peak = _surface("Peak", (0.009, 0.009, 0.011), rough=0.29)
    brass = _surface("Warm piping", (0.28, 0.155, 0.043), metal=0.7, rough=0.46)

    def ring(z, w, d, m=0, taper=0):
        return [
            pt(w * cos(t), m + d * sin(t), z + taper * sin(t) + 0.6 * cos(3 * t + 0.5))
            for t in [2 * pi * j / 80 for j in range(80)]
        ]

    part.net([ring(55, 86, 103, -4, 19), ring(79, 88, 110, -4, 25)], band, caps=True)
    part.net(
        [
            ring(77, 86, 108, -4, 24),
            ring(96, 104, 127, 4, 25),
            ring(106, 112, 127, 3, 23),
            ring(116, 108, 119, 0, 21),
            ring(123, 72, 85, -1, 9),
            ring(125, 18, 28, -2, 4),
        ],
        cap,
        caps=True,
    )
    line(
        [(87 * cos(t), -5 + 105 * sin(t), 61 + 17 * sin(t)) for t in [pi * i / 48 for i in range(49)]],
        1.8,
        brass,
    )
    for s in (-1, 1):
        lens((s * 86, 15, 61), (4, 7, 7), brass)
    rows = []
    for i in range(10):
        u = i / 9
        rows.append(
            [
                pt(
                    86 * cos(t),
                    17 + (86 + 47 * u) * sin(t),
                    53 + (21 - 9 * u) * sin(t) - 9 * u + 4 * sin(3 * t),
                )
                for t in [pi * j / 50 for j in range(51)]
            ]
        )
    part.net(rows, peak, wrap=False)
    line(
        [
            (86 * cos(t), 17 + 133 * sin(t), 44 + 12 * sin(t) + 4 * sin(3 * t))
            for t in [pi * j / 50 for j in range(51)]
        ],
        2,
        peak,
    )
    # Collar, shoulder seam and a small dark fold below the collar.
    for s in (-1, 1):
        part.pipe(
            [
                (-0.51 + s * x, y, z)
                for x, y, z in (
                    (0.083, 6.953, 0.512),
                    (0.079, 7.008, 0.5),
                    (0.06, 7.055, 0.48),
                    (0.016, 7.083, 0.414),
                )
            ],
            0.006,
            linen,
        )
        part.pipe(
            [
                (-0.51 + s * x, y, z)
                for x, y, z in (
                    (0.13, 6.874, 0.391),
                    (0.127, 6.924, 0.465),
                    (0.117, 6.988, 0.47),
                    (0.1, 7.054, 0.436),
                    (0.075, 7.087, 0.369),
                    (0.051, 7.096, 0.298),
                    (0.058, 7.099, 0.182),
                )
            ],
            0.018,
            navy,
        )
    # The collar turns over. Its edge sits higher under the near ear.
    collar = []
    for i in range(6):
        row = []
        for j in range(26):
            a = -1.42 + 2.8 * j / 25
            k = i / 5
            z = 0.49 + 0.035 * k + 0.016 * cos(a + 0.44) - 0.03 * max(0, -a) ** 3 - 0.005 * cos(4 * a)
            row.append(
                Vector((-0.519 - (0.099 - 0.012 * k) * cos(a), 6.963 - (0.087 + 0.006 * k) * sin(a), z))
            )
        collar.append(row)
    part.net(collar, linen, wrap=False)
    part.pipe(collar[-1], 0.0021, linen)
    # Upholstered backrest, cloth folds on the nearest sleeve.
    pad = _surface("Pressed hide", (0.059, 0.037, 0.021), rough=0.5)
    seam = _surface("Cuff", (0.28, 0.214, 0.148), rough=0.74)
    piping = _surface("Piping", (0.097, 0.063, 0.043), rough=0.51)
    smooth = []
    for k in range(36):
        z = 0.095 + 0.503 * k / 35
        w = 0.246 - 0.023 * k / 35 - 0.026 * max(0, 1 - ((z - 0.598) / 0.055) ** 2)
        edge = 6.835 - 0.155 * z
        row = []
        for i in range(54):
            t = 2 * pi * i / 54
            x = cos(t)
            y = sin(t)
            centre = -0.477 + w * (1 if x >= 0 else -1) * abs(x) ** 0.44
            contact = 0.083 - 0.012 * exp(-(((z - 0.413) / 0.066) ** 2))
            row.append(Vector((centre, edge + contact * (1 if y >= 0 else -1) * abs(y) ** 0.45, z)))
        smooth.append(row)
    part.net(smooth, pad, caps=True)
    part.pipe([r[21] for r in smooth], 0.0035, piping)
    part.pipe(smooth[-1], 0.003, piping, loop=True)
    # Sleeve over the shoulder, with compression where the forearm bends.
    folds = []
    for k in range(45):
        t = k / 44
        row = []
        vol = sqrt(max(0.017, 1 - max(0, (t - 0.69) / 0.316) ** 2))
        for i in range(48):
            a = 2 * pi * i / 48
            ripple = 0.005 * cos(32 * t + 2.09 * sin(a)) * exp(
                -(((t - 0.28) / 0.27) ** 2)
            ) + 0.004 * sin(38 * t + 3 * cos(a) + 1.1 * sin(a)) * exp(-(((t - 0.49) / 0.32) ** 2))
            radius = vol * (0.070 + 0.008 * t + ripple)
            row.append(
                Vector(
                    (
                        -0.725 + 0.044 * t + radius * cos(a),
                        7.086 - 0.158 * t + radius * sin(a),
                        0.193 + 0.26 * t + 0.013 * cos(a) + 0.005 * sin(a),
                    )
                )
            )
        folds.append(row)
    part.net(folds, linen, caps=True)
    part.pipe([r[19] for r in folds], 0.0026, seam)
    part.pipe(folds[8], 0.0036, seam, loop=True)
    part.pipe(
        [
            (-0.66, 6.833, 0.387),
            (-0.689, 6.889, 0.442),
            (-0.681, 6.933, 0.46),
            (-0.664, 6.977, 0.467),
            (-0.636, 7.04, 0.453),
            (-0.617, 7.076, 0.422),
            (-0.586, 7.089, 0.353),
        ],
        0.011,
        navy,
    )
    for z in (0.335, 0.381):
        part.rod((-0.6, 7.08, z), (-0.623, 7.08, z + 0.008), 0.005, steel)
    body = part.publish("Civilian flight crew | profile", window, Matrix.Identity(3), Vector((0, 0, 0)))
    body.data.validate()
    body.data.update()

    def source(name, at, power, diameter, rgb):
        emitter = bpy.data.lights.new(name, "AREA")
        emitter.shape = "DISK"
        emitter.size = diameter
        emitter.energy = power
        emitter.color = rgb
        lamp = bpy.data.objects.new(name, emitter)
        scene.collection.objects.link(lamp)
        lamp.parent = window
        lamp.location = Vector(at)
        lamp.rotation_euler = (head - lamp.location).to_track_quat("-Z", "Y").to_euler()

    source("Light over the nose", (-0.709, 7.342, 0.758), key, 0.29, (1, 0.73, 0.51))
    source("Side pane", (-0.79, 6.863, 0.748), level, 0.41, (0.64, 0.81, 1))
    return body


GUIDE = """Last light through glass
Pika Studio  /  Project Habakkuk

The man and the aircraft are fictional civilian figures in an imagined scene.
This study isolates a single print camera from the carrier file. It has its own
glazing, sky reflections and close figure. The pose is built for this view.

F12 draws the full 3840 × 2160 frame. Use 25 percent for a proof.
Try selecting Civilian flight crew | profile or the two area lights
parented to Dawn transport • Glazing and details. To see the cabin up
close, use a render border around the left forward side window.
"""


def read_back(scene):
    _check(len(bpy.data.scenes) == 1 and scene.get("pika_cabin_study"), "Use the cabin print scene")
    _check(bpy.data.texts[_GUIDE].as_string().strip() == GUIDE.strip(), "Unexpected guide")
    _check(
        (scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage)
        == (3840, 2160, 100),
        "Print resolution",
    )
    _check(
        scene.render.image_settings.color_depth == "16"
        and scene.frame_end == 1
        and not scene.render.use_border,
        "Print format",
    )
    info = json.loads(scene["pika_cabin_study"])
    _check(len(scene.objects) == info["objects"], "Changed studio")
    for key in ("Light over the nose", "Side pane"):
        light = scene.objects.get(key)
        _check(
            light
            and light.type == "LIGHT"
            and light.data.type == "AREA"
            and light.parent == scene.objects[info["window"]],
            "Missing window lighting",
        )
    for field in ("body", "window"):
        ob = scene.objects[info[field]]
        _check(
            [len(ob.data.vertices), len(ob.data.polygons)] == info[field + "_size"], "Geometry changed"
        )
    _check(scene.objects[info["body"]].parent == scene.objects[info["window"]], "Missing figure")
    _check(
        scene.camera.name == info["camera"]["name"]
        and abs(scene.camera.data.lens - info["camera"]["lens"]) < 0.001,
        "Print camera changed",
    )
    _check(all(t.packed_files for t in bpy.data.images if t.source == "FILE"), "Unpacked image")
    return info


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    source = args.source.resolve(strict=True)
    before = _digest(source)

    def open_safe(path):
        _check(
            "FINISHED" in bpy.ops.wm.open_mainfile(filepath=str(path), use_scripts=False, load_ui=True),
            "Unable to open file",
        )

    open_safe(source)
    if not args.out:
        print("CABIN", json.dumps(read_back(bpy.context.scene), sort_keys=True))
        return
    out = args.out.absolute()
    _check(
        out.suffix == ".blend" and not out.exists() and not out.is_symlink(),
        "Choose a new .blend destination",
    )
    _inspect()
    (sc,) = (s for s in bpy.data.scenes if s.get("print_camera") == "aircraft")
    _switch(sc)
    o = sc.objects["Dawn transport • Glazing and details"]
    body = run(sc, o)
    for s in list(bpy.data.scenes):
        if s != sc:
            bpy.data.scenes.remove(s)
    for key in (TAG, _METADATA, "print_camera"):
        del sc[key]
    sc.name = "Pilot · Last light"
    _switch(sc)
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"
    sc.render.image_settings.color_depth = "16"
    sc.render.use_border = False
    sc.cycles.device = "CPU"
    sc.cycles.denoiser = "OPENIMAGEDENOISE"
    sc.cycles.denoising_use_gpu = False
    guide = bpy.data.texts[_GUIDE]
    guide.clear()
    guide.write(GUIDE)
    _paths()
    info = dict(
        source_sha256=before,
        script_sha256=_digest(Path(__file__)),
        objects=len(sc.objects),
        camera=_camera(sc),
        body=body.name,
        window=o.name,
    )
    for field, ob in (("body", body), ("window", o)):
        info[field + "_size"] = [len(ob.data.vertices), len(ob.data.polygons)]
    sc["pika_cabin_study"] = json.dumps(info, sort_keys=True)
    read_back(sc)
    out.parent.mkdir(parents=True, exist_ok=True)
    bpy.context.preferences.filepaths.save_version = 0
    _check(
        "FINISHED"
        in bpy.ops.wm.save_as_mainfile(filepath=str(out), compress=True, relative_remap=False),
        "Unable to save",
    )
    open_safe(out)
    checked = read_back(bpy.context.scene)
    _check(checked == info and _digest(source) == before, "Source or packed model changed")
    print("CABIN", json.dumps(checked, sort_keys=True))


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1 :])
