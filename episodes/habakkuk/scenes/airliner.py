"""Original civilian transport for the Habakkuk reconstruction. Metres, +Y nose, +Z up.

The design is a fictional period airliner, loosely proportioned from the museum's
DC-3 dimensions. The paint scheme, panel layout and cabin detailing are invented.
References, consulted via web catalog and photo descriptions:
https://www.si.edu/object/nasm_A19530075000
https://aeroresourcesinc.com/uploads/199112-1940%20Douglas%20DC-3.pdf
https://www.txkmag.com/news/community-culture/texarkana-regional-airport-authority-groundbreaking-ceremony/
"""

import bpy
from math import sin, cos, pi, sqrt, atan2, asin
from mathutils import Vector, Matrix
from mathutils.geometry import delaunay_2d_cdt
from bisect import bisect_right
from scenic import Shader

_TAU = 2 * pi
_X, _Y, _Z = (Vector(v) for v in ((1, 0, 0), (0, 1, 0), (0, 0, 1)))


def _duralumin(i, value):
    """Cladding in aircraft space. Oil and wiped salt move with the airframe."""
    name = f"Transport • Clad {i}"
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    base = (0.665 * value, 0.69 * value, 0.715 * value)
    g = Shader(name, base)
    g.mat.diffuse_color = (*base, 1.0)
    p = g.node("TexCoord").outputs["Object"]
    x, y, z = g.xyz(p)
    # Object tint gives weathered parked machines individual finishes while
    # keeping their geometry linked. White is the polished lead transport.
    tint = g.node("ObjectInfo").outputs["Color"]
    age = g.sub(1, tint)
    wash = g.noise(g.vec("MULTIPLY", p, (5.2, 0.68, 5.6)), 1, 3, 0.61, 0.23)
    bloom = g.noise(p, 1.22, 4, 0.67)
    salt = g.range(g.add(g.mul(wash, 0.46), g.mul(bloom, 0.54)), 0.32, 0.69)
    # Aft of each radial, the oil streak widens and feathers into the
    # surrounding finish. Wipe marks also collect under the window sills.
    station = g.ab(x)
    aft = g.range(y, -1.59, 3.71)
    drift = g.add(3.53, g.mul(g.sub(1, aft), 0.22))
    streak = g.ab(g.sub(station, g.add(drift, g.mul(g.sub(bloom, 0.5), 0.32))))
    trail = g.range(g.add(streak, g.mul(aft, 0.41)), 0.19, 1.17, 1, 0)
    trail = g.mul(trail, g.mul(g.range(y, 3.23, 3.77, 1, 0), g.range(y, -1.64, 1.02)))
    sill = g.mul(g.range(station, 1.28, 1.6, 1, 0), g.range(z, -0.04, 0.23, 1, 0))
    grime = g.add(g.mul(sill, 0.24), g.mul(trail, 0.56))
    stain = g.mul(grime, g.range(wash, 0.32, 0.67, 0.13, 1.08))
    # Patchy oxide on the crown, streaky marks along the flight direction.
    # The smaller scale breaks up the low sun reflected across several panels.
    haze = g.noise(p, 3.82, 3, 0.61, 0.18)
    film = g.range(g.add(g.mul(haze, 0.73), g.mul(salt, 0.27)), 0.32, 0.71)
    tarnish = g.range(film, 0.51, 0.94, 0.0, 0.145)
    # Finger-width, overlapping smears confined to the rear latch and jamb.
    latch = g.add(g.ab(g.add(y, 3.074)), g.mul(g.ab(g.sub(z, 0.012)), 0.57))
    touch = g.noise(g.vec("MULTIPLY", p, (5, 33, 12)), 1, 2, 0.58, 0.64)
    rub = g.mul(g.range(latch, 0.065, 0.312, 1, 0), g.range(touch, 0.36, 0.69, 0.0, 0.39))
    oxidized = g.add(g.add(g.mul(salt, 0.089), stain), g.add(tarnish, rub))
    g.set("Base Color", g.mix(g.mix(base, tint, 1, "MULTIPLY"), (0.124, 0.092, 0.063), oxidized))
    g.set("Metallic", g.sub(0.952, g.mul(oxidized, 0.49)))
    rough = g.add(0.159 + 0.012 * i, g.mul(film, 0.231))
    g.set("Roughness", g.add(rough, g.add(g.mul(g.add(stain, rub), 0.32), g.mul(age, 0.235))))
    # Shallow waviness in the sheet, with fine irregularities in the polish.
    roll = g.bump(g.add(bloom, g.mul(haze, 0.41)), 0.0051, 0.39)
    tooth = g.bump(g.noise(p, 75, 2), 0.00006, 0.28)
    g.feed(tooth, "Normal", roll.outputs[0])
    return g.finish()


def _surface(tag, color, metal=0.0, rough=0.4, grain=False, coat=0.0, glazed=0.0):
    name = "Transport • " + tag
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.diffuse_color = (*color, 1)
    nodes, links = m.node_tree.nodes, m.node_tree.links
    bsdf = nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Metallic"].default_value = metal
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Coat Weight"].default_value = coat
    bsdf.inputs["Coat Roughness"].default_value = 0.115
    if grain:
        coord = nodes.new("ShaderNodeTexCoord")
        coord.location = (-1000, 100)

        def noise(freq, pos):
            n = nodes.new("ShaderNodeTexNoise")
            n.location = (-740, pos)
            n.inputs["Scale"].default_value = freq
            n.inputs["Detail"].default_value = 3.0
            n.inputs["Roughness"].default_value = 0.62
            links.new(coord.outputs["Object"], n.inputs["Vector"])
            return n.outputs["Fac"]

        oxidation = noise(3.8, 300)
        roll = nodes.new("ShaderNodeMapRange")
        roll.location = (-410, 260)
        roll.inputs["From Min"].default_value = 0.28
        roll.inputs["From Max"].default_value = 0.72
        roll.inputs["To Min"].default_value = max(0.09, rough - 0.057)
        roll.inputs["To Max"].default_value = rough + 0.12
        links.new(oxidation, roll.inputs[0])
        links.new(roll.outputs[0], bsdf.inputs["Roughness"])
        for freq, amp, y in ((105, 0.000048, -150), (1.85, 0.00092, -460)):
            p = nodes.new("ShaderNodeBump")
            p.location = (-410 if freq > 20 else -150, y)
            p.inputs["Strength"].default_value = 0.31
            p.inputs["Distance"].default_value = amp
            links.new(noise(freq, y), p.inputs["Height"])
            if freq > 20:
                fine = p
            else:
                links.new(fine.outputs[0], p.inputs["Normal"])
                links.new(p.outputs[0], bsdf.inputs["Normal"])
    if glazed:
        # Thin tinted glazing. One optical sheet, so a dark cabin can be read
        # without treating a single plane as the face of a deep glass solid.
        clear = nodes.new("ShaderNodeBsdfTransparent")
        clear.inputs[0].default_value = (*color, 1.0)
        # Two reflected interfaces share a single thin surface.
        bsdf.inputs["Metallic"].default_value = 1.0
        bsdf.inputs["Base Color"].default_value = (0.76, 0.891, 0.982, 1.0)
        bsdf.inputs["Coat Weight"].default_value = 0.0
        fres = nodes.new("ShaderNodeFresnel")
        fres.inputs[0].default_value = 1.59
        weight = nodes.new("ShaderNodeMath")
        weight.operation = "MULTIPLY_ADD"
        weight.inputs[1].default_value = 1.68
        weight.inputs[2].default_value = glazed
        weight.use_clamp = True
        mix = nodes.new("ShaderNodeMixShader")
        links.new(fres.outputs[0], weight.inputs[0])
        links.new(weight.outputs[0], mix.inputs[0])
        links.new(clear.outputs[0], mix.inputs[1])
        links.new(bsdf.outputs[0], mix.inputs[2])
        links.new(mix.outputs[0], nodes.get("Material Output").inputs[0])
    return m


