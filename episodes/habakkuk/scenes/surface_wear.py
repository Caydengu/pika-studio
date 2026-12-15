"""Localized runoff, damp sole marks and worn end bars for the sealed apron."""

import bpy

from scenic import Shader


class _Wear(Shader):
    def __init__(self, mat):
        # Reuse the live ramp shader, including the existing asphalt and snow.
        self.mat = mat
        self.t = mat.node_tree
        self.out = next(n for n in self.t.nodes if n.type == "OUTPUT_MATERIAL")
        self.bs = next(n for n in self.t.nodes if n.type == "BSDF_PRINCIPLED")
        self.pos_ws = next(n for n in self.t.nodes if n.type == "NEW_GEOMETRY").outputs["Position"]
        self.x, self.y, _ = self.xyz(self.pos_ws)

    def ramp_input(self, low, high):
        # Identify ramp.py's endpoint pair, independent of node names and layout.
        (node,) = (
            n
            for n in self.t.nodes
            if n.type == "MAP_RANGE"
            and abs(n.inputs[1].default_value - low) < 1e-5
            and abs(n.inputs[2].default_value - high) < 1e-5
        )
        return node.inputs[0]

    def field(self, u, v, depth=3):
        return self.noise(self.vec("MULTIPLY", self.pos_ws, (u, v, 1)), 1, depth, 0.62)

    def distance(self, point, centre):
        n = self.node("VectorMath")
        n.operation = "DISTANCE"
        self.feed(n, 0, point)
        self.feed(n, 1, centre)
        return n.outputs["Value"]

    def soles(self):
        # Heel and forefoot centre in metres, from the planted phases of the
        # fitter's carry loop at frames -9, -23, -37, -51 and -65. Leave the
        # impressions stationary when the fitter walks out of the shot.
        contact = (
            (15.9502, -227.6760, 16.0365, -227.5545, 0.82),
            (15.6701, -228.3112, 15.7748, -228.2052, 1.00),
            (15.0932, -228.6974, 15.1794, -228.5759, 0.75),
            (14.8130, -229.3326, 14.9177, -229.2266, 0.86),
            (14.2361, -229.7188, 14.3224, -229.5972, 0.52),
        )
        stamp = 0
        for hx, hy, tx, ty, strength in contact:
            heel = self.distance(self.pos_ws, (hx, hy, 15.8))
            pad = self.distance(self.pos_ws, (tx, ty, 15.8))
            d = self.mn(self.mul(heel, 17.3), self.mul(pad, 13.7))
            stamp = self.mx(stamp, self.range(d, 0.70, 1.16, strength, 0))
        return self.mul(stamp, self.range(self.field(41, 34, 2), 0.32, 0.495, 0.12, 1))

    def hollow(self, x, y, rx, ry):
        delta = self.vec("SUBTRACT", self.pos_ws, (x, y, 15.8))
        scale = self.vec("MULTIPLY", delta, (1 / rx, 1 / ry, 1))
        return self.range(self.distance(scale, (0, 0, 0)), 0, 1, 1, 0)

    def apron(self):
        wet = self.ramp_input(0.355, 0.658)
        coat = self.bs.inputs["Coat Weight"].links[0].from_node
        film = coat.inputs[0].links[0].from_socket
        targets = [link.to_socket for link in film.links]
        level = wet.links[0].from_socket
        # The raised patches shed their film. Rainwater in the adjacent
        # hollows smooths out some of the rough aggregate.
        basin = self.mx(self.hollow(15.58, -229.42, 3.38, 4.33), self.hollow(18.78, -230.92, 1.74, 3.54))
        runoff = self.add(self.field(0.84, 0.51, 5), self.mul(self.field(9.3, 4.6), 0.33))
        height = self.add(runoff, self.mul(basin, 0.091))
        edge = self.range(basin, 0.05, 0.48)
        dry = self.mul(edge, self.range(height, 0.771, 0.863))
        water = self.mul(edge, self.range(height, 0.598, 0.696, 1, 0))
        stamp = self.soles()
        transfer = self.mul(water, 0.83)
        # Rubber soles pick up the top film and leave a damp broken contact.
        dry = self.mx(dry, stamp)
        transfer = self.mul(transfer, self.sub(1, stamp))
        # Leave the height field alone. Feeding a film discontinuity into
        # bump height would emboss the liquid at the circumference.
        bump = self.bs.inputs["Normal"].links[0].from_node
        self.feed(
            bump, "Strength", self.range(transfer, 0, 1, bump.inputs["Strength"].default_value, 0.15)
        )
        rough = self.bs.inputs["Roughness"]
        roughness = rough.links[0].from_socket
        self.t.links.new(self.add(roughness, self.mul(stamp, 0.19)), rough)
        h = self.mul(film, self.sub(1, self.mul(dry, 0.88)))
        h = self.add(h, self.mul(transfer, self.sub(1, h)))
        for socket in targets:
            self.t.links.new(h, socket)
        self.t.links.new(self.add(level, self.sub(self.mul(transfer, 0.20), self.mul(dry, 0.101))), wet)

    def bars(self):
        paint = self.ramp_input(0.335, 0.55)
        weather = paint.links[0].from_socket
        end = self.ab(self.sub(self.ab(self.y), 285))
        area = self.mul(self.range(end, 7.86, 8.22, 1, 0), self.range(self.ab(self.x), 2, 2.4))
        area = self.mul(area, self.range(self.ab(self.x), 28.5, 30, 1, 0))
        # Long travelling scuffs, unevenly renewed paint and a more fragile
        # outer lip. Feed into the existing chipped-paint response.
        traffic = self.range(self.ab(self.x), 4, 20, 1, 0)
        polish = self.range(self.field(2.48, 0.089), 0.51, 0.68)
        flake = self.add(self.field(0.75, 0.53, 4), self.mul(self.field(0.17, 0.061), 0.72))
        chip = self.range(flake, 0.899, 1.075)
        abrasion = self.mul(polish, self.add(0.033, self.mul(traffic, 0.103)))
        loss = self.add(self.mul(chip, 0.143), self.add(abrasion, self.range(end, 7.38, 7.90, 0, 0.07)))
        self.t.links.new(self.sub(weather, self.mul(area, loss)), paint)


def refine():
    """Apply once after shift.refine(). The marks stay fixed in deck space."""
    mat = bpy.data.materials.get("Apron | sealed joints, slush and abraded paint")
    if not mat or mat.get("localized_wear"):
        return
    wear = _Wear(mat)
    wear.apron()
    wear.bars()
    wear.finish()
    mat["localized_wear"] = True
