"""Section through an enclosed duct. The moving edge and fog are explanatory."""

from math import sin, cos, pi
import numpy as np
import bpy
from mathutils import Vector as V
import coldroom as c


def continuation():
    end, axis = c.elbow_point(2)
    x = axis.cross(V((0, 0, 1))).normalized()
    y = axis.cross(x)
    pts, faces, cold, pitch = [], [], [], []
    n = 105
    for k, s in enumerate(np.linspace(-0.021, 2.19, 447)):
        center = end + axis * s
        d = s - 0.073
        lap = np.exp(-((d / 0.019) ** 8))
        seam = np.exp(-(((d + 0.019) / 0.0047) ** 2)) + np.exp(-(((d - 0.019) / 0.0047) ** 2))
        for j in range(n):
            a = j * 2 * pi / n
            normal = x * cos(a) + y * sin(a)
            radius = (
                0.1103
                + 0.0009 * sin(a * 7 + s * 17)
                + 0.0021 * lap
                + 0.0045 * seam
                + 0.0029 * np.exp(-((s / 0.007) ** 2))
            )
            pts.append(center + normal * radius)
            cold.append(0.28 + 0.68 * max(0, normal.z) + 0.57 * seam)
            pitch.append(0.63 * seam + 0.37 * lap)
            if k:
                i = (k - 1) * n + j
                t = (k - 1) * n + (j + 1) % n
                faces.append((i, t, t + n, i + n))
    main = bpy.data.objects["Sheet metal • upturned mouth"]
    ob = c.geom("Chilled air • enclosed return", pts, faces, list(main.data.materials), True)
    for key, val in [("hoarfrost", cold), ("pitch", pitch)]:
        a = ob.data.attributes.new(key, "FLOAT", "POINT")
        a.data.foreach_set("value", val)
    mod = ob.modifiers.new("Sheet", "SOLIDIFY")
    mod.material_offset = 1
    mod.thickness = 0.00254
    mod = ob.modifiers.new("Turned lip", "BEVEL")
    mod.width = 0.00078
    mod.segments = 2
    return end, axis


def project(g, p, v):
    n = g.node("VectorMath")
    n.operation = "DOT_PRODUCT"
    g.feed(n, 0, p)
    g.feed(n, 1, v)
    return n.outputs["Value"]


def opened(g):
    slide = g.node("Value")
    slide.label = "Front of the section"
    for k, q in (
        (1, -0.217),
        (32, -0.217),
        (44, -0.128),
        (64, 0.34),
        (79, 0.461),
        (112, 0.461),
        (128, 0.461),
    ):
        slide.outputs[0].default_value = q
        slide.outputs[0].keyframe_insert("default_value", frame=k)
    return slide.outputs[0]


def split(mat, center, axis, accent):
    g = c.Surface.__new__(c.Surface)
    g.t = mat.node_tree
    g.m = mat
    g.out = next(n for n in g.t.nodes if n.type == "OUTPUT_MATERIAL")
    g.p = g.node("NewGeometry").outputs["Position"]
    initial = g.out.inputs["Surface"].links[0].from_socket
    viewer = V((-0.28, -0.92, 0.295))
    cross = (viewer - axis * axis.dot(viewer)).normalized()
    delta = g.vec("SUBTRACT", g.p, center)
    u = project(g, delta, axis)
    r = project(g, delta, cross)
    edge = opened(g)
    op = g.op
    along = op("MINIMUM", op("SUBTRACT", edge, u), op("ADD", u, 0.18))
    # Ignore the return at the bottom of the loop, even where it passes
    # through the same plane. Its insulation and frost stay intact.
    field = op("SUBTRACT", g.xyz(g.p)[2], 0.417)
    gate = op("MINIMUM", field, op("MINIMUM", along, op("SUBTRACT", r, 0.039)))
    exposed = op("GREATER_THAN", gate, 0)
    tr = g.node("BsdfTransparent")
    mix = g.node("MixShader")
    for i, t in enumerate((exposed, initial, tr.outputs[0])):
        g.feed(mix, i, t)
    if accent:
        highlight = op("LESS_THAN", op("ABSOLUTE", gate, 0), 0.00228)
        visible = op("GREATER_THAN", edge, -0.178)
        ray = g.node("LightPath").outputs["Is Camera Ray"]
        show = op("MULTIPLY", ray, op("MULTIPLY", visible, highlight))
        line = g.node("Emission")
        g.feed(line, "Color", (1, 0.571, 0.216))
        g.feed(line, "Strength", 1.248)
        result = g.node("MixShader")
        for i, t in enumerate((show, mix.outputs[0], line.outputs[0])):
            g.feed(result, i, t)
        mix = result
    g.feed(g.out, "Surface", mix.outputs[0])
    g.m.cycles.emission_sampling = "NONE"


