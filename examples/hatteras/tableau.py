"""Cape Hatteras, November 1999. A camera rehearsal for the last line.

Build the evening shot of examples/hatteras/brief.json. The National Park
Service describes the metalwork and opposed rotary beacons. The dimensions,
lighting, location of the camera and phase of the turn are illustrative.
"""

from math import cos, pi, sin, tau
import bpy
from mathutils import Vector


def finish(title, color, metal=0.0, rough=0.32, weather=0):
    material = bpy.data.materials.new(title)
    material.diffuse_color = (*color, 1)
    material.use_nodes = True
    tree = material.node_tree
    shader = tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = (*color, 1)
    shader.inputs["Metallic"].default_value = metal
    shader.inputs["Roughness"].default_value = rough
    if weather:
        nodes, link = tree.nodes, tree.links.new
        tex = nodes.new("ShaderNodeTexCoord")
        tex.location = (-830, 0)
        salt = nodes.new("ShaderNodeTexNoise")
        salt.location = (-630, 0)
        link(tex.outputs["Object"], salt.inputs["Vector"])
        salt.inputs["Scale"].default_value = 14
        salt.inputs["Detail"].default_value = 5
        pigment = nodes.new("ShaderNodeValToRGB")
        pigment.location = (-339, 220)
        colors = pigment.color_ramp.elements
        colors[0].position = 0.31
        colors[0].color = (*(v * 0.40 for v in color), 1)
        colors[1].position = 0.7
        colors[1].color = (*(v * 1.8 for v in color), 1)
        link(salt.outputs["Fac"], pigment.inputs["Fac"])
        link(pigment.outputs[0], shader.inputs["Base Color"])
        bump = nodes.new("ShaderNodeBump")
        bump.location = (-330, -120)
        bump.inputs["Distance"].default_value = weather
        bump.inputs["Strength"].default_value = 0.32
        link(salt.outputs["Fac"], bump.inputs["Height"])
        link(bump.outputs[0], shader.inputs["Normal"])
    return material


def mesh(name, pts, faces, material, bevel=0, parent=None, smooth=False):
    data = bpy.data.meshes.new(name)
    data.from_pydata(pts, [], faces)
    data.update()
    ob = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(ob)
    ob.parent = parent
    data.materials.append(material)
    for f in data.polygons:
        f.use_smooth = smooth
    if bevel:
        cut = ob.modifiers.new("Rolled edge", "BEVEL")
        cut.width = bevel
        cut.segments = 3
        cut.harden_normals = True
    return ob


def rod(name, p, q, r, material, end=None, sides=24, edge=0, parent=None, phase=0):
    # A frustum of revolution, including the caps. A single axis also
    # describes the seams, posts, screws and rotated lamp housings.
    a, b = Vector(p), Vector(q)
    direction = b - a
    rotation = direction.to_track_quat("Z", "Y")
    ring = [
        rotation @ Vector((cos(phase + i * tau / sides), sin(phase + i * tau / sides), 0))
        for i in range(sides)
    ]
    pts = [a + r * v for v in ring] + [b + (r if end is None else end) * v for v in ring]
    faces = [(i, (i + 1) % sides, sides + (i + 1) % sides, sides + i) for i in range(sides)]
    faces.extend((tuple(reversed(range(sides))), tuple(range(sides, 2 * sides))))
    return mesh(name, pts, faces, material, edge, parent)


def drum(name, z, h, r, m, end=None, edge=0.004, sides=80, phase=0):
    return rod(name, (0, 0, z), (0, 0, z + h), r, m, end, sides, edge, phase=phase)


def hoop(name, r, z, t, m):
    points, faces = [], []
    for i in range(96):
        theta = tau * i / 96
        for j in range(10):
            a = tau * j / 10
            along = r + t * cos(a)
            points.append((along * cos(theta), along * sin(theta), z + t * sin(a)))
            k = i * 10 + j
            v = i * 10 + (j + 1) % 10
            faces.append((k, (k + 10) % 960, (v + 10) % 960, v))
    return mesh(name, points, faces, m, smooth=True)


