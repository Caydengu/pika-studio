"""Slant-lit North Atlantic scud, in metres. Intended for the starboard tracking shot.

Use water.horizon(), water.air() and a sea surface, then build(), then
water.surface_haze(sc). The ordinary mist pass obscures scattering volumes.
"""

import bpy
from scenic import Shader, xyz_mesh, move
from mathutils import Vector

# Each entry gives the centre at frame one, half-extents, peak scatter per
# metre and a texture offset. Leave air between the near shreds and the sea.
_BANKS = (
    ("Horizon", (-1100, 1770, 537), (1250, 870, 230), 0.00605, 1.07835),
    ("Western shelf", (-1270, 380, 460), (890, 600, 272), 0.00726, 1.29402),
    ("Break", (-265, 390, 502), (233, 178, 119), 0.01936, 3.45072),
    ("Spray", (-130, -7, 612), (118, 83, 37), 0.01452, 2.58804),
    ("Remnant", (-93, 240, 607), (86, 71, 45), 0.01936, 3.62),
    ("Lower", (-450, 300, 306), (343, 218, 102), 0.0121, 2.1567),
)


def _vapour(tag, density, seed, step):
    g = Shader("Cloud | " + tag)
    g.t.nodes.remove(g.bs)
    x, y, z = g.xyz(g.node("TexCoord").outputs["Generated"])
    u, v = [g.sub(g.mul(2, a), 1) for a in (x, y)]
    # Drift the upper surface downwind. Generated coordinates keep the
    # turbulence attached to the translating domain even at shutter subframes.
    p = g.combine(g.sub(g.mul(u, 1.8), g.mul(z, 0.63)), g.mul(v, 2.5), g.mul(z, 1.6))
    p = g.vec("ADD", p, (seed, 11.0, 3.0))
    field = g.noise(p, 1.21, 5.0, 0.626, 0.15)
    footprint = g.add(g.mul(u, u), g.mul(v, v))
    # A steep condensation base and shallower cap leave torn peaks instead
    # of symmetric puffs. Fall to zero before every face of the domain.
    fringe = g.mul(g.range(footprint, 0.4, 1.0), 0.19)
    cap = g.mul(g.mul(z, z), 0.19)
    bottom = g.mul(g.range(z, 0.24, 0.01), 0.17)
    raised = g.sub(field, g.add(g.add(cap, bottom), fringe))
    edge = g.range(raised, 0.462, 0.58)
    core = g.mul(edge, edge)
    fade = g.mul(
        g.range(footprint, 0.84, 0.999, 1.0, 0.0), g.mul(g.range(z, 0, 0.12), g.range(z, 0.8, 1, 1, 0))
    )
    d = g.mul(g.mul(core, fade), density)
    fog = g.node("VolumeScatter")
    g.feed(fog, "Density", d)
    g.feed(fog, "Anisotropy", 0.28)
    # Cooler undersides under the low amber key.
    g.feed(fog, "Color", g.mix((0.57, 0.72, 0.90), (0.99, 0.995, 1.0), g.range(z, 0.14, 0.51)))
    g.feed(g.out, "Volume", fog.outputs[0])
    m = g.finish()
    m.cycles.volume_step_rate = step
    m.cycles.volume_sampling = "DISTANCE"
    return m


def build(density_scale=1.0, step=2.1, wind=(7.0, 2.0, 0.0)):
    """Return the six volumes. Wind is in m/s. Smaller Cycles steps cost more.

    The field is framed for an aircraft following x=0 from y=-160 to y=161
    at z=640–657. Neither the world nor the compositor is changed here.
    """
    sc = bpy.context.scene
    dt = (sc.frame_end - 1) * sc.render.fps_base / sc.render.fps
    travel = Vector(wind) * dt
    results = []
    faces = [(0, 3, 2, 1), (4, 5, 6, 7)] + [(i, (i + 1) % 4, (i + 1) % 4 + 4, i + 4) for i in range(4)]
    for tag, centre, radii, density, seed in _BANKS:
        verts = [
            (x * radii[0], y * radii[1], z * radii[2])
            for z in (-1, 1)
            for x, y in [(-1, -1), (1, -1), (1, 1), (-1, 1)]
        ]
        ob = xyz_mesh("Bank | " + tag, verts, faces, _vapour(tag, density * density_scale, seed, step))
        ob.display_type = "WIRE"
        move(ob, "location", [centre, Vector(centre) + travel])
        results.append(ob)
    return results