class _Batch:
    """Accumulate disconnected pieces in a handful of meshes for instancing."""

    def __init__(self):
        self.v = []
        self.f = []
        self.m = []
        self.s = []

    def face(self, indices, m, smooth=False):
        self.f.append(tuple(indices))
        self.m.append(m)
        self.s.append(smooth)

    def poly(self, pts, m, smooth=False):
        k = len(self.v)
        self.v.extend(pts)
        self.face(range(k, len(self.v)), m, smooth)

    def net(self, rows, m, wrap=True, closed=False, smooth=True, reverse=False, caps=False):
        n = len(rows[0])
        k = len(self.v)
        for row in rows:
            self.v.extend(row)
        for i in range(len(rows) - 1 + closed):
            a = k + i * n
            b = k + ((i + 1) % len(rows)) * n
            for j in range(n - 1 + wrap):
                j1 = (j + 1) % n
                f = (a + j, a + j1, b + j1, b + j)
                self.face(f[::-1] if reverse else f, m(i, j) if callable(m) else m, smooth)
        if caps:
            for index, rev in ((0, not reverse), (len(rows) - 1, reverse)):
                u = k + index * n
                f = tuple(range(u, u + n))
                self.face(f[::-1] if rev else f, m(0, 0) if callable(m) else m)

    def lathe(self, c, axis, profile, m, n=24, closed=False, caps=True, smooth=True):
        axis = Vector(axis).normalized()
        a = axis.cross(_Z if abs(axis.z) < 0.9 else _X).normalized()
        b = axis.cross(a)
        dirs = [a * cos(i * _TAU / n) + b * sin(i * _TAU / n) for i in range(n)]
        self.net(
            [[Vector(c) + axis * t + d * r for d in dirs] for t, r in profile],
            m,
            closed=closed,
            caps=caps and not closed,
            smooth=smooth,
        )

    def rod(self, p, q, r, m, n=10, r2=None):
        d = Vector(q) - Vector(p)
        if d.length > 1.0e-7:
            self.lathe(p, d, [(0, r), (d.length, r if r2 is None else r2)], m, n)

    def pipe(self, pts, r, m, n=6, loop=False):
        pts = [Vector(p) for p in pts]
        rows = []
        for i, p in enumerate(pts):
            d = (pts[(i + 1) % len(pts)] if loop or i < len(pts) - 1 else p) - (
                pts[i - 1] if loop or i else p
            )
            d.normalize()
            if not i:
                a = d.cross(_Z if abs(d.z) < 0.9 else _X).normalized()
            else:
                a = (a - d * a.dot(d)).normalized()
            b = d.cross(a)
            rows.append([p + (a * cos(j * _TAU / n) + b * sin(j * _TAU / n)) * r for j in range(n)])
        self.net(rows, m, closed=loop)

    def dot(self, p, normal, r, m):
        n = Vector(normal).normalized()
        a = n.cross(_Z if abs(n.z) < 0.92 else _X).normalized() * r
        b = n.cross(a)
        self.poly([Vector(p) + a * cos(i * _TAU / 6) + b * sin(i * _TAU / 6) for i in range(6)], m)

    def publish(self, label, root, pitch, offset, pivot=(0, 0, 0)):
        if not self.f:
            return
        mesh = bpy.data.meshes.new(label)
        base = Vector(pivot)
        mesh.from_pydata([Vector(v) - base for v in self.v], [], self.f)
        slots = {}
        for mat in self.m:
            if mat not in slots:
                slots[mat] = len(slots)
                mesh.materials.append(mat)
        mesh.polygons.foreach_set("material_index", [slots[m] for m in self.m])
        mesh.polygons.foreach_set("use_smooth", self.s)
        mesh.update()
        obj = bpy.data.objects.new(label, mesh)
        root.users_collection[0].objects.link(obj)
        obj.parent = root
        obj.location = offset + pitch @ base
        obj.rotation_mode = "YXZ"  # local Y propeller spin precedes the parked pitch
        obj.rotation_euler.x = atan2(pitch[2][1], pitch[1][1])
        return obj


def _interp(stations, t):
    # Cubic Hermite loft. Shape-preserving slopes keep short nose stations smooth.
    i = 0
    while i < len(stations) - 2 and t > stations[i + 1][0]:
        i += 1
    x0, x1 = stations[i][0], stations[i + 1][0]
    h = x1 - x0
    a = max(0.0, min(1.0, (t - x0) / h))

    def slope(j, c):
        p, q = stations[j : j + 2]
        return (q[c] - p[c]) / (q[0] - p[0])

    def tangent(j, c):
        if j == 0 or j == len(stations) - 1:
            return slope(max(0, j - 1), c)
        u, v = slope(j - 1, c), slope(j, c)
        return 0 if u * v <= 0 else 2 * u * v / (u + v)

    return tuple(
        (1 - a) ** 2 * ((1 + 2 * a) * stations[i][c] + a * h * tangent(i, c))
        + a * a * ((3 - 2 * a) * stations[i + 1][c] - (1 - a) * h * tangent(i + 1, c))
        for c in range(1, len(stations[0]))
    )


def _rounded(w, h, r, n=4):
    return [
        (
            sx * (w * 0.5 - r) + r * cos((k + i / n) * pi / 2),
            sy * (h * 0.5 - r) + r * sin((k + i / n) * pi / 2),
        )
        for k, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1)))
        for i in range(n + 1)
    ]


def _sweep_material(tip):
    # The flight prop is a single annulus with continuously varying coverage.
    # The swept tip has a separate pigment and a feathered outer boundary.
    name = "Transport • Swept " + ("brass" if tip else "ebony")
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = (0.36, 0.23, 0.035, 0.1) if tip else (0.012, 0.014, 0.016, 0.16)
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    surf = nodes.get("Principled BSDF")
    surf.inputs["Base Color"].default_value = (
        (0.725, 0.432, 0.116, 1) if tip else (0.049, 0.057, 0.062, 1)
    )
    surf.inputs["Roughness"].default_value = 0.415
    surf.inputs["Metallic"].default_value = 0.31
    alpha = nodes.new("ShaderNodeAttribute")
    alpha.attribute_name = "swept_coverage"
    clear = nodes.new("ShaderNodeBsdfTransparent")
    blend = nodes.new("ShaderNodeMixShader")
    links.new(alpha.outputs["Fac"], blend.inputs[0])
    links.new(clear.outputs[0], blend.inputs[1])
    links.new(surf.outputs[0], blend.inputs[2])
    links.new(blend.outputs[0], nodes.get("Material Output").inputs[0])
    return mat


