"""Surface pass for the civilian transports. All patterns travel in aircraft space."""

import bpy
from scenic import Shader


class _Finish(Shader):
    """Retain the existing airliner material, including its original optical layers."""

    def __init__(self, mat):
        self.mat = mat
        self.t = mat.node_tree
        self.out = self.t.nodes.get("Material Output")
        self.bs = self.t.nodes.get("Principled BSDF")
        self.p = self.node("TexCoord").outputs["Object"]

    def source(self, key):
        return self.bs.inputs[key].links[0].from_socket


def _glass(g, index):
    # Preserve the thin-sheet Fresnel model. Clearer replacements transmit more
    # cabin light. A little waviness displaces the sky in the older panes.
    gain, veil, blur, wave = (
        (1.49, 0.008, 0.071, 0.0020),
        (1.56, 0.064, 0.129, 0.0037),
        (1.14, 0.005, 0.085, 0.0028),
        (1.68, 0.094, 0.193, 0.0043),
    )[index]
    weight = next(n for n in g.t.nodes if n.type == "MATH" and n.operation == "MULTIPLY_ADD")
    g.feed(weight, 1, gain)
    g.feed(weight, 2, veil)
    haze = g.noise(g.vec("MULTIPLY", g.p, (9, 15, 5)), 1, 3, 0.58, 0.25)
    g.set("Roughness", g.range(haze, 0.30, 0.71, blur - 0.022, blur + 0.109))
    g.bump(g.noise(g.p, 3.55, 1, 0.34), wave, 0.94)


def _drapes(g):
    # Shade the folds even in the part of the light approximated by emission.
    folds = g.noise(g.vec("MULTIPLY", g.p, (5, 41, 1.2)), 1, 2, 0.41)
    g.set("Emission Strength", g.range(folds, 0.29, 0.72, 0.080, 0.47))


def _bounce(g):
    # Soften the small patches of warm indirect light behind three seat backs.
    # Their edges fade into the same wall tone as the rest of the cabin.
    _, y, z = g.xyz(g.p)
    u = g.math("FLOORED_MODULO", g.sub(5.723, y), 1.036)
    across = g.range(g.ab(g.sub(u, 0.518)), 0.016, 0.185, 1, 0)
    height = g.range(g.ab(g.sub(z, 0.371)), 0.008, 0.068, 1, 0)
    light = g.mul(across, height)
    wall = bpy.data.materials["Transport • Cabin wall"].diffuse_color
    tone = g.mix(wall, g.mat.diffuse_color, light)
    g.set("Base Color", tone)
    g.set("Emission Color", tone)
    g.set("Emission Strength", g.range(light, 0, 1, 0.075, 0.51))


def _paint(g):
    # Patchy chalking on the enamel. Keep the colour legible against the metal.
    rub = g.noise(g.vec("MULTIPLY", g.p, (9, 4, 11)), 1, 4, 0.68, 0.32)
    chalk = g.range(rub, 0.40, 0.70, 0.012, 0.36)
    g.set("Base Color", g.mix(g.mat.diffuse_color, (0.132, 0.115, 0.094), chalk))
    g.set("Roughness", g.add(g.source("Roughness"), g.mul(chalk, 0.69)))
    g.set("Coat Roughness", g.add(0.162, chalk))


def _trim(g):
    film = g.noise(g.p, 13, 3, 0.61, 0.22)
    tarnish = g.range(film, 0.28, 0.73, 0.04, 0.59)
    g.set("Base Color", g.mix(g.mat.diffuse_color, (0.19, 0.165, 0.129), tarnish))
    g.set("Roughness", g.add(g.source("Roughness"), g.mul(tarnish, 0.48)))
    g.set("Metallic", g.sub(0.96, g.mul(tarnish, 0.53)))


def _laps(g):
    # Break up the dark line as the polished lap catches the sky.
    rub = g.range(g.noise(g.p, 3.9, 3), 0.28, 0.71)
    g.set("Base Color", g.mix((0.26, 0.267, 0.27), (0.627, 0.65, 0.68), rub))
    g.set("Roughness", g.range(rub, 0, 1, 0.50, 0.30))
    fade = g.node("MixShader")
    g.feed(fade, 0, g.range(rub, 0, 1, 0.07, 0.60))
    g.feed(fade, 1, g.bs.outputs[0])
    g.feed(fade, 2, g.node("BsdfTransparent").outputs[0])
    g.feed(g.out, "Surface", fade.outputs[0])


def _sills(g):
    # Spacing and lower edge follow the eight cabin openings in airliner.py.
    # Gravity pulls residue down and slightly aft on the parked machine.
    x, y, z = g.xyz(g.p)
    down = g.sub(0.061, z)
    dy = g.add(g.sub(5.27, y), 0.518)
    phase = g.math("FLOORED_MODULO", g.sub(dy, g.mul(down, 0.17)), 1.036)
    sides = g.range(g.ab(g.sub(phase, 0.518)), 0.18, 0.31, 1, 0)
    sill = g.mul(g.range(down, -0.006, 0.013), g.range(down, 0.01, 0.34, 1, 0))
    row = g.range(g.ab(g.sub(y, 1.644)), 3.97, 4.09, 1, 0)
    row = g.mul(row, g.range(g.ab(x), 1.28, 1.39, 1, 0))
    trails = g.noise(g.vec("MULTIPLY", g.p, (4, 38, 3)), 1, 3, 0.56, 0.19)
    dust = g.mul(g.mul(sides, sill), g.mul(row, g.range(trails, 0.37, 0.68, 0, 0.49)))
    g.set("Base Color", g.mix(g.source("Base Color"), (0.093, 0.075, 0.061), dust))
    g.set("Roughness", g.add(g.source("Roughness"), g.mul(dust, 0.43)))


def refine():
    """Apply once to shared civilian finishes, leaving mesh and animation untouched."""
    edits = [
        ("Window drapes", _drapes, ()),
        ("Cabin bounce", _bounce, ()),
        ("Oxide vermilion", _paint, ()),
        ("Petrol enamel", _paint, ()),
        ("Polished edges", _trim, ()),
        ("Sheet laps", _laps, ()),
    ]
    for i in range(4):
        edits.append((f"Cabin glass {i}", _glass, (i,)))
        edits.append((f"Clad {i}", _sills, ()))
    for tag, edit, args in edits:
        mat = bpy.data.materials.get("Transport • " + tag)
        if mat is None or mat.get("cabin_wear"):
            continue
        g = _Finish(mat)
        edit(g, *args)
        g.finish()
        mat["cabin_wear"] = True
