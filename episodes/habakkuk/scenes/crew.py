"""Civilian deck hands for distant exterior shots. No scene or third-party inputs.

build_person returns an unanimated placement Empty. Local +Y faces forward.
A 24 fps walk covers 4/3 m every 32 frames, i.e. 1 m/s, measured from frame 1.
The placement handle stays put. All translations, including locomotion, are on
its children. To arrive at (x,y) on frame F, place the handle (F-1)/24 metres
behind that point along its local forward axis. 'phase' is cycles, not metres.
Standing (96 frames) and signalling (64 frames) are stationary loops.
The 'carry' loop has three 28-frame strides and covers 4 m in 84 frames.
"""

from math import sin, cos, sqrt, pi, floor, atan2
from mathutils import Vector, Quaternion
import bpy

T = 2 * pi
X, Y, Z = (Vector(x) for x in ((1, 0, 0), (0, 1, 0), (0, 0, 1)))
ORIGIN = Vector((0, 0, 0))
SIZES = (1.0, 0.967, 1.025, 0.965, 1.007, 0.983)


def _fabric(name, color, grain=True, rough=0.72):
    key = "Deck hand / " + name
    if key in bpy.data.materials:
        return bpy.data.materials[key]
    m = bpy.data.materials.new(key)
    m.use_nodes = True
    m.diffuse_color = (*color, 1)
    nodes = m.node_tree.nodes
    join = m.node_tree.links.new
    surface = nodes.get("Principled BSDF")
    surface.inputs["Base Color"].default_value = (*color, 1)
    surface.inputs["Roughness"].default_value = rough
    if grain:
        coord = nodes.new("ShaderNodeTexCoord")
        coarse = nodes.new("ShaderNodeTexNoise")
        coarse.inputs["Scale"].default_value = 22.0
        coarse.inputs["Detail"].default_value = 3.0
        join(coord.outputs["Object"], coarse.inputs["Vector"])
        ramp = nodes.new("ShaderNodeValToRGB")
        for i, factor in enumerate((0.52, 1.48)):
            ramp.color_ramp.elements[i].color = tuple(factor * c for c in color) + (1,)
        join(coarse.outputs["Fac"], ramp.inputs["Fac"])
        join(ramp.outputs["Color"], surface.inputs["Base Color"])
        fine = nodes.new("ShaderNodeTexNoise")
        fine.inputs["Scale"].default_value = 240.0
        fine.inputs["Detail"].default_value = 1.0
        join(coord.outputs["Object"], fine.inputs["Vector"])
        bump = nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.27
        bump.inputs["Distance"].default_value = 0.0008
        join(fine.outputs[0], bump.inputs["Height"])
        join(bump.outputs["Normal"], surface.inputs["Normal"])
        surface.inputs["Sheen Weight"].default_value = 0.123
    return m


class _Part:
    """Lofted volumes in metres. Rings run bottom to top in local +Z."""

    def __init__(self):
        self.v = []
        self.f = []
        self.m = []

    def face(self, ix, m):
        self.f.append(tuple(ix))
        self.m.append(m)

    def loft(self, rows, m, closed=False):
        k = len(self.v)
        n = len(rows[0])
        for row in rows:
            self.v.extend(row)
        for i in range(len(rows) - 1 + closed):
            a = k + n * i
            b = k + n * ((i + 1) % len(rows))
            for j in range(n):
                jj = (j + 1) % n
                self.face((a + j, a + jj, b + jj, b + j), m(i, j) if callable(m) else m)
        if not closed:
            self.face(reversed(range(k, k + n)), m(0, 0) if callable(m) else m)
            self.face(range(len(self.v) - n, len(self.v)), m(len(rows) - 2, 0) if callable(m) else m)

    def shell(self, profiles, m, n=18, wrinkle=0.0, shift=ORIGIN, box=1.0, cloth=None):
        if cloth:
            profiles = _tailor(profiles)
            n = max(n, 40)

        rows = []
        for i, r in enumerate(profiles):
            z, rx, ry = r[:3]
            dy = r[3] if len(r) > 3 else 0
            dx = r[4] if len(r) > 4 else 0
            pts = []
            for j in range(n):
                a = j * T / n
                x, y = cos(a), sin(a)
                if box != 1:
                    x = (1 if x >= 0 else -1) * abs(x) ** box
                    y = (1 if y >= 0 else -1) * abs(y) ** box
                f = wrinkle * (
                    0.47 * sin(5 * a + z * 15) + 0.39 * cos(3 * a - z * 22) + 0.14 * sin(8 * a + i)
                )
                if cloth:
                    f = wrinkle * (0.61 * sin(5 * a + z * 15) + 0.39 * cos(3 * a - z * 22)) + _pleat(
                        cloth, a, z
                    )
                    wave = 0.5 * wrinkle * sin(2 * a + z * 10)
                else:
                    wave = 0.5 * wrinkle * sin(a * 2 + i * 0.52)
                pts.append(shift + Vector((dx + x * (rx + f), dy + y * (ry + f), z + wave)))
            rows.append(pts)
        self.loft(rows, m)

    def oval(self, c, r, m, n=12, h=7):
        x, y, z = r
        self.shell(
            [
                (z * sin(a), x * cos(a), y * cos(a))
                for a in [-1.492 + 2.984 * j / (h - 1) for j in range(h)]
            ],
            m,
            n,
            shift=Vector(c),
        )

    def cord(self, pts, r, m, n=6, loop=False):
        pts = list(map(Vector, pts))
        rows = []
        for i, p in enumerate(pts):
            d = (pts[(i + 1) % len(pts)] if i < len(pts) - 1 or loop else p) - (
                pts[i - 1] if i or loop else p
            )
            d.normalize()
            if not i:
                u = d.cross(Z if abs(d.z) < 0.88 else X).normalized()
            else:
                u = (u - d * u.dot(d)).normalized()
            v = d.cross(u)
            rows.append([p + r * (u * cos(j * T / n) + v * sin(j * T / n)) for j in range(n)])
        self.loft(rows, m, loop)

    def band(self, x, y, z, rx, ry, thick, m):
        self.cord(
            [(x + rx * cos(a * T / 24), y + ry * sin(a * T / 24), z) for a in range(24)],
            thick,
            m,
            5,
            True,
        )

    def publish(self, root, name, scale):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata([v * scale for v in self.v], [], self.f)
        mats = {}
        for mat in self.m:
            if mat not in mats:
                mats[mat] = len(mats)
                mesh.materials.append(mat)
        mesh.polygons.foreach_set("material_index", [mats[m] for m in self.m])
        mesh.polygons.foreach_set("use_smooth", [True] * len(self.m))
        mesh.update()
        ob = bpy.data.objects.new(name, mesh)
        root.users_collection[0].objects.link(ob)
        ob.rotation_mode = "QUATERNION"
        ob.parent = root
        return ob


def _tailor(rows):
    """Add cloth folds at bends, in the mesh's own rest space.

    Densify the section before displacing it, so the folds affect silhouette
    and cast directional shadows even at grazing incidence.
    """
    rows = [tuple(row) + (0.0,) * (5 - len(row)) for row in rows]
    dense = []
    for lower, upper in zip(rows, rows[1:]):
        n = 1 + int((upper[0] - lower[0]) / 0.009)
        for k in range(n):
            dense.append(tuple(x + (y - x) * k / n for x, y in zip(lower, upper)))
    dense.append(rows[-1])
    return dense


