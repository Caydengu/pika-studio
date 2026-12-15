"""An illustrative Atlantic. All coordinates of the aircraft, light and ink are compositional.
The relief is cut from a contemporary Natural Earth base. No historical ranges are drawn.
"""

import json
from math import cos, pi, radians, sin
from pathlib import Path

import bpy
from mathutils import Vector as V

ART = Path(__file__).with_name("chart_art")


def add(name, data):
    o = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(o)
    return o


def key(obj, path, frame, value):
    setattr(obj, path, value)
    obj.keyframe_insert(data_path=path, frame=frame)


def paper_shader(island):
    mat = bpy.data.materials.new("Vellum • land" if island else "Prussian blue • open water")
    mat.use_nodes = True
    g = mat.node_tree
    p = g.nodes.get("Principled BSDF")
    p.location = (820, 200)
    g.nodes.get("Material Output").location = (1180, 200)

    def make(typ, x, y, label):
        n = g.nodes.new("ShaderNode" + typ)
        n.location = (x, y)
        n.label = label
        return n

    def connect(a, b):
        g.links.new(a, b)

    q = make("TexCoord", -1300, 350, "Chart paper")
    mapping = make("Mapping", -1030, 350, "Same print on both layers")
    mapping.inputs["Location"].default_value = (0.5, 7 / 17, 0)
    mapping.inputs["Scale"].default_value = (1 / 12, 1 / 17, 1)
    connect(q.outputs["Object"], mapping.inputs["Vector"])

    def tex(name, y):
        n = make("TexImage", -740, y, name)
        n.image = bpy.data.images.load(str(ART / (name + ".png")), check_existing=True)
        n.image.colorspace_settings.name = "Non-Color"
        connect(mapping.outputs[0], n.inputs[0])
        return n.outputs[0]

    pigment = tex("land" if island else "sea", 610)
    tooth = tex("paper", 255)
    ink = make("ValToRGB", -398, 595, "Land • relief" if island else "Ink density")
    ink.width = 260
    if island:
        stops = [
            (0.0, (0.05, 0.04, 0.02)),
            (0.36, (0.185, 0.116, 0.05)),
            (0.73, (0.505, 0.387, 0.239)),
            (1.0, (0.796, 0.682, 0.50)),
        ]
    else:
        stops = [
            (0, (0.002, 0.008, 0.016)),
            (0.15, (0.006, 0.019, 0.027)),
            (0.34, (0.021, 0.062, 0.078)),
            (0.78, (0.173, 0.292, 0.283)),
            (1, (0.48, 0.48, 0.38)),
        ]
    ramp = ink.color_ramp
    ramp.elements.remove(ramp.elements[1])
    for i, (x, v) in enumerate(stops):
        e = ramp.elements.new(x) if i else ramp.elements[0]
        e.position = x
        e.color = (*v, 1)
    connect(pigment, ink.inputs[0])
    rgb = ink.outputs[0]
    bump = make("Bump", 370, 80, "Linen tooth")
    bump.inputs["Strength"].default_value = 0.33
    bump.inputs["Distance"].default_value = 0.0029
    if not island:
        coords = make("Mapping", -1040, -88, "Close engraving plate")
        coords.inputs["Location"].default_value = (0.5, 0.584, 0)
        coords.inputs["Scale"].default_value = (0.478, 0.478, 1)
        connect(q.outputs["Object"], coords.inputs[0])
        print_node = make("TexImage", -730, -119, "Sea • cut strokes")
        print_node.image = bpy.data.images.load(str(ART / "engraving.png"), check_existing=True)
        print_node.image.colorspace_settings.name = "Non-Color"
        print_node.extension = "CLIP"
        connect(coords.outputs[0], print_node.inputs[0])
        strokes = make("MixRGB", 130, 558, "Silver • worn troughs")
        connect(print_node.outputs[0], strokes.inputs[0])
        connect(rgb, strokes.inputs[1])
        strokes.inputs[2].default_value = (0.041, 0.115, 0.163, 1.0)
        rgb = strokes.outputs[0]
        relief_bump = make("Bump", -214, -163, "Press • shallow relief")
        relief_bump.invert = True
        relief_bump.inputs["Strength"].default_value = 0.58
        relief_bump.inputs["Distance"].default_value = 0.00077
        connect(print_node.outputs[0], relief_bump.inputs["Height"])
        connect(relief_bump.outputs[0], bump.inputs["Normal"])
    connect(tooth, bump.inputs["Height"])
    connect(bump.outputs[0], p.inputs["Normal"])
    connect(rgb, p.inputs["Base Color"])
    p.inputs["Roughness"].default_value = 0.55 if island else 0.6
    p.inputs["Specular IOR Level"].default_value = 0.19
    return mat


