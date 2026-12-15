"""Atlantic water detail for the approach and the wide cover camera.

The displaced simulation supplies the compression field and wave heights.
Small wind waves cross the larger periods. Sea fog near the horizon changes
only the radiance reaching the camera. Studio lights keep their photometry.
"""

import math

import bpy
from mathutils import Vector
from scenic import Shader
from water import rectangle


def fog(start=637.0, half=570.0, exponent=1.21):
    """Fog beyond start. Contrast halves at start + half metres."""
    tree = bpy.data.node_groups["Sea air | camera path"]
    distance = next(n for n in tree.nodes if n.type == "CAMERA").outputs["View Distance"]
    path = next(
        n
        for n in tree.nodes
        if n.type == "MATH"
        and n.operation == "POWER"
        and not n.inputs[0].is_linked
        and abs(n.inputs[0].default_value - math.e) < 0.01
    )

    def calc(op, a, b, x, y):
        m = tree.nodes.new("ShaderNodeMath")
        m.operation = op
        m.location = path.location + Vector((x, y))
        for src, dst in zip((a, b), m.inputs):
            if isinstance(src, (int, float)):
                dst.default_value = src
            else:
                tree.links.new(src, dst)
        return m

    slope = path.inputs[1].links[0].from_socket
    extra = calc("SUBTRACT", distance, start, -1400, -700)
    d = calc("MAXIMUM", extra.outputs[0], 0, -1160, -700)
    power = calc("POWER", d.outputs[0], exponent, -890, -700)
    weight = calc("MULTIPLY", power.outputs[0], -math.log(2) / half**exponent, -650, -700)
    scatter = calc("ADD", slope, weight.outputs[0], -350, -250)
    tree.links.new(scatter.outputs[0], path.inputs[1])
    extra.label = "Clear foreground (m)"
    weight.label = "Extinction over open water"


def _toe(g, x, y):
    # Project the lower edge of the ice onto the horizontal surface. Positive distances extend into the water.
    nose = g.range(y, 238.0, 305.0)
    width = g.sub(45.4, g.mul(20.0, g.mul(nose, nose)))
    edge = rectangle(g, x, y, width, 304.0, 11.0)
    u = g.sub(g.ab(x), 31.63)
    v = g.add(y, 304.38)
    end = g.sub(g.mul(u, 0.483), g.mul(v, 0.876))
    shoulder = g.sub(g.mul(g.sub(u, 10.7), 0.897), g.mul(g.sub(v, 5.9), 0.442))
    return g.mx(edge, g.mx(end, shoulder))


