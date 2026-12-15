"""Rest-space leatherwork for the two visible, unoccupied apron gloves."""

from math import cos, sin, tau
import bmesh
from mathutils import Vector

_MARK = "apron_glove_v1"


def _leather(source):
    # Keep object-space grain and the oilcloth palette. Give the high spots
    # a little more reflected light than the leather between the fingers.
    mat = source.copy()
    mat.name = "Deck hand / Burnished glove"
    nodes = mat.node_tree.nodes
    shader = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")
    shader.inputs["Roughness"].default_value = 0.475
    ramp = next(n for n in nodes if n.type == "VALTORGB")
    for stop in ramp.color_ramp.elements:
        r, g, b, _ = stop.color
        stop.color = 1.48 * r, 1.41 * g, 1.36 * b, 1
    return mat


def _cut(mesh, side, scale, leather):
    bm = bmesh.new()
    bm.from_mesh(mesh)
    glove = mesh.materials.find("Deck hand / Glove")
    if glove < 0 or mesh.users != 1:
        raise ValueError(mesh.name)
    # The guide's old mitten has three leather strips. Keep wrist flares,
    # tailored sleeves and all binding, including their custom point data.
    strips = mesh.materials.find("Deck hand / Boot leather")
    remove = {
        v
        for f in bm.faces
        if f.material_index in (glove, strips)
        for v in f.verts
        if v.co.z < -0.346 * scale
    }
    queue = list(remove)
    for v in queue:
        for e in v.link_edges:
            w = e.other_vert(v)
            if w not in remove:
                remove.add(w)
                queue.append(w)
    if len(remove) != (187 if side == 1 else 208):
        raise ValueError((mesh.name, len(remove)))
    bmesh.ops.delete(bm, geom=list(remove), context="VERTS")
    shine = len(mesh.materials)
    mesh.materials.append(leather)
    faces = []

    def panel(loop, material):
        f = bm.faces.new(loop)
        f.material_index = material
        f.smooth = True
        faces.append(f)

    def sweep(rows, n=14, palm=False, welt=False):
        # Pattern dimensions in mm. +X faces the back of either hand.
        centres = [Vector(row[:3]) for row in rows]
        prev = None
        right = Vector((0, 1, 0))
        for i, (centre, row) in enumerate(zip(centres, rows)):
            tangent = (centres[min(i + 1, len(rows) - 1)] - centres[max(i - 1, 0)]).normalized()
            if palm:
                tangent = Vector((0, 0, 1))
            dorsal = right.cross(tangent).normalized()
            right = tangent.cross(dorsal)
            ring = []
            for j in range(n):
                a = tau * j / n
                x, y = cos(a), sin(a)
                if palm:
                    x *= 1 + 0.22 * y * y
                    y *= 1 + 0.14 * x * x
                pt = centre + dorsal * (row[3] * x) + right * (row[4] * y)
                if palm:
                    pt.z += 3 * y + 1.7 * sin(a * 3 + centre.z * 0.034) + (centre.z - 333) * 0.085 * x
                ring.append(
                    bm.verts.new(
                        (side * pt.x * scale * 0.001, pt.y * scale * 0.001, -pt.z * scale * 0.001)
                    )
                )
            if prev is None:
                panel(ring, glove)
            else:
                for j in range(n):
                    high = not welt and (palm or abs(cos(tau * (j - 0.5) / n)) > 0.56)
                    panel([prev[j - 1], prev[j], ring[j], ring[j - 1]], shine if high else glove)
            prev = ring
        panel(prev, glove)

    sweep(
        [
            (0, 0, 315, 39, 40),
            (0, 0, 333, 41, 45),
            (0, 1, 338, 42, 46),
            (0, 1, 341, 38, 44),
            (0, 2, 346, 39, 46),
            (0, 3, 358, 36, 50),
            (0, 4, 369, 34, 52),
            (1, 5, 373, 35, 52),
            (1, 5, 376, 32, 51),
            (1, 5, 381, 33, 52),
            (1, 5, 391, 29, 51),
            (0, 5, 397, 22, 48),
            (0, 6, 401, 15, 42),
            (0, 7, 404, 9, 34),
        ],
        32,
        palm=True,
    )

    # More flexion on the little-finger side as the arm swings. The
    # guide's flatter hand presents the outer knuckles to the light.
    reach = side == 1
    for k, y in enumerate((40, 17, -6, -28)):
        length = ((78, 87, 80, 62) if reach else (72, 74, 63, 47))[k]
        curl = ((11, 10, 12, 13) if reach else (29, 42, 46, 40))[k]
        spread = ((4, 1, -2, -5) if reach else (3, 1, 0, 0))[k]
        r = (12.9, 12.7, 12.1, 11.5)[k]
        rows = []
        for t, bend, width, depth in (
            (0, 0, 1.09, 1.36),
            (0.15, 0.00, 1.09, 1.52),
            (0.32, 0.055, 1.02, 1.25),
            (0.44, 0.12, 1, 1.17),
            (0.49, 0.17, 0.97, 1.03),
            (0.54, 0.23, 1, 1.11),
            (0.71, 0.47, 0.93, 1),
            (0.79, 0.60, 0.94, 0.95),
            (0.87, 0.75, 0.90, 0.91),
            (0.93, 0.86, 0.79, 0.79),
            (0.98, 0.96, 0.53, 0.54),
            (1, 1, 0.22, 0.23),
        ):
            rows.append(
                (
                    (13 if reach else 1) - curl * bend,
                    y + spread * t,
                    381 + length * t,
                    r * depth,
                    r * width,
                )
            )
        sweep(rows, 16)
    if reach:
        sweep(
            [
                (-8, 27, 345, 16, 17),
                (-17, 35, 357, 22, 20),
                (-26, 45, 370, 21, 19),
                (-30, 54, 380, 18, 17),
                (-33, 59, 392, 16, 15),
                (-34, 62, 401, 14, 14),
                (-34, 63, 409, 11, 12),
                (-34, 63, 413, 7, 8),
                (-34, 63, 415, 3, 3),
            ],
            20,
        )
    else:
        sweep(
            [
                (-8, 27, 345, 16, 17),
                (-17, 34, 357, 22, 20),
                (-26, 40, 370, 21, 19),
                (-32, 49, 378, 18, 17),
                (-36, 53, 388, 16, 15),
                (-40, 53, 395, 14, 14),
                (-42, 52, 401, 11, 12),
                (-43, 51, 405, 7, 8),
                (-43, 50, 407, 3, 3),
            ],
            20,
        )
    # Double-turned wrist edge with a dark welt.
    sweep(
        [(0, 1, 335, 42, 46), (0, 1, 336, 43, 47), (0, 1, 339, 43, 47), (0, 1, 340, 40, 45)],
        32,
        palm=True,
        welt=True,
    )
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    mesh[_MARK] = True


def refine(scene):
    """Run once after wardrobe. The camera scenes share these meshes."""
    leather = None
    for number, side, scale in ((5, -1, 0.967), (3, 1, 0.965)):
        mesh = scene.objects[f"Apron worker {number:02d} • Cuff{side}"].data
        if mesh.get(_MARK):
            continue
        if leather is None:
            leather = _leather(mesh.materials["Deck hand / Glove"])
        _cut(mesh, side, scale, leather)