def simple(name, color, metal, rough):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    shader = mat.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = (*color, 1)
    shader.inputs["Metallic"].default_value = metal
    shader.inputs["Roughness"].default_value = rough
    # Uneven surface under a polish, most visible in the first closeup.
    if name.startswith(("Hull", "Deck", "Ivory", "Funnel", "Bridge", "Coaming", "Tarnished")):
        tree = mat.node_tree
        n = tree.nodes.new("ShaderNodeTexNoise")
        n.location = (-880, 230)
        n.label = "Casting grain"
        n.inputs["Scale"].default_value = 138 if not name.startswith("Ivory") else 244
        n.inputs["Detail"].default_value = 2.0
        bump = tree.nodes.new("ShaderNodeBump")
        bump.location = (-520, -120)
        bump.inputs["Distance"].default_value = 0.00038
        bump.inputs["Strength"].default_value = 0.22
        tree.links.new(n.outputs[0], bump.inputs["Height"])
        tree.links.new(bump.outputs[0], shader.inputs["Normal"])
        sat = tree.nodes.new("ShaderNodeMapRange")
        sat.location = (-520, 240)
        sat.label = "Uneven polish"
        sat.inputs[3].default_value = rough * 0.53
        sat.inputs[4].default_value = rough * 1.52
        tree.links.new(n.outputs[0], sat.inputs[0])
        tree.links.new(sat.outputs[0], shader.inputs["Roughness"])
    return mat


def mesh(name, points, faces, mats):
    geo = bpy.data.meshes.new(name)
    geo.from_pydata(points, [], faces)
    geo.update()
    for mat in mats:
        geo.materials.append(mat)
    return add(name, geo)


def cutout(name, rings, z, materials):
    v, f, idx = [], [], []
    for ring in rings:
        n = len(ring)
        a = len(v)
        if sum(x * q - y * p for (x, y), (p, q) in zip(ring, ring[1:] + ring[:1])) < 0:
            ring = ring[::-1]
        v.extend((x, y, z) for x, y in ring)
        f.append(tuple(range(a, a + n)))
        idx.append(0)
        if len(materials) > 1:
            v.extend((x, y, 0.0) for x, y in ring)
            for i in range(n):
                j = (i + 1) % n
                f.append((a + i, a + i + n, a + j + n, a + j))
                idx.append(1)
            f.append(tuple(reversed(range(a + n, a + 2 * n))))
            idx.append(1)
    obj = mesh(name, v, f, materials)
    obj.data.polygons.foreach_set("material_index", idx)
    return obj


