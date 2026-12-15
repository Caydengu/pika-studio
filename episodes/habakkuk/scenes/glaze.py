"""A little compressed grain under the melt film of the close island shot."""

import bpy


def refine():
    """Set broken beds of compact ice and pulp into the existing lit surface."""
    scene = bpy.context.scene
    if scene.name != "island":
        return
    wall = scene.objects.get("Visible frozen material • illustrative section")
    if not wall or wall.active_material.get("pressed_grain"):
        return
    from breakers import ContactShader

    g = ContactShader(wall, "Compressed grain | wet tracks")
    # Leave the animating sheet of spray and runoff on top of the new colour.
    color = g.bs.inputs["Base Color"]
    rough = g.bs.inputs["Roughness"]
    if "surge_front" in wall.data.attributes:
        color = color.links[0].from_node.inputs[1]
        rough = rough.links[0].from_node.inputs[1]

    p = g.node("TexCoord").outputs["Object"]
    x, y, z = g.xyz(p)
    face = g.range(g.mx(g.attribute("chasm"), g.attribute("clefts")), 0.03, 0.47, 1.0, 0.0)
    skin = g.mul(face, g.range(z, 1.45, 4.4))

    # Follow the horizontal lift of the material, interrupted where the face spalls.
    drift = g.noise(p, 0.31, 3.5, 0.58)
    h = g.add(z, g.mul(g.sub(drift, 0.5), 1.08))
    bed = g.noise(g.combine(g.mul(x, 0.47), g.mul(y, 0.23), h), 1.23, 2.8, 0.61, 0.28)
    fleck = g.noise(g.vec("MULTIPLY", p, (2.66, 1.62, 5.48)), 1, 2.4, 0.57)
    channel = g.noise(g.vec("MULTIPLY", p, (0.8, 0.76, 0.105)), 1.3, 3.5, 0.57, 0.23)
    grit = g.sub(fleck, 0.5)
    press = g.add(bed, g.mul(grit, 0.52))
    soak = g.add(g.mul(g.sub(channel, 0.5), 0.74), press)
    damp = g.mul(skin, g.range(soak, 0.47, 0.76, 0.055, 0.71))
    fiber = g.mul(g.range(drift, 0.49, 0.66), g.range(press, 0.5, 0.22, 0, 0.61))
    ice = g.mix(color.links[0].from_socket, (0.045, 0.249, 0.409), damp)
    ice = g.mix(ice, (0.471, 0.255, 0.104), g.mul(skin, fiber))
    g.t.links.new(ice, color)
    g.t.links.new(g.sub(rough.links[0].from_socket, g.mul(damp, 0.22)), rough)
    bump = g.original("Normal").node
    relief = g.add(g.mul(g.sub(bed, 0.5), 0.45), g.mul(grit, 0.46))
    g.feed(bump, "Height", g.sub(bump.inputs["Height"].links[0].from_socket, g.mul(skin, relief)))
    g.finish()
    g.mat["pressed_grain"] = True