def _pleat(garment, a, z):
    x, y = cos(a), sin(a)

    def fold(h, w):
        # A trough and a lifted edge; width and depth are independent.
        u = (z - h) / w
        if abs(u) >= 1:
            return 0.0
        return sin(pi * u) * (1 - u * u) ** 2

    if garment == "Coat":
        dart = 0.069 * x + 0.031 * sin(2 * a + 0.72)
        width = 0.011 * fold(0.146 + dart, 0.055) + 0.017 * fold(0.194 + dart, 0.046)
        width += 0.015 * fold(0.25 + 0.036 * y - 0.089 * x, 0.062)
        width += 0.014 * fold(0.355 + 0.107 * x - 0.028 * cos(3 * a), 0.062)
        width += 0.013 * sin(8 * a + z * 4) * _smooth((0.194 - z) / 0.16)
    elif garment == "Sleeve":
        # Compressed inside elbow and tension from shoulder to elbow.
        width = 0.017 * fold(-0.271 + 0.03 * x + 0.021 * y, 0.056)
        width += 0.019 * fold(-0.222 + 0.052 * x - 0.02 * y, 0.046)
        width += 0.016 * fold(-0.175 - 0.051 * x + 0.023 * y, 0.064)
        width += 0.012 * fold(-0.152 + 0.073 * sin(2 * a), 0.048)
    elif garment == "Cuff":
        dart = 0.029 * x + 0.021 * sin(2 * a - 0.48)
        width = 0.018 * fold(-0.07 + dart, 0.057) + 0.016 * fold(-0.112 - 0.021 * x, 0.048)
        width += 0.018 * fold(-0.184 + 0.033 * y - 0.026 * x, 0.047) + 0.013 * fold(
            -0.215 + 0.013 * y, 0.043
        )
    elif garment == "Thigh":
        width = 0.016 * fold(-0.341 - 0.045 * x + 0.04 * y, 0.079) + 0.021 * fold(
            -0.37 + 0.018 * x - 0.027 * y, 0.054
        )
        width += 0.013 * fold(-0.168 + 0.06 * x + 0.011 * y, 0.056)
    elif garment == "Calf":
        width = 0.016 * fold(-0.119 - 0.051 * x + 0.042 * y, 0.067)
        width += 0.018 * fold(-0.24 + 0.019 * x - 0.031 * y, 0.048) + 0.018 * fold(
            -0.292 - 0.027 * x + 0.02 * y, 0.047
        )
        width += 0.013 * fold(-0.311 - 0.028 * sin(2 * a), 0.039)
    else:
        width = 0.015 * fold(-0.271 + 0.066 * y - 0.014 * x, 0.064) + 0.009 * fold(
            -0.307 - 0.044 * y, 0.056
        )
        width += 0.009 * fold(-0.245 + 0.049 * sin(3 * a), 0.048)
    return 0.72 * width


def _satchel():
    """Soft tool bag, centre of the rolled handle at the origin."""
    bag = _Part()
    cloth = _fabric("Flax canvas", (0.379, 0.261, 0.152), True, 0.84)
    flap = _fabric("Waxed canvas", (0.207, 0.157, 0.087), True, 0.64)
    hide = _fabric("Harness leather", (0.059, 0.026, 0.012), True, 0.44)
    brass = _fabric("Brass stud", (0.35, 0.187, 0.055), False, 0.31)
    bag.shell(
        [
            (-0.402, 0.086, 0.212),
            (-0.392, 0.118, 0.254),
            (-0.371, 0.124, 0.26),
            (-0.335, 0.116, 0.252),
            (-0.31, 0.12, 0.251),
            (-0.272, 0.116, 0.249),
            (-0.231, 0.107, 0.242),
            (-0.179, 0.096, 0.246),
            (-0.135, 0.066, 0.233),
            (-0.117, 0.049, 0.231),
        ],
        cloth,
        28,
        0.006,
        box=0.41,
        cloth="Canvas",
    )
    bag.shell(
        [(-0.413, 0.108, 0.241), (-0.405, 0.12, 0.254), (-0.382, 0.125, 0.262), (-0.359, 0.124, 0.261)],
        hide,
        28,
        0.002,
        box=0.38,
    )
    bag.shell(
        [
            (-0.212, 0.113, 0.255),
            (-0.203, 0.111, 0.253),
            (-0.157, 0.097, 0.248),
            (-0.124, 0.082, 0.241),
            (-0.11, 0.068, 0.237),
            (-0.102, 0.047, 0.227),
        ],
        flap,
        28,
        0.004,
        box=0.43,
        cloth="Canvas",
    )
    for side in (-1, 1):
        for band in (-1, 1):
            # Straps, brass rivets and double rolled handles on each face.
            y = 0.147 * band
            bag.cord(
                [
                    (side * x, y, z)
                    for x, z in (
                        (0.115, -0.403),
                        (0.126, -0.366),
                        (0.122, -0.319),
                        (0.121, -0.27),
                        (0.114, -0.21),
                        (0.094, -0.142),
                        (0.07, -0.107),
                    )
                ],
                0.014,
                hide,
                8,
            )
            bag.oval((side * 0.121, y, -0.21), (0.006, 0.012, 0.014), brass, 10, 5)
        bag.cord(
            [
                (side * 0.075, -0.148, -0.122),
                (side * 0.055, -0.122, -0.061),
                (side * 0.019, -0.088, -0.011),
                (side * 0.009, -0.066, 0),
                (side * 0.009, 0.066, 0),
                (side * 0.019, 0.088, -0.011),
                (side * 0.055, 0.122, -0.061),
                (side * 0.075, 0.148, -0.122),
            ],
            0.013,
            hide,
            8,
        )
        bag.cord(
            [
                (side * 0.114, -0.24, -0.21),
                (side * 0.115, -0.17, -0.208),
                (side * 0.115, 0, -0.219),
                (side * 0.115, 0.181, -0.21),
                (side * 0.105, 0.233, -0.208),
            ],
            0.005,
            hide,
        )
    # Compact canvas bag. Preserve the grip and the height of the handle,
    # shorten the body so the lifted heel clears the lower leather edge.
    for point in bag.v:
        point.z -= 0.40 * min(0.0, point.z + 0.112)
        point.y *= 0.9
    return bag


def _storm_collar(torso, coat, trim, scarf):
    """Storm yoke and collapsed hood between the shoulders."""
    torso.shell(
        [
            (0.386, 0.213, 0.128, -0.051),
            (0.397, 0.225, 0.134, -0.056),
            (0.424, 0.232, 0.145, -0.04),
            (0.469, 0.247, 0.146, -0.025),
            (0.505, 0.244, 0.144, -0.021),
            (0.547, 0.218, 0.121, -0.021),
            (0.57, 0.174, 0.103, -0.024),
        ],
        coat,
        28,
        0.013,
        box=0.797,
    )
    torso.shell(
        [
            (0.358, 0.061, 0.028, -0.171, 0.034),
            (0.377, 0.123, 0.044, -0.179, 0.027),
            (0.407, 0.148, 0.041, -0.185, 0.018),
            (0.431, 0.159, 0.05, -0.192, 0.016),
            (0.464, 0.161, 0.055, -0.177, 0.035),
            (0.489, 0.15, 0.058, -0.17, 0.017),
            (0.519, 0.155, 0.072, -0.143, 0.012),
            (0.54, 0.167, 0.071, -0.129, -0.004),
            (0.563, 0.164, 0.087, -0.099),
            (0.577, 0.144, 0.079, -0.081),
        ],
        coat,
        26,
        0.014,
    )
    torso.cord(
        [
            (-0.124, -0.119, 0.558),
            (-0.126, -0.197, 0.508),
            (-0.074, -0.229, 0.461),
            (0.028, -0.236, 0.418),
            (0.098, -0.224, 0.424),
            (0.154, -0.156, 0.471),
            (0.131, -0.096, 0.554),
        ],
        0.009,
        trim,
        8,
    )
    torso.shell(
        [
            (0.532, 0.136, 0.135, 0.024),
            (0.552, 0.157, 0.141, 0.022),
            (0.574, 0.149, 0.139, 0.026),
            (0.588, 0.145, 0.124, 0.043),
            (0.611, 0.129, 0.111, 0.038),
            (0.624, 0.117, 0.106, 0.033),
        ],
        scarf,
        26,
        0.009,
    )
    torso.cord(
        [
            (-0.098, 0.127, 0.594),
            (-0.044, 0.156, 0.577),
            (0.032, 0.166, 0.563),
            (0.057, 0.156, 0.546),
            (0.098, 0.127, 0.526),
            (0.139, 0.06, 0.52),
        ],
        0.018,
        scarf,
        8,
    )