def token(side, ivory, trim):
    # Original die-cut glyph • a rounded toy with an oversized wing.
    half = [
        (0.435, 0),
        (0.421, 0.036),
        (0.396, 0.054),
        (0.35, 0.063),
        (0.236, 0.063),
        (0.19, 0.435),
        (0.166, 0.488),
        (0.127, 0.51),
        (0.081, 0.51),
        (0.057, 0.493),
        (-0.021, 0.061),
        (-0.292, 0.031),
        (-0.359, 0.184),
        (-0.426, 0.17),
        (-0.402, 0.018),
        (-0.426, 0),
    ]
    ring = half + [(x, -y) for x, y in half[-2:0:-1]]
    name = "West • ivory token" if side == -1 else "East • ivory token"
    token = cutout(name, [ring], 0.035, [ivory, trim])
    b = token.modifiers.new("Pressed edge", "BEVEL")
    b.width = 0.008
    b.segments = 3
    b.harden_normals = True
    token.modifiers.new("Polished facets", "WEIGHTED_NORMAL")

    # Small curved enamel windscreen and a pressed brass inner wing.
    # Raised centre and faceted canopy in translucent-looking enamel.
    def form(name, profiles, m):
        pts = []
        faces = []
        for i, (x, w, h) in enumerate(profiles):
            for k in range(13):
                a = pi * k / 12
                pts.append((x, w * cos(a), 0.034 + h * sin(a)))
                if k and i:
                    t = i * 13 + k
                    faces.append((t - 14, t - 13, t, t - 1))
        c = mesh(name, pts, faces, [m])
        c.parent = token
        for face in c.data.polygons:
            face.use_smooth = True

    form(
        "Ridge • ceramic",
        [
            (-0.41, 0.002, 0.006),
            (-0.278, 0.023, 0.018),
            (0.015, 0.055, 0.043),
            (0.247, 0.06, 0.057),
            (0.34, 0.051, 0.049),
            (0.405, 0.034, 0.029),
            (0.43, 0.004, 0.003),
        ],
        ivory,
    )
    form(
        "Windshield • gold leaf",
        [
            (0.23, 0.032, 0.062),
            (0.252, 0.038, 0.073),
            (0.275, 0.038, 0.073),
            (0.323, 0.027, 0.052),
        ],
        trim,
    )
    for t in [-1, 1]:
        for d, w in [(0.129, 0.006), (0.239, 0.006), (0.338, 0.005), (0.414, 0.029)]:
            x0 = -0.016 + 0.178 * (d - 0.054)
            x1 = 0.227 - 0.113 * (d - 0.054)
            tip = [(x1, t * d), (x1, t * (d + w)), (x0, t * (d + w)), (x0, t * d)]
            c = cutout("Wing • rolled trim", [tip], 0.0018, [trim])
            c.parent = token
            c.location.z = 0.0351
        tip = [(0.011, t * 0.074), (0.082, t * 0.479), (0.09, t * 0.479), (0.02, t * 0.074)]
        c = cutout("Wing • inlaid seam", [tip], 0.0014, [trim])
        c.parent = token
        c.location.z = 0.035
    token.scale = (0.787,) * 3
    for f, d, rise, bank in [
        (1, 1.89, 0, 0),
        (20, 1.65, 0, 0),
        (41, 1.025, 0.047, 0.042),
        (48, 0.958, 0.051, 0.038),
        (67, 0.97, 0.046, 0.02),
    ]:
        h = 0.118 + rise
        key(token, "location", f, (side * d, side * d * 0.137 - 0.186, h))
        key(token, "rotation_euler", f, (bank * side, 0.012, pi * (side > 0) + 0.137))
    return token


def point(obj, at, roll=0):
    obj.rotation_euler = ((V(at) - obj.location).to_track_quat("-Z", "Y")).to_euler()
    obj.rotation_euler.rotate_axis("Z", roll)


def lamp(name, xyz, at, power, color, size, shape="DISK"):
    data = bpy.data.lights.new(name, "AREA")
    obj = add(name, data)
    obj.location = xyz
    point(obj, at)
    data.energy = power
    data.color = color
    data.shape = shape
    data.size = size
    return obj