def _passenger_pilot(batch):
    # A deliberately anonymous seated adult, visible only through the windscreen.
    # A small amount of warm bounce keeps the profile readable in flat light.
    face = _surface("Pilot warmth", (0.42, 0.194, 0.093), 0.0, 0.6)
    shirt = _surface("Pilot linen", (0.45, 0.373, 0.254), 0.0, 0.8)
    hair = _surface("Pilot hair", (0.035, 0.018, 0.012), 0.0, 0.62)
    headset = _surface("Earphones", (0.01, 0.013, 0.016), 0.13, 0.53)
    for mat, strength in ((face, 0.39), (shirt, 0.13)):
        shader = mat.node_tree.nodes.get("Principled BSDF")
        shader.inputs["Emission Color"].default_value = mat.diffuse_color
        shader.inputs["Emission Strength"].default_value = strength

    def oval(p, profiles, mat, n=18):
        rows = []
        for z, w, d, dy in profiles:
            rows.append(
                [p + Vector((w * cos(i * _TAU / n), d * sin(i * _TAU / n) + dy, z)) for i in range(n)]
            )
        batch.net(rows, mat, caps=True)

    base = Vector((-0.509, 6.916, 0.0))
    oval(
        base,
        [
            (0.015, 0.146, 0.126, 0.02),
            (0.216, 0.162, 0.131, 0.029),
            (0.376, 0.203, 0.136, 0.035),
            (0.423, 0.216, 0.112, 0.033),
            (0.466, 0.159, 0.093, 0.039),
            (0.49, 0.087, 0.075, 0.043),
        ],
        shirt,
    )
    head = base + Vector((-0.032, 0.075, 0.619))
    batch.rod(base + Vector((0, 0.043, 0.46)), head - _Z * 0.037, 0.068, face, 14, 0.055)
    oval(
        base,
        [(0.452, 0.108, 0.098, 0.054), (0.48, 0.095, 0.09, 0.055), (0.521, 0.08, 0.079, 0.055)],
        shirt,
    )
    oval(
        head,
        [
            (-0.117, 0.034, 0.04, 0.048),
            (-0.091, 0.061, 0.082, 0.033),
            (-0.047, 0.079, 0.096, 0.014),
            (0.018, 0.089, 0.104, 0.006),
            (0.072, 0.078, 0.089, -0.002),
            (0.109, 0.047, 0.063, -0.013),
            (0.12, 0.014, 0.019, -0.012),
        ],
        face,
    )
    oval(
        head,
        [
            (0.043, 0.088, 0.103, -0.005),
            (0.074, 0.087, 0.098, -0.003),
            (0.112, 0.062, 0.079, -0.012),
            (0.128, 0.028, 0.037, -0.01),
        ],
        hair,
    )
    oval(
        head,
        [(-0.078, 0.042, 0.031, -0.061), (0.01, 0.083, 0.054, -0.048), (0.063, 0.084, 0.069, -0.041)],
        hair,
    )
    band = [
        head + Vector((0.101 * cos(j * pi / 14), -0.017, 0.144 * sin(j * pi / 14))) for j in range(15)
    ]
    batch.pipe(band, 0.009, headset, 7)
    for s in (-1, 1):
        shoulder = base + Vector((s * 0.183, 0.04, 0.395))
        elbow = base + Vector((s * 0.209, 0.181, 0.173))
        wrist = base + Vector((s * 0.126, 0.423, 0.288))
        oval(
            shoulder,
            [
                (-0.061, 0.04, 0.051, 0),
                (-0.017, 0.07, 0.073, 0.004),
                (0.018, 0.072, 0.065, 0.006),
                (0.046, 0.05, 0.045, 0.009),
            ],
            shirt,
            12,
        )
        batch.rod(shoulder, elbow, 0.077, shirt, 12, 0.058)
        batch.rod(elbow, wrist, 0.057, shirt, 12, 0.038)
        grip = wrist + Vector((0, 0.053, 0.017))
        oval(
            grip,
            [
                (-0.041, 0.016, 0.023, 0),
                (-0.019, 0.028, 0.047, 0),
                (0.011, 0.032, 0.051, 0),
                (0.037, 0.024, 0.027, 0),
            ],
            face,
            14,
        )
        batch.rod(grip + _Z * 0.055, grip - _Z * 0.077, 0.016, headset, 10)
        batch.rod(grip - _Z * 0.077, base + Vector((0, 0.476, 0.193)), 0.015, headset, 10)
        batch.rod(
            head + Vector((s * 0.072, -0.014, 0.0)),
            head + Vector((s * 0.115, -0.014, 0.0)),
            0.051,
            headset,
            16,
            0.042,
        )
    batch.rod(base + Vector((0, 0.476, 0.193)), base + Vector((0, 0.444, 0.012)), 0.024, headset, 10)


