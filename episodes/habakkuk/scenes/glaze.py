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

    shore()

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
    ice = g.mix(color.links[0].from_socket, (0.165, 0.342, 0.472), damp)
    ice = g.mix(ice, (0.471, 0.255, 0.104), g.mul(skin, fiber))
    soaked, bloom, planar = g.xyz(g.attribute("Worn surface", "Color"))
    haze = g.noise(g.vec("MULTIPLY", p, (0.29, 0.41, 0.85)), 0.72, 5.3, 0.66, 0.32)
    fracture = g.range(
        g.add(g.mul(grit, 0.33), g.add(g.mul(g.sub(haze, 0.5), 1.38), soaked)), 0.05, 0.91
    )
    rime = g.range(g.add(bloom, g.add(g.mul(grit, 0.74), g.mul(g.sub(bed, 0.5), 0.96))), 0.52, 1.23)
    tone = g.mix((0.651, 0.813, 0.916), (0.084, 0.368, 0.594), fracture)
    capped = g.mix(tone, (0.91, 0.945, 0.963), rime)
    air = g.range(g.add(g.mul(planar, 0.3), g.mul(rime, 0.55)), 0, 0.74, 0.247, 0.603)
    pale = g.mix(ice, capped, air)
    bottom = g.range(g.add(z, g.mul(g.sub(haze, 0.5), 6.71)), 0.44, 2.67, 0.46, 0.0)
    depth = g.mul(g.range(g.add(soaked, g.mul(g.sub(bed, 0.5), 0.83)), 0.15, 0.98), 0.39)
    facing = g.mix(pale, (0.024, 0.278, 0.536), depth)
    # Wet patches and hard-packed rime meet in irregular lenses along
    # the waterline. Put the last sheet of runoff over both.
    glaze = g.mix(facing, (0.042, 0.19, 0.285), bottom)
    tide = g.add(z, g.add(g.mul(g.sub(haze, 0.5), 3.4), g.mul(g.sub(press, 0.5), 1.5)))
    foot = g.mul(g.range(tide, 1.81, 3.96, 1, 0), g.range(z, -0.24, 0.51))
    salt = g.mul(
        foot,
        g.range(
            g.add(
                g.mul(g.sub(soak, 0.5), 0.94), g.add(g.mul(g.sub(haze, 0.5), 0.73), g.mul(channel, 0.65))
            ),
            0.06,
            0.47,
            0.21,
            1.0,
        ),
    )
    snow = g.mix(
        (0.16, 0.362, 0.486), (0.623, 0.777, 0.81), g.range(g.add(press, g.mul(grit, 0.5)), 0.218, 0.77)
    )
    g.t.links.new(g.mix(glaze, snow, g.mul(salt, 0.745)), color)
    rime = g.mx(rime, salt)

    g.t.links.new(
        g.add(rough.links[0].from_socket, g.add(g.mul(fracture, -0.073), g.mul(rime, 0.25))), rough
    )
    g.set("Coat Weight", g.mul(g.original("Coat Weight"), g.range(rime, 0, 1, 0.54, 0.031)))
    g.set("Specular IOR Level", g.range(rime, 0.07, 0.85, 0.411, 0.102))
    g.set("Subsurface Weight", g.range(fracture, 0.13, 0.88, 0.32, 0.55))
    g.set("Subsurface Scale", 0.51)
    bump = g.original("Normal").node
    g.feed(bump, "Distance", 0.061)
    relief = g.add(g.mul(g.sub(bed, 0.5), 0.45), g.mul(grit, 0.46))
    g.feed(bump, "Height", g.sub(bump.inputs["Height"].links[0].from_socket, g.mul(skin, relief)))
    g.finish()
    g.mat["pressed_grain"] = True


def shore():
    """Use one profile for the contact simulation and the camera, even on a still."""

    wall = bpy.context.scene.objects["Visible frozen material • illustrative section"]
    if "Worn surface" in wall.data.attributes:
        return
    _scallops(wall)


