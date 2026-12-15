"""Spray-dulled glass, salt deposits and damp painted steel along the inspection walk."""

from carrier import TOP, W
from scenic import Shader


class _Finish(Shader):
    def __init__(self, source):
        self.mat = source.copy()
        self.mat.name = "Seaward | " + source.name
        self.t = self.mat.node_tree
        self.out = next(n for n in self.t.nodes if n.type == "OUTPUT_MATERIAL")
        self.bs = next(n for n in self.t.nodes if n.type == "BSDF_PRINCIPLED")
        self.geo = self.node("NewGeometry")
        self.p = self.geo.outputs["Position"]
        self.x, self.y, self.z = self.xyz(self.p)
        self.patch = self.geo.outputs["Random Per Island"]

    def original(self, key):
        inp = self.bs.inputs[key]
        return inp.links[0].from_socket if inp.is_linked else inp.default_value

    def aperture(self):
        # Opaque corners of the two rectangular housings. Preserve the
        # small separate lamps on the refuges and the distant end caps.
        across = self.ab(self.x)
        opening = 1
        for x, y, pitch, hx, hy, base in (
            (29.21, -272.35, 9.4, 0.115, 0.23, 0.081),
            (W - 1.4, -285, 12.26, 0.145, 0.105, 0.208),
        ):
            offset = self.ab(self.sub(across, x))
            along = self.math("PINGPONG", self.sub(self.y, y), 0.5 * pitch)
            dx = self.mul(offset, 1 / hx)
            dy = self.mul(along, 1 / hy)
            r2 = self.add(self.mul(dx, dx), self.mul(dy, dy))
            mask = self.range(r2, 0.77, 1.52, 1, 0.181)
            glass = self.range(self.z, TOP + base, TOP + base + 0.024, 0.093, 1)
            near = self.range(offset, hx, hx + 0.031, 1, 0)
            shade = self.mul(near, self.sub(1, self.mul(mask, glass)))
            opening = self.sub(opening, shade)
        return opening

    def lens(self):
        # The glass and metal retaining lip share a mesh. Diffuse through a
        # thinner centre, clouded differently on each connected fixture.
        glass = tuple(self.original("Emission Color"))
        power = self.original("Emission Strength")
        angle = self.xyz(self.geo.outputs["Incoming"])[2]
        facing = self.range(angle, 0.024, 0.59, 0.82, 1.0)
        dust = self.noise(self.p, 13.7, 2, 0.56)
        density = self.add(self.patch, self.mul(self.sub(dust, 0.5), 0.51))
        luminous = self.range(density, 0.031, 0.91, 0.294, 1.46)
        opening = self.aperture()
        lamp = self.mul(power, self.mul(facing, luminous))
        dirt = self.range(density, 0.08, 0.76, 0.19, 0)
        self.set("Emission Color", self.mix(glass, (0.746, 0.219, 0.041), dirt))
        self.set("Emission Strength", self.mul(opening, lamp))
        self.set("Base Color", self.mix((0.044, 0.039, 0.034), glass, self.mul(opening, 0.34)))
        self.set("Roughness", self.range(density, 0.23, 0.82, 0.48, 0.14))
        self.set("Coat Weight", 0.49)
        self.set("Coat Roughness", 0.124)
        return self.finish()

    def steel(self, wall):
        # Approximate the four supporting posts in each bay of edge_detail.
        # Deposits spread out on either side of each fixing.
        near = self.math("PINGPONG", self.add(self.y, 285 - 12.26 / 8), 12.26 / 8)
        seam = self.range(near, 0.08, 0.71, 1, 0)
        # Gravity pulls rain and thaw through the salt film under the deck.
        gust = self.noise(self.vec("MULTIPLY", self.p, (0.58, 0.27, 0.4)), 1, 3, 0.63)
        runs = self.noise(self.vec("MULTIPLY", self.p, (3.7, 2.84, 0.267)), 1, 4, 0.63, 0.18)
        flake = self.noise(self.p, 12.8, 3, 0.58)
        wash = self.add(runs, self.mul(self.sub(gust, 0.5), 0.738))
        wash = self.add(wash, self.mul(self.sub(flake, 0.5), 0.48))
        # Thin spray accumulates in irregular bays. Protected metal under
        # the landing receives less spray than the boards in front of it.
        tide = self.noise(self.vec("MULTIPLY", self.p, (0.91, 0.175, 0.24)), 1, 3, 0.54)
        salt = self.range(tide, 0.365, 0.627, 0.19, 1)
        water = self.range(wash, 0.512, 0.684)
        scale = self.range(wash, 0.473, 0.227, 0, 0.41 if wall else 0.21)
        oxide = self.mul(self.range(gust, 0.498, 0.643), self.range(runs, 0.42, 0.269, 0, 0.58))
        age = 0.105 if wall else self.range(self.patch, 0.116, 0.903, 0.018, 0.709)
        base = self.mix(self.original("Base Color"), (0.174, 0.213, 0.218), age)
        scale = self.mul(scale, salt)
        if not wall:
            # Wind-scoured iron at the ends of wet and dry runs.
            spray = self.range(gust, 0.43, 0.59)
            deposits = self.mul(self.range(wash, 0.61, 0.31), spray)
            scale = self.mx(scale, self.mul(seam, self.mul(deposits, 0.54)))
        streak = self.mul(seam, self.range(wash, 0.525, 0.295))
        oxide = self.mx(oxide, self.mul(streak, self.range(gust, 0.41, 0.65, 0.08, 0.69)))
        base = self.mix(base, (0.356, 0.405, 0.423), scale)
        base = self.mix(base, (0.215, 0.090, 0.041), oxide)
        self.set("Base Color", self.mix(base, (0.026, 0.036, 0.042), self.mul(water, 0.44)))
        self.set("Metallic", self.range(self.mx(scale, oxide), 0, 0.73, 0.41, 0.04))
        dry = self.range(wash, 0.35, 0.68, 0.655, 0.215)
        self.set("Roughness", self.add(self.mul(dry, 0.79), self.mul(self.original("Roughness"), 0.21)))
        self.set("Coat Weight", self.mul(water, 0.4))
        self.set("Coat Roughness", 0.179)
        # Approximate the cool bounce from the ice on downward-facing
        # braces in deep shade. No extra illuminating surfaces in the scene.
        if not wall:
            up = self.xyz(self.geo.outputs["Normal"])[2]
            exposure = self.range(up, -0.63, 0.65, 1, 0)
            foot = self.range(self.z, 13.07, 15.65, 1, 0.31)
            shine = self.range(gust, 0.336, 0.644, 0.012, 0.105)
            glint = self.mul(shine, self.add(0.51, age))
            glint = self.add(glint, self.mul(scale, 0.105))
            bounce = self.mul(glint, self.mul(foot, exposure))
            self.set("Emission Color", (0.21, 0.344, 0.43))
            self.set("Emission Strength", bounce)
            self.mat.cycles.emission_sampling = "NONE"
        grain = self.add(runs, self.mul(flake, 0.47))
        normal = self.original("Normal") if self.bs.inputs["Normal"].is_linked else None
        relief = self.bump(grain, 0.011, 0.244)
        if normal is not None:
            self.feed(relief, "Normal", normal)
        return self.finish()


def refine(scene):
    """Keep the tower, aircraft, apron and the ice itself on their original finishes."""
    if scene.name != "island":
        return
    bank = {}
    for label in (
        "Catwalks | louvres, service bays, safety lights",
        "Walkway | worn panels and ice along the edges",
        "Outer cladding • illustrative",
    ):
        obj = scene.objects[label]
        for slot in obj.material_slots:
            source = slot.material
            name = source.name
            if name not in bank:
                if name.startswith(("Pilot light", "Amber lens")):
                    bank[name] = _Finish(source).lens()
                elif name.startswith(
                    (
                        "Weathered blue-black",
                        "Blackened angles",
                        "Abraded edges",
                        "Underframe",
                        "Slate enamel",
                        "Ageing vent",
                        "Green grey enamel",
                    )
                ):
                    bank[name] = _Finish(source).steel(name.startswith("Weathered blue-black"))
                else:
                    continue
            slot.material = bank[name]


def build(kind):
    """Carry the opening crew and focus into the seaward reverse shot."""
    import bpy
    import deck_life

    deck_life.build(kind)
    if kind == "island":
        refine(bpy.context.scene)