def build_airliner(name="Transport", flying=False, occupied=False):
    """Create a complete mesh assembly. Rotate props about their local Y axes.

    The returned empty is the single placement handle. With flying=False its
    origin sits on the ground between projected nose and tail. Flying=True puts
    the fuselage axis level through the origin, with partial wheel retraction,
    an anonymous pilot and a translucent propeller sweep for rendering.
    """
    root = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(root)
    root.empty_display_type = "PLAIN_AXES"
    root.empty_display_size = 0.45
    plates = [_duralumin(i, d) for i, d in enumerate((1.0, 0.935, 0.988, 0.898))]
    al = plates[0]
    silver = _surface("Polished edges", (0.75, 0.77, 0.79), 0.96, 0.158, True)
    rail = _surface("Brushed fittings", (0.43, 0.455, 0.465), 0.83, 0.301, True)
    seal = _surface("Gaskets", (0.009, 0.012, 0.016), 0.12, 0.455)
    lap = _surface("Sheet laps", (0.287, 0.305, 0.322), 0.78, 0.345)
    seams = _surface("Seams", (0.076, 0.085, 0.097), 0.62, 0.38)
    red = _surface("Oxide vermilion", (0.369, 0.022, 0.008), 0.16, 0.265, True, 0.2)
    ruby = _surface("Ruby lens", (0.37, 0.018, 0.009), 0.25, 0.122, False, 0.5)
    blue = _surface("Petrol enamel", (0.013, 0.04, 0.068), 0.24, 0.26, True, 0.22)
    black = _surface("Anti-glare", (0.012, 0.017, 0.019), 0.08, 0.455, True)
    tires = _surface("Rubber", (0.016, 0.018, 0.020), 0.0, 0.68, True)
    gold = _surface("Tip yellow", (0.91, 0.52, 0.047), 0.16, 0.32)
    smoke = _surface("Exhaust", (0.12, 0.092, 0.083), 0.72, 0.4, True)
    # Clear and aged replacement panes, small differences in surface haze.
    glass = [
        _surface(f"Cabin glass {i}", tint, rough=blur, glazed=glint)
        for i, (tint, blur, glint) in enumerate(
            (
                ((0.78, 0.872, 0.89), 0.057, 0.013),
                ((0.68, 0.768, 0.77), 0.135, 0.079),
                ((0.63, 0.755, 0.803), 0.085, 0.032),
                ((0.74, 0.821, 0.84), 0.169, 0.162),
            )
        )
    ]
    upholstery = _surface("Upholstery", (0.032, 0.044, 0.053), 0.04, 0.65)
    dark = _surface("Inside", (0.009, 0.008, 0.008), 0.0, 0.79)
    cloth = _surface("Window drapes", (0.395, 0.315, 0.203), 0.0, 0.78)
    cabin = _surface("Cabin wall", (0.128, 0.104, 0.072), 0.0, 0.83)
    glow = _surface("Cabin bounce", (0.49, 0.331, 0.19), 0.0, 0.9)
    for mat, level in ((cabin, 0.075), (cloth, 0.275), (glow, 0.60)):
        lit = mat.node_tree.nodes.get("Principled BSDF")
        lit.inputs["Emission Color"].default_value = mat.diffuse_color
        lit.inputs["Emission Strength"].default_value = level
    # Main and tailwheel centres in an unpitched aircraft frame.
    my, mz, mr = 3.18, -2.39, 0.594
    ty, tz, tr = -8.24, -0.855, 0.239
    dy, dz = my - ty, mz - tz
    pitch = 0.0 if flying else asin((mr - tr) / sqrt(dy**2 + dz**2)) - atan2(dz, dy)
    R = Matrix.Rotation(pitch, 3, "X")
    # Centre the projected footprint including the position light and fin.
    off = Vector(
        (0, 0.0315 if flying else 0.21228, 0 if flying else mr - my * sin(pitch) - mz * cos(pitch))
    )
    body = _Batch()
    trim = _Batch()
    wing = _Batch()
    under = _Batch()
    engines = _Batch()
    # Stations specify half width, keel and crown. The crown steps down ahead
    # of the cockpit, giving the aircraft its low short rounded nose.
    loft = [
        (-9.84, 0.018, 0.29, 0.33),
        (-9.64, 0.205, 0.15, 0.46),
        (-9.05, 0.32, -0.015, 0.62),
        (-8.2, 0.405, -0.16, 0.74),
        (-7.18, 0.55, -0.317, 0.849),
        (-5.5, 0.80, -0.595, 0.99),
        (-3.2, 1.075, -0.965, 1.177),
        (-0.85, 1.233, -1.221, 1.295),
        (1.5, 1.265, -1.285, 1.34),
        (4.65, 1.26, -1.262, 1.34),
        (6.02, 1.207, -1.179, 1.308),
        (6.85, 1.122, -1.059, 1.24),
        (7.43, 1.021, -0.99, 1.113),
        (7.78, 0.954, -0.949, 0.91),
        (8.27, 0.857, -0.866, 0.442),
        (8.55, 0.792, -0.817, 0.322),
        (9.16, 0.683, -0.729, 0.211),
        (9.58, 0.49, -0.613, 0.089),
        (9.78, 0.283, -0.454, -0.042),
        (9.85, 0.025, -0.276, -0.226),
    ]
    cache = {}

    def profile(y):
        if y not in cache:
            w, b, t = _interp(loft, y)
            cache[y] = (w, (t + b) / 2, (t - b) / 2)
        return cache[y]

    def hull(y, a, d=0):
        w, h, r = profile(y)
        return Vector(((w + d) * cos(a), y, h + (r + d) * sin(a)))

    def side(s, y, z, d=0):
        w, h, r = profile(y)
        return Vector((s * (w * sqrt(max(0, 1 - ((z - h) / r) ** 2)) + d), y, z))

    def top(y, x, d=0):
        w, h, r = profile(y)
        return Vector((x, y, h + r * sqrt(max(0, 1 - (x / w) ** 2)) + d))

    stations = [loft[0][0]]
    for u, v in zip(loft, loft[1:]):
        n = max(4, int((v[0] - u[0]) * 4.5))
        stations.extend(u[0] + (v[0] - u[0]) * i / n for i in range(1, n + 1))
    circum = 64

    def skin(i, j):
        k = int((stations[min(i, len(stations) - 1)] + 10) / 1.06)
        return plates[(k * 7 + (j // 8) * 5 + (j // 8) * k) % 4 if k % 4 == 0 else (j // 12 + k) % 3]

    holes = []

    def cut(points):
        path = []
        for p in points:
            w, h, r = profile(p.y)
            a = atan2((p.z - h) / r, p.x / w)
            if a < -0.5 * pi:
                a += _TAU
            path.append(Vector((p.y, a)))
        if sum(p.x * q.y - p.y * q.x for p, q in zip(path, path[1:] + path[:1])) < 0:
            path.reverse()
        holes.append(path)

    def skin_shell():
        # Trim the loft in unwrapped (station, angle) coordinates. Pass each
        # aperture as a constrained face so all its interior triangles can be
        # omitted. This is data-only and never depends on selection or mode.
        verts = [Vector((y, _TAU * j / circum)) for y in stations for j in range(-16, 49)]
        loops = []
        for path in holes:
            loops.append(list(range(len(verts), len(verts) + len(path))))
            verts.extend(path)
        uv, _, faces, _, _, origin = delaunay_2d_cdt(verts, [], loops, 0, 1.0e-6)
        indices = {}
        remap = []
        for p in uv:
            y, a = p
            if a > pi * 1.5 - 0.00001:
                a = -pi * 0.5
            key = (round(y, 6), round(a, 6))
            if key not in indices:
                indices[key] = len(body.v)
                body.v.append(hull(y, a))
            remap.append(indices[key])
        for f, o in zip(faces, origin):
            if o:
                continue
            y, a = sum((uv[k] for k in f), Vector((0.0, 0.0))) / 3
            m = skin(max(0, bisect_right(stations, y) - 1), int((a % _TAU) * circum / _TAU))
            body.face([remap[k] for k in f], m, True)
        for y, flip in ((stations[0], False), (stations[-1], True)):
            pts = [hull(y, j * _TAU / circum) for j in range(circum)]
            body.poly(pts[::-1] if flip else pts, al)

    # Split each panel line only where a window, fairing or door covers it.
    for k in range(-9, 10):
        y = k * 1.015 + 0.085

        def arc(a, b):
            n = max(3, int((b - a) * 13.5))
            trim.pipe([hull(y, a + (b - a) * j / n, 0.0014) for j in range(n + 1)], 0.0018, lap, 4)

        if 6.45 < y < 8.51:
            arc(pi - 0.061, _TAU + 0.061)
        elif -3.9 < y < 5.56:
            arc(pi + 0.076, _TAU - 0.076)
            arc(0.88, pi - 0.88)
        else:
            trim.pipe([hull(y, _TAU * j / 80, 0.0015) for j in range(80)], 0.0018, lap, 4, True)
        for j in range(106):
            a = _TAU * j / 106
            if (-3.92 < y < 5.64 and -0.076 < sin(a) < 0.775) or (6.4 < y < 8.6 and sin(a) > 0.061):
                continue
            trim.dot(hull(y + 0.021, a, 0.0037), (cos(a), 0, sin(a)), 0.0058, rail)
    # A seam along the top of each coachline ends the lower arcs.
    for s in (-1, 1):
        trim.pipe(
            [hull(-3.98 + i * 9.82 / 64, -0.076 if s > 0 else pi + 0.076, 0.0018) for i in range(65)],
            0.002,
            seams,
            4,
        )
    for a in (0.88, 2.262, -0.74, pi + 0.74, -1.56):
        trim.pipe([hull(y, a, 0.001) for y in stations[2:-3] if y < 6.4 or sin(a) < 0], 0.0019, lap, 4)

    for s in (-1, 1):
        # Narrow painted coachlines wrap the fuselage without any branding.
        for h, width, mat in ((-0.085, 0.115, blue), (0.015, 0.032, red)):
            ys = [-7.9 + i * 17.40 / 115 for i in range(116)]

            def stripe(y, j):
                width_scale = min(1, (y + 8) / 2.75, (9.54 - y) / 1.65)
                center = h + max(0.0, -y - 3.25) * 0.057 - max(0.0, y - 7.0) * 0.11
                return side(s, y, center + j * width * width_scale, 0.008)

            trim.net([[stripe(y, j) for j in (-0.5, 0, 0.5)] for y in ys], mat, False, reverse=s > 0)

        def aperture(y, z, w, h, rad, mat, draw=0, border=0.028, d=0.009):
            rows = []
            for t, lift in (
                (0, 0),
                (0.009, 0.011),
                (border, 0.016),
                (border + 0.014, 0.018),
                (border + 0.023, 0.011),
            ):
                rows.append(
                    [
                        side(s, y + u, z + v, d + lift)
                        for u, v in _rounded(w - 2 * t, h - 2 * t, max(0.01, rad - t))
                    ]
                )
            trim.net(rows, lambda i, j: (rail, silver, seal, seal)[i], reverse=s < 0)
            cut(rows[-2])
            trim.net([rows[-2], [p - _X * s * 0.043 for p in rows[-2]]], seal)
            # Interior reveals, dark cabin, seat shoulders and occasional
            # gathered curtains give the glass a physical depth.
            x = side(s, y, z).x

            def wall(p, q, a, b):
                trim.poly((p, q, a, b), cabin)

            rim = [
                Vector((x + s * 0.036, y + u * w * 0.608, z + v * h * 0.77))
                for u, v in ((1, 1), (-1, 1), (-1, -1), (1, -1))
            ]
            innerwall = [p - _X * s * 0.59 for p in rim]
            # Leave the outer reveal just behind the loft, including on taper.
            rim = [side(s, p.y, p.z, -0.025) for p in rim]
            for j in range(4):
                wall(rim[j - 1], rim[j], innerwall[j], innerwall[j - 1])
            trim.poly(innerwall, cabin)
            if 1.1 < y < 1.3 or -1.2 < y < -0.75 or 5.2 < y < 5.3:
                trim.poly(
                    [
                        Vector((x - s * 0.536, y + u, z + v))
                        for u, v in ((-0.25, 0.024), (0.12, 0.024), (0.12, 0.16), (-0.25, 0.16))
                    ],
                    glow,
                )
            ctr = Vector((x - s * 0.329, y - 0.116, z - 0.101 + 0.045 * sin(y * 4.327)))
            trim.lathe(
                ctr, _Z, [(-0.06, 0.129), (0.13, 0.121), (0.197, 0.097), (0.208, 0.071)], upholstery, 10
            )
            if draw:
                curtain = []
                for j in range(5):
                    curtain.append(
                        [
                            side(
                                s,
                                y - w * 0.49 + w * (draw + 0.065 * cos(j * 1.33)) * i / 10,
                                z + (j / 4 - 0.5) * h,
                                -0.073 + 0.009 * cos(i * 2.77),
                            )
                            for i in range(11)
                        ]
                    )
                trim.net(curtain, cloth, False, reverse=s < 0)
            # Subdivide the curved glazing. Small changes in glass angle catch
            # the sky independently across the cabin.
            # An even grid follows the skin. Shared normals give the moving
            # cloud reflections a continuous tangent across the pane.
            tilt = 0.022 * sin(y * 4.712 + s * 1.23)
            rake = 0.032 * cos(y * 2.39 - s * 0.57)
            glazed = []
            hw = w * 0.5 - border - 0.020
            hh = h * 0.5 - border - 0.020
            cr = max(0.012, rad - border - 0.018)
            for j in range(19):
                v = hh * (j / 9 - 1)
                u = hw - cr + sqrt(max(0, cr * cr - max(0, abs(v) - hh + cr) ** 2))

                def pane_x(t, v=v):
                    # Slight differences in the angle and camber of the glass.
                    q = d + 0.0075 + tilt * t + rake * v + 0.002 * (1.0 - (t / hw) ** 2)
                    return side(s, y + t, z + v, q)

                glazed.append([pane_x(u * (i / 12 - 1)) for i in range(25)])
            trim.net(glazed, mat, False, reverse=s < 0)
            for i, pt in enumerate(rows[1]):
                if i % 5 == 2:
                    trim.dot(pt + _X * s * 0.0016, _X * s, 0.0047, seams)

        # Pane index and fraction of each curtain pulled across the window.
        shades = ((2, 0.18), (0, 0.68), (3, 0.0), (1, 0.21), (0, 0.87), (2, 0.38), (1, 0.0), (3, 0.58))
        for i, (pane_index, draw) in enumerate(shades if s > 0 else reversed(shades)):
            y = 5.27 - i * 1.036
            aperture(y, 0.279, 0.523, 0.437, 0.072, glass[pane_index], draw)
        cy = -3.46
        corners = _rounded(0.914, 1.505, 0.169, 8)
        doorframe = []
        for (u, v), (u1, v1) in zip(corners, corners[1:] + corners[:1]):
            steps = max(1, int(16 * max(abs(u - u1), abs(v - v1))))
            doorframe.extend((u + (u1 - u) * i / steps, v + (v1 - v) * i / steps) for i in range(steps))
        trim.pipe([side(s, cy + u, v + 0.075, 0.015) for u, v in doorframe], 0.010, seal, 7, True)
        trim.pipe(
            [side(s, cy + u * 1.05, v * 1.035 + 0.075, 0.013) for u, v in doorframe],
            0.009,
            silver,
            6,
            True,
        )
        for i, (u, v) in enumerate(doorframe):
            if i % 2 == 0:
                trim.dot(side(s, cy + u * 1.074, v * 1.056 + 0.075, 0.008), (s, 0, v * 0.6), 0.006, rail)
        aperture(cy, 0.295, 0.398, 0.378, 0.08, glass[1])
        trim.rod(side(s, cy + 0.288, -0.065, 0.03), side(s, cy + 0.407, -0.065, 0.036), 0.019, silver)
        trim.rod(side(s, cy + 0.392, -0.065, 0.008), side(s, cy + 0.392, -0.065, 0.045), 0.039, rail, 12)
        trim.rod(side(s, cy + 0.392, -0.065, 0.045), side(s, cy + 0.392, -0.065, 0.048), 0.013, seal, 10)
        # Small service panel below the rear windows, conforming to the shell.
        p = []
        contour = _rounded(0.846, 0.346, 0.051)
        for (u, v), (b, c) in zip(contour, contour[1:] + contour[:1]):
            steps = max(1, int(19 * max(abs(u - b), abs(v - c))))
            p.extend(
                side(s, -2.171 + u + (b - u) * i / steps, -0.507 + v + (c - v) * i / steps, 0.005)
                for i in range(steps)
            )
        trim.pipe(p, 0.0046, seams, 5, True)
        for dy in (-0.28, 0.28):
            trim.rod(
                side(s, -2.171 + dy, -0.382, 0.004), side(s, -2.171 + dy, -0.382, 0.014), 0.028, rail, 12
            )
        for z in (-0.415, 0.095, 0.59):
            trim.rod(
                side(s, cy - 0.453, z - 0.06, 0.025), side(s, cy - 0.453, z + 0.06, 0.025), 0.022, rail
            )

        # Split windshield, quarterlights and sliding side lights.
        def pane(mapper, cols=7, rows=6):
            def g(u, v):
                return mapper(u, v)

            edge = (
                [g(i / cols, 0) for i in range(cols)]
                + [g(1, i / rows) for i in range(rows)]
                + [g(1 - i / cols, 1) for i in range(cols)]
                + [g(0, 1 - i / rows) for i in range(rows)]
            )
            p = g(0.5, 0.5)
            flip = (g(0.6, 0.5) - p).cross(g(0.5, 0.6) - p).dot(Vector((p.x, p.y - 6, p.z))) < 0
            trim.net(
                [[g(i / cols, j / rows) for i in range(cols + 1)] for j in range(rows + 1)],
                glass[0],
                False,
                reverse=flip,
            )
            cut(edge)
            trim.net([edge, [p * 0.967 + Vector((0, 0.208, 0)) for p in edge]], seal)
            trim.pipe(edge, 0.023, rail, 8, True)
            for j in range(0, len(edge), 2):
                p = edge[j]
                normal = Vector((p.x, p.y - 6.7, p.z)).normalized()
                trim.dot(p + normal * 0.024, normal, 0.0055, seams)
            trim.pipe(
                [g(0.023 + 0.954 * i / cols, 0.033) for i in range(cols)]
                + [g(0.977, 0.033 + 0.934 * i / rows) for i in range(rows)]
                + [g(0.977 - 0.954 * i / cols, 0.967) for i in range(cols)]
                + [g(0.023, 0.967 - 0.934 * i / rows) for i in range(rows)],
                0.013,
                seal,
                6,
                True,
            )

        def front(u, v):
            y = 8.415 - 0.651 * v - 0.318 * u
            return top(y, s * (0.032 + u * (0.624 + 0.037 * v)), 0.013)

        pane(front)

        def qtr(u, v):
            p = front(1, v)
            y = p.y - 0.056 - u * (p.y - 0.056 - (7.46 - 0.36 * v))
            z = p.z + (0.212 + 0.612 * v - p.z) * u
            return side(s, y, z, 0.019)

        pane(qtr)
        pane(
            lambda u, v: side(
                s, 7.397 - 0.36 * v - u * (0.786 - 0.281 * v), 0.207 + 0.612 * v + 0.047 * u * v, 0.027
            )
        )
        # A dark anti-reflection panel over the nose follows the curved crown.
        ys = [8.473 + i * 1.29 / 18 for i in range(19)]
        trim.net(
            [
                [
                    top(y - 0.303 * u * (9.77 - y) / 1.3, s * u * profile(y)[0] * 0.77, 0.013)
                    for u in [i / 10 for i in range(11)]
                ]
                for y in ys
            ],
            black,
            False,
            reverse=s < 0,
        )
        trim.pipe(
            [front(0.22 + 0.52 * i / 12, 0.04 + 0.55 * i / 12) + _Z * 0.023 for i in range(13)],
            0.009,
            seams,
        )
        trim.pipe(
            [front(0.61 + 0.255 * i / 12, 0.363 + 0.442 * i / 12) + _Z * 0.025 for i in range(13)],
            0.013,
            seal,
        )
        trim.rod(front(0.22, 0.04), front(0.22, 0.04) + _Z * 0.049, 0.022, rail, 10)
        # Cockpit interior silhouettes.
        p = Vector((s * 0.462, 6.81, 0.014))
        trim.net(
            [
                [p + Vector((u, -0.23 * t, v + t)) for u, v in _rounded(0.47, 0.153, 0.054)]
                for t in (0.04, 0.57, 0.625)
            ],
            upholstery,
            caps=True,
        )
        trim.lathe((s * 0.462, 6.677, 0.58), _Z, [(0, 0.124), (0.104, 0.108), (0.138, 0.082)], black, 10)
    trim.lathe((0, 6.186, 0.044), _Y, [(-0.04, 1.181), (0.025, 1.172)], dark, 32)
    trim.poly([(-1, 6.2, 0), (1, 6.2, 0), (0.807, 8.1, 0), (-0.807, 8.1, 0)], dark)
    trim.rod((-0.719, 7.84, 0.139), (0.719, 7.84, 0.139), 0.164, black, 16)
    trim.rod((-0.79, 7.759, 0.271), (0.79, 7.759, 0.271), 0.046, seal, 12)
    skin_shell()
    if flying or occupied:
        _passenger_pilot(trim)
    # A continuous cambered section with a strong centre panel and thinner,
    # swept outer wings. All hinge seams follow the same loft as the skin.
    main = [
        (0.04, 3.97, -1.81, -0.674, 0.154),
        (1.23, 3.89, -1.75, -0.641, 0.155),
        (3.58, 3.68, -1.59, -0.598, 0.15),
        (4.86, 3.43, -1.54, -0.515, 0.149),
        (8.3, 2.28, -1.5, -0.05, 0.137),
        (12.25, 0.99, -1.462, 0.487, 0.122),
        (13.68, 0.415, -1.39, 0.664, 0.118),
        (14.10, 0.122, -1.245, 0.716, 0.121),
        (14.36, -0.13, -1.003, 0.756, 0.129),
        (14.47, -0.40, -0.741, 0.775, 0.139),
        (14.49, -0.548, -0.62, 0.779, 0.15),
    ]
    stab = [
        (0.01, -5.985, -9.36, 0.182, 0.12),
        (1.15, -6.286, -9.263, 0.24, 0.119),
        (3.515, -7.049, -9.011, 0.381, 0.107),
        (4.625, -7.496, -8.85, 0.448, 0.117),
        (4.996, -7.899, -8.61, 0.467, 0.131),
        (5.095, -8.212, -8.309, 0.471, 0.145),
    ]
    fin = [
        (0.138, -4.755, -9.684, 0.0, 0.094),
        (0.868, -5.45, -9.744, 0.0, 0.091),
        (1.115, -6.426, -9.78, 0.0, 0.091),
        (1.605, -7.099, -9.814, 0.0, 0.095),
        (2.94, -7.825, -9.82, 0.0, 0.091),
        (3.613, -8.27, -9.682, 0.0, 0.101),
        (3.86, -8.726, -9.44, 0.0, 0.11),
        (3.916, -9.003, -9.126, 0.0, 0.11),
    ]

    def foil(st, s):
        vertical = st is fin
        large = st is main
        props = {}

        def at(a, t, v=1, lift=0):
            if a not in props:
                props[a] = _interp(st, a)
            lead, trail, h, f = props[a]
            chord = lead - trail
            thickness = (
                f
                * chord
                * 5
                * (0.2969 * sqrt(t) - 0.126 * t - 0.3516 * t**2 + 0.2843 * t**3 - 0.1015 * t**4)
            )
            y = lead - chord * t
            c = h + v * (thickness + lift)
            if large:
                c += chord * (0.065 * t * (1 - t) + 0.024 * (0.5 - t))
            return Vector((c, y, a)) if vertical else Vector((s * a, y, c))

        path = [st[0][0]]
        for u, v in zip(st, st[1:]):
            m = max(3, int((v[0] - u[0]) * (3 if large else 4)))
            path.extend(u[0] + (v[0] - u[0]) * i / m for i in range(1, m + 1))
        chord = [(1 - cos(i * pi / 20)) / 2 for i in range(21)]

        def skinmat(i, j):
            a = path[i]
            t = chord[min(20, j if j <= 20 else 41 - j)]
            if vertical:
                if 2.96 < a < 3.4 or 1.73 < a < 1.88:
                    return red
                if 1.93 < a < 2.84:
                    return blue
            if large and t < 0.0245 and 4.79 < a < 13.93:
                return black
            if large and 12.57 < a < 12.97:
                return red
            if t > 0.755:
                return plates[3]
            return plates[(int(a * 0.79) + int(t * 4.7)) % 3]

        def section(a):
            return [at(a, t) for t in chord] + [at(a, t, -1) for t in chord[:0:-1]]

        wing.net([section(a) for a in path], skinmat, reverse=vertical or s < 0, caps=True)
        for face in (-1, 1):
            aa = [
                a
                for a in path
                if a > (1.18 if large else (0.43 if vertical else 0.38)) and a < st[-2][0]
            ]
            hinge = 0.732 if large else (0.636 if vertical else 0.674)
            for t in (0.145, 0.41, hinge):
                trim.pipe(
                    [at(a, t, face, 0.003) for a in aa],
                    0.008 if t == hinge else 0.002,
                    seams if t == hinge else lap,
                    5,
                )
            spans = (
                [1.7, 2.7, 4.72, 5.59, 6.51, 7.47, 8.43, 9.38, 10.35, 11.32, 12.28, 13.25, 13.91]
                if large
                else ([1.1, 1.87, 2.63, 3.265] if vertical else [1.1, 1.88, 2.66, 3.43, 4.22, 4.75])
            )
            for k, a in enumerate(spans):
                trim.pipe([at(a, t, face, 0.002) for t in chord], 0.003 if k % 3 == 0 else 0.002, lap, 5)
                if large and face > 0 and k % 2 == 0:
                    for j in range(38):
                        trim.dot(at(a + 0.02, 0.046 + 0.902 * j / 37, face, 0.005), _Z, 0.006, rail)
            for a in (
                [1.58, 4.69, 8.43, 13.18] if large else ([1.18, 3.74] if vertical else [1.03, 4.57])
            ):
                trim.pipe(
                    [at(a, hinge + (1 - hinge) * j / 8, face, 0.005) for j in range(9)], 0.009, seal, 6
                )
            if large:
                for a in (2.09, 4.96, 6.77, 8.11, 9.37, 11.03, 12.43):
                    trim.rod(at(a, 0.684, face, 0.006), at(a, 0.778, face, 0.006), 0.019, rail)
                for a in (5.26, 7.77, 10.75):
                    p = at(a, 0.245, face, 0.008)
                    trim.lathe(p, face * _Z, [(0, 0.10), (0.006, 0.095), (0.008, 0.083)], rail, 20)
                    trim.lathe(p, face * _Z, [(0.008, 0.063), (0.01, 0.062)], seams, 20)
                if face > 0:
                    # Narrow access treads close to the fuselage.
                    trim.net(
                        [
                            [at(a, t, 1, 0.012) for t in (0.378, 0.48, 0.60, 0.71, 0.742)]
                            for a in (1.29, 1.52, 1.79)
                        ],
                        black,
                        False,
                        reverse=s < 0,
                    )
        if large:
            light = (
                _surface("Starboard green", (0.025, 0.30, 0.123), 0.25, 0.122, False, 0.5)
                if s > 0
                else ruby
            )
            trim.lathe(
                at(14.38, 0.37),
                s * _X,
                [(-0.04, 0.064), (0.043, 0.071), (0.121, 0.043), (0.137, 0.014)],
                light,
                12,
            )
            # Recessed landing lights in the leading edge.
            centre = at(9.6, 0.003)
            trim.lathe(centre, _Y, [(-0.135, 0.102), (-0.014, 0.122), (0.027, 0.091)], rail, 24)
            trim.lathe(centre, _Y, [(0.021, 0.09), (0.046, 0.076), (0.057, 0.041)], silver, 24)

    for s in (-1, 1):
        foil(main, s)
        foil(stab, s)
    foil(fin, 1)

    # Wheels, sidewalls, rim lips, recessed hubs and structural members.
    def wheel(c, r, small=False):
        c = Vector(c)

        def turn(profile, m, closed=False):
            under.lathe(c, _X, [(a * r, b * r) for a, b in profile], m, 32 if small else 52, closed)

        tyre = [
            (-0.205, 0.434),
            (-0.25, 0.485),
            (-0.294, 0.63),
            (-0.293, 0.771),
            (-0.26, 0.872),
            (-0.195, 0.957),
            (-0.126, 0.991),
            (-0.073, 0.999),
            (-0.049, 0.999),
            (-0.044, 0.982),
            (-0.03, 1),
            (0.03, 1),
            (0.044, 0.982),
            (0.049, 0.999),
            (0.073, 0.999),
            (0.126, 0.991),
            (0.195, 0.957),
            (0.26, 0.872),
            (0.293, 0.771),
            (0.294, 0.63),
            (0.25, 0.485),
            (0.205, 0.434),
        ]
        turn(tyre, tires, True)
        turn([(-0.242, 0.426), (-0.216, 0.458), (0.216, 0.458), (0.242, 0.426)], rail)
        for d in (-1, 1):

            def lip(points, m):
                turn([(d * t, b) for t, b in (points if d > 0 else points[::-1])], m)

            lip([(0.239, 0.405), (0.244, 0.387), (0.249, 0.314)], seams)
            lip([(0.248, 0.29), (0.271, 0.276), (0.284, 0.24)], al)
            lip([(0.278, 0.152), (0.329, 0.132), (0.342, 0.115)], rail)
            if not small:
                for i in range(10):
                    a = i * _TAU / 10
                    p = c + Vector((d * 0.28, 0.203 * cos(a), 0.203 * sin(a))) * r
                    under.rod(p, p + d * _X * 0.014, 0.015, seams, 6)
                    p = c + Vector((d * 0.247, 0.344 * cos(a), 0.344 * sin(a))) * r
                    under.rod(p, p + d * _X * 0.009, 0.022, seal, 10)
        if not small:
            turn([(-0.299, 0.667), (-0.298, 0.69), (-0.294, 0.69), (-0.294, 0.667)], black, True)
            turn([(0.298, 0.69), (0.299, 0.667), (0.294, 0.667), (0.294, 0.69)], black, True)

    ex = 3.52
    for s in (-1, 1):
        x = s * ex
        if flying:
            wheel((x, 2.03, -1.002), mr)
            continue
        wheel((x, my, mz), mr)

        # Recessed dark wheel opening against the belly of the nacelle.
        def well(y, dx, lift=0):
            radius = _interp(
                [
                    (-0.21, 0.384),
                    (0.403, 0.507),
                    (1.34, 0.628),
                    (2.41, 0.765),
                    (3.215, 0.786),
                    (3.7, 0.763),
                ],
                y,
            )[0]
            return Vector((x + dx, y, -0.411 - sqrt(max(0.03, radius**2 - dx * dx)) - lift))

        wellrows = []
        for j in range(20):
            t = pi * j / 19
            y = 2.363 + cos(t) * 1.041
            width = 0.42 * (0.18 + 0.82 * sin(t) ** 0.51)
            wellrows.append([well(y, width * (k / 8 - 1), 0.014) for k in range(17)])
        under.net(wellrows, black, False, reverse=True)
        for k in (0, -1):
            under.pipe([row[k] for row in wellrows], 0.014, rail)
        under.rod((x - 0.282, my, mz), (x + 0.282, my, mz), 0.069, rail, 14)
        for d in (-1, 1):
            foot = Vector((x + d * 0.224, my, mz))
            head = Vector((x + d * 0.34, 3.46, -0.982))
            p = foot.lerp(head, 0.315)
            q = foot.lerp(head, 0.538)
            under.rod(foot, p, 0.078, rail, 12)
            under.rod(p, q, 0.053, silver, 12)
            under.rod(q, head, 0.096, rail, 14)
            for loc in (0.27, 0.534, 0.684, 0.754):
                under.rod(foot.lerp(head, loc), foot.lerp(head, loc + 0.044), 0.109, seams, 12)
            upper = (x + d * 0.242, 1.01, -1.013)
            lower = foot.lerp(head, 0.132)
            under.rod(upper, lower, 0.048, rail, 10)
            under.rod(upper, foot.lerp(head, 0.57), 0.035, seams)
            under.rod(foot.lerp(head, 0.335), foot + Vector((0, 0.143, 0.552)), 0.025, rail)
            under.rod(foot + Vector((0, 0.143, 0.552)), foot.lerp(head, 0.527), 0.023, rail)
            under.pipe(
                [
                    foot + Vector((0.012, 0.061, 0.006)),
                    foot + Vector((0.035, 0.151, 0.112)),
                    p + Vector((0.014, 0.106, 0)),
                    q + Vector((0.014, 0.117, 0)),
                    head,
                ],
                0.013,
                seal,
            )
        under.rod((x - 0.326, 3.346, -1.584), (x + 0.326, 3.346, -1.584), 0.048, rail)
    wheel((0, ty, tz), tr, True)
    under.rod((0, ty + 0.237, -0.571), (0, ty + 0.247, 0.085), 0.082, rail)
    for s in (-1, 1):
        under.rod((s * 0.097, ty, tz), (s * 0.097, ty + 0.237, -0.568), 0.038, rail)
        under.rod((s * 0.097, ty + 0.237, -0.568), (0, ty + 0.237, -0.48), 0.041, seams)
    under.rod((-0.124, ty, tz), (0.124, ty, tz), 0.035, rail, 10)
    # Round polished cowlings. Deep black wells carry layered relief behind
    # the propellers, so neither engine reads as a solid silver cylinder.
    for s in (-1, 1):
        x, z = ex * s, -0.411
        center = Vector((x, 0, z))

        def turn(prof, m, n=48, closed=False):
            engines.lathe(center, _Y, prof, m, n, closed)

        turn(
            [
                (-1.088, 0.08),
                (-0.81, 0.224),
                (-0.215, 0.384),
                (0.403, 0.507),
                (1.34, 0.628),
                (2.41, 0.765),
                (3.215, 0.786),
                (3.7, 0.763),
                (4.19, 0.742),
            ],
            plates[1],
        )
        for y, r in ((0.4, 0.515), (1.35, 0.636), (2.45, 0.772), (3.225, 0.79)):
            turn([(y - 0.012, r), (y + 0.012, r)], rail)
        turn(
            [
                (3.57, 0.785),
                (3.88, 0.808),
                (4.15, 0.817),
                (4.736, 0.803),
                (4.91, 0.791),
                (5.023, 0.739),
                (5.077, 0.675),
                (5.084, 0.623),
                (5.052, 0.59),
                (4.94, 0.569),
                (4.41, 0.552),
                (4.1, 0.502),
            ],
            lambda i, j: seal if i >= 9 else red if i >= 4 else silver if i == 3 else plates[j // 8 % 3],
            64,
            True,
        )
        turn([(4.335, 0.558), (4.4, 0.562)], seal)
        turn([(4.594, 0.812), (4.656, 0.81)], blue)
        turn([(4.715, 0.807), (4.73, 0.806)], seams)
        turn([(4.924, 0.788), (4.933, 0.784), (4.933, 0.778), (4.924, 0.777)], rail, 64, True)
        turn([(5.073, 0.659), (5.083, 0.633), (5.084, 0.623), (5.074, 0.606)], silver, 64, True)
        # Shingled cooling panels and two fastener rows on the rear skirt.
        for i in range(20):
            a = i * _TAU / 20
            skirt = []
            for h, rad in ((3.621, 0.826), (3.684, 0.827), (3.936, 0.817), (4.01, 0.814)):
                skirt.append(
                    [
                        center + _Y * h + Vector((cos(b), 0, sin(b))) * rad
                        for b in [a + 0.008 + (0.296 * j / 4) for j in range(5)]
                    ]
                )
            engines.net(skirt, plates[(i % 3)], False, reverse=True)
            engines.net(
                [skirt[0], [center + _Y * 3.621 + (p - center - _Y * 3.621) * 0.936 for p in skirt[0]]],
                seams,
                False,
            )
            for k in (0, -1):
                engines.poly(
                    [skirt[0][k], skirt[-1][k], skirt[0][k] - Vector((cos(a), 0, sin(a))) * 0.04], rail
                )
            for j in (0, 1):
                theta = a + 0.062 + 0.181 * j
                n = Vector((cos(theta), 0, sin(theta)))
                engines.dot(center + _Y * 3.945 + n * 0.821, n, 0.0082, seams)
                engines.dot(center + _Y * 4.54 + n * 0.817, n, 0.0074, seams)
            d = Vector((cos(a), 0, sin(a)))
            engines.rod(center + d * 0.827 + _Y * 3.63, center + d * 0.812 + _Y * 3.976, 0.004, seams, 5)
            engines.dot(center + d * 0.813 + _Y * 4.541, d, 0.011, rail)
        for i in range(9):
            a = (i + 0.25) * _TAU / 9
            d = Vector((cos(a), 0, sin(a)))
            tangent = d.cross(_Y)
            p = center + _Y * 4.702
            engines.rod(p + d * 0.191, p + d * 0.554, 0.102, seams, 10, 0.124)
            for j in range(7):
                pos = p + d * (0.311 + 0.033 * j)
                engines.rod(pos, pos + d * 0.014, 0.119 + j * 0.003, rail, 12)
            for sign in (-1, 1):
                engines.rod(
                    p + d * 0.156 + _Y * 0.176,
                    p + d * 0.511 + _Y * 0.134 + tangent * sign * 0.062,
                    0.013,
                    rail,
                    6,
                )
        turn([(4.68, 0.282), (4.843, 0.271), (4.99, 0.21), (5.067, 0.182), (5.136, 0.12)], rail, 32)
        turn([(5.089, 0.148), (5.148, 0.147), (5.171, 0.125), (5.284, 0.118)], seams, 24)
        # Top scoop and small lower intake.
        for h, c, rad in ((0.746, 4.193, 0.132), (-0.694, 4.302, 0.175)):
            p = center + _Z * h + _Y * c
            engines.lathe(
                p,
                _Y,
                [
                    (-0.869, 0.031),
                    (-0.43, rad * 0.845),
                    (0.065, rad),
                    (0.406, rad),
                    (0.419, rad * 0.873),
                    (0.38, rad * 0.795),
                    (0.264, rad * 0.785),
                ],
                al,
                20,
                True,
            )
            engines.rod(p + 0.28 * _Y, p + 0.32 * _Y, rad * 0.84, seal, 20)
        # Warm discoloration on the short outlet beneath the cowling.
        p = center + Vector((s * 0.534, 3.748, -0.395))
        end = p + Vector((s * 0.279, -0.674, -0.243))
        engines.rod(p, end, 0.121, smoke, 16, 0.091)
        engines.rod(end, end + Vector((s * 0.008, -0.019, -0.007)), 0.076, seal, 16)
        # Separate prop mesh. Pivot coincides with the visible polished hub.
        prop = _Batch()
        hub = center + _Y * 5.344
        prop.lathe(
            hub,
            _Y,
            [
                (-0.115, 0.118),
                (-0.083, 0.16),
                (0.088, 0.16),
                (0.148, 0.13),
                (0.237, 0.115),
                (0.305, 0.092),
                (0.345, 0.044),
                (0.358, 0.014),
            ],
            silver,
            32,
        )
        prop.lathe(hub, _Y, [(0.112, 0.156), (0.137, 0.15)], seams, 32)
        for j in range(6):
            a = j * pi / 3
            p = hub + _Y * 0.143 + Vector((cos(a), 0, sin(a))) * 0.131
            prop.rod(p, p + _Y * 0.012, 0.012, seams, 6)
        coverage = []
        if flying:
            prop.lathe(
                hub, _Y, [(-0.078, 0.139), (-0.046, 0.217), (0.048, 0.219), (0.096, 0.152)], rail, 36
            )
            coverage = [0.0] * len(prop.v)
            swept = [_sweep_material(False), _sweep_material(True)]
            rings = []
            for radius, weight in (
                (0.182, 0.68),
                (0.239, 0.47),
                (0.364, 0.342),
                (0.563, 0.265),
                (0.904, 0.181),
                (1.165, 0.137),
                (1.45, 0.112),
                (1.536, 0.085),
                (1.664, 0.042),
                (1.702, 0.026),
                (1.724, 0.0),
            ):
                row = []
                for j in range(132):
                    a = j * _TAU / 132
                    phase = 3 * (a + 0.277 * s + 0.086 * radius)
                    arc = 0.087 + 1.49 * ((1 + cos(phase)) * 0.5) ** 1.39
                    row.append(hub + Vector((radius * sin(a), 0.012, radius * cos(a))))
                    coverage.append(min(0.97, weight * arc * (2.17 if radius > 1.5 else 1.47)))
                rings.append(row)
            prop.net(rings, lambda i, j: swept[i >= 7])
        for i in range(0 if flying else 3):
            a = (0.37 if s < 0 else -0.24) + i * _TAU / 3
            d = Vector((sin(a), 0, cos(a)))
            t = _Y.cross(d)
            prop.rod(hub + d * 0.072, hub + d * 0.302, 0.093, rail, 14, 0.072)
            prop.rod(hub + d * 0.188, hub + d * 0.251, 0.099, silver, 14)
            rows = []
            for r, w, twist in (
                (0.266, 0.047, 0.98),
                (0.344, 0.075, 0.80),
                (0.523, 0.119, 0.618),
                (0.83, 0.127, 0.465),
                (1.13, 0.118, 0.351),
                (1.445, 0.095, 0.288),
                (1.536, 0.089, 0.26),
                (1.633, 0.078, 0.249),
                (1.69, 0.054, 0.242),
                (1.707, 0.012, 0.24),
            ):
                u = t * cos(twist) + _Y * sin(twist)
                v = d.cross(u)
                ctr = hub + d * r + t * (0.037 * sin(r * 2.5) - 0.012)
                rows.append(
                    [
                        ctr + u * (w * cos(j * pi / 6)) + v * (w * 0.152 * sin(j * pi / 6))
                        for j in range(12)
                    ]
                )
            prop.net(
                rows,
                lambda band, j: gold if band >= 6 else silver if j in (0, 1, 6) else black,
                caps=True,
            )
        rotor = prop.publish(name + (" • Prop L" if s < 0 else " • Prop R"), root, R, off, hub)
        if flying:
            attr = rotor.data.attributes.new("swept_coverage", "FLOAT", "POINT")
            attr.data.foreach_set("value", coverage)
    # Two tiny red and green navigation lenses are paired with a clear
    # rear position light. The tail housing is wholly separate from the fin.
    trim.lathe((0, -9.753, 0.30), -_Y, [(0, 0.11), (0.057, 0.09), (0.105, 0.059)], al, 16)
    trim.lathe((0, -9.858, 0.30), -_Y, [(0, 0.058), (0.042, 0.041), (0.055, 0.018)], silver, 12)
    # Fine silhouette cues on the cabin roof and tail.
    trim.rod((0, 4.19, 1.31), (0, 4.05, 1.79), 0.039, rail, 8, 0.016)
    trim.rod((0, 4.05, 1.79), (0, -8.518, 3.62), 0.0035, seams, 5)
    trim.rod((0, -0.16, 1.251), (0, -0.236, 1.53), 0.045, rail, 10, 0.018)
    trim.lathe((0, 2.16, 1.318), _Z, [(0, 0.113), (0.048, 0.103), (0.066, 0.072)], rail, 20)
    trim.lathe((0, 2.16, 1.376), _Z, [(0, 0.072), (0.049, 0.069), (0.089, 0.039)], ruby, 20)
    if not flying:
        # The unloaded tyre profile is round. Compress only the contact patch,
        # preserving shoulder geometry while seating all three tyres at z=0.
        inv = R.transposed()
        for i, p in enumerate(under.v):
            q = R @ p + off
            if q.z < 0.098:
                q.z = max(0.0, q.z - (0.006 if abs(q.x) < 1 else 0.021) * (1 - q.z / 0.098))
                under.v[i] = inv @ (q - off)
    for label, batch in [
        ("Fuselage", body),
        ("Glazing and details", trim),
        ("Flying surfaces", wing),
        ("Undercarriage", under),
        ("Nacelles", engines),
    ]:
        batch.publish(name + " • " + label, root, R, off)
    return root