def lantern(iron, bronze):
    copper = finish("Weathered copper", (0.037, 0.072, 0.074), 0.74, 0.43, 0.003)
    glass = finish("Lantern plate", (0.32, 0.45, 0.53), 0.84, 0.12, 0.0002)
    nodes, connect = glass.node_tree.nodes, glass.node_tree.links.new
    reflect = nodes.get("Principled BSDF")
    clear = nodes.new("ShaderNodeBsdfTransparent")
    clear.inputs[0].default_value = (0.94, 0.976, 0.989, 1)
    mix = nodes.new("ShaderNodeMixShader")
    mix.inputs[0].default_value = 0.18
    connect(clear.outputs[0], mix.inputs[1])
    connect(reflect.outputs[0], mix.inputs[2])
    connect(mix.outputs[0], nodes.get("Material Output").inputs["Surface"])
    # Upper gallery and the deep overhang above the glass.
    drum("Watch room", -5, 3.9, 1.9, iron, 1.82)
    for name, z, h, r, b, m in [
        ("Collar", -1.15, 0.22, 1.87, 2.05, iron),
        ("Walk", -0.94, 0.09, 2.28, 2.28, iron),
        ("Sill", -0.85, 0.98, 1.64, 1.64, iron),
        ("Drip edge", 0.12, 0.08, 1.74, 1.69, bronze),
        ("Seat", 0.2, 0.13, 1.66, 1.62, iron),
        ("Lower ring", 2.64, 0.13, 1.65, 1.65, iron),
        ("Crown", 2.76, 0.1, 1.7, 1.83, bronze),
        ("Eaves", 2.85, 0.1, 1.91, 1.91, copper),
        ("Bell", 2.95, 0.38, 1.84, 1.13, copper),
        ("Upper bell", 3.33, 0.67, 1.135, 0.27, copper),
        ("Vent", 3.99, 0.188, 0.265, 0.265, bronze),
        ("Hood", 4.178, 0.142, 0.33, 0.12, copper),
        ("Rod", 4.3, 0.77, 0.032, 0.013, bronze),
    ]:
        drum(name, z, h, r, m, b)
    for r, z, t in [
        (1.652, -0.68, 0.031),
        (1.658, -0.1, 0.022),
        (1.7, 0.17, 0.03),
        (1.692, 2.78, 0.026),
        (1.91, 2.93, 0.024),
        (0.257, 4.128, 0.018),
    ]:
        hoop("Beading", r, z, t, bronze)
    for r, z, t in [(2.201, -0.53, 0.021), (2.201, -0.18, 0.02), (2.201, 0.18, 0.032)]:
        hoop("Rail", r, z, t, iron)
    n = 16
    for i in range(n):
        a = tau * i / n - pi / 2

        def point(r, z, angle=a):
            return Vector((r * cos(angle), r * sin(angle), z))

        rod("Baluster", point(2.2, -0.85), point(2.2, 0.18), 0.024, iron)
        rod("Shoe", point(2.2, -0.85), point(2.2, -0.734), 0.047, iron, edge=0.006)
        rod("Roof seam", point(1.85, 2.955), point(1.14, 3.34), 0.013, copper)
        rod("Roof seam", point(1.14, 3.34), point(0.25, 4.024), 0.013, copper)
        rod("Frame", point(1.584, 0.324), point(1.584, 2.65), 0.058, bronze, sides=8, edge=0.004)
        for z in (0.36, 2.59):
            rod("Clamp", point(1.584, z - 0.044), point(1.584, z + 0.044), 0.084, iron, edge=0.007)
            rod("Fastener", point(1.658, z), point(1.68, z), 0.023, bronze, sides=6, edge=0.003)
        b = a + tau / n
        for z, top in ((0.33, 1.09), (1.09, 1.90), (1.90, 2.65)):
            mesh(
                "Pane",
                [point(1.58, z), point(1.58, z, b), point(1.58, top, b), point(1.58, top)],
                [(0, 1, 2, 3)],
                glass,
            )
            rod("Transom", point(1.582, z), point(1.582, z, b), 0.016, bronze)