def _scallops(wall):
    """Break exposed joints into uneven planes high enough to clear the water."""

    import numpy as np

    def ramp(value):
        a = np.clip(value, 0, 1)
        return a * a * (3 - 2 * a)

    mesh = wall.data
    shape = len(mesh.vertices) // wall["curve_count"], wall["curve_count"]
    coords = np.empty(shape + (3,), "f")
    mesh.vertices.foreach_get("co", coords.ravel())
    x, y, _ = coords.transpose(2, 0, 1)
    section = (x[-1] > 43) & (y[-1] > -287) & (y[-1] < -177)
    if not np.any(section):
        raise ValueError("Expected the exposed side of the Habakkuk ice wall")
    X, Y, Z = coords[:, section].transpose(2, 0, 1)
    rng = np.random.default_rng(2849123)

    def drift(a, b, dx, dz):
        i, j = (a + 330) / dx, (b + 90) / dz
        x, y = np.floor(i).astype("i"), np.floor(j).astype("i")
        fx, fy = i - x, j - y
        grid = rng.uniform(-1, 1, (y.max() + 2, x.max() + 2)).astype("f")
        lo = grid[y, x] * (1 - fx) + grid[y, x + 1] * fx
        hi = grid[y + 1, x] * (1 - fx) + grid[y + 1, x + 1] * fx
        return lo * (1 - fy) + hi * fy

    flow = drift(Y, Z, 10.3, 7.15)
    shell = drift(Y, Z - 0.31 * flow + 0.29 * Y, 3.46, 0.96)
    tear = drift(Y, Z + 0.125 * Y, 0.86, 0.51)
    flake = drift(Y, Z, 0.49, 0.37)
    lean = drift(Y, Z, 14.2, 15.1)
    split = Z + flow * 0.43 + shell * 0.23 + tear * 0.14 + 0.063 * flake
    plate = drift(Y, split - 0.15 * Y, 5.7, 1.6)
    # Sweep the remaining fracture marks around the edges of crumbling slabs.
    depth = np.zeros_like(X)
    for at, height, w, rise, tilt, rake, cut in (
        (-267.5, 6.84, 7.5, 1.71, -0.49, 0.78, 1.23),
        (-260.2, 3.17, 6.61, 3.64, 0.29, -0.71, 1.37),
        (-251.66, 4.12, 1.34, 3.44, -0.13, 0.413, 1.01),
        (-246.45, 9.22, 1.28, 0.45, -0.27, 0.59, 0.36),
        (-242.15, 3.03, 5.47, 1.78, 0.243, -0.46, 1.17),
        (-234.47, 6.71, 1.26, 3.39, 0.44, -0.59, 1.22),
        (-226.7, 3.76, 6.35, 1.74, -0.29, 0.74, 1.15),
        (-219.7, 7.91, 4.81, 1.86, -0.53, 0.39, 1.28),
        (-205.0, 5.91, 6.41, 4.87, 0.41, 0.28, 1.63),
    ):
        v = split - height
        u = Y - at - v * rake + 0.293 * flow + 0.22 * shell + 0.084 * tear
        lip = rise - v + u * tilt - 0.022 * u**2 - 0.111 * shell + 0.141 * plate
        foot = rise + v - u * tilt * 0.43 + 0.52 * flow
        side = np.minimum(w + u + v * 0.15, w * 0.84 - u - 0.24 * v)
        plane = cut - v * 0.127 - u * 0.043 + 0.197 * plate + 0.065 * flake
        depth = np.maximum(
            depth, np.minimum(np.minimum(lip * 2.3, foot * 1.1), np.minimum(1.45 * side, plane))
        )

    band = split + 1.41 * lean + 0.82 * flow + 0.48 * shell
    chip = ramp((0.36 * flow + 0.48 * shell + 0.53 * plate + 0.24 * tear + 0.16 * flake - 0.03) * 3.71)
    ledge = ramp(3.11 - band) * (0.63 + 0.44 * chip)
    field = (
        ramp((Y + 285) / 12) * ramp((-185 - Y) / 17) * ramp((13.75 - Z) / 1.27) * ramp((Z - 1.17) / 1.18)
    )
    hollow = np.maximum(depth, ledge)
    floor = ramp(3.45 - (Z + 0.74 * flow + 0.53 * lean))
    burl = drift(Y + split * 0.158, split + 0.103 * Y, 2.13, 0.45)
    chip2 = ramp((0.24 * burl + 0.15 * flake + 0.46 * plate + 0.25 * lean + 0.31 * flow) * 3.7)
    plane = 44.95 + 0.29 * lean - hollow + 0.096 * shell + 0.083 * burl + 0.185 * flow + 0.142 * plate
    erase = ramp(0.42 + 0.63 * depth + 0.29 * lean + 0.15 * plate + 0.14 * flow) * 0.87
    detail = -0.069 * chip - 0.105 * chip2 + 0.021 * flake + 0.039 * shell
    # Let the exposed planes melt in short, separate steps. The lower
    # edge is wet and a little darker where the waves pass over it.
    lower = ramp((Z - 0.46) / 0.95) * ramp((3.87 - Z + 0.99 * flow + 0.85 * shell) / 1.16)
    lip = ramp((0.35 * shell - 0.32 * plate - 0.39 * burl + 0.22 * lean + 0.18 * tear - 0.021) * 3.24)
    step = 0.095 * plate + 0.109 * flow - 0.33 * lip - 0.148 * chip2
    icework = drift(Y - 0.11 * Z, Z + 0.21 * Y - 0.29 * flow, 1.31, 0.31)
    nicks = ramp((0.34 * tear + 0.53 * plate + 0.29 * shell + 0.71 * icework + 0.18 * flake) * 3.4)
    step -= 0.078 * nicks + 0.061 * icework
    trim = ramp((Y + 284) / 11) * ramp((-185 - Y) / 18) * lower
    # Preserve the unbroken upper planes in the lee and open the wet
    # notch only where the crumbling wall catches a returning wave.
    swath = ramp((0.43 + 0.48 * flow + 0.13 * plate + 0.109 * shell + 0.28 * lean) * 1.41)
    field *= 0.39 + 0.56 * swath
    x[:, section] = (
        X + field * (np.minimum(0.21, plane - X) * erase + detail + 0.088 * lean) + trim * step
    )
    mesh.vertices.foreach_set("co", coords.ravel())
    for name in ("chasm", "clefts"):
        arr = np.empty(shape, "f")
        att = mesh.attributes[name]
        att.data.foreach_get("value", arr.ravel())
        arr[:, section] *= 1 - erase * field
        att.data.foreach_set("value", arr.ravel())
    tint = mesh.attributes.new("Worn surface", "FLOAT_COLOR", "POINT")
    colors = np.empty(shape + (4,), "f")
    colors[:] = 0

    wet = ramp(
        0.23 + 0.47 * lean - 0.09 * chip - 0.38 * shell + 0.68 * plate + 0.46 * depth + 0.34 * floor
    )
    white = ramp(
        0.46 + 0.27 * lean - 0.25 * depth + 0.46 * chip + 0.74 * chip2 - 0.11 * plate + 0.24 * burl
    )
    damp = field * wet * (1 - 0.65 * white)
    dust = ramp(0.22 + 0.63 * chip + 0.41 * chip2 + 0.47 * shell + 0.28 * lean)
    dry = ramp(0.84 * white + 0.56 * dust + 0.37 * floor - 0.36 * wet)
    # Store wet pockets, opaque rime, laid-back joints and blend weight.
    colors[:, section, 0] = damp
    colors[:, section, 1] = np.maximum(field * dry, trim * (0.88 - 0.31 * chip))
    colors[:, section, 2] = field * erase
    colors[:, section, 3] = field
    tint.data.foreach_set("color", colors.ravel())
    mesh.update()
