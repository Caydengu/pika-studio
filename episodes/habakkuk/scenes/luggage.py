"""Local refinements for the stationary luggage trailer. Call after shift.refine()."""

from math import ceil, cos, exp, pi, sin
from random import Random

import bmesh
import bpy
from mathutils import Vector


def _gauss(t):
    return exp(-t * t)


def _bare_ash(source):
    """Keep the plank's grain and bump. Only freshly exposed fibres go pale."""
    mat = source.copy()
    mat.name = "Waiting baggage / Rubbed " + source.name.split("/")[-1].strip()
    tree = mat.node_tree
    bs = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
    color = bs.inputs["Base Color"]
    grain = color.links[0].from_socket
    attr = tree.nodes.new("ShaderNodeAttribute")
    attr.attribute_name = "scuff"
    mix = tree.nodes.new("ShaderNodeMixRGB")
    attr.location = bs.location + Vector((-470, 440))
    mix.location = bs.location + Vector((-220, 370))
    mix.inputs[2].default_value = (0.79, 0.53, 0.266, 1.0)
    tree.links.new(attr.outputs["Fac"], mix.inputs[0])
    tree.links.new(grain, mix.inputs[1])
    tree.links.new(mix.outputs[0], color)
    return mat


def _slats(frame):
    # Separate the twelve boards from the bevel modifier on the steel frame.
    # The floorboards and chocks stay as built.
    mesh = frame.data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    wood = {
        i
        for i, m in enumerate(mesh.materials)
        if m.name.startswith(("Portage / Rough crosscut", "Portage / Ash"))
    }
    old = [v for v in bm.verts if v.co.z > 0.59 and v.link_faces[0].material_index in wood]
    if len(old) != 12 * 8:
        bm.free()
        raise ValueError("Expected twelve original ash slats")
    bmesh.ops.delete(bm, geom=old, context="VERTS")
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()

    rng = Random(6109)
    pts, faces, slots, masks = [], [], [], []
    boards = bpy.data.meshes.new("Waiting baggage / Worn ash boards")
    for i in sorted(wood):
        boards.materials.append(_bare_ash(mesh.materials[i]))

    for end in (True, False):
        span, offset, depth, height = (
            (0.604, 0.968, 0.0235, 0.053) if end else (1.0, 0.632, 0.019, 0.0535)
        )
        count = round(2 * span / 0.01)
        for sign in (-1, 1):
            for row in range(3):
                start = len(pts)
                first = len(faces)
                slot = 3 + row % 2 if end else (row + 1) % 3
                # Short splintered bevels, with widely separated long rubs.
                damage = [
                    [
                        (rng.uniform(-span, span), rng.uniform(0.017, 0.171), rng.uniform(0.22, 1.14))
                        for _ in range(round(7 * span))
                    ]
                    for _ in range(2)
                ]
                phase = rng.random() * 2 * pi
                for i in range(count + 1):
                    s = span * (2 * i / count - 1)
                    z = 0.649 + 0.148 * row + 0.0038 * sin(4 * s + phase) + 0.0013 * cos(14 * s - phase)

                    def edge(k):
                        a = max(a * _gauss((s - c) / w) for c, w, a in damage[k])
                        return min(1.0, a * rng.uniform(0.77, 1.11))

                    lo, hi = edge(0) * 0.75, edge(1)
                    b = -height + 0.0035 * lo
                    t = height - 0.005 * hi
                    d = depth
                    profile = [
                        (-d, b + 0.003, 0),
                        (-d + 0.003, b, 0),
                        (d - 0.002 - 0.007 * lo, b, lo),
                        (d, b + 0.002 + 0.009 * lo, lo),
                        (d, b + 0.016 + 0.007 * lo, 0),
                        (d, t - 0.017 - 0.008 * hi, 0),
                        (d, t - 0.002 - 0.011 * hi, hi),
                        (d - 0.003 - 0.01 * hi, t, hi),
                        (-d + 0.003, t, 0),
                        (-d, t - 0.003, 0),
                    ]
                    for v, h, mask in profile:
                        u = sign * (offset + v)
                        pts.append((s, u, z + h) if end else (u, s, z + h))
                        masks.append(mask)
                    n = len(profile)
                    if i == 0:
                        faces.append(tuple(reversed(range(start, start + n))))
                    else:
                        base = start + (i - 1) * n
                        for j in range(n):
                            a, b = base + j, base + (j + 1) % n
                            faces.append((a, b, b + n, a + n))
                faces.append(tuple(range(len(pts) - n, len(pts))))
                if (sign < 0) == end:
                    faces[first:] = [f[::-1] for f in faces[first:]]
                slots.extend([slot] * (len(faces) - first))
    boards.from_pydata(pts, [], faces)
    boards.polygons.foreach_set("material_index", slots)
    boards.attributes.new("scuff", "FLOAT", "POINT").data.foreach_set("value", masks)
    boards.update()
    obj = bpy.data.objects.new(boards.name, boards)
    frame.users_collection[0].objects.link(obj)
    obj.parent = frame