def ship():
    # Hand-made pewter miniature. A visual echo of the outgoing steamer.
    root = add("Convoy • pewter miniature", None)
    root.empty_display_type = "PLAIN_AXES"
    root.empty_display_size = 0.09
    root.scale = (0.6,) * 3
    root.location = (0, -0.186, 0.003)
    root.rotation_euler.z = radians(-42)
    nickel = simple("Hull • burnished nickel", (0.27, 0.3, 0.31), 0.69, 0.38)
    cream = simple("Bridge • cream lacquer", (0.642, 0.573, 0.45), 0.18, 0.31)
    brass = simple("Coaming • brass", (0.483, 0.238, 0.077), 0.71, 0.27)
    red = simple("Funnel • oxblood", (0.53, 0.052, 0.013), 0.23, 0.39)
    black = simple("Windows • charcoal black", (0.012, 0.023, 0.025), 0.21, 0.36)
    deck = simple("Deck • stained oak", (0.174, 0.067, 0.028), 0.17, 0.41)

    def bevel(obj, r):
        obj.parent = root
        if r:
            mod = obj.modifiers.new("Rounded edge", "BEVEL")
            mod.segments = 3
            mod.width = r
            mod.harden_normals = True
            obj.modifiers.new("Polish", "WEIGHTED_NORMAL")
        return obj

    def box(name, x, y, z, dx, dy, dz, m, r=0.002):
        obj = cutout(
            name,
            [[(-dx / 2, -dy / 2), (dx / 2, -dy / 2), (dx / 2, dy / 2), (-dx / 2, dy / 2)]],
            dz,
            [m, m],
        )
        obj.location = (x, y, z)
        return bevel(obj, r)

    def pin(name, x, y, z, radius, height, m, count=24):
        ring = [
            (radius * cos(2 * pi * i / count), radius * sin(2 * pi * i / count)) for i in range(count)
        ]
        obj = cutout(name, [ring], height, [m, m])
        obj.location = (x, y, z)
        return bevel(obj, min(0.0012, radius * 0.285, height * 0.4))

    side = [
        (-0.5, 0),
        (-0.497, 0.023),
        (-0.487, 0.047),
        (-0.46, 0.06),
        (-0.36, 0.071),
        (-0.29, 0.073),
        (0.29, 0.073),
        (0.338, 0.071),
        (0.392, 0.062),
        (0.432, 0.048),
        (0.471, 0.026),
        (0.5, 0),
    ]
    outline = side + [(x, -y) for x, y in side[-2:0:-1]]

    def layer(name, scale, z, dz, m, r=0.002):
        obj = cutout(name, [[(x * scale, y * scale) for x, y in outline]], dz, [m, m])
        obj.location.z = z
        return bevel(obj, r)

    layer("Keel • dark lacquer", 0.97, 0, 0.011, black)
    layer("Hull", 1, 0.009, 0.058, nickel, 0.005)
    layer("Gunwale • polished brass", 1.003, 0.065, 0.005, brass)
    layer("Sheer • narrow ivory stripe", 1.001, 0.051, 0.0038, cream, 0.001)
    layer("Deck", 0.988, 0.069, 0.003, deck, 0.001)
    # Tiny clearances and an ivory lip frame the dark varnished deck.
    for sign in [-1, 1]:
        box("Bulwark", -0.02, sign * 0.068, 0.071, 0.66, 0.004, 0.008, cream, 0.001)
    for k in range(-4, 5):
        box("Plank", 0, k * 0.0125, 0.072, 0.775, 0.0005, 0.0005, brass, 0.0001)
    for x in [-0.358, -0.235, 0.194, 0.318]:
        box("Raised hatch", x, 0, 0.072, 0.096, 0.086, 0.014, brass)
        box("Cover", x, 0, 0.086, 0.09, 0.078, 0.004, deck, 0.001)
        for h in [-0.025, 0.025]:
            box("Hatch band", x + h, 0, 0.09, 0.003, 0.078, 0.0015, brass, 0.0005)
    box("Engine house", -0.015, 0, 0.072, 0.272, 0.117, 0.043, cream)
    box("Shade", -0.021, 0, 0.115, 0.276, 0.125, 0.004, brass, 0.0013)
    box("Wheelhouse", 0.07, 0, 0.118, 0.085, 0.102, 0.033, cream)
    box("Windows", 0.07, 0, 0.151, 0.082, 0.101, 0.013, black, 0.0016)
    box("Roof", 0.07, 0, 0.164, 0.092, 0.123, 0.006, cream)
    for sign in [-1, 1]:
        for x in [
            -0.127,
            -0.105,
            -0.083,
            -0.061,
            -0.039,
            -0.017,
            0.005,
            0.027,
            0.049,
            0.071,
            0.093,
        ]:
            box("Port", x, 0.0585 * sign, 0.093, 0.009, 0.001, 0.01, black, 0.0004)
        for x in [-0.07, 0.005]:
            box("Lifeboat", x, 0.046 * sign, 0.121, 0.065, 0.022, 0.017, cream, 0.008)
        for x in [-0.455, -0.413, 0.414]:
            pin("Bollard", x, 0.028 * sign, 0.072, 0.005, 0.012, brass)
            pin("Head", x, 0.028 * sign, 0.083, 0.006, 0.004, brass)
        for x in [0.052, 0.071, 0.09]:
            box("Mullion", x, 0.051 * sign, 0.15, 0.004, 0.004, 0.016, cream, 0.001)
    pin("Funnel foot", -0.043, 0, 0.119, 0.034, 0.014, brass)
    pin("Funnel", -0.043, 0, 0.131, 0.030, 0.065, red)
    pin("Funnel band", -0.043, 0, 0.193, 0.031, 0.007, cream)
    pin("Funnel cap", -0.043, 0, 0.2, 0.0315, 0.022, black)
    pin("Funnel rim", -0.043, 0, 0.221, 0.032, 0.003, brass)
    pin("Funnel mouth", -0.043, 0, 0.224, 0.027, 0.0004, black)
    for i in range(-13, 14):
        for sign in [-1, 1]:
            pin("Stanchion", i * 0.0225, sign * 0.068, 0.074, 0.001, 0.009, brass, 8)
    for sign in [-1, 1]:
        box("Top rail", 0.0, sign * 0.068, 0.082, 0.592, 0.0017, 0.0018, brass, 0.0005)
    for x in [-0.298, 0.257]:
        pin("Heel", x, 0, 0.072, 0.012, 0.021, black)
        pin("Mast", x, 0, 0.088, 0.0038, 0.172, brass)
        pin("Finial", x, 0, 0.26, 0.005, 0.005, cream)
        box("Spar", x, 0, 0.222, 0.005, 0.086, 0.005, brass, 0.001)
        for sign in [-1, 1]:
            spar = pin("Boom", x, 0, 0.095, 0.0026, 0.125, brass)
            spar.rotation_euler.y = radians(62 * sign)

    def line(name, a, b, r, m):
        a = V(a)
        b = V(b)
        o = pin(name, *a, r, (b - a).length, m, 10)
        o.rotation_euler = (b - a).to_track_quat("Z", "Y").to_euler()
        return o

    # Fine wire stays, brass hinges, projecting vents and a pinstripe around the boot.
    for mast in [-0.298, 0.257]:
        pos = 1 if mast > 0 else -1
        line("Forestay", (mast, 0, 0.252), (0.464 * pos, 0, 0.078), 0.0012, black)
        line("Stainless rigging", (mast, 0, 0.25), (0.14 * pos, 0, 0.106), 0.00088, black)
        for side in [-1, 1]:
            line(
                "Backstay",
                (mast, 0, 0.222),
                (mast - 0.071 * pos, 0.064 * side, 0.081),
                0.00065,
                black,
            )
            line("Runner", (mast, 0, 0.205), (mast + 0.108 * side, 0, 0.154), 0.00074, brass)
            line("Span", (mast, 0, 0.255), (mast, 0.043 * side, 0.225), 0.0009, brass)
    for x in [-0.357, -0.235, 0.194, 0.318]:
        for side in [-1, 1]:
            box("Hinge", x, side * 0.037, 0.091, 0.016, 0.004, 0.003, black, 0.00055)
    for side in [-1, 1]:
        for x in [-0.105, 0.012]:
            pin("Vent", x, 0.023 * side, 0.12, 0.007, 0.038, brass)
            pin("Bonnet", x, 0.023 * side, 0.157, 0.009, 0.005, cream)
        for x in [-0.276, -0.254, -0.232, -0.211, 0.216, 0.238, 0.260, 0.282]:
            line("Ox eye", (x, 0.071 * side, 0.042), (x, 0.074 * side, 0.042), 0.004, brass)
            line("Glass", (x, 0.074 * side, 0.042), (x, 0.0745 * side, 0.042), 0.0027, black)
        for x in [-0.08, 0.005]:
            box("Boat cover", x, 0.046 * side, 0.138, 0.056, 0.016, 0.003, deck, 0.0014)
        for k in range(3):
            box(
                "Wheelhouse light",
                0.111,
                k * 0.012 * side,
                0.156,
                0.0025,
                0.0025,
                0.012,
                cream,
                0.0006,
            )
    box("Bridge brow", 0.073, 0, 0.17, 0.043, 0.079, 0.004, brass, 0.0014)
    box("Sky light", 0.073, 0, 0.174, 0.039, 0.075, 0.002, deck, 0.0007)
    for k in range(-3, 4):
        box("Sky light divider", 0.073, k * 0.01, 0.176, 0.039, 0.001, 0.002, brass, 0.0003)
    box("Forward hatch", 0.416, 0, 0.073, 0.06, 0.039, 0.012, cream, 0.0025)
    box("Forward roof", 0.416, 0, 0.085, 0.063, 0.044, 0.004, brass, 0.0015)
    box("Stern locker", -0.44, 0, 0.073, 0.052, 0.045, 0.023, cream, 0.0027)
    box("Stern locker cover", -0.44, 0, 0.096, 0.054, 0.048, 0.003, brass, 0.001)
    return root