def mist(sc, center, axis):
    # Chilled air is normally invisible. Keep the explanatory vapour inside
    # the bounds of the duct and advect its texture along the bore.
    g = c.Surface("Illustration • flow inside the return")
    g.t.links.remove(g.out.inputs["Surface"].links[0])
    flow = g.node("Value")
    for k in (1, sc.frame_end):
        flow.outputs[0].default_value = (k - 1) / sc.render.fps
        flow.outputs[0].keyframe_insert("default_value", frame=k)
    for curve in g.t.animation_data.action.fcurves:
        for key in curve.keyframe_points:
            key.interpolation = "LINEAR"
    age = flow.outputs[0]
    op = g.op
    p = g.vec("SUBTRACT", g.p, center)
    u = project(g, p, axis)
    r = g.vec("SUBTRACT", p, g.vec("MULTIPLY", u, axis))
    n = g.node("VectorMath")
    n.operation = "LENGTH"
    g.feed(n, 0, r)
    rad = n.outputs["Value"]
    v = op("SUBTRACT", u, op("MULTIPLY", age, 0.546))
    eddy = g.vec("ADD", r, g.vec("MULTIPLY", v, axis * 0.523))
    spin = g.node("VectorRotate")
    g.feed(spin, "Vector", eddy)
    g.feed(spin, "Axis", axis)
    g.feed(spin, "Angle", op("MULTIPLY", v, 4.83))
    drift = spin.outputs[0]
    mass = g.noise(drift, 10.6, 4, 0.603, 0.533)
    fine = g.noise(drift, 39, 2, 0.51, 0.205)
    wisps = op("ADD", mass, op("MULTIPLY", fine, 0.325))
    depth = g.ramp(rad, 0.061, 0.102, 1, 0)
    span = op("MULTIPLY", g.ramp(u, -0.26, -0.168), g.ramp(u, 0.61, 0.811, 1, 0))
    body = op("MULTIPLY", span, op("MULTIPLY", depth, g.ramp(wisps, 0.598, 0.818, 0.006, 1.94)))
    volume = g.node("VolumePrincipled")
    g.feed(volume, "Color", (0.734, 0.875, 0.974))
    g.feed(volume, "Density", body)
    g.feed(volume, "Emission Color", (0.471, 0.778, 0.934))
    g.feed(volume, "Emission Strength", op("MULTIPLY", body, 1.517))
    g.feed(g.out, "Volume", volume.outputs[0])
    g.m.cycles.emission_sampling = "NONE"
    c.box("Window • circulation", center + axis * 0.255, (1.111, 1.112, 0.72), g.finish(), bevel=0)


def build(shot):
    if shot != "pipes":
        raise ValueError(shot)
    sc = bpy.context.scene
    c.lighting(sc)
    mats = c.grains()
    chips = [mats[0], c.chip_ice(False), c.chip_ice(True)]
    c.site(chips)
    c.hoar(c.pipe(), mats)
    c.coupling()
    c.second_run(mats)
    blocks = c.masonry()
    bpy.context.view_layer.update()
    c.crystals(blocks, chips)
    c.pack(chips)
    c.buried()
    c.motes(sc)
    c.camera(sc)
    center, axis = continuation()
    used = set()
    for name in ("Sheet metal • upturned mouth", "Hoar around the rims", "Dew on metal"):
        obj = bpy.data.objects[name]
        for mat in obj.data.materials:
            if mat.name not in used:
                used.add(mat.name)
                split(mat, center, axis, name.startswith("Sheet"))
    mist(sc, center, axis)
    sc.cycles.transparent_max_bounces = 26
