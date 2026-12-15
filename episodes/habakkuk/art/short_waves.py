"""Add short wind waves around the low camera, downstream of the recorded simulation."""

from math import cos, sin, sqrt, tau
import bpy

MOD = "Alongside | short seas"


class Graph:
    def __init__(self):
        group = self.group = bpy.data.node_groups.new(MOD, "GeometryNodeTree")
        group.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
        group.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
        self.geometry = self.node("NodeGroupInput", 0, 0).outputs[0]
        self.final = self.node("NodeGroupOutput", 15, 0).inputs[0]

    def node(self, kind, x, y, label=""):
        n = self.group.nodes.new(kind)
        n.location = (239 * x, 255 * y)
        n.label = label
        return n

    def feed(self, n, slot, v):
        if isinstance(v, (int, float, tuple)):
            n.inputs[slot].default_value = v
        else:
            self.group.links.new(v, n.inputs[slot])

    def math(self, op, a, b, x, y, third=None):
        n = self.node("ShaderNodeMath", x, y)
        n.operation = op
        self.feed(n, 0, a)
        if b is not None:
            self.feed(n, 1, b)
        if third is not None:
            self.feed(n, 2, third)
        return n.outputs[0]

    def sector(self, n, level):
        # Constant face numbers preserve the same topology across all shutter evaluations.
        index = self.node("GeometryNodeInputIndex", 0, -2).outputs[0]
        i = self.math("FLOOR", self.math("DIVIDE", index, n, 1, -2), None, 2, -2)
        j = self.math("MODULO", index, n, 2, -3)
        rows = self.math(
            "MULTIPLY",
            self.math("GREATER_THAN", i, 272, 3, -1),
            self.math("LESS_THAN", i, 395, 3, -2),
            4,
            -1,
        )
        cols = self.math(
            "MULTIPLY",
            self.math("GREATER_THAN", j, 665, 3, -3),
            self.math("LESS_THAN", j, 775, 3, -4),
            4,
            -3,
        )
        mask = self.math("MULTIPLY", rows, cols, 5, -2)
        area = self.node("GeometryNodeSeparateGeometry", 6, 0, "Near the waterline camera")
        area.domain = "FACE"
        self.feed(area, 0, self.geometry)
        self.feed(area, 1, mask)
        edges = self.node("GeometryNodeInputMeshEdgeNeighbors", 6, -2)
        boundary = self.math("LESS_THAN", edges.outputs[0], 2, 7, -2)
        sub = self.node("GeometryNodeSubdivisionSurface", 8, 0, "Keep border edges straight")
        self.feed(sub, "Mesh", area.outputs[0])
        self.feed(sub, "Level", level)
        self.feed(sub, "Edge Crease", boundary)
        neighbours = self.node("GeometryNodeInputMeshVertexNeighbors", 6, -3)
        vertex = self.math("LESS_THAN", neighbours.outputs[0], 4, 7, -3)
        self.feed(sub, "Vertex Crease", vertex)
        return sub.outputs[0], area.outputs[1]

    def travel(self, move, strength):
        pos = self.node("GeometryNodeInputPosition", 0, -7).outputs[0]
        seconds = self.node("GeometryNodeInputSceneTime", 0, -8).outputs["Seconds"]
        t = self.math("SUBTRACT", seconds, 1 / 24, 1, -8) if move else 0.0
        flow = self.node("ShaderNodeCombineXYZ", 2, -7)
        self.feed(flow, "X", self.math("MULTIPLY", t, -0.86, 1, -9))
        self.feed(flow, "Y", self.math("MULTIPLY", t, -0.42, 1, -10))
        q = self.node("ShaderNodeVectorMath", 3, -7)
        q.operation = "ADD"
        self.feed(q, 0, pos)
        self.feed(q, 1, flow.outputs[0])
        gust = self.node("ShaderNodeTexNoise", 4, -7, "Breaking crosswind")
        for k, v in {
            "Vector": q.outputs[0],
            "Scale": 0.72,
            "Roughness": 0.61,
            "Detail": 2.5,
            "Distortion": 0.31,
        }.items():
            self.feed(gust, k, v)
        twist = self.math("MULTIPLY_ADD", gust.outputs["Fac"], 5.82, 5, -7, -2.91)
        parts = self.node("ShaderNodeSeparateXYZ", 1, -5)
        self.feed(parts, 0, pos)
        x, y, z = parts.outputs
        dx = self.math("ABSOLUTE", self.math("SUBTRACT", x, 66.0, 2, -5), None, 3, -5)
        dy = self.math("ABSOLUTE", self.math("ADD", y, 263.0, 2, -6), None, 3, -6)

        def falloff(v, a, b, col, row):
            remap = self.node("ShaderNodeMapRange", col, row)
            remap.interpolation_type = "SMOOTHERSTEP"
            for index, value in enumerate([v, a, b, 1.0, 0.0]):
                self.feed(remap, index, value)
            return remap.outputs[0]

        # Return to the recorded elevation well before the tessellation boundary.
        amp = self.math("MULTIPLY", falloff(dx, 16, 27, 6, -4), falloff(dy, 37, 59, 6, -6), 7, -4)
        crest = falloff(z, -1.07, 1.17, 7, -6)
        weight = self.math("MULTIPLY_ADD", crest, -0.46, 8, -6, 1.18)
        env = self.math("MULTIPLY", self.math("MULTIPLY", amp, weight, 9, -4), strength, 10, -4)
        ripple = 0.0
        # Directions are radians east through north. Gravity-wave dispersion in deep water.
        for i, (length, angle, height, shift) in enumerate(
            [
                (3.72, 0.65, 0.039, 0.64),
                (2.54, -0.50, 0.027, 4.1),
                (1.74, 0.18, 0.023, 2.57),
                (1.22, 1.16, 0.017, 5.81),
                (0.946, 0.51, 0.013, 1.7),
                (0.72, -0.89, 0.008, 3.31),
            ]
        ):
            k = tau / length
            y0 = -10 - i * 1.5
            dot = self.node("ShaderNodeVectorMath", 3, y0, f"{length:.2f} m")
            dot.operation = "DOT_PRODUCT"
            self.feed(dot, 0, pos)
            self.feed(dot, 1, (k * cos(angle), k * sin(angle), 0.47 * k))
            advance = self.math("MULTIPLY_ADD", t, -sqrt(9.81 * k), 4, y0, shift)
            phase = self.math("ADD", advance, dot.outputs["Value"], 5, y0)
            wind = self.math("MULTIPLY_ADD", twist, 0.46 + 0.126 * i, 6, y0, phase)
            term = self.math("SINE", wind, None, 7, y0)
            ripple = self.math("MULTIPLY_ADD", term, height, 8 + i * 0.5, y0, ripple)
        # Short disordered chops emerge as the water rises under a crosswind.
        froth = self.node("ShaderNodeTexNoise", 8, -22, "Broken ridgeline")
        for k, value in {
            "Vector": q.outputs[0],
            "Scale": 2.32,
            "Roughness": 0.62,
            "Detail": 1.86,
            "Distortion": 0.34,
        }.items():
            self.feed(froth, k, value)
        tear = self.math("MULTIPLY_ADD", froth.outputs["Fac"], 0.327, 9, -22, -0.1635)
        fresh = falloff(z, 1.21, 0.05, 8, -24)
        air = self.math("MULTIPLY_ADD", fresh, 0.86, 9, -24, 0.11)
        ripple = self.math("MULTIPLY_ADD", tear, air, 11, -21, ripple)
        disp = self.math("MULTIPLY", env, ripple, 11, -5)
        v = self.node("ShaderNodeCombineXYZ", 11, -3)
        self.feed(v, "Z", disp)
        return v.outputs[0]

    def finish(self, area, far, delta):
        offset = self.node("GeometryNodeSetPosition", 12, 0)
        self.feed(offset, "Geometry", area)
        self.feed(offset, "Offset", delta)
        join = self.node("GeometryNodeJoinGeometry", 14, 0)
        self.feed(join, 0, offset.outputs[0])
        self.feed(join, 0, far)
        self.group.links.new(join.outputs[0], self.final)


def refine(scene, level=3, strength=1.0):
    sea = scene.objects["Atlantic • spectral surface"]
    if sea.modifiers.get(MOD):
        return
    if len(sea.data.polygons) != 1220**2:
        raise ValueError("Close water requires the recorded 1,220-interval sea")
    move = sea.modifiers[0].type == "NODES"
    graph = Graph()
    patch, far = graph.sector(1220, level)
    offset = graph.travel(move, strength)
    graph.finish(patch, far, offset)
    mod = sea.modifiers.new(MOD, "NODES")
    mod.node_group = graph.group