def _watch_cap(head, cap, hair, skin, umber):
    # Ribbed turn-up and a crown pulled back by the wind.
    cuff = _fabric("Marl ribbing", (0.243, 0.208, 0.155), True, 0.86)
    head.shell(
        [
            (0.047, 0.109, 0.122, -0.009),
            (0.074, 0.114, 0.13, -0.009),
            (0.096, 0.119, 0.133, -0.016),
            (0.132, 0.107, 0.119, -0.023),
            (0.165, 0.085, 0.103, -0.04),
            (0.183, 0.072, 0.074, -0.048),
            (0.195, 0.051, 0.051, -0.054),
            (0.203, 0.017, 0.021, -0.062),
        ],
        cap,
        28,
        0.004,
    )
    head.band(0, -0.009, 0.046, 0.112, 0.129, 0.006, cuff)
    head.band(0, -0.016, 0.091, 0.12, 0.134, 0.006, cuff)
    for j in range(48):
        a = T * j / 48
        head.cord(
            [
                (0.113 * cos(a), 0.131 * sin(a) - 0.009, 0.044),
                (0.117 * cos(a), 0.135 * sin(a) - 0.012, 0.066),
                (0.12 * cos(a), 0.135 * sin(a) - 0.016, 0.09),
            ],
            0.0047,
            cuff,
            6,
        )
    for s in (-1, 1):
        head.cord(
            [
                (s * 0.082, 0.044, 0.043),
                (s * 0.081, 0.037, -0.011),
                (s * 0.073, 0.04, -0.048),
                (s * 0.053, 0.075, -0.068),
            ],
            0.012,
            hair,
            8,
        )
        head.oval((s * 0.094, -0.003, 0.004), (0.013, 0.02, 0.032), skin, 12)
        head.oval((s * 0.102, 0.003, 0.005), (0.005, 0.01, 0.019), umber, 8)
        head.cord(
            [(s * 0.013, 0.103, 0.042), (s * 0.032, 0.103, 0.048), (s * 0.059, 0.091, 0.039)],
            0.007,
            hair,
        )
        head.oval((s * 0.041, 0.085, -0.009), (0.026, 0.011, 0.022), skin, 10)
    head.shell(
        [
            (-0.032, 0.013, 0.013, 0.111),
            (-0.02, 0.017, 0.018, 0.12),
            (-0.01, 0.015, 0.016, 0.119),
            (0.018, 0.013, 0.013, 0.104),
        ],
        skin,
        10,
    )


def _folds(parts):
    # Drape the back lower over the hips and bring boots in under the wool cuffs.
    for p in parts["Coat"].v:
        if p.z < 0.15:
            # The longer tails overlap the moving upper thigh.
            opening = 1 - _smooth((p.z + 0.054) / 0.204)
            p.y += 0.075 * opening * _smooth((p.y + 0.009) / 0.125)

        if p.z < 0.145:
            amount = 1 - _smooth((p.z + 0.036) / 0.181)
            p.x *= 1 - 0.021 * amount
            p.z -= 0.036 * amount * (1 - 0.44 * sin(atan2(p.y, p.x)))
    for s in ("-1", "1"):
        for p in parts["Boot" + s].v:
            p.x *= 0.856
            p.z *= 0.914 + 0.086 * _smooth((p.z - 0.093) / 0.092)