def camera(sc):
    data = bpy.data.cameras.new("Atlas lens")
    cam = add("Atlantic • crane", data)
    sc.camera = cam
    data.lens = 51
    data.sensor_fit = "HORIZONTAL"
    data.sensor_width = 24
    data.dof.use_dof = True
    data.dof.aperture_fstop = 0.205
    data.dof.aperture_blades = 9
    for f, width, angle, yaw, roll, x, y, z, stop in [
        (0, 0.696, 58, 0, 0, -0.009, -0.149, 0.031, 2.72),
        (3, 0.776, 55, 0, 0, -0.01, -0.152, 0.031, 2.45),
        (7, 1.16, 47, -1, -1.5, -0.013, -0.212, 0.025, 1.85),
        (12, 2.48, 38, -3, -3, -0.01, -0.4, 0.025, 0.66),
        (18, 4.83, 34, -5, -4, 0, -0.637, 0.016, 0.25),
        (26, 5.84, 33, -5, -4, 0, -0.74, 0, 0.196),
        (35, 5.74, 32, -4, -3, 0, -0.732, 0, 0.198),
        (69, 4.22, 27, 2, 2, 0, -0.595, 0, 0.245),
    ]:
        inc = radians(angle)
        az = radians(yaw)
        distance = width * 51 / 24
        cam.location = (
            x + distance * sin(inc) * sin(az),
            y - distance * sin(inc) * cos(az),
            z + distance * cos(inc),
        )
        point(cam, (x, y, z), radians(roll))
        cam.keyframe_insert(data_path="location", frame=f)
        cam.keyframe_insert(data_path="rotation_euler", frame=f)
        key(
            data.dof,
            "focus_distance",
            f,
            distance + (-0.18 - y) * sin(inc) - min(0.065, width * 0.016),
        )
        key(data.dof, "aperture_fstop", f, stop)


