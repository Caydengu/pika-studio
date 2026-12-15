"""Native Cycles spray for the six-vertex crest marks in the close camera set."""

import bpy

TITLE = "Spray | brine and fine mist"


def _material():
    mat = bpy.data.materials.new("Spray | sunlit brine")
    mat.use_nodes = True
    mat.cycles.emission_sampling = "NONE"
    t = mat.node_tree
    bs = next(n for n in t.nodes if n.type == "BSDF_PRINCIPLED")
    for key, value in {
        "Base Color": (0.62, 0.78, 0.86, 1),
        "Roughness": 0.14,
        "IOR": 1.333,
        "Emission Color": (0.62, 0.76, 0.84, 1),
        "Transmission Weight": 0.34,
    }.items():
        bs.inputs[key].default_value = value
    point = t.nodes.new("ShaderNodePointInfo")
    point.location = (-680, 60)
    energy = t.nodes.new("ShaderNodeMapRange")
    energy.location = (-440, 60)
    energy.inputs[3].default_value = 0.012
    energy.inputs[4].default_value = 0.74
    t.links.new(point.outputs["Random"], energy.inputs[0])
    t.links.new(energy.outputs[0], bs.inputs["Emission Strength"])
    return mat


def refine(scene):
    """Append one modifier after all playback and shutter sampling modifiers."""
    obj = scene.objects["Falling spray"]
    if TITLE in obj.modifiers:
        return obj.modifiers[TITLE]
    if (
        obj.type != "MESH"
        or len(obj.data.vertices) % 6
        or len(obj.data.vertices) * 4 != len(obj.data.polygons) * 3
    ):
        raise ValueError("Expected the six-vertex crest marks")
    g = bpy.data.node_groups.new(TITLE, "GeometryNodeTree")
    for io in ("INPUT", "OUTPUT"):
        g.interface.new_socket(name="Geometry", in_out=io, socket_type="NodeSocketGeometry")

    def node(kind, x, y, inputs=(), label="", **settings):
        n = g.nodes.new(kind)
        n.location = x * 220, y * 305
        n.label = label
        for key, value in settings.items():
            setattr(n, key, value)
        for i, value in enumerate(inputs):
            if isinstance(value, bpy.types.NodeSocket):
                g.links.new(value, n.inputs[i])
            elif value is not None:
                n.inputs[i].default_value = value
        return n

    def math(op, x, y, a, b):
        return node("ShaderNodeMath", x, y, [a, b], operation=op).outputs[0]

    def vec(op, x, y, *args):
        return node("ShaderNodeVectorMath", x, y, args, operation=op).outputs[int(op == "DISTANCE")]

    def width(x, y, lo, hi, seed):
        return node(
            "FunctionNodeRandomValue",
            x,
            y,
            [None, None, lo, hi, None, None, None, idx, seed],
            data_type="FLOAT",
        ).outputs[1]

    source = node("NodeGroupInput", -7, 4).outputs[0]
    idx = node("GeometryNodeInputIndex", -7, 2).outputs[0]
    p = node("GeometryNodeInputPosition", -7, 0).outputs[0]
    # Every +/- X pair is centered on its cached arc. Always include zero-radius
    # parcels to preserve point ordering over shutter subframes.
    first = math("LESS_THAN", -5, 3, math("MODULO", -6, 3, idx, 6), 0.5)
    q = node(
        "GeometryNodeFieldAtIndex",
        -5,
        1,
        [math("ADD", -6, 1, idx, 1), p],
        "Opposite pole",
        data_type="FLOAT_VECTOR",
    ).outputs[0]
    center = vec("SCALE", -3, 1, vec("ADD", -4, 1, p, q), None, None, 0.5)
    diam = vec("DISTANCE", -4, 0, p, q)
    # Active spray contains coherent pockets of larger drops. Use the same
    # turbulence field across a parcel. Its center still follows the recording.
    texture = node("ShaderNodeTexNoise", -3, -2, [center], "Spray turbulence")
    for name, value in (("Scale", 1.52), ("Detail", 2.86), ("Roughness", 0.586), ("Distortion", 0.628)):
        texture.inputs[name].default_value = value
    gust = node(
        "ShaderNodeMapRange", -2, -2, [texture.outputs["Fac"], 0.364, 0.635, 0.228, 1.413], "Clumps"
    )
    diam = math("MULTIPLY", -1, 1, diam, gust.outputs[0])
    beaded = node(
        "GeometryNodeMeshToPoints",
        -1,
        4,
        [source, first, center, diam],
        "Parcel centers • diameters in radius",
    ).outputs[0]
    d = node("GeometryNodeInputRadius", -1, 0).outputs[0]
    join = node("GeometryNodeJoinGeometry", 6, 4)
    core = math("MULTIPLY", 2, 5, d, width(1, 5, 0.027, 0.199, 823))
    n = node("GeometryNodeSetPointRadius", 4, 5, [beaded, None, core], "Wet core")
    g.links.new(n.outputs[0], join.inputs[0])

    def flake(row, key, rx, rz):
        rnd = node(
            "FunctionNodeRandomValue",
            0,
            row,
            [(-rx, -rx, -rz), (rx, rx, rz), None, None, None, None, None, idx, key],
            data_type="FLOAT_VECTOR",
        ).outputs[0]
        return vec("SCALE", 1, row, rnd, None, None, d)

    # Each group of three has the same radius and zero net offset. Index
    # seeds keep the flecks tied to their parent over the shutter interval.
    for y, rx, rz, size, seed in [
        (3, 0.69, 1.26, 0.153, 85),
        (-2, 1.95, 3.49, 0.10, 49),
    ]:
        a, b = flake(y, seed, rx, rz), flake(y - 1, seed + 27, rx, rz)
        c = vec("SCALE", 3, y - 2, vec("ADD", 2, y - 2, a, b), None, None, -1)
        r = math("MULTIPLY", 2, y - 3, d, width(1, y - 3, size * 0.24, size, seed + 90))
        for j, offset in enumerate((a, b, c)):
            n = node("GeometryNodeSetPosition", 4, y - j, [beaded, None, None, offset])
            n = node("GeometryNodeSetPointRadius", 5, y - j, [n.outputs[0], None, r])
            g.links.new(n.outputs[0], join.inputs[0])
    spray = node("GeometryNodeSetMaterial", 7, 4, [join.outputs[0], None, _material()])
    node("NodeGroupOutput", 8, 4, [spray.outputs[0]])
    mod = obj.modifiers.new(TITLE, "NODES")
    mod.node_group = g
    return mod
