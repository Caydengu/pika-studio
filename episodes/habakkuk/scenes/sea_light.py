"""Opening approach and still cameras above the North Atlantic.

Keep the angle, light and duration of the deck match. Let the low sun
pick out rime, salt spray, short wind waves and torn white water at very
different scales. The still camera shares every model with the film.
"""

from math import e

import bpy
import ocean
from framing import approach
from scenic import V, Shader


def coast(scene, moving):
    import numpy as np
    import spindrift
    import floe

    ice = scene.objects["Visible frozen material • illustrative section"].data
    layer = ice.attributes[floe._TINT]
    rgba = np.empty((len(ice.vertices), 4), "f")
    xyz = np.empty((len(ice.vertices), 3), "f")
    ice.vertices.foreach_get("co", xyz.ravel())
    layer.data.foreach_get("color", rgba.ravel())
    x, y, z = xyz.T
    # Broken, light-scattering rime on the low seaward shoulder.
    edge = floe._ramp((x - 29.0) / 8.0) * floe._ramp((y + 200) / 140)
    streak = 0.42 * np.sin(0.23 * y + 0.5 * z) + 0.31 * np.cos(0.64 * y + 0.87 * x)
    grain = 0.18 * np.sin(1.67 * y + 1.63 * z) + 0.09 * np.cos(2.17 * y - 1.37 * x)
    rime = floe._ramp((4.1 - z + streak + grain) * 0.64) * edge
    scale = 0.53 * np.sin(y * 0.163 - x * 0.56) + 0.47 * np.cos(y * 0.054 + z * 0.83)
    dry = rime * floe._ramp(0.93 + scale * 0.55 + streak * 0.41 + grain * 0.84)
    rgba[:, 3] = np.maximum(rgba[:, 3], dry)
    rgba[:, :3] *= 1 - dry[:, None] * (0.49, 0.35, 0.22)
    layer.data.foreach_set("color", rgba.ravel())
    # Scatter the grazing reflection from low shelves of spray-frozen rime.
    ice.attributes.new("Shelf rime", "FLOAT", "POINT").data.foreach_set("value", dry.ravel())
    ice.update()
    tree = ice.materials[0].node_tree
    bs = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
    salt = tree.nodes.new("ShaderNodeAttribute")
    salt.attribute_name = "Shelf rime"
    salt.location = bs.location + V((-890, -2210))
    factor = tree.nodes.new("ShaderNodeMath")
    factor.location = bs.location + V((-560, -2180))
    factor.operation = "MULTIPLY_ADD"
    tree.links.new(salt.outputs["Fac"], factor.inputs[0])
    factor.inputs[1].default_value = -0.926
    factor.inputs[2].default_value = 1.0
    for i, name in enumerate(("Specular IOR Level", "Coat Weight")):
        plug = bs.inputs[name]
        mix = tree.nodes.new("ShaderNodeMath")
        mix.location = bs.location + V((-275, -2180 - i * 270))
        mix.operation = "MULTIPLY"
        tree.links.new(plug.links[0].from_socket, mix.inputs[0])
        tree.links.new(factor.outputs[0], mix.inputs[1])
        tree.links.new(mix.outputs[0], plug)
    import undercut
    import backwash

    undercut.weather(scene.objects["Visible frozen material • illustrative section"])
    sea, surface, epoch = next(h.swell for h in bpy.app.handlers.frame_change_pre if hasattr(h, "swell"))
    wash = backwash.Return(
        sea, surface, epoch, (scene.frame_end - 1) * scene.render.fps_base / scene.render.fps
    )
    spindrift.approach(1.65, 0.45, moving=moving, spume=_spume, return_flow=wash.update)