def beacon(sc, iron, bronze):
    slate = finish("Sea grey", (0.124, 0.181, 0.175), 0.41, 0.39, 0.001)
    enamel = finish("Enamel", (0.38, 0.34, 0.246), 0.46, 0.21)
    lit = finish("Light behind the lens", (0.65, 0.36, 0.18), 0.37, 0.15)
    bsdf = lit.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Emission Color"].default_value = (1, 0.47, 0.16, 1)
    bsdf.inputs["Emission Strength"].default_value = 7.4
    drum("Drive", 0.33, 0.56, 0.23, slate)
    for z in (0.36, 0.72, 0.84):
        drum("Stator band", z, 0.032, 0.26, bronze)
    drum("Shaft", 0.89, 0.15, 0.14, bronze)
    drum("Bearing", 1.04, 0.075, 0.33, iron)
    bpy.ops.object.empty_add()
    rotor = bpy.context.object
    rotor.name = "Both heads · constant rotation"
    rod("Bridge", (-0.59, 0, 1.126), (0.59, 0, 1.126), 0.082, slate, sides=8, edge=0.008, parent=rotor)
    for k in (-1, 1):
        x = -0.349 * k
        rod("Block", (x, 0, 1.124), (x, 0, 1.31), 0.094, slate, parent=rotor)

        def head(name, y0, y1, r1, r2, finish, edge=0.004):
            rod(name, (x, k * y0, 1.535), (x, k * y1, 1.535), r1, finish, r2, 64, edge, rotor)

        head("Casting", -0.316, -0.123, 0.17, 0.315, slate)
        head("Motor cover", -0.377, -0.316, 0.112, 0.12, iron)
        head("Tub", -0.126, 0.248, 0.314, 0.318, slate)
        head("Flange", 0.25, 0.292, 0.334, 0.334, enamel)
        head("Seal", 0.284, 0.312, 0.312, 0.308, iron)
        head("Lamp", 0.311, 0.317, 0.295, 0.294, lit)
        head("Stop", 0.32, 0.35, 0.081, 0.073, bronze)
        for a in (0, tau / 3, -tau / 3):
            rod(
                "Stay",
                (x, k * 0.337, 1.535),
                (x + 0.307 * cos(a), k * 0.294, 1.535 + 0.307 * sin(a)),
                0.008,
                iron,
                parent=rotor,
            )
        bpy.ops.object.light_add(type="POINT", location=(x, k * 0.47, 1.54))
        lamp = bpy.context.object
        lamp.parent = rotor
        lamp.data.energy = 20
        lamp.data.shadow_soft_size = 0.21
        lamp.data.color = (1, 0.42, 0.16)
    # Half a turn in 7.5 s. Keep both heads off the viewing axis.
    for frame in (1, sc.frame_end):
        rotor.rotation_euler.z = -2.076 + tau * (frame - 1) / (sc.render.fps * 15)
        rotor.keyframe_insert(data_path="rotation_euler", frame=frame)
    for curve in rotor.animation_data.action.fcurves:
        for point in curve.keyframe_points:
            point.interpolation = "LINEAR"


def dusk(scene):
    world = scene.world = bpy.data.worlds.new("Cloud bank")
    world.use_nodes = True
    nodes = world.node_tree.nodes
    link = world.node_tree.links.new
    normal = nodes.new("ShaderNodeTexCoord").outputs["Normal"]
    horizon = nodes.new("ShaderNodeSeparateXYZ")
    link(normal, horizon.inputs[0])
    # Break the band of light with long, low clouds.
    stretch = nodes.new("ShaderNodeVectorMath")
    stretch.operation = "MULTIPLY"
    stretch.inputs[1].default_value = (2.0, 2.0, 14.0)
    link(normal, stretch.inputs[0])
    cloud = nodes.new("ShaderNodeTexNoise")
    cloud.inputs["Scale"].default_value = 4.2
    cloud.inputs["Detail"].default_value = 7.5
    link(stretch.outputs[0], cloud.inputs[0])
    height = nodes.new("ShaderNodeMath")
    height.operation = "MULTIPLY_ADD"
    link(cloud.outputs["Fac"], height.inputs[0])
    height.inputs[1].default_value = 0.127
    elevation = nodes.new("ShaderNodeMath")
    elevation.operation = "MULTIPLY"
    link(horizon.outputs["Z"], elevation.inputs[0])
    elevation.inputs[1].default_value = -1
    link(elevation.outputs[0], height.inputs[2])
    ramp = nodes.new("ShaderNodeValToRGB")
    link(height.outputs[0], ramp.inputs[0])
    colors = ramp.color_ramp
    colors.interpolation = "EASE"
    colors.elements[0].color = (0.023, 0.058, 0.093, 1)
    colors.elements[1].color = (0.071, 0.106, 0.149, 1)
    for pos, c in [
        (0.041, (0.11, 0.17, 0.265)),
        (0.073, (0.854, 0.447, 0.234)),
        (0.099, (0.58, 0.331, 0.256)),
        (0.136, (0.18, 0.202, 0.24)),
        (0.39, (0.034, 0.085, 0.184)),
        (0.79, (0.019, 0.05, 0.091)),
    ]:
        colors.elements.new(pos).color = (*c, 1)
    # The water and the sky meet in the same band of distant haze.
    air = nodes.new("ShaderNodeMapRange")
    air.inputs[1].default_value = -0.0075
    air.inputs[2].default_value = 0.022
    link(elevation.outputs[0], air.inputs[0])
    far = nodes.new("ShaderNodeMixRGB")
    far.inputs[1].default_value = (0.116, 0.159, 0.222, 1)
    link(air.outputs[0], far.inputs[0])
    link(ramp.outputs[0], far.inputs[2])
    link(far.outputs[0], nodes.get("Background").inputs[0])
    for pos, hue, energy, size in (
        ((-6, 1, 2.8), (1, 0.46, 0.174), 470, 2.1),
        ((4, -6, 6), (0.41, 0.62, 1), 460, 5),
    ):
        bpy.ops.object.light_add(type="AREA", location=pos)
        light = bpy.context.object
        light.data.color = hue
        light.data.energy = energy
        light.data.size = size
        light.rotation_euler = (Vector((0, 0, 1.3)) - light.location).to_track_quat("-Z", "Y").to_euler()


