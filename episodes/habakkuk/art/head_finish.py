"""Two static, local-space watch-cap portraits. Measurements in mm before the crew scale."""

from math import cos, sin, tau, exp
from random import Random
import bpy
from mathutils import Vector


class _Portrait:
    def __init__(self, obj, carrier, scale):
        self.obj, self.carrier, self.scale = obj, carrier, scale / 1000
        self.rand = Random(863 if carrier else 761).uniform
        self.points, self.faces, self.ids = [], [], []
        src = obj.data.materials
        self.materials = [src[0].copy(), src[1], src[2], src[3].copy()]
        self.skin, self.hair, self.shadow, self.cap = range(4)
        cuff = src[4].copy() if carrier else src[3].copy()
        self.cuff = self.add(cuff)
        for mat, name, weight in [(self.materials[3], "Fulled crown", 0.24), (cuff, "Folded rib", 0.30)]:
            mat.name = obj.parent.name + " / " + name
            shader = mat.node_tree.nodes.get("Principled BSDF")
            shader.inputs["Sheen Weight"].default_value = weight
            shader.inputs["Sheen Roughness"].default_value = 0.55
            for n in mat.node_tree.nodes:
                if n.type == "VALTORGB":
                    for element in n.color_ramp.elements:
                        element.color = tuple(
                            0.66 * a + 0.34 * b for a, b in zip(element.color, mat.diffuse_color)
                        )
                if n.type == "BUMP":
                    n.inputs["Strength"].default_value = 0.44
                    n.inputs["Distance"].default_value = 0.0013
                if n.type == "TEX_NOISE" and n.inputs["Scale"].default_value < 100:
                    n.inputs["Scale"].default_value = 64
        skin = self.materials[0]
        skin.name = obj.parent.name + " / Windburn"
        shader = skin.node_tree.nodes.get("Principled BSDF")
        color = shader.inputs["Base Color"]
        self.tone = tuple(color.default_value[:3])
        attr = skin.node_tree.nodes.new("ShaderNodeVertexColor")
        attr.layer_name = "Weather"
        attr.location = (-345, 295)
        skin.node_tree.links.new(attr.outputs["Color"], color)
        shader.inputs["Subsurface Weight"].default_value = 0.15
        shader.inputs["Subsurface Scale"].default_value = 0.003

    def add(self, mat):
        self.materials.append(mat)
        return len(self.materials) - 1

    def loft(self, rows, mat):
        n = len(rows[0])
        a = len(self.points)
        self.faces.append(tuple(reversed(range(a, a + n))))
        for k, row in enumerate(rows):
            self.points.extend(row)
            if k:
                for i in range(n):
                    j = (i + 1) % n
                    self.faces.append((a + i, a + j, a + j + n, a + i + n))
                a += n
        self.faces.append(tuple(range(a, a + n)))
        self.ids.extend([mat] * ((len(rows) - 1) * n + 2))

    def oval(self, center, size, mat, n=16):
        x, y, z = center
        u, v, w = size
        rows = []
        for i in range(11):
            t = (i - 5) * 0.308
            rows.append(
                [
                    (
                        x + u * cos(t) * cos(tau * j / n),
                        y + v * cos(t) * sin(tau * j / n),
                        z + w * sin(t),
                    )
                    for j in range(n)
                ]
            )
        self.loft(rows, mat)

    def lock(self, path, mat, n=6):
        points = [Vector(v[:3]) for v in path]
        rows = []
        axis = None
        for i, p in enumerate(points):
            d = (points[min(i + 1, len(path) - 1)] - points[max(0, i - 1)]).normalized()
            if axis is None:
                axis = d.orthogonal()
            axis = (axis - d * d.dot(axis)).normalized()
            across = d.cross(axis)
            rows.append(
                [
                    p + path[i][3] * (axis * cos(tau * j / n) + across * sin(tau * j / n))
                    for j in range(n)
                ]
            )
        self.loft(rows, mat)

    def hat(self):
        # Asymmetric four-way shaping. The turn-up is a folded surface with
        # continuous rib displacement, twisted by tension around the forehead.
        c = self.carrier
        phase = 0.36 if c else 1.79
        crown = [
            (43, 100, 115, -9),
            (80, 111, 124, -11),
            (96, 113, 126, -16),
            (105, 109, 123, -18),
            (115, 110, 121, -21),
            (125, 105, 118, -23),
            (139, 100, 114, -28),
            (153, 92, 105, -34),
            (165, 83, 94, -39),
            (176, 69, 80, -45),
            (186, 57, 63, -52),
            (192, 43, 47, -55),
            (196, 26, 29, -58),
            (197, 12, 15, -61),
            (196, 3, 4, -61),
        ]

        def wav(a):
            return 4 * sin(a + 0.5) + 2.1 * cos(3 * a + phase) + 1.25 * sin(5 * a - 0.75)

        rows = []
        for z, u, v, b in crown:
            row = []
            h = (z - 80) / 117
            for j in range(216):
                a = tau * j / 216
                t = a + 0.21 * h + phase
                crease = (
                    9
                    * exp(-(((h - 0.64 - 0.18 * sin(3 * t)) / 0.32) ** 2))
                    * ((1 + cos(5 * t)) / 2) ** 6
                )
                pinch = (
                    6
                    * exp(-(((h - 0.32 - 0.14 * sin(2 * t)) / 0.081) ** 2))
                    * (0.65 + 0.35 * cos(3 * t))
                )
                d = min(u / 24, 1) * (
                    2.1 * sin(4 * t) + 1.15 * sin(9 * t) + 0.51 * cos(66 * t) - crease - pinch
                )
                row.append(
                    (
                        (u + d) * cos(a) + h * (6 if c else -10),
                        (v + d) * sin(a) + b + (0 if c else 12 * h),
                        z + min(1, u / 42) * (wav(a) + 3.6 * h * cos(3 * a + 0.9)) + (0 if c else 5 * h),
                    )
                )
            rows.append(row)
        self.loft(rows, self.cap)

        def rim(a, z, d):
            h = (z - 40) / 54
            t = a + 0.03 * h + 0.009 * sin(6 * a + 2 * h) + 0.005 * cos(9 * a)
            rib = (1.12 * cos(72 * t) - 0.31 * cos(144 * t) + 0.51 * cos(36 * t)) if d > 0 else 0
            bulge = d + rib + 1.65 * sin(3 * a + phase) + 0.93 * sin(7 * a - h) + 0.4 * cos(15 * a)
            return (
                (109 + 4 * h + bulge) * cos(a),
                (123 + 4 * h + bulge) * sin(a) - 9 - 5 * h,
                z
                + wav(a)
                + 3 * sin(a)
                + 1.35 * h * cos(4 * a)
                + 0.54 * sin(36 * a)
                + 0.87 * cos(10 * a)
                - (0 if c else 4),
            )

        profile = [
            (44, -13),
            (39, -6),
            (38, 1),
            (39, 4),
            (42, 6),
            (46, 6.4),
            (51, 6),
            (61, 5.7),
            (73, 5.5),
            (83, 6),
            (89, 6.1),
            (93, 5.1),
            (95, 3),
            (96, 0),
            (94, -4),
            (91, -8),
        ]
        self.loft([[rim(tau * j / 432, z, d) for j in range(432)] for z, d in profile], self.cuff)
        for i in range(340):
            a = self.rand(0, tau)
            z, d = self.rand(42, 91), 6
            if i % 3 == 0:
                z, d = 39, 3
            x, y, w = rim(a, z, d)
            length = self.rand(1, 4.8)
            drift = self.rand(-4, 4)
            drop = self.rand(-4, 3) if z > 40 else -length
            self.lock(
                [
                    (x - 2 * cos(a), y - 2 * sin(a), w + 1, 0.46),
                    (x + length * cos(a), y + length * sin(a), w + drop * 0.7, 0.41),
                    (
                        x + length * cos(a) - drift * sin(a),
                        y + length * sin(a) + drift * cos(a),
                        w + drop,
                        0.095,
                    ),
                ],
                self.cuff,
                3,
            )

    def face(self):
        # Work directly into the front plane. Radial profiles retain the
        # silhouette of the jaw at the collar while blending nose into cheek.
        rows = []
        for z, u, b, front, nose, width in [
            (-86, 32, 48, 95, 0, 11),
            (-82, 46, 42, 104, 0, 11),
            (-75, 59, 30, 109, 0, 11),
            (-66, 67, 23, 108, 0, 11),
            (-57, 72, 18, 105, 0, 11),
            (-53, 73, 16, 107, 0, 11),
            (-49, 74, 15, 111, 0, 11),
            (-46, 75, 14, 112, 0, 11),
            (-44, 76, 14, 109, 0, 11),
            (-42, 76, 14, 109, 0, 11),
            (-40, 77, 13, 112, 0, 11),
            (-37, 77, 12, 113, 0, 11),
            (-33, 78, 11, 110, 0, 11),
            (-29, 79, 10, 108, 2, 10),
            (-26, 80, 10, 107, 8, 10),
            (-23, 81, 9, 107, 16, 12),
            (-19, 82, 9, 107, 26, 14),
            (-15, 83, 9, 106, 30, 14),
            (-10, 84, 8, 105, 29, 13),
            (-6, 85, 8, 104, 26, 12),
            (0, 86, 7, 103, 24, 11),
            (7, 86, 6, 102, 21, 10),
            (15, 86, 6, 102, 17, 10),
            (22, 87, 5, 103, 12, 11),
            (28, 88, 5, 105, 8, 12),
            (35, 89, 5, 108, 5, 13),
            (42, 90, 4, 109, 3, 13),
            (55, 90, 3, 108, 1, 13),
            (72, 89, 2, 105, 0, 11),
            (108, 83, 0, 93, 0, 11),
        ]:
            row = []
            for j in range(144):
                a = tau * j / 144
                x = u * cos(a)
                y = b + (front - b) * sin(a)
                if sin(a) > 0:

                    def g(cx, cz, dx, dz):
                        return exp(-(((abs(x) - cx) / dx) ** 2) - ((z - cz) / dz) ** 2)

                    y += (1 if self.carrier else 0.86) * nose * exp(-((x / width) ** 2)) + 8 * g(
                        13, -18, 7, 6
                    )
                    y += 8 * g(49, -5, 24, 19) - 6 * g(35, 16, 19, 10) + 4 * g(39, 33, 23, 8)
                    y -= 4 * g(24, -39, 8, 13) + 3 * g(53, -32, 18, 18)
                if not self.carrier:
                    # Recess the lip corners into the cheek instead of drawing
                    # the separation between lips all the way to the ear.
                    y -= (front - 106) * min(1, (x / 24) ** 2) * exp(-(((z + 43) / 12) ** 2))
                row.append((x, y, z))
            rows.append(row)
        self.loft(rows, self.skin)
        self.oval((0, -51, 34), (92, 63, 84), self.hair, 40)
        for s in [-1, 1]:
            self.oval((s * 10, 119, -21), (4, 3, 1.9), self.hair)
            self.lock(
                [
                    (s * 14, 108, 31, 1.6),
                    (s * 27, 106, 34, 4.9),
                    (s * 42, 99, 35, 4),
                    (s * 53, 90, 33, 3),
                    (s * 63, 78, 28, 0.7),
                ],
                self.hair,
            )
            self.lock(
                [
                    (s * 19, 98, 15, 0.8),
                    (s * 31, 92, 17, 2.2),
                    (s * 43, 86, 17, 2.5),
                    (s * 55, 79, 15, 0.5),
                ],
                self.shadow,
            )
            self.oval((s * 35, 88, 16), (4, 3, 3), self.shadow)
            self.lock([(0, 110, -43, 1.3), (s * 11, 109, -43, 1.3), (s * 20, 102, -45, 0.42)], self.hair)
            # Ear helix rolls into a depressed concha. Cross-section is
            # closed on the inner side where it disappears inside the head.
            ear = []
            for dx, r in [
                (75, 0.6),
                (86, 0.94),
                (94, 1),
                (99, 0.96),
                (102, 0.84),
                (102, 0.75),
                (98, 0.66),
                (97, 0.54),
                (99, 0.44),
                (96, 0.33),
                (91, 0.21),
                (90, 0.03),
            ]:
                row = []
                for i in range(36):
                    t = s * tau * i / 36
                    z = 31 * r * sin(t)
                    row.append(
                        (s * (dx + 0.08 * z), -4 + 18 * r * cos(t) * (1 + z * 0.009) - 0.23 * z, z + 1)
                    )
                ear.append(row)
            self.loft(ear, self.skin)
            self.oval((s * 97, 7, -2), (4, 5, 8), self.skin)
            for i in range(19):
                u = self.rand(0, 1)
                self.lock(
                    [
                        (s * (87 - 9 * u), 22 + 35 * u, 53, 6),
                        (s * (90 - 11 * u), 19 + 31 * u, 18, 5.4),
                        (s * (87 - 11 * u), 19 + 31 * u, self.rand(-15, 9), 3.6),
                        (s * (83 - 8 * u), 18 + 26 * u, self.rand(-28, -16), 0.45),
                    ],
                    self.hair,
                )
        # Dark underlayer at the nape, with windswept locks across it.
        self.oval((0, -50, 5), (87, 61, 60), self.hair, 40)
        for i in range(96):
            a = self.rand(3.34, 6.08)
            self.lock(
                [
                    (91 * cos(a), 92 * sin(a) - 15, 43, 8),
                    (90 * cos(a), 89 * sin(a) - 19, 11, 7),
                    (88 * cos(a - 0.09), 86 * sin(a - 0.09) - 21, -15, 6),
                    (83 * cos(a - 0.20), 80 * sin(a - 0.20) - 25, self.rand(-48, -22), 0.7),
                ],
                self.hair,
            )
        if self.carrier:
            self.beard()

    def beard(self):
        # A dipped moustache, denser along the chin, broken at the edge.
        rows = []
        for z, u, b, f in [
            (-98, 33, 55, 99),
            (-92, 51, 45, 113),
            (-79, 66, 32, 119),
            (-67, 75, 23, 119),
            (-55, 78, 20, 115),
            (-48, 78, 19, 107),
        ]:
            rows.append(
                [
                    (
                        u * cos(tau * j / 72),
                        b + (f - b) * sin(tau * j / 72),
                        z + 1.1 * cos(tau * j * 17 / 72),
                    )
                    for j in range(72)
                ]
            )
        self.loft(rows, self.hair)
        for s in [-1, 1]:
            for i in range(20):
                u = self.rand(0, 1)
                self.lock(
                    [
                        (s * (1 + 14 * u), 108, -28, 3),
                        (s * (8 + 18 * u), 113 - 6 * u, -34, 6),
                        (s * (16 + 22 * u), 114 - 11 * u, -40 - 6 * u, 4),
                        (s * (22 + 21 * u), 110 - 10 * u, -44 - 15 * u, 0.65),
                    ],
                    self.hair,
                )
            for i in range(32):
                u = self.rand(0, 1)
                self.lock(
                    [
                        (s * (83 - 9 * u), 20 + 27 * u, 6 - 32 * u, 5),
                        (s * (81 - 11 * u), 25 + 31 * u, -27 - 19 * u, 7),
                        (s * (74 - 18 * u), 38 + 39 * u, -60, 7),
                        (s * (57 - 18 * u), 53 + 40 * u, -83, 0.6),
                    ],
                    self.hair,
                )
        for i in range(132):
            a = self.rand(0.03, 3.11)
            self.lock(
                [
                    (77 * cos(a), 18 + 93 * sin(a), -48, 2),
                    (74 * cos(a), 23 + 98 * sin(a), -67, 3.1),
                    (66 * cos(a), 32 + 89 * sin(a), -80, 2.5),
                    (52 * cos(a), 47 + 68 * sin(a), self.rand(-99, -88), 0.4),
                ],
                self.hair,
            )

    def build(self):
        self.face()
        self.hat()
        mesh = bpy.data.meshes.new(self.obj.data.name + " / Winter")
        mesh.from_pydata([tuple(v * self.scale for v in p) for p in self.points], [], self.faces)
        for m in self.materials:
            mesh.materials.append(m)
        mesh.polygons.foreach_set("material_index", self.ids)
        mesh.polygons.foreach_set("use_smooth", [True] * len(self.ids))
        tint = mesh.color_attributes.new(name="Weather", type="FLOAT_COLOR", domain="POINT")
        colors = []
        for x, y, z in self.points:
            flush = max(
                exp(-(((abs(x) - 46) / 25) ** 2) - ((z + 7) / 25) ** 2 - ((y - 90) / 25) ** 2),
                exp(-(((y - 130) / 19) ** 2) - ((z + 15) / 14) ** 2),
                exp(-(((abs(x) - 99) / 12) ** 2) - (y / 21) ** 2),
            )
            lip = exp(-(((z + 43) / 7) ** 2) - (x / 21) ** 2 - ((y - 111) / 15) ** 2)
            r, g, b = self.tone
            colors.extend(
                (
                    r * (1.11 + 0.23 * flush - 0.08 * lip),
                    g * (1 - 0.1 * flush - 0.4 * lip),
                    b * (0.97 - 0.17 * lip),
                    1,
                )
            )
        tint.data.foreach_set("color", colors)
        mesh.update()
        mesh["winter_portrait"] = True
        return mesh


def refine(scene):
    """Idempotent, targeted at the two directed roles shared by all cameras."""
    pending = []
    for number, carrier, scale, count in [("03", False, 0.965, 1141), ("05", True, 0.967, 2849)]:
        obj = scene.objects.get("Apron worker " + number + " • Head")
        if not obj or obj.data.get("winter_portrait"):
            continue
        if len(obj.data.vertices) != count or obj.parent.get("wardrobe") != (1 if carrier else 3):
            raise ValueError("Unexpected source portrait on " + obj.name)
        pending.append((obj, _Portrait(obj, carrier, scale).build()))
    for obj, mesh in pending:
        obj.data = mesh
    return [o.name for o, m in pending]