def _geometry(v, carrying=False, guiding=False):
    # Sun-faded oilskin, dark wool and salt-scuffed leather.
    navy = _fabric("Midnight wool", (0.022, 0.042, 0.061))
    blue = _fabric("Slate blue", (0.063, 0.119, 0.164))
    ochre = _fabric("Yellow oilskin", (0.392, 0.172, 0.029), True, 0.46)
    khaki = _fabric("Canvas", (0.276, 0.182, 0.099))
    umber = _fabric("Brown wool", (0.101, 0.057, 0.033))
    slate = _fabric("Coal", (0.033, 0.037, 0.042))
    capred = _fabric("Rust", (0.233, 0.051, 0.027))
    grey = _fabric("Ecru", (0.382, 0.325, 0.236))
    cork = _fabric("Kapok", (0.347, 0.161, 0.041))
    cord = _fabric("Webbing", (0.149, 0.115, 0.071))
    leather = _fabric("Boot leather", (0.042, 0.028, 0.021), True, 0.418)
    glove = _fabric("Glove", (0.093, 0.061, 0.036), True, 0.606)
    rubber = _fabric("Rubber", (0.011, 0.013, 0.014), False, 0.65)
    button = _fabric("Horn", (0.055, 0.042, 0.031), False, 0.4)
    skin = _fabric(
        "Complexion " + str(v),
        (
            (0.392, 0.196, 0.104),
            (0.268, 0.108, 0.046),
            (0.49, 0.263, 0.153),
            (0.185, 0.071, 0.037),
            (0.443, 0.214, 0.13),
            (0.329, 0.159, 0.097),
        )[v],
        False,
        0.59,
    )
    hair = (umber, slate, slate, umber, slate, umber)[v]
    coat = (navy, ochre, khaki, blue, slate, umber)[v]
    pants = (slate, navy, blue, slate, navy, slate)[v]
    cap = (capred, navy, umber, grey, navy, ochre)[v]
    trim = (blue, khaki, umber, navy, slate, khaki)[v]
    scarf = (grey, umber, navy, capred, grey, blue)[v]
    belt = v in (0, 2, 4, 5)
    vest = v in (0, 3, 4)
    broad = (1, 0.962, 1.068, 0.975, 1.038, 0.99)[v]
    parts = {}
    tailored = carrying or guiding
    if guiding:
        cap = _fabric("Faded terracotta", (0.373, 0.112, 0.067), True, 0.87)
    if carrying:
        # Warm wool breaks the silhouette free of the wet tarmac.
        coat = _fabric("Ochre oilcloth", (0.279, 0.137, 0.043), True, 0.55)
        leather = _fabric("Weathered boots", (0.048, 0.029, 0.014), True, 0.54)
        cap = _fabric("Fisherman wool", (0.391, 0.338, 0.232), True, 0.87)
        scarf = _fabric("Red marl scarf", (0.193, 0.041, 0.022), True, 0.82)
        pants = _fabric("Weathered serge", (0.060, 0.090, 0.116), True, 0.77)
        trim = _fabric("Oiled hems", (0.206, 0.092, 0.027), True, 0.51)
        hair = umber
        parts["Tool bag"] = _satchel()

    torso = parts["Coat"] = _Part()
    # The back of the coat sits low over the seat, with room at the shoulders.
    torso.shell(
        [
            (z, w * broad, d, y)
            for z, w, d, y in [
                (-0.069, 0.231, 0.171, 0.001),
                (-0.055, 0.24, 0.174, 0.002),
                (-0.036, 0.238, 0.17, 0.002),
                (0.015, 0.224, 0.158, 0.004),
                (0.085, 0.19, 0.144, -0.011),
                (0.128, 0.184, 0.144, -0.009),
                (0.142, 0.199, 0.156, -0.008),
                (0.165, 0.183, 0.144, -0.008),
                (0.189, 0.187, 0.148, -0.006),
                (0.25, 0.205, 0.151, -0.005),
                (0.274, 0.202, 0.154, -0.005),
                (0.344, 0.22, 0.16, -0.008),
                (0.388, 0.22, 0.151, -0.010),
                (0.436, 0.236, 0.142, -0.012),
                (0.482, 0.246, 0.13, -0.014),
                (0.52, 0.236, 0.115, -0.012),
                (0.559, 0.188, 0.098, -0.01),
                (0.586, 0.098, 0.087, 0.004),
            ]
        ],
        coat,
        24,
        0.007,
        box=0.829,
        cloth="Coat" if tailored else None,
    )
    torso.shell(
        [
            (-0.068, 0.232 * broad, 0.171, 0.001),
            (-0.059, 0.241 * broad, 0.176, 0.002),
            (-0.048, 0.241 * broad, 0.175, 0.002),
        ],
        trim,
        24,
        0.003,
        box=0.825,
    )
    if belt:
        torso.shell(
            [
                (0.153, 0.2 * broad, 0.16, -0.009),
                (0.158, 0.203 * broad, 0.166, -0.009),
                (0.205, 0.205 * broad, 0.164, -0.007),
                (0.211, 0.20 * broad, 0.161, -0.009),
            ],
            cord,
            24,
            box=0.791,
        )
        torso.cord(
            [(-0.037, 0.158, 0.16), (0.039, 0.158, 0.16), (0.039, 0.158, 0.203), (-0.037, 0.158, 0.203)],
            0.006,
            button,
            6,
            True,
        )
    torso.cord(
        [
            (0, 0.177, -0.062),
            (0.006, 0.163, 0.016),
            (0.006, 0.139, 0.077),
            (0.005, 0.149, 0.147),
            (0.004, 0.144, 0.197),
            (0, 0.15, 0.266),
            (0.005, 0.154, 0.377),
            (0.004, 0.133, 0.481),
            (0, 0.107, 0.543),
        ],
        0.007,
        trim,
    )
    if not vest:
        for row in (-0.055, 0.055) if v == 2 else (0.023,):
            for j in range(6):
                z = 0.044 + j * 0.084
                torso.oval((row, 0.146 if j != 4 else 0.155, z), (0.011, 0.006, 0.011), button, 8, 4)
    for side in (-1, 1):
        s = side
        # Canvas pocket flap and seam on each side of the skirt.
        torso.shell(
            [
                (0.011, 0.053, 0.013, 0.136, s * 0.119),
                (0.023, 0.062, 0.017, 0.136, s * 0.119),
                (0.108, 0.064, 0.019, 0.117, s * 0.117),
                (0.124, 0.062, 0.016, 0.113, s * 0.117),
            ],
            coat,
            12,
            0.003,
            box=0.6,
        )
        torso.cord(
            [
                (s * 0.058, 0.132, 0.111),
                (s * 0.103, 0.137, 0.101),
                (s * 0.133, 0.134, 0.096),
                (s * 0.175, 0.123, 0.107),
            ],
            0.006,
            trim,
        )
        torso.oval((s * 0.12, 0.135, 0.093), (0.009, 0.006, 0.009), button, 8, 4)
        torso.cord(
            [
                (s * 0.143, 0.071, 0.53),
                (s * 0.122, 0.118, 0.457),
                (s * 0.049, 0.156, 0.394),
                (s * 0.126, 0.126, 0.515),
                (s * 0.102, 0.084, 0.575),
            ],
            0.011,
            trim,
        )
    torso.shell(
        [(0.489, 0.109, 0.081, 0.009), (0.546, 0.104, 0.076, 0.016), (0.649, 0.077, 0.071, 0.014)], skin
    )
    torso.shell(
        [
            (0.486, 0.119, 0.106),
            (0.518, 0.146, 0.116),
            (0.541, 0.137, 0.121),
            (0.557, 0.142, 0.114),
            (0.589, 0.135, 0.11),
            (0.602, 0.101, 0.096),
        ],
        scarf,
        20,
        0.007,
    )
    torso.band(0, 0, 0.549, 0.139, 0.117, 0.007, scarf)
    torso.shell(
        [
            (0.484, 0.148, 0.136, -0.019),
            (0.501, 0.16, 0.14, -0.019),
            (0.566, 0.15, 0.126, -0.024),
            (0.576, 0.134, 0.12, -0.021),
        ],
        coat,
        20,
        0.005,
    )
    if vest:
        # Sewn kapok sections, folded edges and two webbing ties.
        pad = cork if v != 4 else khaki
        for s in (-1, 1):
            torso.shell(
                [
                    (0.221, 0.067, 0.04, 0.143, s * 0.093),
                    (0.235, 0.085, 0.05, 0.139, s * 0.098),
                    (0.276, 0.09, 0.063, 0.132, s * 0.097),
                    (0.329, 0.092, 0.066, 0.132, s * 0.097),
                    (0.345, 0.087, 0.056, 0.135, s * 0.097),
                    (0.368, 0.094, 0.063, 0.134, s * 0.097),
                    (0.472, 0.097, 0.063, 0.112, s * 0.112),
                    (0.534, 0.082, 0.082, 0.078, s * 0.137),
                    (0.574, 0.072, 0.085, 0.005, s * 0.144),
                    (0.583, 0.051, 0.073, -0.006, s * 0.144),
                ],
                pad,
                16,
                0.003,
                box=0.721,
            )
            torso.cord(
                [
                    (s * 0.024, 0.168, 0.231),
                    (s * 0.006, 0.175, 0.375),
                    (s * 0.022, 0.159, 0.456),
                    (s * 0.084, 0.091, 0.556),
                    (s * 0.109, 0, 0.58),
                ],
                0.0065,
                khaki,
            )
            torso.cord(
                [(s * 0.166, -0.031, 0.541), (s * 0.182, -0.12, 0.452), (s * 0.165, -0.14, 0.279)],
                0.029,
                pad,
                8,
            )
        torso.shell(
            [
                (0.23, 0.178, 0.053, -0.131),
                (0.26, 0.197, 0.061, -0.13),
                (0.438, 0.188, 0.061, -0.119),
                (0.516, 0.149, 0.054, -0.093),
            ],
            pad,
            20,
            0.004,
            box=0.75,
        )
        for z in (0.275, 0.415):
            # Wrap both front pads and the canvas back continuously.
            outline = [
                (0.0, 0.209),
                (0.078, 0.207),
                (0.15, 0.197),
                (0.185, 0.176),
                (0.201, 0.144),
                (0.221, 0.108),
                (0.235, 0.046),
                (0.238, -0.04),
                (0.223, -0.105),
                (0.197, -0.158),
                (0.154, -0.183),
                (0.077, -0.191),
                (0, -0.194),
            ]
            outline += [(-x, y) for x, y in outline[-2:0:-1]]
            torso.loft(
                [[Vector((x, y, z + t)) for x, y in outline[::-1]] for t in (-0.016, 0.016)], cord
            )
            torso.cord(
                [
                    (-0.026, 0.214, z - 0.018),
                    (0.026, 0.214, z - 0.018),
                    (0.026, 0.214, z + 0.019),
                    (-0.026, 0.214, z + 0.019),
                ],
                0.005,
                button,
                5,
                True,
            )
            torso.cord([(0.002, 0.216, z), (0.026, 0.216, z)], 0.004, button, 5)
    if carrying:
        _storm_collar(torso, coat, trim, scarf)
    head = parts["Head"] = _Part()
    # A tapered jaw and a slight forward brow break the distant profile.
    head.shell(
        [
            (-0.086, 0.038, 0.049, 0.048),
            (-0.073, 0.062, 0.084, 0.028),
            (-0.046, 0.075, 0.094, 0.013),
            (-0.014, 0.084, 0.098, 0.009),
            (0.02, 0.086, 0.097, 0.006),
            (0.048, 0.091, 0.105, 0.004),
            (0.102, 0.09, 0.098, -0.001),
            (0.137, 0.071, 0.08, -0.004),
            (0.159, 0.035, 0.042, -0.005),
        ],
        skin,
        20,
        box=0.891,
    )
    head.shell(
        [
            (-0.027, 0.011, 0.014, 0.109),
            (-0.018, 0.019, 0.021, 0.111),
            (-0.002, 0.016, 0.02, 0.108),
            (0.031, 0.011, 0.011, 0.103),
        ],
        skin,
        10,
    )
    for s in (-1, 1):
        head.oval((s * 0.085, -0.005, 0.001), (0.014, 0.019, 0.028), skin, 10, 5)
        head.oval((s * 0.089, -0.006, 0.004), (0.009, 0.013, 0.019), skin, 8, 4)
        head.cord(
            [(s * 0.012, 0.106, 0.035), (s * 0.034, 0.105, 0.039), (s * 0.061, 0.089, 0.033)],
            0.0055,
            hair,
        )
        head.cord(
            [(s * 0.02, 0.103, 0.018), (s * 0.041, 0.099, 0.019), (s * 0.051, 0.094, 0.017)],
            0.0038,
            umber,
            5,
        )
        head.oval((s * 0.038, 0.101, 0.017), (0.0058, 0.0033, 0.0043), rubber, 8, 4)
    head.cord([(-0.021, 0.105, -0.043), (0, 0.112, -0.044), (0.022, 0.105, -0.043)], 0.0026, umber, 5)
    if carrying or v in (0, 2, 5):
        head.shell(
            [
                (-0.1, 0.037, 0.043, 0.055),
                (-0.087, 0.063, 0.082, 0.034),
                (-0.062, 0.078, 0.097, 0.021),
                (-0.045, 0.079, 0.091, 0.018),
            ],
            hair,
            18,
            0.003,
        )
        for s in (-1, 1):
            head.cord(
                [(s * 0.006, 0.108, -0.033), (s * 0.028, 0.111, -0.035), (s * 0.041, 0.103, -0.045)],
                0.007,
                hair,
            )
    head.oval((0, -0.05, 0.034), (0.094, 0.064, 0.088), hair)
    tall = 0.025 if v in (0, 3) else 0
    head.shell(
        [
            (0.04, 0.103, 0.115, -0.012),
            (0.084, 0.111, 0.121, -0.011),
            (0.115, 0.105, 0.116, -0.019),
            (0.149, 0.092, 0.092, -0.014),
            (0.168 + tall, 0.062, 0.064, -0.024),
            (0.18 + tall, 0.019, 0.027, -0.044),
        ],
        cap,
        24,
        0.004,
    )
    head.shell(
        [
            (0.036, 0.105, 0.116, -0.011),
            (0.043, 0.114, 0.13, -0.008),
            (0.086, 0.111, 0.129, -0.01),
            (0.096, 0.105, 0.122, -0.014),
        ],
        cap,
        24,
        0.001,
    )
    for j in range(0 if carrying else 36):
        a = T * j / 36
        head.cord(
            [
                (0.114 * cos(a), 0.13 * sin(a) - 0.008, 0.044),
                (0.111 * cos(a), 0.129 * sin(a) - 0.01, 0.085),
            ],
            0.0019,
            cap,
            4,
        )
    if v in (2, 4):
        head.oval((0, 0.085, 0.054), (0.107, 0.079, 0.016), cap, 16, 5)
    if carrying:
        _watch_cap(head, cap, hair, skin, umber)
    elif v in (1, 5):
        for s in (-1, 1):
            head.oval((s * 0.098, -0.014, 0.002), (0.019, 0.052, 0.074), cap, 10)
    for s in (-1, 1):
        thigh = parts["Thigh" + str(s)] = _Part()
        thigh.shell(
            [
                (-0.481, 0.067, 0.071),
                (-0.439, 0.085, 0.078),
                (-0.421, 0.09, 0.083),
                (-0.402, 0.083, 0.082),
                (-0.383, 0.094, 0.095),
                (-0.336, 0.087, 0.092),
                (-0.21, 0.098, 0.108),
                (-0.102, 0.092, 0.091),
                (-0.026, 0.083, 0.083),
                (0.024, 0.074, 0.074),
                (0.059, 0.062, 0.061),
            ],
            pants,
            16,
            0.006,
            cloth="Thigh" if tailored else None,
        )
        if not tailored:
            thigh.cord(
                [
                    (s * 0.091, 0, -0.405),
                    (s * 0.092, 0.012, -0.323),
                    (s * 0.106, 0.016, -0.212),
                    (s * 0.111, 0.002, -0.093),
                ],
                0.0034,
                slate,
            )
        shin = parts["Calf" + str(s)] = _Part()
        shin.shell(
            [
                (-0.395, 0.061, 0.058),
                (-0.374, 0.071, 0.078),
                (-0.331, 0.084, 0.09),
                (-0.317, 0.079, 0.081),
                (-0.294, 0.091, 0.092),
                (-0.259, 0.081, 0.087),
                (-0.138, 0.09, 0.092, -0.008),
                (-0.071, 0.083, 0.084),
                (-0.041, 0.091, 0.091),
                (-0.018, 0.082, 0.086),
                (0.026, 0.08, 0.08),
                (0.055, 0.063, 0.066),
            ],
            pants,
            16,
            0.006,
            cloth="Calf" if tailored else None,
        )
        if not tailored:
            shin.band(0, 0, -0.339, 0.086, 0.09, 0.004, slate)
        boot = parts["Boot" + str(s)] = _Part()
        # Flat heel, raised arch, front pad, upturned toe and folded boot top.
        boot.shell(
            [(0, 0.063, 0.049, -0.034), (0.008, 0.067, 0.051, -0.034), (0.041, 0.067, 0.051, -0.034)],
            rubber,
            14,
            box=0.48,
        )
        boot.shell(
            [(0, 0.071, 0.065, 0.115), (0.007, 0.078, 0.069, 0.115), (0.032, 0.08, 0.077, 0.115)],
            rubber,
            16,
            box=0.62,
        )
        boot.shell(
            [
                (0.024, 0.074, 0.135, 0.052),
                (0.035, 0.082, 0.141, 0.052),
                (0.057, 0.081, 0.141, 0.051),
                (0.064, 0.079, 0.139, 0.049),
            ],
            rubber,
            18,
            box=0.69,
        )
        boot.shell(
            [
                (0.054, 0.077, 0.138, 0.052),
                (0.063, 0.08, 0.14, 0.051),
                (0.093, 0.078, 0.133, 0.052),
                (0.112, 0.072, 0.122, 0.041),
                (0.141, 0.069, 0.091, 0.011),
                (0.183, 0.066, 0.076, 0.001),
                (0.201, 0.066, 0.073, 0.002),
                (0.222, 0.063, 0.069, 0.001),
            ],
            leather,
            18,
            0.002,
            box=0.766,
        )
        boot.band(0, 0.052, 0.064, 0.078, 0.14, 0.003, umber)
        for j in range(4):
            y = 0.131 - j * 0.012
            z = 0.122 + j * 0.014
            boot.cord(
                [(-0.036, y - 0.011, z - 0.003), (0, y, z), (0.036, y - 0.011, z + 0.002)],
                0.003,
                cord,
                5,
            )
        boot.band(0, 0.001, 0.201, 0.069, 0.073, 0.0055, leather)
        upper = parts["Sleeve" + str(s)] = _Part()
        upper.shell(
            [
                (-0.357, 0.058, 0.069),
                (-0.318, 0.075, 0.084),
                (-0.302, 0.081, 0.088),
                (-0.275, 0.072, 0.08),
                (-0.248, 0.083, 0.088),
                (-0.135, 0.09, 0.102),
                (-0.046, 0.097, 0.11),
                (0.017, 0.089, 0.094),
                (0.053, 0.069, 0.077),
                (0.075, 0.041, 0.045),
                (0.082, 0.018, 0.023),
            ],
            coat,
            16,
            0.006,
            cloth="Sleeve" if tailored else None,
        )
        if not tailored:
            upper.cord(
                [
                    (s * 0.076, 0.002, -0.298),
                    (s * 0.079, 0.002, -0.246),
                    (s * 0.089, 0, -0.13),
                    (s * 0.096, 0, -0.045),
                    (s * 0.088, 0, 0.015),
                    (s * 0.068, 0, 0.051),
                ],
                0.0026,
                trim,
            )
        fore = parts["Cuff" + str(s)] = _Part()
        fore.shell(
            [
                (-0.302, 0.055, 0.053),
                (-0.291, 0.067, 0.064),
                (-0.256, 0.067, 0.066),
                (-0.237, 0.063, 0.061),
                (-0.216, 0.074, 0.074),
                (-0.186, 0.068, 0.069),
                (-0.124, 0.076, 0.076),
                (-0.081, 0.079, 0.077),
                (-0.065, 0.074, 0.074),
                (-0.043, 0.082, 0.084),
                (0.01, 0.077, 0.081),
                (0.045, 0.066, 0.073),
            ],
            coat,
            16,
            0.005,
            cloth="Cuff" if tailored else None,
        )
        fore.band(0, 0, -0.25, 0.067, 0.068, 0.005, trim)
        fore.shell([(-0.335, 0.047, 0.048), (-0.281, 0.057, 0.055)], glove, 14)
        if carrying and s == 1:
            # Wrapped fingers meet below the grip, thumb laid across them.
            fore.shell(
                [
                    (-0.43, 0.027, 0.036, 0.003),
                    (-0.416, 0.041, 0.054, 0.003),
                    (-0.387, 0.048, 0.063, 0.004),
                    (-0.357, 0.043, 0.056, 0.003),
                    (-0.338, 0.036, 0.039),
                    (-0.31, 0.041, 0.044),
                ],
                glove,
                16,
                0.002,
            )
            for j in range(4):
                y = 0.041 - j * 0.025
                fore.cord(
                    [
                        (0.028, y, -0.372),
                        (0.029, y, -0.402),
                        (0.014, y, -0.426),
                        (-0.016, y, -0.425),
                        (-0.027, y, -0.409),
                    ],
                    0.014,
                    glove,
                    8,
                )
            fore.cord(
                [
                    (-0.023, 0.034, -0.344),
                    (-0.036, 0.048, -0.379),
                    (-0.035, 0.029, -0.402),
                    (-0.025, 0.011, -0.405),
                ],
                0.019,
                glove,
                8,
            )
            continue
        if carrying:
            # Loose working hand with staggered, slightly bent fingers.
            fore.shell(
                [
                    (-0.409, 0.031, 0.046, 0.009),
                    (-0.388, 0.039, 0.053, 0.006),
                    (-0.354, 0.04, 0.049),
                    (-0.316, 0.042, 0.044),
                ],
                glove,
                14,
                0.002,
            )
            for j in range(4):
                y = 0.041 - j * 0.023
                length = (0.044, 0.054, 0.051, 0.034)[j]
                fore.cord(
                    [
                        (s * 0.018, y, -0.382),
                        (s * 0.013, y, -0.412),
                        (-s * 0.002, y, -0.414 - length * 0.68),
                        (-s * 0.021, y, -0.412 - length),
                    ],
                    0.012,
                    glove,
                    8,
                )
            fore.cord(
                [(-s * 0.011, 0.036, -0.347), (-s * 0.026, 0.049, -0.367), (-s * 0.042, 0.047, -0.399)],
                0.017,
                glove,
                8,
            )
            continue
        fore.shell(
            [
                (-0.457, 0.015, 0.033, 0.025),
                (-0.438, 0.033, 0.051, 0.018),
                (-0.407, 0.041, 0.055, 0.01),
                (-0.356, 0.04, 0.052, 0.003),
                (-0.324, 0.036, 0.042),
                (-0.301, 0.045, 0.043),
            ],
            glove,
            12,
            0.002,
        )
        fore.oval((-s * 0.023, 0.04, -0.373), (0.026, 0.028, 0.047), glove, 10)
        for j in range(3):
            u = 0.012 + (j - 1) * 0.026
            fore.cord(
                [(s * 0.036, u, -0.402), (s * 0.032, u + 0.005, -0.431), (s * 0.019, u + 0.008, -0.449)],
                0.0027,
                leather,
                5,
            )
    if tailored:
        _folds(parts)
    return parts


