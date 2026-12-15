"""Rest-space tailoring for the two close deck hands on the threshold set."""

from math import cos, exp, sin, tau

import bmesh
import bpy
from mathutils import Vector


# The first closed loft in each of these pieces is the garment. The cuffs
# also hold gloves, fingers and binding, all outside that first loft.
_COUNT = 40
_MARK = "apron_tailored"
_WEAR = "apron_wear"


def _ramp(v):
    v = max(0.0, min(1.0, v))
    return v * v * (3 - 2 * v)


def _crease(t):
    """Concave tuck with a narrow lip and a much softer return."""
    return 0.88 * exp(-((t - 0.95) ** 2)) - exp(-2.4 * t * t)


def _drape(piece, a, z, side, guide):
    # x points to the outseam on *both* sides. The cloth stretches
    # across the kneecap and compresses behind it.
    x, y = side * cos(a), sin(a)
    back = _ramp(0.59 - 0.76 * y)
    outer = _ramp(0.42 + 0.72 * x)
    phase = 0.63 * side + 1.45 * guide
    stagger = 0.015 * sin(phase + a * 2.0 + z * 6.0)
    if piece == "Thigh":
        d = 0.012 * back * _crease((z + 0.367 + 0.067 * x + stagger) / 0.033)
        d += 0.007 * back * _crease((z + 0.408 - 0.025 * x) / 0.018)
        d += 0.005 * outer * _crease((z + 0.252 + 0.109 * y - stagger) / 0.038)
        wear = _ramp((-z - 0.302) / 0.116) * (1 - back)
    elif piece == "Calf":
        d = 0.010 * back * _crease((z + 0.065 - 0.046 * x + stagger) / 0.027)
        d += 0.008 * outer * _crease((z + 0.132 + 0.097 * y - stagger) / 0.037)
        d += 0.011 * (1 - 0.74 * back) * _crease((z + 0.256 - 0.064 * x + stagger) / 0.03)
        d += 0.008 * back * _crease((z + 0.317 + 0.032 * x) / 0.022)
        wear = max(_ramp((-z - 0.23) / 0.119), (1 - back) * _ramp((z + 0.091) / 0.076))
    elif piece == "Sleeve":
        d = 0.010 * (1 - back) * _crease((z + 0.227 - 0.061 * x + stagger) / 0.027)
        d += 0.008 * outer * _crease((z + 0.193 + 0.094 * y + stagger) / 0.032)
        d += 0.006 * back * _crease((z + 0.103 - 0.095 * x - stagger) / 0.043)
        wear = back * _ramp((-z - 0.18) / 0.10)
    else:
        d = 0.009 * (1 - back) * _crease((z + 0.058 + 0.055 * x + stagger) / 0.027)
        d += 0.007 * outer * _crease((z + 0.145 - 0.076 * y - stagger) / 0.029)
        d += 0.009 * back * _crease((z + 0.181 + 0.042 * x - stagger) / 0.022)
        wear = max(back * _ramp((z + 0.097) / 0.086), _ramp((-z - 0.17) / 0.08))
    # Small tension lines radiate from the bent elbow. On the legs,
    # gather a little extra length at the boot and the back of the knee.
    if piece == "Sleeve":
        d += 0.0085 * back * _crease((z + 0.217 + 0.059 * x + stagger) / 0.024)
    if piece == "Cuff":
        d += 0.007 * back * _crease((z + 0.102 - 0.051 * x + stagger) / 0.027)
    if piece == "Calf":
        d += 0.009 * outer * _crease((z + 0.293 + 0.046 * y + stagger) / 0.022)
    d *= 1.24
    d += 0.0023 * sin(5 * a + phase + 6 * z) + 0.0015 * sin(8 * a - 7 * z + phase)
    return d, wear


