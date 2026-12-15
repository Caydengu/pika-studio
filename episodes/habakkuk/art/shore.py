"""Artistic, stable belt of white aerated material on the exposed lower faces."""

from hashlib import sha256

import numpy as np

_LABEL = "Draining ledges"
_TAG = "pika_exposed_ice_1"
_WALL = "Visible frozen material • illustrative section"


def _fade(x):
    t = np.clip(x, 0, 1)
    return t * t * (3 - 2 * t)


def _signal(co):
    # Use metric offsets along the top edge. The visible corners are about
    # ten times as densely tessellated as the long, distant sides.
    top = co[-1, :, :2]
    ds = np.linalg.norm(top - np.roll(top, 1, axis=0), axis=1)
    u = np.cumsum(ds, dtype=np.float64)
    length = u[-1]
    u -= u[0]

    def neighbor(offset):
        return np.searchsorted(u, (u + offset) % length) % len(top)

    along = top[neighbor(0.68)] - top[neighbor(-0.68)]
    out = along[:, ::-1] * np.array([1, -1], "f")
    out /= np.linalg.norm(out, axis=1, keepdims=True)
    z = co[:, :, 2]
    relief = np.einsum("ij,kij->ki", out, co[:, :, :2] - top)

    def surround(radius):
        return (relief[:, neighbor(-radius)] + relief[:, neighbor(radius)]) * 0.5

    high = relief - (0.29 * surround(0.93) + 0.35 * surround(2.4) + 0.36 * surround(5.1))
    high = np.clip(high, -0.82, 0.82)
    rng = np.random.default_rng(425503)
    u = u[None, :].astype("f")

    def noise(x, y, width, height):
        n = max(round(length / width), 3)
        a, b = x * n / float(length), (y + 20) / height
        ax, by = np.floor(a), np.floor(b)
        i, j = ax.astype("i") % n, by.astype("i")
        h = (i + 1) % n
        fx, fy = _fade(a - ax), _fade(b - by)
        grid = rng.uniform(-1, 1, (j.max() + 2, n)).astype("f")
        lo = grid[j, i] * (1 - fx) + grid[j, h] * fx
        hi = grid[j + 1, i] * (1 - fx) + grid[j + 1, h] * fx
        return lo * (1 - fy) + hi * fy

    fold = noise(u + 0.45 * z, z, 8.8, 8.1)
    chunk = noise(u + 0.39 * z, z, 1.7, 1.39)
    fine = noise(u - 0.31 * z, z, 0.38, 0.21)
    strata = noise(u, z + 0.21 * fold + 0.086 * chunk, 4.35, 0.54)
    crest = 0.58 * fold + 0.27 * chunk + 0.11 * fine + 0.14 * strata + 0.64 * high
    exposed = _fade(0.52 + 1.6 * crest)
    full = _fade((z - 0.87 + 3.15 * crest + 0.36 * chunk) / 1.18)
    taper = _fade((5.22 + 0.87 * fold + 0.46 * strata - z) / 2.6)
    depth = _fade((relief + 2.72) / 1.66)
    porous = np.clip(0.53 + 0.28 * strata + 0.18 * chunk + 0.09 * fine, 0.24, 0.86)
    factor = (
        (0.11 + 0.89 * exposed) * taper * (0.14 + 0.86 * full) * porous * depth * _fade((z + 1.2) / 1.5)
    )

    return factor.astype("f")


def _apply(tree):
    bs = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
    y = min(n.location.y - n.height for n in tree.nodes) - 400

    def node(kind, label, col, row):
        n = tree.nodes.new("ShaderNode" + kind)
        n.location = (bs.location.x - col * 258, y - row * 323)
        n.label = label
        return n

    def feed(n, i, v):
        if hasattr(v, "node"):
            tree.links.new(v, n.inputs[i])
        else:
            n.inputs[i].default_value = v

    def muladd(a, b, c, title, col, row, clamp=False):
        m = node("Math", title, col, row)
        m.operation = "MULTIPLY_ADD"
        for i, v in enumerate((a, b, c)):
            feed(m, i, v)
        m.use_clamp = clamp
        return m.outputs[0]

    a = node("Attribute", _LABEL, 6, 0)
    a.attribute_name = _LABEL

    def signal(label):
        return next(n.outputs[0] for n in tree.nodes if n.label == label)

    clumps = muladd(signal("Air lenses"), 0.34, 0.88, "Thin frost", 5, 0)
    melt = muladd(signal("Deep melt lines"), -0.45, clumps, "Melt channels", 4, 0)
    factor = muladd(a.outputs["Fac"], melt, 0, "Chalky edges", 3, 0, True)
    # The overlaid hairline cracks should cross the new faces too.
    base = next(n for n in tree.nodes if n.label == "Blue parting").inputs[1]
    n = node("MixRGB", "Aerated ice", 2, 0)
    n.blend_type = "MIX"
    feed(n, 0, factor)
    feed(n, 1, base.links[0].from_socket)
    feed(n, 2, (0.70, 0.77, 0.80, 1))
    tree.links.new(n.outputs[0], base)
    for k, (key, gain) in enumerate(
        [
            ("Roughness", 0.18),
            ("Coat Weight", -0.76),
            ("Emission Strength", -0.68),
            ("Subsurface Weight", -0.51),
        ],
        1,
    ):
        sock = bs.inputs[key]
        prior = sock.links[0].from_socket if sock.is_linked else sock.default_value
        if key == "Roughness":
            updated = muladd(factor, gain, prior, "Pitting", 1, k, True)
        else:
            amount = muladd(factor, gain, 1, key + " attenuation", 2, k, True)
            updated = muladd(amount, prior, 0, key, 1, k, True)
        tree.links.new(updated, sock)