def _smooth(x):
    t = max(0.0, min(1.0, x))
    return t * t * (3.0 - 2.0 * t)


def _leg(hip, ankle):
    """Two-link sagittal knee solve, given pelvis and boot attachment points."""
    vec = ankle - hip
    length = vec.length
    axis = vec / length
    pole = (Y - axis * axis.y).normalized()
    radius = 0.437
    mid = (hip + ankle) * 0.5
    knee = mid + pole * sqrt(max(0.0, radius**2 - (length * 0.5) ** 2))
    return knee, (-Z).rotation_difference(knee - hip), (-Z).rotation_difference(ankle - knee)


def _boot(s, t, phase, scale, walk, loaded=False):
    # Heel-to-toe roll pivots at the grounded edge. Between those events the
    # planted shoe's pose is invariant in deck space. One foot leads by 1/2 cycle.
    if not walk:
        return Vector((s * 0.146, s * 0.072, 0)), Quaternion(Z, -s * 0.157)
    p = phase + (0 if s < 0 else 0.5)
    cycle = floor(t + p)
    u = t + p - cycle
    step = 4 / (3 * scale)
    # Shorten the reach of the leading heel under load. This keeps
    # enough knee flexion to roll smoothly through double support.
    y = step * (cycle + (0.249 if loaded else 0.29) - p)
    h = 0.0
    roll = 0.0
    if u < 0.081:
        roll = 0.168 * (1 - _smooth(u / 0.081))
    elif u > 0.42:
        roll = -0.544 * _smooth((u - 0.42) / 0.16)
    if u > 0.58:
        a = (u - 0.58) / 0.42
        y += step * _smooth(a**1.19)
        h = 0.036 * sin(pi * a) ** 2 + 0.013 * sin(2 * pi * a) * sin(pi * a)
        roll += -0.086 * sin(pi * min(1.0, a * 2)) + 0.712 * _smooth((a - 0.225) / 0.62)
    pivot = Vector((0.0, -0.083 if roll > 0 else 0.18, 0.0))
    yaw = Quaternion(Z, -s * 0.081)
    bank = Quaternion(X, roll)
    pos = Vector((s * (0.103 if loaded else 0.086), y, h)) + yaw @ (pivot - bank @ pivot)
    return pos, yaw @ bank