def _tailor(mesh, piece, side, guide, scale):
    # Validate the source loft before writing. End caps are the first
    # two 40-gons. Never infer garment membership from height alone.
    caps = [p for p in mesh.polygons if len(p.vertices) == _COUNT]
    assert len(caps) == 2 and min(caps[0].vertices) == 0, mesh.name
    n = max(caps[1].vertices) + 1
    assert n % _COUNT == 0 and n > 30 * _COUNT
    rows = n // _COUNT
    coords = [v.co.copy() for v in mesh.vertices[:n]]
    wear = mesh.attributes.new(name=_WEAR, type="FLOAT", domain="POINT")
    # Smooth the continuous ring ridges along each warp yarn first.
    # Keep the attachment ends and the narrow band at the wrist.
    for i in range(rows):
        ring = i * _COUNT
        z = sum(p.z for p in coords[ring : ring + _COUNT]) / (_COUNT * scale)
        mix = _ramp(min(i, rows - 1 - i) / 6)
        if piece == "Cuff":
            mix *= _ramp((z + 0.241) / 0.036)
        weights = [(k, 9 - abs(k - i)) for k in range(max(0, i - 8), min(rows, i + 9))]
        total = sum(w for _, w in weights)
        for j in range(_COUNT):
            a = tau * j / _COUNT
            p = coords[ring + j]
            smooth = sum((coords[k * _COUNT + j] * w for k, w in weights), Vector()) / total
            d, stain = _drape(piece, a, z, side, guide)
            v = mesh.vertices[ring + j]
            v.co = p.lerp(smooth, mix * 0.81) + Vector((cos(a), sin(a), 0)) * (scale * mix * d)
            v.co.z = p.z
            wear.data[ring + j].value = stain
    mesh.update()
    # A narrow folded seam follows the garment rather than crossing the
    # gaps between limbs. Its two lips disappear under the cloth.
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.ensure_lookup_table()
    seam = 0 if side == 1 else _COUNT // 2
    layer = bm.verts.layers.float[_WEAR]
    prev = None
    for i in range(2, rows - 2):
        idx = i * _COUNT + seam
        base = mesh.vertices[idx]
        if piece == "Cuff" and base.co.z < -0.239 * scale:
            continue
        tangent = (
            coords[i * _COUNT + (seam + 1) % _COUNT] - coords[i * _COUNT + (seam - 1) % _COUNT]
        ).normalized()
        strip = []
        for across, lift in ((-0.006, -0.002), (-0.004, 0.001), (0.002, 0.0025), (0.003, -0.002)):
            v = bm.verts.new(base.co + scale * (across * tangent + lift * base.normal))
            v[layer] = 0.27
            strip.append(v)
        if prev:
            for k in range(3):
                face = bm.faces.new([prev[k], prev[k + 1], strip[k + 1], strip[k]])
                face.smooth = True
        prev = strip
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()


def _cloth(original, trouser):
    """Private materials, with rubbed cuffs and damp patches in local space."""
    mat = original.copy()
    mat.name = original.name + " | Salt and wear"
    nodes, link = mat.node_tree.nodes, mat.node_tree.links.new
    surface = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")
    colour = surface.inputs["Base Color"]
    coord = next(n for n in nodes if n.type == "TEX_COORD")
    stain = nodes.new("ShaderNodeAttribute")
    stain.attribute_name = _WEAR
    wash = nodes.new("ShaderNodeTexNoise")
    wash.inputs["Scale"].default_value = 10.5
    wash.inputs["Detail"].default_value = 4.0
    wash.inputs["Roughness"].default_value = 0.68
    link(coord.outputs["Object"], wash.inputs["Vector"])
    patch = nodes.new("ShaderNodeMapRange")
    link(wash.outputs["Fac"], patch.inputs["Value"])
    for key, value in (("From Min", 0.33), ("From Max", 0.64), ("To Min", 0.07), ("To Max", 0.83)):
        patch.inputs[key].default_value = value
    dirt = nodes.new("ShaderNodeMath")
    dirt.operation = "MULTIPLY"
    link(patch.outputs[0], dirt.inputs[0])
    link(stain.outputs["Fac"], dirt.inputs[1])
    tint = nodes.new("ShaderNodeMixRGB")
    tint.blend_type = "MULTIPLY"
    link(dirt.outputs[0], tint.inputs[0])
    link(colour.links[0].from_socket, tint.inputs[1])
    tint.inputs[2].default_value = (0.58, 0.47, 0.36, 1.0)
    link(tint.outputs[0], colour)
    rough = nodes.new("ShaderNodeMath")
    rough.operation = "MULTIPLY_ADD"
    link(patch.outputs[0], rough.inputs[0])
    rough.inputs[1].default_value = -0.16 if trouser else -0.225
    rough.inputs[2].default_value = surface.inputs["Roughness"].default_value + 0.065
    link(rough.outputs[0], surface.inputs["Roughness"])
    surface.inputs["Sheen Weight"].default_value = 0.20 if trouser else 0.115
    return mat


def refine():
    objects = bpy.context.scene.objects
    for name, scale, guide in (("Apron worker 03", 0.965, True), ("Apron worker 05", 0.967, False)):
        root = objects.get(name)
        if not root or root.get(_MARK):
            continue
        materials = {}
        for piece in ("Sleeve", "Cuff", "Thigh", "Calf"):
            for side in (-1, 1):
                ob = objects[f"{name} • {piece}{side}"]
                assert ob.parent == root
                mesh = ob.data.copy()
                _tailor(mesh, piece, side, guide, scale)
                source = mesh.materials[0]
                if source not in materials:
                    materials[source] = _cloth(source, piece in ("Thigh", "Calf"))
                mesh.materials[0] = materials[source]
                ob.data = mesh
        root[_MARK] = True
