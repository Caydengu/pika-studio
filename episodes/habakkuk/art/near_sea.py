"""Finish the low-angle view without changing the recorded surface or crew rig."""

from hashlib import sha256
from pathlib import Path
import sys

import bpy
import drop_finish
import ice_finish
import short_waves

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scenes"))
try:
    import scenic
    from scenic import Shader
finally:
    sys.path.pop(0)


def white_water(scene):
    """Resolve recent foam near the lens and retain the long-range material offshore."""
    sea = scene.objects["Atlantic • spectral surface"]
    g = Shader.__new__(Shader)
    g.mat = sea.data.materials[0]
    if g.mat.get("salt_ribbon"):
        return
    g.t = g.mat.node_tree
    g.out = next(n for n in g.t.nodes if n.type == "OUTPUT_MATERIAL")
    g.bs = next(n for n in g.t.nodes if n.type == "BSDF_PRINCIPLED")
    tint = g.bs.inputs["Base Color"].links[0].from_node
    mass = tint.inputs[0].links[0].from_socket
    gloss = g.bs.inputs["Roughness"].links[0].from_socket
    diffuse = g.bs.inputs["Emission Color"].links[0].from_socket
    p = g.pos()
    x, _, z = g.xyz(p)
    damp = g.range(g.node("CameraData").outputs["View Distance"], 21.0, 73.0, 1.0, 0.0)
    direction = g.shift(p, (1.39, 0.69, 0)) if sea.modifiers[0].type == "NODES" else p
    a, b, h = g.xyz(direction)
    u = g.add(g.mul(a, 0.86), g.mul(b, 0.51))
    v = g.sub(g.mul(b, 0.86), g.mul(a, 0.51))
    q = g.combine(g.mul(u, 0.476), g.mul(v, 0.91), g.mul(h, 0.64))
    curl = g.noise(q, 0.54, 4.37, 0.59, 0.47)
    spine = g.noise(g.combine(u, g.mul(v, 0.568), z), 1.64, 3.52, 0.648, 0.62)
    advection = g.add(g.mul(g.sub(curl, 0.5), 3.64), g.mul(g.sub(spine, 0.5), 0.71))
    twist = g.combine(
        g.add(g.mul(u, 1.12), g.mul(advection, 0.55)), g.sub(g.mul(v, 0.46), advection), g.mul(z, 0.61)
    )
    web = g.noise(twist, 2.33, 3.43, 0.622, 0.299)
    # Break a connected white rim into different ages of foam.
    cell = g.noise(g.vec("MULTIPLY", direction, (1.24, 0.84, 0.46)), 7.23, 3.34, 0.632, 0.44)
    fleck = g.noise(direction, 25.2, 2.23, 0.587, 0.37)
    wrack = g.add(g.mul(web, 0.71), g.mul(cell, 0.29))
    bubbles = g.add(g.mul(fleck, 0.64), g.mul(cell, 0.36))
    ribbon = g.range(g.ab(g.sub(wrack, 0.544)), 0.003, 0.037, 1.0, 0.0)
    fizz = g.range(bubbles, 0.401, 0.615, 0.02, 1.0)
    holes = g.range(wrack, 0.551, 0.689, 0.008, 0.89)
    crust = g.mx(g.mul(ribbon, g.range(spine, 0.352, 0.656, 0.16, 0.91)), holes)
    lather = g.mul(g.mx(fizz, 0.34), g.add(g.mul(crust, 1.62), g.mul(fizz, 0.17)))
    slope = g.range(z, 0.22, 1.14, 0.07, 1.47)
    edge = g.range(x, 47.5, 62.0, 1.0, 0.0)
    peak = g.mx(
        g.range(g.attribute("foam"), 0.04, 0.52, 0.0, 1.0), g.mul(slope, g.add(0.58, g.mul(0.42, edge)))
    )
    heat = g.mn(
        1.0,
        g.mx(
            g.mul(g.attribute("Wash | entrained air"), 1.1), g.add(g.mul(peak, 1.43), g.mul(mass, 0.83))
        ),
    )
    skim = g.mul(heat, g.range(curl, 0.34, 0.667, 0.4, 1.84))
    bed = g.mul(mass, g.range(bubbles, 0.368, 0.628, 0.17, 1.42))
    close = g.mn(1.0, g.add(bed, g.mul(skim, lather)))
    slate = g.add(mass, g.mul(damp, g.sub(close, mass)))
    g.feed(tint, 0, slate)
    buoy = g.mul(damp, g.mul(skim, lather))
    light = g.mix((0, 0, 0), (0.591, 0.686, 0.74), buoy)
    g.set("Emission Color", g.vec("ADD", diffuse, light))
    g.set("Roughness", g.mn(0.76, g.add(gloss, g.mul(buoy, 0.33))))
    g.finish()
    g.mat["salt_ribbon"] = True


