"""Weather the exposed ice on the long approach. All distances are metres."""

import bpy
import numpy as np


_TINT = "Floe • attenuation and rime"


def _ramp(x):
    t = np.clip(x, 0, 1)
    return t * t * (3 - 2 * t)


def _surface(tree):
    """Use the amount of retained spray to graduate the dry and glazed lobes."""
    bs = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")

    def node(kind, row, col=1):
        n = tree.nodes.new("ShaderNode" + kind)
        n.location = bs.location.x - col * 260, 600 + 300 * row
        return n

    a = node("Attribute", 1, 2)
    a.attribute_name = _TINT
    tint = node("MixRGB", 0)
    tint.blend_type = "MULTIPLY"
    tint.inputs[0].default_value = 1
    base = bs.inputs["Base Color"]
    tree.links.new(base.links[0].from_socket, tint.inputs[1])
    tree.links.new(a.outputs["Color"], tint.inputs[2])
    tree.links.new(tint.outputs[0], base)

    for row, (socket, gain) in enumerate(
        (
            ("Roughness", 0.23),
            ("Coat Weight", -0.93),
            ("Specular IOR Level", -0.67),
            ("Emission Strength", -0.23),
        ),
        1,
    ):
        src = bs.inputs[socket]
        op = node("Math", row)
        op.label = "Rime • " + socket
        if socket == "Roughness":
            op.operation = "MULTIPLY_ADD"
            tree.links.new(a.outputs["Alpha"], op.inputs[0])
            op.inputs[1].default_value = gain
            tree.links.new(src.links[0].from_socket, op.inputs[2])
        else:
            factor = node("Math", row, 3)
            factor.operation = "MULTIPLY_ADD"
            tree.links.new(a.outputs["Alpha"], factor.inputs[0])
            factor.inputs[1].default_value = gain
            factor.inputs[2].default_value = 1
            op.operation = "MULTIPLY"
            tree.links.new(factor.outputs[0], op.inputs[0])
            if src.is_linked:
                tree.links.new(src.links[0].from_socket, op.inputs[1])
            else:
                op.inputs[1].default_value = src.default_value
        tree.links.new(op.outputs[0], src)


