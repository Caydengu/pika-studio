"""Optional late pass on the static, exposed frozen section in the Atlantic set.

Apply once to the shared wall after the sea-light rig is complete. Distances in
metres. No modifier or external driver is required by the resulting material.
"""

import numpy as np

_WALL = "Visible frozen material • illustrative section"
_RIME = "Floe • attenuation and rime"
STAMP = "frozen_ledge_v1"


def _ease(t):
    a = np.clip(t, 0, 1)
    return a * a * (3 - 2 * a)


def _shape(mesh, n):
    shape = len(mesh.vertices) // n, n
    co = np.empty((*shape, 3), "f")
    mesh.vertices.foreach_get("co", co.ravel())
    top = co[-1]
    side = (top[:, 0] > 44.9) & (top[:, 1] > -289) & (top[:, 1] < 235)
    x, y, z = co[:, side].transpose(2, 0, 1)
    rng = np.random.default_rng(1581004)

    def field(u, v, du, dv):
        a, b = u / du, v / dv
        a = a - np.floor(a.min())
        b = b - np.floor(b.min())
        i, j = a.astype("i"), b.astype("i")
        a, b = a - i.astype("f"), b - j.astype("f")
        grid = rng.uniform(-1, 1, (j.max() + 2, i.max() + 2)).astype("f")
        low = grid[j, i] * (1 - a) + grid[j, i + 1] * a
        high = grid[j + 1, i] * (1 - a) + grid[j + 1, i + 1] * a
        return low * (1 - b) + high * b

    # Set a local grain for the broken shell. The long thin white layers can
    # still be traced across the broken edges under a few isolated plates.
    drift = field(y, z, 22.4, 11.9)
    tilt = field(y, z, 8.2, 6.4)
    clast = field(y + 0.39 * z, z - 0.18 * y, 1.17, 0.53)
    grit = field(y - 0.19 * z, z + 0.23 * y, 0.27, 0.21)
    bed = z + 0.58 * tilt + 0.17 * clast + 0.054 * grit
    folia = field(y, bed + 0.075 * y, 4.8, 0.65)
    scale = field(y + 0.13 * z, bed - 0.23 * y, 1.58, 0.32)
    fault = 0.41 * tilt + 0.105 * clast + 0.043 * grit

    # Planes end on two intersecting rakes. The cut surfaces make quiet
    # pools next to lifted margins. Avoid full-height corrugated flutes.
    loss = np.zeros_like(x)
    split = np.zeros_like(x)
    margin = np.zeros_like(x)
    far = _ease((y + 170) / 19)
    for mid, h, width, height, rake, grade, depth in _SLABS:
        j = np.abs(y[-1] - mid) < width + abs(rake) * height + 7
        v = bed[:, j] - h
        u = y[:, j] - mid - rake * v + fault[:, j]
        b = v - grade * u
        boundary = np.minimum(width - u - 0.29 * b, 0.76 * width + u + 0.12 * b)
        roof = np.minimum(height - b + 0.06 * u, 0.7 * height + b + 0.1 * u)
        contour = np.minimum(boundary * 1.34, roof * 1.78)
        plane = depth - 0.062 * u - 0.114 * b + 0.064 * folia[:, j]
        loss[:, j] = np.maximum(loss[:, j], np.minimum(plane, contour))
        margin[:, j] = np.maximum(margin[:, j], _ease(1.2 - abs(contour + 0.025) * 3.1))

    # Follow a few continuous cracks from narrow stress tips to wider
    # recesses. Occasional branches start inside their parent's chipped lip.
    for mid, h, run, rake, kink, radius, depth in _JOINTS:
        j = np.abs(y[-1] - mid) < run * (abs(rake) + abs(kink)) + 4
        v = z[:, j] - h
        u = y[:, j] - mid - rake * v - kink * np.maximum(v, 0) + 0.61 * fault[:, j]
        taper = _ease((run - abs(v + 0.16 * clast[:, j])) / (0.52 * run))
        r = radius * (0.48 + 0.52 * taper) * (1 + 0.29 * clast[:, j])
        gap = np.minimum(1 - u / r, 1 + u / (1.75 * r))
        split[:, j] = np.maximum(split[:, j], np.clip(gap, 0, 1) * taper * depth)
        rim = _ease(1 - np.abs(gap + 0.21) * 1.6) * taper
        margin[:, j] = np.maximum(margin[:, j], rim)

    # Near the water the old profile contains a continuous upturned lip.
    # Break it in longer, irregular pieces with an occasional broad fall.
    # Keep the original vertices on the water datum and under the deck.
    edge = _ease((y + 289) / 8) * _ease((235 - y) / 10)
    mask = edge * _ease((13.79 - z) / 1.13)
    impact = _ease(0.67 + 0.84 * tilt + 0.48 * drift + 0.34 * folia + 0.23 * clast)
    shelf = _ease((3.65 - bed + 1.85 * tilt + 0.51 * folia) / 1.19)
    flakes = _ease((0.56 * folia + 0.49 * clast + 0.68 * scale + 0.26 * grit - 0.12) * 4.4)
    raw = _ease(0.46 + 0.68 * drift + 0.86 * folia + 0.52 * clast + 0.22 * grit)
    # The low bank blends inwards to the old notch, leaving the deepest
    # pockets in place. Spread its break over different wave heights.
    bank = 44.54 + 0.52 * drift + 0.34 * tilt - 0.35 * impact + 0.143 * clast
    bank += 0.056 * scale - 0.14 * flakes + 0.16 * folia + 0.036 * grit
    # Vary the lip height across individual broken plates so the grazing
    # reflection does not travel uninterrupted along the entire hull.
    rim = _ease(0.47 + 1.46 * drift + 0.84 * tilt + 0.34 * clast)
    shore = 0.46 + 0.61 * impact + 0.34 * clast + 0.18 * scale
    shave = _ease((z - 0.14) / shore.clip(0.38, 1.52)) * shelf * far
    bank += 0.23 * rim - 0.07 * impact + 0.12 * raw
    target = x + shave * np.clip(bank - x, -2.61, 0.64) * 0.88
    rubbed = _ease(loss * 2.1 + 0.36 * raw + 0.76 * tilt + 0.35 * drift)
    patch = 44.81 + 0.29 * tilt + 0.21 * drift + 0.062 * folia + 0.033 * clast - loss
    cover = _ease((z - 1.18) / 1.68) * (0.145 + 0.574 * rubbed) * (1 - 0.58 * far)
    target += np.clip(patch - target, -1.82, 0.42) * cover
    crumble = (0.169 + 0.659 * raw + 0.37 * margin) * (0.049 * scale + 0.034 * grit - 0.102 * flakes)
    target += _ease((z - 0.42) / 1.18) * (crumble + 0.062 * margin - split)
    # Projecting ribs in the near bay shelter the unbroken glaze. Only the
    # channels between them have suffered deep slabbing. The protected
    # surfaces on the lee side catch a broad, warm grazing reflection.
    u = y + 0.21 * (bed - 6) - 0.29 * tilt
    crest = np.maximum(_ease((4.7 - abs(u + 248.1)) / 2.2), _ease((4.1 - abs(u + 237.8)) / 2.9))
    crest = np.maximum(crest, _ease((5.4 - abs(u + 265.7)) / 3.2))
    crest = np.maximum(crest, _ease((6.2 - abs(u + 257.9)) / 3.8))
    crest = np.maximum(crest, _ease((3.7 - abs(u + 227.6)) / 2.1))
    crest = np.maximum(crest * 0.92, (1 - far) * _ease(0.34 + 0.87 * drift + 0.56 * tilt))
    intact = (1 - 0.88 * crest) * (0.89 + 0.11 * far)
    co[:, side, 0] = x + mask * intact * (target - x)
    mesh.vertices.foreach_set("co", co.ravel())

    # Colour and scatter the exposed cores separately from the air-filled
    # chipped face. Reuse existing point fields for the combined material.
    tint = mesh.attributes[_RIME]
    rgba = np.empty((*shape, 4), "f")
    tint.data.foreach_get("color", rgba.ravel())
    colour = rgba[:, side]
    wet = _ease((3.34 - bed + 1.3 * drift + 0.74 * folia + 0.72 * tilt) / 2.46)
    core = _ease(0.15 + 2.4 * split + 0.32 * loss + 0.47 * raw + 0.34 * clast + 0.19 * scale)
    chalk = _ease(0.96 * margin + 0.48 * flakes + 0.39 * folia + 0.31 * tilt + 0.27 * clast - 0.07)
    dark = np.maximum((0.53 - 0.38 * crest) * core, wet) * (1 - 0.68 * chalk)
    for k, low in enumerate((0.21, 0.54, 0.74)):
        colour[:, :, k] *= 1 + mask * ((low - 1) * dark + 0.34 * chalk + 0.19 * crest)
    colour[:, :, 3] = np.maximum(colour[:, :, 3], mask * np.minimum(1, 0.59 + 0.36 * chalk + 0.23 * raw))
    rgba[:, side] = colour
    tint.data.foreach_set("color", rgba.ravel())
    # Wet, pitted low ledges scatter the grazing light most strongly on
    # the exposed, wave-cut side. Keep small smooth pockets between them.
    salt = mesh.attributes["Shelf rime"]
    coat = np.empty(shape, "f")
    salt.data.foreach_get("value", coat.ravel())
    pockets = _ease((2.65 - bed) / 1.08) * edge * far * (0.96 - 0.29 * rim)
    coat[:, side] = np.maximum(coat[:, side], pockets)
    salt.data.foreach_set("value", coat.ravel())
    mesh.update()


