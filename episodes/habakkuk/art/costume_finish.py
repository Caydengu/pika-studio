"""Rest-space workwear for the two tailored hands. Call once on any shared set."""

from math import cos, floor, sin, tau

import bmesh


def _surface(source, kind):
    """Worn-in mottling in object space, keeping the original apron wear masks."""
    mat = source.copy()
    mat.name = source.name.split(" |")[0] + " | " + kind
    nodes, link = mat.node_tree.nodes, mat.node_tree.links.new
    bs = next(node for node in nodes if node.type == "BSDF_PRINCIPLED")
    tex = next(node for node in nodes if node.type == "TEX_COORD")
    leather = kind in ("oiled hide", "quarter")
    wool = kind in ("serge", "turn-up")
    trim = kind in ("turn-up", "storm flap", "quarter")
    # Coarser fibre clumps and irregular scuffs survive the long lens.
    grit = nodes.new("ShaderNodeTexNoise")
    grit.inputs["Scale"].default_value = 72 if leather else 96
    grit.inputs["Detail"].default_value = 2.5
    grit.inputs["Roughness"].default_value = 0.62
    link(tex.outputs["Object"], grit.inputs["Vector"])
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Distance"].default_value = 0.0014 if leather else 0.0012
    bump.inputs["Strength"].default_value = 0.34
    link(grit.outputs["Fac"], bump.inputs["Height"])
    normal = bs.inputs["Normal"]
    link(normal.links[0].from_socket, bump.inputs["Normal"])
    link(bump.outputs[0], normal)

    wash = nodes.new("ShaderNodeValToRGB")
    levels = (1.38, 2.22) if leather else ((1.08, 1.38) if wool else (0.96, 1.20))
    for el, pos, level in zip(wash.color_ramp.elements, (0.32, 0.68), levels):
        el.position = pos
        value = level * (0.84 if trim else 1.0)
        el.color = (value, value, value, 1)
    link(grit.outputs["Fac"], wash.inputs[0])
    mix = nodes.new("ShaderNodeMixRGB")
    mix.blend_type = "MULTIPLY"
    mix.inputs[0].default_value = 1.0
    color = bs.inputs["Base Color"]
    link(color.links[0].from_socket, mix.inputs[1])
    link(wash.outputs[0], mix.inputs[2])
    link(mix.outputs[0], color)
    if leather:
        rough = nodes.new("ShaderNodeMapRange")
        rough.inputs["To Min"].default_value = 0.39
        rough.inputs["To Max"].default_value = 0.88
        link(grit.outputs["Fac"], rough.inputs[0])
        link(rough.outputs[0], bs.inputs["Roughness"])
        bs.inputs["Sheen Weight"].default_value = 0.056
    else:
        bs.inputs["Sheen Weight"].default_value = 0.26 if wool else 0.146
    for node, location in (
        (grit, (-1040, -540)),
        (wash, (-800, -540)),
        (mix, (-455, -420)),
        (bump, (-455, -710)),
    ):
        node.location = location
    if leather:
        rough.location = (-795, -865)
    return mat


def _sheet(bm, rows, material):
    prev = None
    for row in rows:
        verts = [bm.verts.new(p) for p in row]
        if prev:
            for i in range(len(row) - 1):
                face = bm.faces.new((prev[i], prev[i + 1], verts[i + 1], verts[i]))
                face.material_index = material
                face.smooth = True
        prev = verts


def _point(mesh, j, i, lift, n=40, start=0):
    """Bilinear sample of the existing garment in ring coordinates."""
    a, b = floor(j), floor(i)

    def get(x, y):
        v = mesh.vertices[start + n * y + x % n]
        return v.co + lift * v.normal

    return get(a, b).lerp(get(a + 1, b), j - a).lerp(get(a, b + 1).lerp(get(a + 1, b + 1), j - a), i - b)


def _fold(bm, mesh, course, offsets, slot, n=40, start=0):
    # A raised double turn with the raw edges tucked inside the source shell.
    _sheet(
        bm,
        ([_point(mesh, j, i + di, depth, n, start) for j, i in course] for di, depth in offsets),
        slot,
    )


def _boot(bm, mesh, slot):
    # Two curved, raked quarter seams climb from the welt to the tongue.
    # Leave both pads and the full rubber sole exactly as modelled.
    for side in (-1, 1):
        base = 0 if side == 1 else 9
        _sheet(
            bm,
            (
                [
                    _point(mesh, base + side * seam + shift, i, lift, 18, 162)
                    for shift, lift in (
                        (-0.43, -0.002),
                        (-0.32, 0.003),
                        (-0.18, 0.004),
                        (-0.08, 0.002),
                        (0.06, 0.004),
                        (0.14, -0.002),
                    )
                ]
                for i, seam in (
                    (0.86, -0.12),
                    (1, -0.06),
                    (2, 0.08),
                    (2.6, 0.32),
                    (3, 0.70),
                    (4, 1.85),
                    (5, 2.44),
                    (6, 2.6),
                )
            ),
            slot,
        )
    # An overlapping heel counter, higher at the back and rolled at its top.
    course = [(j, 3.1 + 0.95 * sin((j - 9) * tau / 18) ** 2) for j in range(9, 19)]
    _fold(
        bm,
        mesh,
        course,
        [(-0.38, -0.003), (-0.21, 0.0035), (-0.04, 0.004), (0.07, -0.003)],
        slot,
        18,
        162,
    )
    # Cap seam over the curved front of the vamp.
    course = [(j, 1.06 + 2.14 * sin((j - 1) * tau / 14)) for j in range(1, 9)]
    _fold(
        bm,
        mesh,
        course,
        [(-0.24, -0.002), (-0.14, 0.0017), (-0.04, 0.0024), (0.04, -0.002)],
        slot,
        18,
        162,
    )
    _fold(
        bm,
        mesh,
        [(j, 1.12) for j in range(19)],
        [(-0.34, -0.002), (-0.18, 0.005), (0.02, 0.004), (0.12, -0.001)],
        2,
        18,
        162,
    )