def _pack(bag, trim):
    # Original soft load is a 25-ring loft. Densify only the long angular
    # spans across flat cloth panels so a strap cannot bridge the centre.
    mesh = bag.data
    cloth = [v.co.copy() for v in mesh.vertices]
    rows, n = 25, 88
    h = cloth[-1].z / 1.016
    depth = max(abs(p.y) for p in cloth)
    # In portage the first strap box follows 88 segments of hem piping.
    hardware = trim.data.vertices
    hem = n * 12
    hand = abs(sum(v.co.x for v in hardware[hem : hem + 8]) / 8)
    phase = 12.7 * bag.location.y + 7.3 * bag.location.x

    def pressure(p, strap=False):
        x, y, z = p
        u = min(1.0, max(0.0, z / h))
        side = 1 if y >= 0 else -1
        arm = 1 if x > 0 else -1
        dx = abs(x) - hand
        # The webbing beds into the filling. Keep the entire width of
        # leather on the flat trough, with displaced cloth either side.
        pinch = _gauss(max(0.0, abs(dx) - 0.021) / 0.029) if not strap else 1.0
        lip = 0.006 * _gauss((abs(dx) - 0.065) / 0.026)
        crease = 0.0
        if not strap:
            for direction, slope, size, offset in [
                (-1, 0.57, 0.021, 0.89),
                (1, 0.78, 0.018, 0.77),
                (-1, 0.84, 0.010, 0.53),
            ]:
                distance = direction * dx
                tilt = slope + 0.16 * sin(phase + arm + side + offset)
                k = (z - h * offset + distance * tilt + 0.016 * sin(21 * x + phase)) / 0.019
                run = _gauss((distance - 0.103) / 0.087)
                crease += size * run * (0.67 * _gauss(k + 1.44) - _gauss(k))
        # Pull the end panel towards the upper strap anchors.
        panel = _gauss((dx - 0.172) / 0.077)
        k = (u - 0.735 + 0.44 * y / depth + 0.12 * cos(phase + arm)) / 0.067
        x += arm * panel * 0.014 * (0.74 * _gauss(k + 1.43) - _gauss(k)) * sin(pi * u)
        slack = 0.015 * sin(9 * x + phase) + 0.007 * cos(24 * x - phase + 5 * y)
        y += y / depth * (lip + crease - 0.023 * pinch) * sin(2.14 * u)
        z += u**4 * (slack - 0.021 * pinch + lip)
        # A slight skew in the loaded bag also carries the webbing.
        x += 0.015 * u * sin(phase + 6 * x + 3 * y)
        return x, y, z

    strands = []
    for i in range(n):
        j = (i + 1) % n
        cuts = max(1, ceil((cloth[i] - cloth[j]).length / 0.009))
        strands.extend((i, j, t / cuts) for t in range(cuts))
    count = len(strands)
    pts, faces = [], []
    for row in range(rows):
        for i, j, t in strands:
            p = cloth[row * n + i].lerp(cloth[row * n + j], t)
            pts.append(pressure(p))
    for r in range(1, 14):
        for i, j, t in strands:
            p = cloth[(rows - 1) * n + i].lerp(cloth[(rows - 1) * n + j], t)
            pts.append(pressure(p.lerp(cloth[-1], r / 14)))
    top = len(pts)
    pts.append(pressure(cloth[-1]))
    for start in range(0, top, count):
        for i in range(count):
            a, b = start + i, start + (i + 1) % count
            faces.append((a, b, b + count, a + count) if start + count < top else (a, b, top))
    faces.append(tuple(reversed(range(count))))
    mesh.clear_geometry()
    mesh.from_pydata(pts, [], faces)
    mesh.polygons.foreach_set("use_smooth", [True] * len(faces))
    mesh.update()

    # Last 24 six-sided rods are the grips. Lean one in on its mate,
    # flatten the leather, and let each end follow the crown of the bag.
    zipper = len(hardware) - 14
    handles = zipper - 24 * 12
    # The inset leather of each buckle is buried in the brass by
    # 1–4 mm on the stock bags. Reveal it just above the frame.
    brass = {i for f in trim.data.polygons if f.material_index == 1 for i in f.vertices if i < handles}
    for i in sorted(brass):
        v = hardware[i + 8]
        v.co.y += 0.006 if v.co.y > 0 else -0.006
    for v in hardware[:handles]:
        v.co = pressure(v.co, v.index >= hem)
    for base in range(handles, zipper, 6):
        ring = hardware[base : base + 6]
        c = sum((v.co for v in ring), Vector()) / 6
        side = 1 if c.y > 0 else -1
        lift = c.z - 0.956 * h
        anchor = Vector(pressure(c))
        anchor.y += lift * (0.5 * sin(phase) - 0.16 * side)
        anchor.z -= lift * (0.24 + 0.19 * cos(phase + side))
        for v in ring:
            a = v.co - c
            v.co = anchor + Vector((a.x * 0.7, a.y * 0.91, a.z * 0.64))
    for v in hardware[zipper:]:
        v.co = pressure(v.co)
    trim.data.update()


def refine():
    """Apply once to the parked cart, leaving other portage assets alone."""
    cart = bpy.context.scene.objects.get("Waiting baggage")
    if cart is None or cart.get("rubbed_boards"):
        return
    frame = next(c for c in cart.children if "Slatted ash" in c.name)
    ties = {tuple(c.location): c for c in cart.children if "Piping and ties" in c.name}
    _slats(frame)
    for c in cart.children:
        if "Travel bag" in c.name and c.location.z > 0.9:
            _pack(c, ties[tuple(c.location)])
    cart["rubbed_boards"] = True