def refine():
    """Carve broad planes in the existing wall grid and modify its own shader once."""
    ob = bpy.context.scene.objects.get("Visible frozen material • illustrative section")
    if ob is None:
        return
    mesh = ob.data
    if _TINT in mesh.attributes:
        return

    n = ob["curve_count"]
    xyz = np.empty((len(mesh.vertices) // n, n, 3), "f")
    mesh.vertices.foreach_get("co", xyz.ravel())

    # Follow the undeformed top ring from the starboard stern corner, wrapping
    # backwards across the transom. Keep the impact and close camera bay intact.
    rim = xyz[-1, :, :2]
    d = np.linalg.norm(rim - np.roll(rim, 1, axis=0), axis=1)
    s = np.cumsum(d, dtype=np.float64)
    s = ((s - s[0] + s[-1] / 2) % s[-1] - s[-1] / 2).astype("f")
    active = _ramp((s + 102) / 4) * _ramp((535 - s) / 16)
    active *= _ramp((16 - s) / 8) + _ramp((s - 110) / 18)
    idx = active > 0
    u = s[idx][None, :]
    z = xyz[:, idx, 2]
    rng = np.random.default_rng(8817)

    def grain(x, y, width, height):
        # Bilinear breakup on the unwrapped face, fixed across frames.
        xx, yy = (x + 130) / width, (y + 30) / height
        ix, iy = xx.astype("i"), yy.astype("i")
        a, b = xx - ix.astype("f"), yy - iy.astype("f")
        lattice = rng.uniform(-1, 1, (iy.max() + 2, ix.max() + 2)).astype("f")
        lo = lattice[iy, ix] * (1 - a) + lattice[iy, ix + 1] * a
        hi = lattice[iy + 1, ix] * (1 - a) + lattice[iy + 1, ix + 1] * a
        return lo * (1 - b) + hi * b

    veil = grain(u, z, 7.8, 14.2)
    ledge = grain(u, z, 3.1, 1.26)
    chips = grain(u, z, 0.34, 0.25)
    rift = 0.56 * grain(u, z, 1.8, 2.5) + 0.105 * chips
    bed = z + 0.51 * veil + 0.44 * ledge + 0.11 * chips
    loss = np.zeros_like(z)

    # A handful of angled parting planes, a broad scallop beneath one plate
    # and a second, detached sliver. Avoid a regular comb of full-height cuts.
    for center, elevation, width, height, rake, pitch, depth in (
        (-77.4, 5.6, 1.8, 3.4, 0.26, -0.34, 1.17),
        (-61.8, 3.4, 5.6, 1.27, -0.47, 0.16, 1.83),
        (-56.2, 7.1, 1.97, 6.10, -0.21, 0.28, 2.17),
        (-53.6, 6.5, 1.14, 3.66, -0.66, 0.19, 1.14),
        (-28.6, 3.53, 5.1, 1.26, 0.47, -0.13, 1.31),
        (-22.6, 7.3, 0.82, 4.8, 0.15, 0.34, 1.17),
        (-12.23, 5.3, 1.32, 4.11, 0.19, 0.07, 1.59),
        (5.3, 3.9, 3.2, 1.35, -0.32, -0.16, 1.48),
        (137, 6.4, 4.4, 5.1, -0.28, 0.27, 2.36),
        (179, 4.5, 12.8, 2.3, 0.11, 0.13, 1.9),
        (257, 7.4, 7.4, 6.7, -0.29, 0.23, 2.4),
        (383, 4.6, 14.6, 3.3, 0.21, -0.13, 2.15),
    ):
        j = np.abs(u[0] - center) < width + 10
        v = bed[:, j] - elevation
        h = u[:, j] - center - rake * v + rift[:, j]
        q = v - pitch * h
        flanks = np.minimum(width + h - 0.21 * v, width - h + 0.04 * v)
        cap = np.minimum(height - q, height + q)
        plane = depth + 0.057 * h - 0.08 * v + 0.23 * ledge[:, j] + 0.07 * chips[:, j]
        cut = np.minimum(np.minimum(1.41 * flanks, 1.73 * cap), plane)
        loss[:, j] = np.maximum(loss[:, j], cut)

    # Wave-polished hollows end below the rime. Leave the water intersection
    # and the last ring exactly where the scene generator put them.
    line = bed - 1.18 * grain(u, z, 5.7, 8.1) - 0.77 * grain(u, z, 1.4, 6)
    wave = _ramp((3.65 - line) * 1.4)
    loss = np.maximum(loss, wave * (0.29 + 0.26 * veil + 0.12 * chips))
    # Shallow flaking straddles the underside of the break in short shelves.
    layer = grain(u + rift * 0.52, bed, 3.6, 0.63)
    flake = _ramp((layer + 0.43 * ledge + 0.28 * chips - 0.21) * 4)
    loss += flake * (0.19 + 0.12 * loss) * _ramp((7.8 - line) / 4.1)
    loss *= _ramp((z - 1.55) / 1.26) * _ramp((13.82 - z) / 1.21) * active[idx]
    # Take one direction per plane. Differentiating the slight jitter in the
    # top row would make adjacent vertices cross in the deeper recesses.
    # These are the six stern corners and the shoulder in carrier.rim(0.62).
    knots = np.array(
        [
            (-45.03, -293),
            (-42.33, -298.48),
            (-31.63, -304.38),
            (31.63, -304.38),
            (42.33, -298.48),
            (45.03, -293),
            (45.03, 236),
        ],
        "f",
    )
    corners = s[np.linalg.norm(knots[:, None] - rim, axis=-1).argmin(axis=1)]
    directions = np.diff(knots, axis=0)
    directions /= np.linalg.norm(directions, axis=1, keepdims=True)
    tangent = directions[np.searchsorted(corners[1:-1], u[0])]
    for corner in corners[1:-1]:
        loss *= _ramp((np.abs(u - corner) - 0.55) / 1.55)
    loss *= _ramp((u - corners[0]) / 2) * _ramp((corners[-1] - u) / 6)
    xyz[:, idx, 0] -= loss * tangent[:, 1]
    xyz[:, idx, 1] += loss * tangent[:, 0]
    mesh.vertices.foreach_set("co", xyz.ravel())

    # Cloudy, air-filled patches bleach in the spray. Blue cores appear where
    # the outer skin has broken off and the lower wall stays saturated.
    chasm = np.empty(xyz.shape[:2], "f")
    mesh.attributes["chasm"].data.foreach_get("value", chasm.ravel())
    core = _ramp(loss * 0.67 + chasm[:, idx] * 1.32)
    pulp = _ramp(0.46 + 0.88 * veil + 0.18 * ledge)
    wet = _ramp((4.17 - line) / 2.12)
    cool = 1 - (1 - 0.47 * core) * (1 - 0.62 * wet)
    # Runoff from the steel gathers in discrete, oxidised tongues.
    drip = grain(u + 0.074 * rift, z, 0.38, 5.27)
    stain = _ramp((drip + 0.58 * veil + 0.26 * ledge + 0.14 * chips - 0.38) * 1.63)
    stain *= _ramp((z - 7.3 + 2.1 * veil) / 6)
    rim_light = _ramp((layer + 0.22 * ledge + 0.09 * chips - 0.42) * 4)
    rim_light *= _ramp((9.3 - line) / 5.2)
    rgba = np.ones((*xyz.shape[:2], 4), "f")
    for i, (pale, warm, dark) in enumerate(
        ((0.54, 1.59, 0.054), (0.62, 1.23, 0.21), (0.71, 1.05, 0.43))
    ):
        gain = (pale + (warm - pale) * pulp) * (1 - cool) + dark * cool
        gain *= 1 + 0.37 * rim_light - (0.16, 0.29, 0.36)[i] * stain
        rgba[:, idx, i] += (gain - 1) * active[idx]
    rgba[:, :, 3] = 0
    rgba[:, idx, 3] = _ramp((line - 0.98 - 0.76 * veil) / 2.03) * active[idx]
    mesh.attributes.new(_TINT, "FLOAT_COLOR", "POINT").data.foreach_set("color", rgba.ravel())
    mesh.update()
    _surface(mesh.materials[0].node_tree)
