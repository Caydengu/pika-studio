"""Low marine haze. Keep the upper layer against the light. Give the lowest
bank its own irregular contour, dark base and narrow line of warmed mist.
All levels are approximations for the lighting of this shot.
"""

import bpy
from scenic import Shader


def _bank(g, direction, tint, weight, factor):
    z = g.xyz(direction)[2]
    # Faint descending streaks from the higher cloud deck. The low,
    # almost horizontal layer is far away enough to follow view angle.
    p = g.vec("MULTIPLY", direction, (1.12, 1, 2.87))
    storm = g.sub(g.noise(p, 6.2, 4.62, 0.554, 0.325), 0.5)
    lines = g.vec("MULTIPLY", direction, (1, 1, 9.8))
    banks = g.sub(g.noise(lines, 4.89, 4.93, 0.587, 0.459), 0.5)
    wisps = g.sub(g.noise(lines, 21.58, 3.3, 0.568, 0.283), 0.5)
    var = g.add(g.mul(banks, 0.72), g.mul(wisps, 0.38))
    h = g.add(g.add(z, g.mul(storm, 0.016)), g.mul(var, 0.013))
    rim = g.range(g.ab(g.sub(h, 0.0048)), 0.001, 0.014, 1, 0)
    dark = g.mul(g.range(h, 0.015, 0.037), g.range(h, 0.096, 0.042))
    gain = g.add(g.mul(var, 0.308), g.mul(storm, 0.245))
    gain = g.add(g.add(gain, g.mul(rim, 0.058)), g.mul(dark, -0.048))
    gain = g.add(gain, g.range(h, -0.027, 0.004, -0.104, 0.016))
    # Higher cloud shadows break up the far band of haze.
    x, y, _ = g.xyz(direction)
    steep = g.noise(
        g.combine(g.add(x, g.mul(z, 0.478)), g.mul(y, 0.73), g.mul(z, 0.455)), 19.7, 3.59, 0.556, 0.227
    )
    veil = g.mul(g.range(steep, 0.384, 0.67, -0.034, 0.071), g.range(storm, -0.16, 0.11))
    gain = g.add(gain, veil)
    fade = g.mul(g.range(z, -0.143, -0.04), g.range(z, 0.13, 0.038))
    k = g.mul(g.mul(weight, fade), factor)
    gray = g.add(1, g.mul(k, gain))
    warm = g.mul(k, g.add(g.mul(rim, 0.044), g.mul(storm, 0.104)))
    return g.vec("MULTIPLY", tint, g.combine(g.add(gray, warm), gray, g.sub(gray, g.mul(warm, 0.63))))


def marine_layer(scene, weight=1):
    g = Shader.__new__(Shader)
    g.t = scene.world.node_tree
    direction = next(n for n in g.t.nodes if n.type == "TEX_COORD").outputs["Generated"]
    mix = next(n for n in g.t.nodes if n.type == "BACKGROUND").inputs["Color"].links[0].from_node
    tint = mix.inputs[2].links[0].from_socket
    g.feed(mix, 2, _bank(g, direction, tint, weight, 1))
    g.out = next(n for n in g.t.nodes if n.type == "OUTPUT_WORLD")
    g.mat = scene.world
    g.finish()

    g.mat = bpy.data.node_groups["Sea air | camera path"]
    g.t = g.mat
    em = next(n for n in g.t.nodes if n.type == "EMISSION")
    d = next(n for n in g.t.nodes if n.type == "CAMERA").outputs["View Distance"]
    tint = em.inputs["Color"].links[0].from_socket
    ray = g.vec("MULTIPLY", g.node("NewGeometry").outputs["Incoming"], (-1.0,) * 3)
    falloff = g.range(d, 1240, 4480)
    # Keep a small luminance step against the low sky at the earth's limb.
    tinted = _bank(g, ray, tint, weight, g.range(d, 341, 1493))
    tint_scale = g.sub(1, g.mul(falloff, 0.104))
    g.feed(em, "Color", g.vec("MULTIPLY", tinted, g.combine(tint_scale, tint_scale, tint_scale)))
    g.out = next(n for n in g.t.nodes if n.type == "GROUP_OUTPUT")
    g.finish()