def _finish(tree):
    """Put a broken, thin skin over the compressed layers of the core."""
    bs = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
    bump = bs.inputs["Normal"].links[0].from_node
    origin = min(n.location.y - n.height for n in tree.nodes) - 320
    links = tree.links

    def node(kind, title, col, row):
        n = tree.nodes.new("ShaderNode" + kind)
        n.location = bs.location.x - 225 * col, origin - row * 325
        n.label = title
        return n

    def feed(n, i, value):
        if hasattr(value, "node"):
            links.new(value, n.inputs[i])
        else:
            n.inputs[i].default_value = value

    def muladd(title, a, b, c, col, row, clamp=False):
        m = node("Math", title, col, row)
        m.operation = "MULTIPLY_ADD"
        m.use_clamp = clamp
        for i, v in enumerate((a, b, c)):
            feed(m, i, v)
        return m.outputs[0]

    def field(title, p, scale, col, row):
        m = node("VectorMath", title, col, row)
        m.operation = "MULTIPLY"
        feed(m, 0, p)
        feed(m, 1, scale)
        n = node("TexNoise", title, col - 1, row)
        feed(n, "Vector", m.outputs[0])
        feed(n, "Scale", 1)
        feed(n, "Detail", 3.5)
        feed(n, "Roughness", 0.6)
        feed(n, "Distortion", 0.18)
        return n.outputs["Fac"]

    # Layer spacing changes through the section. Terminate the short pale
    # lenses where the grain turns to compressed clear ice.
    coord = node("TexCoord", "Hull coordinates", 12, 1).outputs["Object"]
    bed = field("Laminated pockets", coord, (0.57, 0.37, 2.18), 11, 0)
    shell = field("Disrupted strata", coord, (2.4, 2.1, 6.8), 11, 2)
    flake = muladd("Soft edge", shell, 0.59, bed, 9, 0)
    shards = muladd("Air lenses", flake, 8.2, -6.88, 8, 0, True)
    gray = muladd("Deep melt lines", flake, -9.3, 6.63, 8, 1, True)
    sat = muladd("Absorption", gray, 0.336, 0, 7, 1)
    sky = node("SeparateXYZ", "Height", 11, 4)
    feed(sky, 0, coord)
    above = muladd("White ice cap", sky.outputs["Z"], 0.31, -0.037, 10, 4, True)
    bloom = muladd("Trapped air", above, 0.243, 0.049, 9, 4)
    pale = muladd("Frost", shards, bloom, 0, 7, 0)
    socket = bs.inputs["Base Color"]
    for name, op, fac, color, col in (
        ("Depth", "MULTIPLY", sat, (0.058, 0.418, 0.639, 1), 6),
        ("Thin white facets", "MIX", pale, (0.92, 0.969, 0.99, 1), 5),
    ):
        n = node("MixRGB", name, col, 0)
        n.blend_type = op
        feed(n, 0, fac)
        feed(n, 1, socket.links[0].from_socket)
        feed(n, 2, color)
        links.new(n.outputs[0], socket)

    # Add edge relief only to partially frost-covered pockets. Maintain
    # the original displacements in the compressed, less reflective zones.
    height = bump.inputs["Height"]
    level = muladd("Peeling", shards, 0.151, height.links[0].from_socket, 6, 2)
    level = muladd("Incised", gray, -0.094, level, 5, 2)
    # Local hairline fractures stop where ice crimps and softens.
    plate = node("VectorMath", "Plane of separation", 11, 6)
    plate.operation = "MULTIPLY"
    feed(plate, 0, coord)
    feed(plate, 1, (0.22, 0.39, 0.25))
    offset = muladd("Crack deviation", shell, 0.035, -0.097, 10, 5)
    noise = muladd("Slight bow", bed, 0.158, offset, 9, 5)
    warp = node("VectorMath", "Crimp", 8, 6)
    warp.operation = "ADD"
    feed(warp, 0, plate.outputs[0])
    feed(warp, 1, noise)
    vein = node("TexVoronoi", "Stress boundaries", 7, 6)
    vein.feature = "DISTANCE_TO_EDGE"
    feed(vein, "Vector", warp.outputs[0])
    feed(vein, "Scale", 1)
    fine = muladd("Taper", vein.outputs["Distance"], -68, 1.14, 6, 6, True)
    drift = field("Brittle patches", coord, (0.11, 0.19, 0.24), 11, 8)
    patch = muladd("Brittle limits", drift, 8.5, -4.53, 8, 8, True)
    line = muladd("Fissure", fine, patch, 0, 5, 6)
    dark = node("MixRGB", "Blue parting", 4, 0)
    dark.blend_type = "MULTIPLY"
    feed(dark, 0, line)
    feed(dark, 1, socket.links[0].from_socket)
    feed(dark, 2, (0.159, 0.371, 0.544, 1))
    links.new(dark.outputs[0], socket)
    level = muladd("Thin fissure", line, -0.141, level, 4, 3)
    links.new(level, height)
    bump.inputs["Distance"].default_value = 0.101
    links.new(bump.outputs["Normal"], bs.inputs["Coat Normal"])
    # Grant a high microfacet roughness to pitted horizontal lip remnants.
    # Leave the grazing sheen of the vertical melt face undisturbed.
    normal = node("NewGeometry", "Face slope", 11, 10)
    tilt = node("SeparateXYZ", "Light-facing shelves", 10, 10)
    feed(tilt, 0, normal.outputs["Normal"])
    shelf = muladd("Sloping ledges", tilt.outputs["Z"], 1.55, -0.24, 9, 10, True)
    foot = muladd("Low shore", sky.outputs["Z"], -0.53, 1.13, 8, 10, True)
    pitting = muladd("Pitted shelves", shelf, foot, 0, 7, 10)
    rough = bs.inputs["Roughness"]
    wet = muladd("Glassy layers", gray, -0.119, rough.links[0].from_socket, 4, 1, True)
    frost = muladd("Roughened facets", shards, 0.127, wet, 3, 1, True)
    links.new(muladd("Pitted margins", pitting, 0.29, frost, 2, 1, True), rough)