def _pose(frame, phase, scale, pose, variant, loaded=False):
    walk = pose == "walk"
    signal = pose == "signal"
    period = 32 if walk else 64 if signal else 96
    t = frame / period
    a = T * (t + phase)
    stride = cos(a - 0.224)
    drift = sin(a - 0.192)
    if walk:
        # Vertical oscillation is lowest at transfer, highest over mid-stance.
        height = 0.943 - 0.023 * cos(2 * a + 0.119) if loaded else 0.957 - 0.020 * cos(2 * a - 0.56)
        pelvis = Vector((-0.034 * drift, frame / (24 * scale), height))
        hipturn = Quaternion(Z, -0.105 * stride) @ Quaternion(Y, -0.042 * drift)
        coatrot = (
            Quaternion(Z, 0.137 * stride)
            @ Quaternion(Y, 0.045 * drift)
            @ Quaternion(X, -0.082 + 0.018 * cos(2 * a + 0.24))
        )
    else:
        lean = 0.036 * cos(variant * 2.3) + 0.016 * sin(a)
        pelvis = Vector((lean, -0.009 + 0.007 * cos(a), 0.967 - 0.004 * cos(a + 0.42)))
        hipturn = Quaternion(Z, 0.064) @ Quaternion(Y, 0.021 * drift)
        coatrot = (
            Quaternion(Z, -0.129 + 0.059 * sin(a))
            @ Quaternion(Y, -0.039 * sin(a) - lean)
            @ Quaternion(X, -0.044 + 0.014 * cos(a - 0.4))
        )
    # Constrain hip height by the nearer straight-leg limit. A soft minimum
    # preserves a slight knee bend without snapping at heel contact.
    if walk:
        for s in (-1, 1):
            p, b = _boot(s, t, phase, scale, walk, loaded)
            ankle = p + b @ Vector((0, 0, 0.113))
            h0 = hipturn @ Vector((0.102 * s, 0, 0))
            delta = pelvis + h0 - ankle
            cap = ankle.z - h0.z + sqrt(max(0.0, 0.871**2 - delta.x**2 - delta.y**2))
            pelvis.z = 0.5 * (cap + pelvis.z - sqrt((cap - pelvis.z) ** 2 + 0.014**2))
    result = {"Coat": (pelvis, coatrot)}
    neck = pelvis + coatrot @ Vector((0.006, 0.03, 0.657))
    nod = (
        -0.066 + 0.022 * sin(2 * a)
        if walk
        else 0.155 + 0.067 * cos(a)
        if signal
        else -0.048 + 0.056 * sin(a)
    )
    gaze = (
        (-0.08 + 0.086 * sin(a))
        if walk
        else (-0.24 + 0.146 * sin(a + 0.3))
        if signal
        else (0.432 * cos(variant * 1.3) + 0.164 * sin(a - 0.68))
    )
    result["Head"] = (neck, Quaternion(Z, gaze) @ Quaternion(Y, 0.025 * cos(a)) @ Quaternion(X, nod))
    for s in (-1, 1):
        hip = pelvis + hipturn @ Vector((0.102 * s, 0, 0))
        pos, boot = _boot(s, t, phase, scale, walk, loaded)
        ankle = pos + boot @ Vector((0, 0, 0.113))
        knee, thigh, shin = _leg(hip, ankle)
        side = str(s)
        result["Boot" + side] = (pos, boot)
        result["Thigh" + side] = (hip, thigh)
        result["Calf" + side] = (knee, shin)
        shoulder = pelvis + coatrot @ Vector((s * 0.229, -0.011, 0.485))
        if walk:
            # Right arm advances as the left foot moves forward.
            pitch = 0.422 * s * cos(a - 0.046) - 0.141
            elbow = 0.361 + 0.128 * s * cos(a - 0.69)
            upper = Quaternion(Y, -s * (0.155 + 0.037 * sin(a))) @ Quaternion(X, pitch)
            fore = Quaternion(Z, 0.238 * s) @ Quaternion(Y, -s * 0.028) @ Quaternion(X, pitch + elbow)
        elif signal and s > 0:
            # A bent elbow, exposed palm and small lateral sweep keep the upper
            # arm relaxed even at the top of a directing gesture.
            upper = Quaternion(Z, 0.245) @ Quaternion(Y, -1.83 - 0.204 * sin(a)) @ Quaternion(X, 0.17)
            fore = Quaternion(Y, -2.908 - 0.49 * sin(2 * a - 0.6)) @ Quaternion(
                X, 0.193 + 0.091 * cos(a)
            )
        elif signal:
            upper = Quaternion(Y, 0.251) @ Quaternion(X, -0.186 + 0.032 * sin(a))
            fore = Quaternion(Z, -0.283) @ Quaternion(X, 0.716 + 0.062 * cos(a))
        else:
            upper = Quaternion(Y, -s * (0.167 + 0.014 * sin(a))) @ Quaternion(
                X, -0.14 + 0.066 * s + 0.027 * cos(a)
            )
            fore = Quaternion(Z, 0.262 * s) @ Quaternion(X, 0.226 + 0.074 * s + 0.046 * sin(a - 0.22))
        result["Sleeve" + side] = (shoulder, upper)
        result["Cuff" + side] = (shoulder + upper @ Vector((0, 0, -0.316)), fore)
    return result