def build(shot_id):
    sc = bpy.context.scene
    sc["chart_credit"] = "Made with Natural Earth • 1:50m land • naturalearthdata.com"
    sc["intent"] = (
        "Illustrative Atlantic. No routes, range calculations, operational limits or historical markers."
    )
    sc.world = bpy.data.worlds.new("Gallery")
    sc.world.color = (0.031, 0.056, 0.097)
    mesh(
        "Ocean • engraved linen",
        [(-6, -7, 0), (6, -7, 0), (6, 10, 0), (-6, 10, 0)],
        [(0, 1, 2, 3)],
        [paper_shader(False)],
    )
    land = [paper_shader(True)]
    land.append(simple("Ochre • cut edge", (0.18, 0.079, 0.026), 0.22, 0.48))
    cutout(
        "Land • azimuthal projection",
        json.loads((ART / "coast.json").read_text()),
        0.069,
        land,
    )
    ivory = simple("Ivory enamel", (0.48, 0.441, 0.344), 0.14, 0.31)
    trim = simple("Tarnished brass", (0.372, 0.172, 0.046), 0.72, 0.32)
    for side in (-1, 1):
        token(side, ivory, trim)
    ship()
    camera(sc)
    glimmer = lamp(
        "Ship • box reflection",
        (-0.72, -0.045, 0.421),
        (0, -0.18, 0.05),
        13,
        (1.0, 0.614, 0.322),
        0.22,
    )
    glimmer.data.shape = "RECTANGLE"
    glimmer.data.size_y = 0.446
    for f, value in [(1, 17), (14, 10), (42, 4.25), (68, 4.7)]:
        key(glimmer.data, "energy", f, value)
    strip = lamp("Lip • cool strip", (0.48, 0.52, 0.46), (0, -0.18, 0.05), 6, (0.34, 0.683, 1.0), 0.376)
    strip.data.shape = "RECTANGLE"
    strip.data.size_y = 0.155
    for f, value in [(1, 5.5), (16, 2.5), (42, 1.35), (68, 1.15)]:
        key(strip.data, "energy", f, value)
    keylight = lamp("North window", (-2.8, 1.4, 3.1), (0, 0, 0), 312, (1.0, 0.665, 0.391), 1.7)
    lamp("Skylight", (3.0, 2.8, 4.5), (0, 0, 0), 92, (0.467, 0.68, 1.0), 2.12)
    for frame, x in [(0, -6.4), (28, -4.68), (68, -3.83)]:
        keylight.location.x = x
        point(keylight, (0, 0, 0))
        keylight.keyframe_insert(data_path="location", frame=frame)
        keylight.keyframe_insert(data_path="rotation_euler", frame=frame)

    # Two banks of light move towards the centre. Their penumbras remain apart.
    for side in [-1, 1]:
        spill = lamp("Raking pool", (side * 2.2, 0.0, 1.15), (0, 0, 0), 56, (0.72, 0.87, 1.0), 1.3)
        spill.data.shape = "RECTANGLE"
        spill.data.size = 0.54
        spill.data.size_y = 1.19
        for f, d, powr in [(0, 2.72, 28), (14, 2.0, 33), (42, 1.215, 37), (68, 1.18, 41)]:
            spill.location = (side * (d + 0.46), -0.19 + side * d * 0.137, 1.15)
            point(spill, (side * d, -0.19 + side * d * 0.137, 0))
            spill.keyframe_insert(data_path="location", frame=f)
            spill.keyframe_insert(data_path="rotation_euler", frame=f)
            key(spill.data, "energy", f, powr)