def _spume():
    import numpy as np
    import crest_marks
    import veil

    # A thin wind-borne veil follows the very same crest marks as the
    # individual drops. Use the undulating toe as each patch's baseline.
    line, s, sample = crest_marks._waterline()
    hits = np.array(crest_marks.HITS)
    center = np.array([s[np.argmin(np.linalg.norm(line - xy, axis=1))] for xy in hits[:, :2]])
    start, span, speed, slope = hits[:, 2:].T[:, :, None, None]
    # The wall screens most of the low warm light here. Keep a weak
    # forward-scattering sun tint in the predominantly blue fill.
    mist = veil.veil_material(0.52, True)
    tree = mist.node_tree
    emission = next(n for n in tree.nodes if n.type == "EMISSION")
    color = emission.inputs["Color"]
    tint = tree.nodes.new("ShaderNodeMixRGB")
    tint.blend_type = "MULTIPLY"
    tint.inputs[0].default_value = 1
    tint.inputs[2].default_value = (0.56, 0.81, 1.0, 1)
    tint.location = emission.location + V((-275, 385))
    tree.links.new(color.links[0].from_socket, tint.inputs[1])
    tree.links.new(tint.outputs[0], color)
    film = veil.Sheet(None, "Wind | breaking spume", len(hits), 25, 81, mist)
    v, u = film.x, film.y
    q = u * span
    strike = center[:, None, None] + q
    # Smooth over a few metres of broken ice. Keep the fan open even
    # where an individual cleft would fold one column across its neighbour.
    toe = np.mean([sample(strike + off) for off in np.linspace(-2.8, 2.8, 19)], axis=0)
    tangent = sample(strike + 5.0) - sample(strike - 5.0)
    tangent /= np.linalg.norm(tangent, axis=-1, keepdims=True)
    normal = tangent[..., (1, 0)] * (1, -1)
    shreds = np.cos(u * 9.34 + (start * 10.46 + 0.88)) * 0.20 + np.sin(u * 14.2 - 0.58) * 0.12
    lift = speed * (0.36 + 0.64 * np.sqrt(1 - u * u)) * (1 + 0.32 * shreds)
    ramp = veil.ramp

    def draw(t):
        age = t - start - slope * q + 0.068 * np.sin(q * 2.3 + start)
        a = np.clip(age, 0, 1.5)
        fold = 0.55 * np.sin(q * 2.64 + a * 3.1 + v * 4.1) + 0.45 * np.cos(q * 5.23 - a * 2.8)
        h = v * 5.6
        head = 1.84 + (lift * (0.96 + 0.18 * fold) - 4.8 * a) * a
        mass = ramp((age + 0.14) / 0.37) * ramp((1.46 - age) / 0.91) * ramp((1 - abs(u)) / 0.44)
        mass = mass * ramp((head - h) / 1.68) * ramp(h / 1.85) * (1.06 + 0.47 * fold)
        xy = toe + normal * (0.76 + 0.25 * h)[..., None] + tangent * (0.22 * h)[..., None]
        z = h - 0.48 + 0 * q
        uv = np.stack(
            (q + 0.12 * fold, 0.91 * h - 2.5 * a + 0.24 * fold, start + 0.73 * a + 0.24 * h),
            axis=-1,
        )
        film.submit(xy, z, mass, uv)

    draw(0)
    return film.obj, draw