def _guide(frame, phase, scale, v):
    """A single broad cue from a braced stance, one hand at the ear."""
    t = T * (frame / 64.0 + phase)
    gait = {}
    # The forward boot takes the weight before the arm reaches full height.
    # Let the shoulder lead the glove up. Set the back heel down before
    # the body returns across the stance, keeping some bend in both knees.
    u = (frame / 64.0 + phase - 0.75) % 1.0
    load = _smooth((u - 0.067) / 0.331) - _smooth((u - 0.50) / 0.415)
    reach = _smooth((u - 0.015) / 0.428) - _smooth((u - 0.516) / 0.418)
    wrist = _smooth((u - 0.054) / 0.419) - _smooth((u - 0.558) / 0.417)
    lift = _smooth((u - 0.205) / 0.185) - _smooth((u - 0.455) / 0.188)
    shift = 2.0 * load - 1.0
    hip = Vector(
        (0.116 * shift + 0.008, 0.049 * shift - 0.008, 0.896 + 0.025 * load - 0.013 * cos(2 * t + 1.30))
    )
    hipturn = Quaternion(Z, 0.036 - 0.051 * shift) @ Quaternion(Y, -0.024 * shift)
    coat = (
        Quaternion(Z, -0.209 + 0.227 * reach + 0.021 * sin(t + 0.42))
        @ Quaternion(Y, -0.086 + 0.117 * reach - 0.022 * cos(t))
        @ Quaternion(X, -0.151 - 0.046 * cos(t - 0.54))
    )
    gait["Coat"] = (hip, coat)
    gait["Head"] = (
        hip + coat @ Vector((0, 0.037, 0.664)),
        Quaternion(Z, -0.26 + 0.149 * reach) @ Quaternion(X, 0.155 + 0.043 * cos(t - 0.22)),
    )
    for s in (-1, 1):
        side = str(s)
        pelvis = hip + hipturn @ Vector((s * 0.101, 0, 0))
        sole = Vector((s * 0.257, s * 0.161, 0))
        boot = Quaternion(Z, -s * 0.26 + 0.073)
        if s < 0:
            # Unweight the rear heel. Rotate about the sole's front pad so
            # the toe stays in place while the calf follows the ankle.
            pivot = Vector((0, 0.18, 0))
            bank = Quaternion(X, -0.159 * lift)
            sole += boot @ (pivot - bank @ pivot)
            boot = boot @ bank
        knee, thigh, shin = _leg(pelvis, sole + boot @ Vector((0, 0, 0.113)))
        gait["Boot" + side] = (sole, boot)
        gait["Thigh" + side] = (pelvis, thigh)
        gait["Calf" + side] = (knee, shin)
        shoulder = hip + coat @ Vector((s * 0.227, -0.014, 0.482))
        if s > 0:
            shoulder.z += 0.031 * reach
            upper = Quaternion(Z, 0.31) @ Quaternion(Y, -1.22 - 0.91 * reach) @ Quaternion(X, 0.187)
            fore = (
                Quaternion(Z, 0.294)
                @ Quaternion(Y, -1.95 - 1.194 * wrist - 0.137 * cos(t))
                @ Quaternion(X, 0.179 + 0.108 * cos(t))
            )
        else:
            # Solve back from the ear to keep the gloved hand in place.
            ear = gait["Head"][0] + gait["Head"][1] @ Vector((-0.144, 0, 0.006))
            arm = ear - shoulder
            axis = arm.normalized()
            pole = Vector((-0.79, 0.25, -1))
            bend = (pole - axis * axis.dot(pole)).normalized()
            run = (0.316**2 - 0.391**2 + arm.length_squared) / (2 * arm.length)
            elbow = shoulder + axis * run + bend * sqrt(max(0, 0.316**2 - run**2))
            upper = (-Z).rotation_difference(elbow - shoulder)
            fore = (-Z).rotation_difference(ear - elbow)
        gait["Sleeve" + side] = (shoulder, upper)
        gait["Cuff" + side] = (shoulder + upper @ Vector((0, 0, -0.316)), fore)
    return gait