def atlantic():
    """Only the last few miles of sea are visible from the lantern gallery."""
    water = finish("Afterglow on the water", (0.026, 0.057, 0.071), 0.47, 0.31)
    nodes = water.node_tree.nodes
    link = water.node_tree.links.new
    coords = nodes.new("ShaderNodeTexCoord")
    stretch = nodes.new("ShaderNodeVectorMath")
    stretch.operation = "MULTIPLY"
    stretch.inputs[1].default_value = (0.085, 0.27, 0.02)
    link(coords.outputs["Object"], stretch.inputs[0])
    swell = nodes.new("ShaderNodeTexNoise")
    swell.inputs["Scale"].default_value = 1.36
    swell.inputs["Detail"].default_value = 5
    link(stretch.outputs[0], swell.inputs["Vector"])
    rise = nodes.new("ShaderNodeBump")
    link(swell.outputs["Fac"], rise.inputs["Height"])
    rise.inputs["Distance"].default_value = 0.45
    rise.inputs["Strength"].default_value = 0.28
    base = nodes.get("Principled BSDF")
    link(rise.outputs[0], base.inputs["Normal"])
    # Roll off contrast toward the horizon without sampling a volume.
    distance = nodes.new("ShaderNodeCameraData")
    shore = nodes.new("ShaderNodeMapRange")
    shore.inputs[1].default_value = 190
    shore.inputs[2].default_value = 2550
    link(distance.outputs["View Distance"], shore.inputs[0])
    fog = nodes.new("ShaderNodeEmission")
    fog.inputs[0].default_value = (0.116, 0.159, 0.222, 1)
    mix = nodes.new("ShaderNodeMixShader")
    link(shore.outputs[0], mix.inputs[0])
    link(base.outputs[0], mix.inputs[1])
    link(fog.outputs[0], mix.inputs[2])
    link(mix.outputs[0], nodes.get("Material Output").inputs["Surface"])
    w = 8200
    mesh("Atlantic", [(-w, -w, -56), (w, -w, -56), (w, w, -56), (-w, w, -56)], [(0, 1, 2, 3)], water)


def build(shot_id):
    if shot_id != "evening":
        raise ValueError("Only the closing shot, evening, is staged here.")
    sc = bpy.context.scene
    iron = finish("Cast iron", (0.026, 0.034, 0.045), 0.58, 0.41, 0.0037)
    bronze = finish("Oil on bronze", (0.119, 0.082, 0.057), 0.69, 0.27, 0.002)
    lantern(iron, bronze)
    beacon(sc, iron, bronze)
    dusk(sc)
    atlantic()
    bpy.ops.object.camera_add()
    cam = sc.camera = bpy.context.object
    cam.name = "The light came back"
    cam.data.lens = 46
    cam.data.clip_end = 16000
    # Leave clear sky for the reconstruction label, even at the end of the move.
    cam.data.shift_y = 0.115
    cam.data.dof.use_dof = True
    cam.data.dof.aperture_fstop = 5.6
    cam.data.dof.focus_distance = 9.6
    for frame in range(1, sc.frame_end + 1):
        t = (frame - 1) / (sc.frame_end - 1)
        angle = -0.203 + 0.34 * t
        radius = 11.4 - 1.2 * t
        cam.location = (radius * sin(angle), -radius * cos(angle), 2.03 - 0.58 * t)
        cam.rotation_euler = (Vector((0, 0, 1.46)) - cam.location).to_track_quat("-Z", "Y").to_euler()
        for path in ("location", "rotation_euler"):
            cam.keyframe_insert(data_path=path, frame=frame)