def wind(chop=0.61, air=1.0):
    """Thread old foam through the incoming waves and roughen their reflections."""
    g = Shader.__new__(Shader)
    g.mat = bpy.data.materials["Atlantic | white water"]
    g.t = g.mat.node_tree
    g.out = next(n for n in g.t.nodes if n.type == "OUTPUT_MATERIAL")
    g.bs = next(n for n in g.t.nodes if n.type == "BSDF_PRINCIPLED")
    final = g.bs.inputs["Base Color"].links[0].from_node
    bump = g.bs.inputs["Normal"].links[0].from_node
    source = final.inputs[0].links[0].from_socket
    old_rough = g.bs.inputs["Roughness"].links[0].from_socket
    old_height = bump.inputs["Height"].links[0].from_socket
    p = g.pos()
    x, y, z = g.xyz(p)
    edge = _toe(g, x, y)

    # Advect low-lying froth in the direction of the dominant swell.
    move = g.shift(p, (1.13, 0.614, 0))
    a, b, c = g.xyz(move)
    along = g.add(g.mul(a, 0.8575), g.mul(b, 0.5145))
    across = g.sub(g.mul(b, 0.8575), g.mul(a, 0.5145))
    drift = g.noise(move, 0.094, 3.3, 0.55, 0.18)
    curl = g.noise(
        g.combine(g.mul(along, 0.76), g.mul(across, 1.42), g.mul(z, 0.37)), 0.39, 3.1, 0.62, 0.34
    )
    shear = g.add(g.mul(g.sub(drift, 0.5), 7.65), g.mul(g.sub(curl, 0.5), 1.69))
    elongated = g.combine(g.mul(along, 0.21), g.add(across, shear), g.mul(z, 0.84))
    windrows = g.noise(elongated, 0.7, 3.65, 0.609, 0.24)
    grain = g.noise(move, 2.32, 2.35, 0.63, 0.37)
    salt = g.add(g.mul(grain, 0.37), g.mul(windrows, 0.63))

    # Make a ragged, curling edge along a break. Open thin channels of dark
    # water through the large patches instead of filling a whole crest.
    foam = g.attribute("foam")
    lace = g.range(g.ab(g.sub(windrows, 0.467)), 0.012, 0.083, 1, 0)
    foam_net = g.add(g.mul(g.range(salt, 0.419, 0.604, 0.01, 1), 0.74), g.mul(lace, 0.55))
    tip = g.range(g.add(z, g.mul(shear, 0.18)), 0.37, 1.59, 0.0, 1)
    old = g.mul(source, g.range(curl, 0.30, 0.696, 0.2, 0.994))
    spray = g.mul(g.mul(g.range(foam, 0.047, 0.79), foam_net), g.add(0.48, g.mul(tip, 1.12)))
    threads = g.mul(g.range(windrows, 0.54, 0.738), g.range(drift, 0.409, 0.65))
    streaks = g.mul(threads, g.add(g.mul(tip, 0.203), 0.054))
    outside = g.mx(g.mx(old, spray), streaks)

    # Two intersecting fronts of return wash. Water that has drained back
    # down the ice crosses a fresher crest moving toward it.
    lobe = g.noise(g.combine(g.mul(x, 0.088), g.mul(y, 0.067), g.mul(z, 0.143)), 0.48, 3.71, 0.59, 0.27)
    folded = g.add(g.add(g.mul(g.sub(lobe, 0.5), 39), g.mul(shear, 1.8)), g.mul(g.sub(grain, 0.5), 1.87))
    r = g.add(edge, folded)
    wash = g.mul(
        g.range(g.add(edge, g.mul(folded, 0.35)), 1.36, 18, 1, 0),
        g.range(g.add(z, g.mul(shear, 0.24)), -0.96, 0.97, 0.093, 1),
    )
    fans = g.range(g.ab(g.sub(r, 4.42)), 0.38, 2.83, 1, 0)
    cracks = g.range(g.ab(g.sub(g.add(edge, g.mul(shear, 1.76)), 10.5)), 0.23, 2.43, 1, 0)
    cross = g.mx(fans, g.mul(cracks, 0.74))
    shelf = g.mul(wash, g.add(g.mul(foam_net, g.add(0.18, g.mul(cross, 1.23))), g.mul(threads, 0.78)))
    result = g.mn(1, g.mul(air, g.mx(outside, shelf)))
    # Preserve the water's colour in the channels. The previous broad
    # foam mask contributes geometry but no opaque footprint.
    g.feed(final, 0, result)
    rough = g.add(g.mul(old_rough, 0.79), g.add(g.mul(result, 0.296), 0.024))
    g.set("Roughness", rough)

    # Resolve a second, shorter wind sea. Its crests follow another
    # direction and travel at a different speed to the streaks of foam.
    travel = g.shift(p, (0.64, -0.391, 0.0))
    u, v, w = g.xyz(travel)
    cap = g.noise(
        g.combine(
            g.sub(g.mul(u, 0.88), g.mul(v, 0.49)),
            g.add(g.mul(v, 0.281), g.mul(u, 0.183)),
            g.mul(w, 0.52),
        ),
        0.81,
        2.66,
        0.564,
        0.231,
    )
    roll = g.noise(
        g.combine(g.mul(along, 0.51), g.mul(across, 0.207), g.mul(w, 0.37)), 0.44, 3.34, 0.543, 0.323
    )
    ripple = g.add(g.mul(cap, g.range(roll, 0.34, 0.68, 0.64, 1.19)), g.mul(roll, 2.88))
    g.feed(bump, "Height", g.add(old_height, g.mul(ripple, chop)))
    g.finish()