def _carry(frame, phase, scale, v):
    """Three strides, one glance. Retain the planted boot solve from _pose."""
    t = frame / 28.0
    a = T * (t + phase)
    b = T * frame / 84.0
    gait = _pose(t * 32.0, phase, scale, "walk", v, loaded=True)
    hip = gait["Coat"][0]
    # Weight in the right hand. Counterbalance across the rib cage, lift
    # the loaded shoulder slightly and lead into the breeze.
    twist = 0.142 * cos(a - 0.31) + 0.064 + 0.059 * cos(b - 0.34)
    coat = (
        Quaternion(Z, twist)
        @ Quaternion(Y, -0.071 + 0.049 * sin(a - 0.27))
        @ Quaternion(X, -0.157 + 0.036 * cos(2 * a - 0.60) - 0.014 * sin(b))
    )
    gait["Coat"] = (hip, coat)
    neck = hip + coat @ Vector((0.0, 0.058, 0.664))
    # Check the aircraft during the first three steps, then look down at the path.
    glance = 0.5 + 0.5 * cos(b - 0.653)
    yaw = 0.042 + 1.17 * glance**3 + 0.039 * sin(a - 0.37)
    nod = -0.187 + 0.235 * glance**2 + 0.031 * cos(2 * a - 0.68)
    gait["Head"] = (neck, Quaternion(Z, yaw) @ Quaternion(Y, 0.05 * sin(a + 0.24)) @ Quaternion(X, nod))

    # Unloaded arm swings clear of the body. Keep some bend even at
    # extension. The wrist follows the shoulder by a fraction of a beat.
    shoulder = hip + coat @ Vector((-0.222, -0.018, 0.469))
    swing = -cos(a - 0.16)
    upper = (
        Quaternion(Z, twist)
        @ Quaternion(Y, 0.29 + 0.032 * sin(a))
        @ Quaternion(X, -0.243 + 0.497 * swing)
    )
    fore = (
        Quaternion(Z, -0.06 + 0.336 * swing)
        @ Quaternion(Y, 0.047)
        @ Quaternion(X, 0.447 - 0.655 * cos(a - 0.44))
    )
    gait["Sleeve-1"] = (shoulder, upper)
    gait["Cuff-1"] = (shoulder + upper @ Vector((0, 0, -0.316)), fore)

    # The near elbow opens under the load. Derive the bag from the grip
    # in glove space so it stays attached through heel strike and lift.
    shoulder = hip + coat @ Vector((0.219, -0.012, 0.488))
    upper = (
        Quaternion(Z, twist)
        @ Quaternion(Y, -0.404 + 0.025 * sin(a))
        @ Quaternion(X, -0.343 + 0.214 * cos(a - 0.17))
    )
    fore = Quaternion(Y, -0.156 + 0.033 * sin(a - 0.31)) @ Quaternion(X, 0.046 + 0.125 * cos(a - 0.239))
    elbow = shoulder + upper @ Vector((0, 0, -0.316))
    gait["Sleeve1"] = (shoulder, upper)
    gait["Cuff1"] = (elbow, fore)
    grip = elbow + fore @ Vector((0, 0.003, -0.394))
    # Small delayed pendulum about the handle, never the bag centre.
    hang = (
        Quaternion(Z, 0.053 * sin(a + 0.92))
        @ Quaternion(Y, -0.067 + 0.041 * sin(a - 0.66))
        @ Quaternion(X, 0.172 * cos(a - 0.78))
    )
    gait["Tool bag"] = (grip, hang)
    return gait


def _motion(obj, samples, walk, offset):
    act = bpy.data.actions.new(obj.name + " • loop")
    obj.animation_data_create().action = act
    # Maintain quaternion continuity at the joints and the loop boundary.
    for i in range(1, len(samples)):
        if samples[i][1].dot(samples[i - 1][1]) < 0:
            samples[i][1].negate()
    obj.location = samples[0][0]
    obj.rotation_quaternion = samples[0][1]
    for k, (prop, n) in enumerate((("location", 3), ("rotation_quaternion", 4))):
        for j in range(n):
            values = [sample[k][j] for sample in samples]
            if max(values) - min(values) < 1.0e-7:
                continue
            curve = act.fcurves.new(prop, index=j)
            curve.keyframe_points.add(len(values))
            for i, p in enumerate(curve.keyframe_points):
                p.co = (1 + i - offset, values[i])
                p.interpolation = "LINEAR"
            cyc = curve.modifiers.new("CYCLES")
            cyc.mode_after = cyc.mode_before = (
                "REPEAT_OFFSET" if walk and k == 0 and j == 1 else "REPEAT"
            )
            curve.update()


def build_person(name, variant=0, pose="walk", phase=0.0, offset=0):
    """Build one 24 fps deck-hand loop. Root stays free for placement.

    Variant 0 through 5. Positive phase leads by that fraction of a cycle.
    Pose 'walk' includes travel, 'stand' and 'signal' repeat on the spot.
    'guide' gives a 64-frame cue from a stationary braced stance.
    'carry' walks 8/7 m per second with a moving bag in the right hand.
    Geometry and animation do not require a frame handler or external rig.
    """
    if pose not in ("walk", "stand", "signal", "carry", "guide"):
        raise ValueError("pose must be 'walk', 'stand', 'signal', 'carry' or 'guide'")
    v = int(variant) % 6
    scale = SIZES[v]
    phase = float(phase) % 1.0
    root = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(root)
    root.empty_display_size = 0.21
    period = {"walk": 32, "stand": 96, "signal": 64, "carry": 84, "guide": 64}[pose]
    root["cycle_frames"] = period
    root["travel_m_per_frame"] = {"walk": 1 / 24, "carry": 1 / 21}.get(pose, 0.0)
    root["wardrobe"] = v
    if pose == "guide":
        frames = [_guide(i, phase, scale, v) for i in range(period + 1)]
    elif pose == "carry":
        frames = [_carry(i, phase, scale, v) for i in range(period + 1)]
    else:
        frames = [_pose(i, phase, scale, pose, v) for i in range(period + 1)]
    for label, part in _geometry(v, pose == "carry", pose == "guide").items():
        ob = part.publish(root, name + " • " + label, scale)
        samples = [(f[label][0] * scale, f[label][1]) for f in frames]
        _motion(ob, samples, pose in ("walk", "carry"), offset)
    return root