def _ice(scene):
    wall = scene.objects.get(_WALL)
    if not wall or wall.data.get(_TAG):
        return False
    m = wall.data
    n = wall["curve_count"]
    if not m.get("frozen_ledge_v1") or _LABEL in m.attributes or wall.modifiers or m.shape_keys:
        raise ValueError("Start with the prepared, static ledge")
    coords = np.empty((len(m.vertices) // n, n, 3), "f")
    m.vertices.foreach_get("co", coords.ravel())
    fac = _signal(coords)
    m.attributes.new(_LABEL, "FLOAT", "POINT").data.foreach_set("value", fac.ravel())
    m.update()
    _apply(m.materials[0].node_tree)
    m[_TAG] = True
    return True


def _aerial(scene):
    """Fade out the projected atmosphere at the angles where sheets fold over."""
    mat = scene.objects["Air | sea smoke"].data.materials[0]
    if mat.get("pika_aerial_fade"):
        return False
    tree = mat.node_tree
    lamp = next(n for n in tree.nodes if n.type == "EMISSION")
    value = lamp.inputs["Strength"]

    def node(kind, label, i):
        n = tree.nodes.new("ShaderNode" + kind)
        n.location = lamp.location.x - 224 * i, min(0, lamp.location.y - 650)
        n.label = label
        return n

    ray = node("NewGeometry", "View incidence", 4)
    z = node("SeparateXYZ", "Look down", 3)
    tree.links.new(ray.outputs["Incoming"], z.inputs[0])
    fade = node("MapRange", "Aerial views only", 2)
    fade.interpolation_type = "SMOOTHSTEP"
    fade.clamp = True
    fade.inputs[1].default_value = 0.046
    fade.inputs[2].default_value = 0.162
    tree.links.new(z.outputs["Z"], fade.inputs[0])
    product = node("Math", "Projected scattering", 1)
    product.operation = "MULTIPLY"
    tree.links.new(fade.outputs[0], product.inputs[0])
    tree.links.new(value.links[0].from_socket, product.inputs[1])
    tree.links.new(product.outputs[0], value)
    mat["pika_aerial_fade"] = True
    return True


def record(scene):
    """Measure the material field and verify its active links after reopening."""
    ice = scene.objects[_WALL].data
    field = ice.attributes.get(_LABEL)
    if (
        not ice.get(_TAG)
        or not field
        or field.domain != "POINT"
        or field.data_type != "FLOAT"
        or len(field.data) != len(ice.vertices)
    ):
        raise ValueError("Missing exposure field")
    factors = np.empty(len(ice.vertices), "f")
    field.data.foreach_get("value", factors)
    if not np.all((factors >= 0) & (factors <= 1)) or not factors.any():
        raise ValueError("Invalid exposure field")

    def feeds(socket, label):
        return socket.is_linked and socket.links[0].from_node.label == label

    tree = ice.materials[0].node_tree
    bs = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
    seam = next((n for n in tree.nodes if n.label == "Blue parting"), None)
    mist = scene.objects["Air | sea smoke"].data.materials[0]
    glow = next(n for n in mist.node_tree.nodes if n.type == "EMISSION")
    if (
        not seam
        or not feeds(bs.inputs["Base Color"], "Blue parting")
        or not feeds(seam.inputs[1], "Aerated ice")
        or not feeds(bs.inputs["Roughness"], "Pitting")
        or not mist.get("pika_aerial_fade")
        or not feeds(glow.inputs["Strength"], "Projected scattering")
    ):
        raise ValueError("Changed lower ice or mist links")
    return dict(
        field_sha256=sha256(factors.astype("<f4").tobytes()).hexdigest(),
        points=len(factors),
        exposed=int(np.count_nonzero(factors > 0.25)),
    )


def refine(scene):
    """Apply the two shared material changes once, without moving any face."""
    first = _ice(scene)
    second = _aerial(scene)
    if first != second:
        raise ValueError("Inconsistent shore pass")
    return record(scene)