def refine(scene):
    wall = scene.objects.get(_WALL)
    if not wall or wall.data.get(STAMP):
        return False
    mesh = wall.data
    if (
        mesh.shape_keys
        or wall.modifiers
        or _RIME not in mesh.attributes
        or "Shelf rime" not in mesh.attributes
    ):
        raise ValueError("Expected the static, prepared Atlantic section")
    _shape(mesh, wall["curve_count"])
    _finish(mesh.materials[0].node_tree)
    mesh[STAMP] = True
    return True


# (position along the hull, height, width, rise, rake, grade, relief)
_SLABS = (
    (-278.4, 5.78, 3.8, 2.7, 0.46, -0.37, 1.16),
    (-270.6, 8.9, 2.3, 3.1, -0.24, 0.16, 0.93),
    (-264.3, 5.9, 3.7, 1.58, -0.58, 0.35, 0.93),
    (-255.6, 10.4, 7.3, 1.81, 0.76, -0.24, 0.98),
    (-250.3, 5.82, 3.6, 1.24, -0.12, 0.34, 0.74),
    (-246.7, 4.99, 2.2, 3.42, -0.48, 0.19, 1.16),
    (-242.6, 4.52, 5.7, 1.13, 0.46, -0.18, 1.06),
    (-237.7, 8.19, 2.1, 2.33, 0.76, -0.35, 0.84),
    (-233.5, 5.73, 3.5, 1.48, 0.41, 0.15, 0.96),
    (-226.5, 4.4, 4.26, 2.42, -0.41, 0.39, 1.26),
    (-220.9, 9.7, 4.6, 2.33, 0.14, 0.24, 1.13),
    (-215.8, 6.22, 6.12, 1.65, -0.32, -0.19, 1.08),
    (-205.1, 5.48, 3.21, 2.27, -0.67, 0.31, 1.32),
    (-190, 4.2, 9.5, 3.1, 0.57, 0.085, 1.45),
    (-159, 5.3, 8.12, 2.9, 0.11, -0.19, 1.41),
    (-109, 9.6, 16.1, 2.7, -0.65, 0.12, 1.16),
    (-47, 5.1, 18.3, 2.1, 0.53, -0.103, 1.34),
    (-19, 8.1, 7.3, 3.7, 0.27, 0.16, 1.46),
    (7, 5.1, 6.3, 2.63, -0.31, -0.14, 1.37),
    (55, 5.6, 9.7, 2.65, -0.59, -0.15, 1.73),
    (105, 9.13, 11.2, 2.7, -0.19, 0.16, 1.32),
    (156, 5.4, 14.7, 2.18, 0.65, 0.19, 1.33),
    (218, 6.6, 9.12, 2.46, -0.65, -0.23, 1.62),
)