def _panel(bm, mesh, piece, side, trim):
    if piece == "Calf":
        # A turned, darkened hem following the break at the ankle.
        course = [(j, 7 + 0.56 * sin(tau * j / 20 + side)) for j in range(41)]
        _fold(
            bm,
            mesh,
            course,
            [
                (-2, -0.003),
                (-1.6, 0.004),
                (-1.2, 0.005),
                (0.68, 0.003),
                (0.9, 0.0048),
                (1.2, -0.001),
            ],
            trim,
        )
    elif piece == "Sleeve":
        # Bowed seam where the shoulder reinforcement runs into the sleeve.
        course = [
            (j, 34.5 + 1.5 * sin(j * tau / 40) - 2.6 * side * cos(j * tau / 40)) for j in range(41)
        ]
        _fold(
            bm,
            mesh,
            course,
            [
                (-0.8, -0.001),
                (-0.35, 0.0023),
                (0.12, 0.0028),
                (0.44, 0.001),
                (0.68, 0.0018),
                (1.1, -0.001),
            ],
            trim,
        )
    else:
        for start in (0, 20):
            # A fitted vertical seam on the loose skirt.
            _sheet(
                bm,
                (
                    [
                        _point(mesh, start + j, i, lift)
                        for j, lift in (
                            (-0.23, -0.001),
                            (-0.14, 0.002),
                            (0.09, 0.0035),
                            (0.15, -0.001),
                        )
                    ]
                    for i in range(3, 28)
                ),
                trim,
            )
        # Match the flap to the existing, boxed pocket. Tuck the outer
        # corner in so it no longer reads as a wedge in cross section.
        pockets = [p for p in mesh.polygons if len(p.vertices) == 12 and p.material_index == 0]
        for p in pockets[:4:2]:
            origin = min(p.vertices)
            bm.verts.ensure_lookup_table()
            sign = 1 if mesh.vertices[origin].co.x > 0 else -1
            for k in range(48):
                v = bm.verts[origin + k]
                v.co.y -= 0.012 * sign * cos(tau * k / 12)
            rows = []
            for height, lift in (
                (1.55, -0.004),
                (1.62, 0.005),
                (1.68, 0.008),
                (1.78, 0.006),
                (2, 0.005),
                (2.85, 0.003),
                (2.98, -0.002),
            ):
                row = []
                for j in range(-1, 8):
                    bow = 0.14 * max(0, sin(tau * j / 12)) if height < 2 else 0
                    pt = _point(mesh, j, height - bow, lift, 12, origin)
                    pt.y -= 0.012 * sign * cos(tau * j / 12)
                    row.append(pt)
                rows.append(row)
            _sheet(bm, rows, trim)


def _check_loft(mesh, piece):
    """Guard the source indices used by the inset panels."""
    if piece == "Boot":
        n, first, last = 18, 162, 288
    else:
        n, first = 40, 0
        last = {"Calf": 2200, "Coat": 3200, "Sleeve": 2160}[piece]
    caps = [min(p.vertices) for p in mesh.polygons if len(p.vertices) == n]
    if first not in caps or last not in caps:
        raise ValueError(f"Unexpected {piece} construction in {mesh.name}")


def refine(scene):
    """Apply after wardrobe.refine(). The gallery scenes share the same actors."""
    palette = {}
    for name in ("Apron worker 03", "Apron worker 05"):
        root = scene.objects.get(name)
        if root is None or not root.get("apron_tailored"):
            continue
        for piece in ("Coat", "Sleeve", "Cuff", "Thigh", "Calf", "Boot"):
            for side in ("",) if piece == "Coat" else (-1, 1):
                ob = scene.objects[f"{name} • {piece}{side}"]
                if ob.get("tailored_finish"):
                    continue
                mesh = ob.data
                if piece not in ("Cuff", "Thigh"):
                    _check_loft(mesh, piece)
                if mesh.users > 1:
                    ob.data = mesh = mesh.copy()
                slot = int(piece == "Boot")
                source = mesh.materials[slot]
                if piece == "Boot":
                    kinds = ("oiled hide", "quarter")
                elif piece in ("Thigh", "Calf"):
                    kinds = ("serge", "turn-up")
                else:
                    kinds = ("canvas", "storm flap")
                for kind in kinds:
                    if (source, kind) not in palette:
                        palette[source, kind] = _surface(source, kind)
                mesh.materials[slot] = palette[source, kinds[0]]
                if piece not in ("Cuff", "Thigh"):
                    trim = len(mesh.materials)
                    mesh.materials.append(palette[source, kinds[1]])
                    bm = bmesh.new()
                    bm.from_mesh(mesh)
                    if piece == "Boot":
                        _boot(bm, mesh, trim)
                    else:
                        _panel(bm, mesh, piece, side, trim)
                    bm.to_mesh(mesh)
                    bm.free()
                    mesh.update()
                ob["tailored_finish"] = True