def points(ob, mat):
    """Turn the folded impulse sheet into soft pockets of salt mist."""
    mod = ob.modifiers.new("Waterline | soften spray", "NODES")
    group = mod.node_group = bpy.data.node_groups.new("Wind | fine spray", "GeometryNodeTree")
    for io in ["INPUT", "OUTPUT"]:
        group.interface.new_socket(name="Geometry", in_out=io, socket_type="NodeSocketGeometry")

    def node(k, x, y):
        n = group.nodes.new(k)
        n.location = (x * 226, y * 240)
        return n

    source = node("NodeGroupInput", -3, 2)
    final = node("NodeGroupOutput", 3, 2)
    points = node("GeometryNodeMeshToPoints", 1, 2)
    points.mode = "VERTICES"
    attr = node("GeometryNodeInputNamedAttribute", -3, 1)
    attr.data_type = "FLOAT"
    attr.inputs["Name"].default_value = "mass"
    radius = node("ShaderNodeMapRange", -2, 1)
    radius.inputs[1].default_value = 0.001
    radius.inputs[2].default_value = 0.122
    radius.inputs[3].default_value = 0.0
    radius.inputs[4].default_value = 0.197
    group.links.new(attr.outputs["Attribute"], radius.inputs[0])
    group.links.new(source.outputs[0], points.inputs["Mesh"])
    group.links.new(radius.outputs[0], points.inputs["Radius"])
    assign = node("GeometryNodeSetMaterial", 2, 2)
    assign.inputs["Material"].default_value = mat
    group.links.new(points.outputs[0], assign.inputs[0])
    group.links.new(assign.outputs[0], final.inputs[0])


def fade(ob, top):
    if "run-up" in ob.name:
        points(ob, ob.data.materials[0])
    else:
        mod = ob.modifiers.new("Waterline | soften spray", "SUBSURF")
        mod.levels = mod.render_levels = 1
        mod.quality = 2
        mod.show_only_control_edges = True
    mesh = ob.data
    mat = mesh.materials[0]
    g = Shader.__new__(Shader)
    g.mat = mat
    g.t = mat.node_tree
    g.out = next(n for n in g.t.nodes if n.type == "OUTPUT_MATERIAL")
    emit = next(n for n in g.t.nodes if n.type == "EMISSION")
    original = emit.inputs["Strength"].links[0].from_socket
    geo = g.node("NewGeometry")
    dot = g.node("VectorMath")
    dot.operation = "DOT_PRODUCT"
    g.feed(dot, 0, geo.outputs["Incoming"])
    g.feed(dot, 1, geo.outputs["Normal"])
    edge = g.range(g.ab(dot.outputs["Value"]), 0.25, 0.966, 0.0, 1.0)
    coord = g.attribute("curl", "Vector")
    scale = g.vec("MULTIPLY", coord, (0.47, 0.57, 0.54))
    sphere = g.vec("ADD", geo.outputs["Position"], scale)
    gust = g.noise(sphere, 2.34, 4.55, 0.68, 0.52)
    grain = g.noise(sphere, 10.85, 2.04, 0.57, 0.33)
    tear = g.range(g.add(g.mul(gust, 0.63), g.mul(grain, 0.37)), 0.383, 0.624, 0.018, 1.30)
    if "run-up" in ob.name:
        edge = g.mul(edge, edge)
    scattering = g.mul(g.mul(edge, tear), top)
    g.feed(emit, "Strength", g.mul(original, scattering))
    g.finish()


def mist(scene):
    scene.cycles.transparent_max_bounces = 72
    for name, top in [("Wind | ice run-up", 0.225), ("Wind | breaking spume", 0.89)]:
        ob = scene.objects[name]
        if not ob.modifiers.get("Waterline | soften spray"):
            fade(ob, top)


def record(scene):
    """Inspect attached surface modifiers without running the simulation."""
    expected = [
        ("Atlantic • spectral surface", short_waves.MOD, "NODES"),
        ("Falling spray", drop_finish.TITLE, "NODES"),
        ("Wind | ice run-up", "Waterline | soften spray", "NODES"),
        ("Wind | breaking spume", "Waterline | soften spray", "SUBSURF"),
    ]
    result = {}
    for ob, name, kind in expected:
        obj = scene.objects[ob]
        mod = obj.modifiers[-1]
        if (mod.name, mod.type) != (name, kind) or not (mod.show_render and mod.show_viewport):
            raise ValueError("Incomplete waterline stack on " + ob)
        result[ob] = {
            "source_vertices": len(obj.data.vertices),
            "nodes": len(mod.node_group.nodes) if kind == "NODES" else None,
        }
    mesh = scene.objects["Visible frozen material • illustrative section"].data
    if not mesh.get(ice_finish.STAMP) or not scene.objects["Atlantic • spectral surface"].data.materials[
        0
    ].get("salt_ribbon"):
        raise ValueError("Missing ice or foam pass")
    result["wall_vertices"] = len(mesh.vertices)
    return result


def refine(scene):
    if scene.render.fps != 24 or scene.render.fps_base != 1:
        raise ValueError("The surface phase is locked to the original 24 fps")
    ice_finish.refine(scene)
    short_waves.refine(scene)
    white_water(scene)
    mist(scene)
    drop_finish.refine(scene)
    files = [
        Path(f)
        for f in (
            __file__,
            scenic.__file__,
            ice_finish.__file__,
            short_waves.__file__,
            drop_finish.__file__,
        )
    ]
    return {
        "layers": record(scene),
        "files": {p.name: sha256(p.read_bytes()).hexdigest() for p in files},
    }