def break_up(breaking=1.51, rough=0.04, chop=1.04):
    g = Shader.__new__(Shader)
    g.mat = bpy.data.materials["Atlantic | white water"]
    g.t = g.mat.node_tree
    g.out = next(n for n in g.t.nodes if n.type == "OUTPUT_MATERIAL")
    g.bs = next(n for n in g.t.nodes if n.type == "BSDF_PRINCIPLED")
    shade = g.bs.inputs["Base Color"].links[0].from_node
    foam = shade.inputs[0].links[0].from_socket
    gloss = g.bs.inputs["Roughness"].links[0].from_socket
    bump = g.bs.inputs["Normal"].links[0].from_node
    wave = bump.inputs["Height"].links[0].from_socket

    # Stretch and wrap the remnants of each break. The velocity of the
    # surface scum is distinct from wave phase velocity in the FFT.
    p = g.pos()
    advect = g.shift(p, (1.42, 0.851, 0.0))
    x, y, z = g.xyz(advect)
    u = g.add(g.mul(x, 0.86), g.mul(y, 0.51))
    v = g.add(g.mul(x, -0.51), g.mul(y, 0.86))
    free = g.noise(g.vec("MULTIPLY", advect, (1.52, 0.93, 0.55)), 0.042, 3.61, 0.57, 0.544)
    swash = g.noise(g.combine(u, g.mul(v, 0.367), z), 0.132, 4.345, 0.63, 0.364)
    detour = g.add(g.mul(g.sub(free, 0.5), 19.84), g.mul(g.sub(swash, 0.5), 4.36))
    residue = g.noise(
        g.combine(g.mul(u, 0.54), g.add(v, detour), g.mul(z, 0.76)), 0.721, 3.73, 0.581, 0.428
    )
    scale = g.add(g.mul(g.sub(residue, 0.51), 1.31), detour)
    strands = g.combine(g.add(u, g.mul(scale, 0.33)), g.add(v, scale), z)
    salt = g.noise(strands, 1.05, 3.37, 0.612, 0.273)
    fleck = g.noise(advect, 5.04, 2.71, 0.67, 0.26)
    crisp = g.add(g.mul(fleck, 0.42), g.mul(salt, 0.58))
    cut = g.range(crisp, 0.458, 0.599, 0.026, 1.48)
    steep = g.range(g.add(swash, g.mul(free, 0.75)), 0.665, 1.118, 0.035, 1.48)
    flecks = g.mn(1, g.mul(foam, g.mul(g.mul(cut, steep), breaking)))
    blown = g.range(g.ab(g.sub(residue, 0.544)), 0.021, 0.148, 1, 0.0)
    fringe = g.mul(g.range(g.add(free, g.mul(swash, 0.67)), 0.786, 1.15), g.range(salt, 0.365, 0.712))
    high = g.range(g.add(z, g.sub(free, 0.42)), 0.337, 1.85, 0.092, 1)
    bone = g.mul(
        g.mx(g.mul(g.range(residue, 0.622, 0.819), high), g.mul(blown, g.mul(foam, 0.258))), fringe
    )
    left = g.mn(1, g.mx(flecks, g.mul(bone, 1.947)))
    # The crest tears across the direction of travel. A wake of fine old
    # bubbles survives on the windward slope between two breaking caps.
    gx, gy, _ = g.xyz(g.node("NewGeometry").outputs["Normal"])
    grade = g.add(g.mul(gx, 0.8575), g.mul(gy, 0.5145))
    leaning = g.add(g.mul(grade, 0.57), g.mul(g.sub(z, 0.46), 0.14))
    surface = g.add(g.add(g.mul(free, 0.116), g.mul(swash, 0.147)), g.mul(residue, 0.069))
    cliff = g.range(g.add(g.ab(leaning), surface), 0.372, 0.59)
    longitudinal = g.noise(
        g.combine(g.mul(u, 0.245), g.add(g.mul(v, 0.86), g.mul(scale, 0.441)), g.mul(z, 0.712)),
        0.66,
        4.62,
        0.577,
        0.722,
    )
    net = g.mx(
        g.range(g.ab(g.sub(longitudinal, 0.556)), 0.011, 0.085, 0.619, 0),
        g.range(longitudinal, 0.556, 0.714),
    )
    breaks = g.range(
        g.add(g.mul(g.sub(residue, 0.5), 0.68), g.mul(g.sub(salt, 0.5), 0.73)), -0.077, 0.209, 0.039, 1
    )
    veil = g.mx(g.mul(cliff, g.mul(breaks, net)), g.mul(foam, g.mul(net, 0.452)))
    # Break up neighboring crests with a broader patch of calmer water.
    left = g.mul(left, g.range(swash, 0.32, 0.574, 0.024, 1.12))
    trailing = g.mul(
        g.mul(net, breaks),
        g.mul(g.range(swash, 0.463, 0.68, 0.02, 0.667), g.range(free, 0.278, 0.642, 0.02, 0.557)),
    )
    # Narrow horseshoes of spent froth leave broken trails along the trough.
    sweep = g.combine(
        g.add(g.mul(u, 0.72), g.mul(detour, 0.62)),
        g.add(g.mul(v, 0.178), g.mul(scale, 0.156)),
        g.mul(z, 0.335),
    )
    lace = g.noise(sweep, 0.51, 4.55, 0.60, 0.36)
    rim = g.range(g.ab(g.sub(lace, 0.571)), 0.006, 0.038, 0.38, 0)
    sand = g.range(g.add(g.mul(salt, 0.70), g.mul(fleck, 0.30)), 0.422, 0.668)
    waterline = g.range(g.add(g.mul(leaning, 0.56), g.mul(swash, 0.89)), 0.354, 0.682, 0.015, 1.48)
    folds = g.mul(g.mx(rim, g.range(lace, 0.585, 0.693)), g.mul(sand, waterline))
    sheet = g.mx(g.mul(trailing, 2.6), g.mul(folds, 1.34))
    worn = g.mx(g.mul(veil, 1.94), sheet)
    # Keep the original wave return where the open sea meets the ice.
    from offing import _toe

    edge = g.range(_toe(g, *g.xyz(p)[:2]), 4.3, 19, 1, 0.0)
    fresh = g.mul(foam, g.mul(edge, g.add(0.31, g.mul(cut, 0.78))))
    left = g.mn(1, g.mx(g.mx(worn, left), fresh))
    g.feed(shade, 0, left)
    # Short cross-strokes and patches scoured by a gust. The fine wave
    # normal on an unbroken face stays separate from the turbulent patch.
    cross = g.shift(p, (0.412, 0.941, 0))
    a, b, w = g.xyz(cross)
    fine = g.noise(
        g.combine(g.add(g.mul(a, 0.526), g.mul(b, 0.548)), g.sub(g.mul(a, 0.75), g.mul(b, 1.541)), w),
        0.773,
        2.96,
        0.549,
        0.136,
    )
    ridge = g.noise(
        g.combine(g.mul(a, 0.37), g.add(g.mul(b, 1.71), g.mul(scale, 0.497)), w),
        0.354,
        3.38,
        0.516,
        0.212,
    )
    raised = g.mul(
        g.add(g.mul(ridge, 2.736), g.mul(fine, 1.65)), g.range(swash, 0.27, 0.731, 0.36, 1.153)
    )
    g.feed(bump, "Height", g.add(g.mul(wave, 0.82), g.mul(raised, chop)))
    g.set(
        "Roughness",
        g.mn(
            0.624,
            g.add(
                g.add(g.mul(gloss, 0.786), g.mul(left, 0.194)),
                g.mul(rough, g.range(free, 0.291, 0.681, 0.367, 0.91)),
            ),
        ),
    )
    g.finish()