# (position, height, half-length, slope, change in slope, radius, depth)
_JOINTS = (
    (-271.2, 5.3, 4.7, -0.52, 0.28, 0.22, 0.74),
    (-258.9, 7.8, 5.9, 0.31, -0.61, 0.15, 0.63),
    (-251.5, 5.43, 3.3, -0.17, -0.46, 0.113, 0.53),
    (-245.36, 6.24, 4.54, -0.61, 0.23, 0.19, 0.81),
    (-244.63, 6.92, 2.25, 1.07, 0.22, 0.083, 0.33),
    (-238.3, 5.64, 2.65, 1.44, -0.58, 0.142, 0.47),
    (-230.9, 5.71, 4.97, 0.32, -0.61, 0.23, 0.69),
    (-231.71, 5.23, 2.67, 1.71, -0.31, 0.108, 0.38),
    (-223.72, 4.17, 2.95, -0.61, -0.25, 0.132, 0.58),
    (-212.1, 8.16, 5.7, -0.32, -0.28, 0.3, 1.15),
    (-197.8, 6.97, 3.8, 0.29, 0.47, 0.18, 0.57),
    (-134.4, 5.87, 4.94, -0.57, 0.38, 0.56, 1.07),
    (-78.4, 8.95, 4.52, 0.43, -0.58, 0.53, 0.86),
    (-51.3, 4.56, 3.43, 0.78, 0.49, 0.46, 0.72),
    (-8.3, 7.2, 5.33, 0.69, -0.44, 0.68, 1.23),
    (41.6, 6.2, 4.21, -0.62, 0.26, 0.48, 0.79),
    (46.5, 4.17, 3.51, -0.31, -0.47, 0.57, 0.91),
    (68.3, 8.21, 4.65, 0.64, -0.42, 0.68, 1.19),
    (119.7, 6.1, 5.37, 0.41, -0.72, 0.71, 1.41),
    (172.73, 8.4, 4.26, -0.57, -0.58, 0.67, 1.14),
    (206.39, 5.78, 5.07, 0.28, 0.31, 0.49, 0.87),
)