def _sky(scene):
    """Vary extinction at the cloud edge. Vary the sky lookup only for camera rays."""
    g = Shader.__new__(Shader)
    g.t = scene.world.node_tree
    sky_vector = next(n for n in g.t.nodes if n.type == "TEX_COORD").outputs["Generated"]
    z = g.xyz(sky_vector)[2]
    h = g.mx(z, 0)
    exp = next(
        n
        for n in g.t.nodes
        if n.type == "MATH"
        and n.operation == "POWER"
        and not n.inputs[0].is_linked
        and abs(n.inputs[0].default_value - e) < 0.01
    )
    p = g.vec("MULTIPLY", sky_vector, (1, 1, 4.6))
    large = g.sub(g.noise(p, 12.3, 4.42, 0.57, 0.53), 0.5)
    small = g.sub(g.noise(p, 49.3, 3.32, 0.638, 0.34), 0.5)
    uneven = g.add(g.mul(large, 2.9), g.mul(small, 1.74))
    g.feed(exp, 1, g.mul(g.mul(-778, g.mul(h, h)), g.math("POWER", e, uneven)))
    cam = next(n for n in g.t.nodes if n.type == "LIGHT_PATH").outputs["Is Camera Ray"]
    r = next(n for n in g.t.nodes if n.type == "VECTOR_ROTATE")
    lift = g.mul(cam, g.mul(g.range(z, 0, 0.035), g.range(z, 0.153, 0.085)))
    wiggle = g.mul(lift, g.mul(uneven, 0.006))
    g.feed(r, "Vector", g.vec("ADD", sky_vector, g.combine(0, 0, wiggle)))
    g.out = next(n for n in g.t.nodes if n.type == "OUTPUT_WORLD")
    g.mat = scene.world
    g.finish()


def build(kind):
    import shift
    import deck_life
    import marine_layer
    import floe
    import offing

    if kind != "threshold":
        raise ValueError("Opening requires the bow camera")
    scene = bpy.context.scene
    ocean.proposal(scene, kind)
    shift.refine()
    deck_life.refine(scene)
    approach(scene)
    floe.refine()
    offing.fog(671, 1000, 1.23)
    offing.wind(1.18, 1.115)
    if ocean.sea_backend() == "swell":
        coast(scene, moving=True)
        for obj in scene.objects:
            if obj.name.startswith("Wind | crest flags"):
                obj.hide_render = True
    _sky(scene)
    marine_layer.marine_layer(scene, 1.17)
    break_up()
    if ocean.sea_backend() == "swell":
        import backwash
        import wave_sampling

        backwash.material()
        wave_sampling.sample(scene, kind)
    scene.view_settings.exposure = -0.15
