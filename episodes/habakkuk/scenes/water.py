"""North Atlantic. Surface geometry, wind, wash and light are separate passes in one 3D set."""

from math import cos, sin, radians, pi, e
import bpy
from scenic import ASSETS, Shader, light, linear, xyz_mesh, V


AIR = (0.180, 0.234, 0.299)


def horizon(sc, az=118, sky="dusk", altitude=8, strength=2.55, fill=0.37):
    # Equirectangular source azimuths measured at the strongest 4K pixel.
    filename, u = {
        "rain": ("kloppenheim_01_puresky_4k.hdr", 2450),
        "break": ("citrus_orchard_road_puresky_4k.hdr", 2374),
        "dusk": ("industrial_sunset_puresky_4k.hdr", 2462),
    }[sky]
    g = Shader("Salt air | " + sky, world=True)
    env = g.node("TexEnvironment")
    env.image = bpy.data.images.load(str(ASSETS / filename), check_existing=True)
    rot = g.node("VectorRotate")
    rot.rotation_type = "Z_AXIS"
    sky_vector = g.node("TexCoord").outputs["Generated"]
    g.feed(rot, "Vector", sky_vector)
    g.feed(rot, "Angle", (0.5 - u / 4096) * 2 * pi - radians(az))
    g.feed(env, "Vector", rot.outputs[0])
    colour = g.mix(env.outputs[0], (0.73, 0.89, 1.0), 0.30, "MULTIPLY")
    # Let the lowest portion of the photographed sky merge into the haze.
    # Clamp the transition at the astronomical horizon, including its dip from above.
    z = g.xyz(sky_vector)[2]
    extinction = g.math("POWER", e, g.mul(-33.5, g.mx(z, 0)))
    falloff = g.mul(g.node("LightPath").outputs["Is Camera Ray"], extinction)
    colour = g.mix(colour, tuple(v / fill for v in AIR), falloff)
    bg = g.node("Background")
    g.feed(bg, "Color", colour)
    g.feed(bg, "Strength", fill)
    g.feed(g.out, "Surface", bg.outputs[0])
    sc.world = g.finish()
    phi, theta = radians(altitude), radians(az)
    sun = V((cos(phi) * cos(theta), cos(phi) * sin(theta), sin(phi)))
    if strength > 0:
        light("Break in the cloud", "SUN", sun * 1500, strength, (1, 0.64, 0.371), -sun, 0.025)
    return sun


def air(sc, depth=4400, colour=AIR, strength=0.73, glow=0.095):
    """Approximate atmospheric extinction on the camera path using antialiased mist."""
    sc.world.mist_settings.start = 5.0
    sc.world.mist_settings.depth = 43000.0
    sc.world.mist_settings.falloff = "LINEAR"
    sc.view_layers[0].use_pass_mist = True
    sc.render.film_transparent = True
    sc.view_layers[0].use_pass_environment = True
    sc.use_nodes = True
    nt = sc.node_tree
    nt.nodes.clear()

    def make(id, x, y=0):
        n = nt.nodes.new("CompositorNode" + id)
        n.location = (x, y)
        return n

    def join(a, b, key):
        nt.links.new(a, b.inputs[key])

    source = make("RLayers", -600)
    # Preserve real cloud contrast while the water loses contrast in the distance.
    # The two image passes are premultiplied, including subpixel coverage at silhouettes.
    combo = make("MixRGB", -270, 270)
    combo.blend_type = "ADD"
    combo.inputs[0].default_value = 1.0
    join(source.outputs["Image"], combo, 1)
    join(source.outputs["Env"], combo, 2)
    sky = make("Math", -370, -160)
    sky.operation = "SUBTRACT"
    sky.inputs[0].default_value = 1.0
    join(source.outputs["Alpha"], sky, 1)
    sea = make("Math", -180, -180)
    sea.operation = "SUBTRACT"
    sea.use_clamp = True
    join(source.outputs["Mist"], sea, 0)
    join(sky.outputs[0], sea, 1)
    factor = make("Math", 0, -180)
    factor.operation = "MULTIPLY"
    factor.inputs[1].default_value = -43000.0 * strength / depth
    join(sea.outputs[0], factor, 0)
    trans = make("Math", 215, -180)
    trans.operation = "POWER"
    trans.inputs[0].default_value = e
    join(factor.outputs[0], trans, 1)
    optical = make("Math", 415, -180)
    optical.operation = "SUBTRACT"
    optical.inputs[0].default_value = 1.0
    join(trans.outputs[0], optical, 1)
    mix = make("MixRGB", 640, 140)
    join(optical.outputs[0], mix, 0)
    join(combo.outputs[0], mix, 1)
    mix.inputs[2].default_value = (*colour, 1.0)
    alpha = make("SetAlpha", 840, 140)
    alpha.mode = "REPLACE_ALPHA"
    alpha.inputs[1].default_value = 1.0
    join(mix.outputs[0], alpha, 0)
    out = alpha
    if glow:
        g = make("Glare", 1060, 140)
        g.glare_type = "FOG_GLOW"
        g.quality = "HIGH"
        g.threshold = 1.7
        g.mix = glow - 1.0
        g.size = 7
        join(out.outputs[0], g, 0)
        out = g
    join(out.outputs[0], make("Composite", 1280, 140), 0)


def rectangle(g, x, y, hx, hy, corner):
    ax = g.sub(g.ab(x), g.sub(hx, corner))
    ay = g.sub(g.ab(y), g.sub(hy, corner))
    v = g.node("VectorMath")
    v.operation = "LENGTH"
    g.feed(v, 0, g.combine(g.mx(ax, 0), g.mx(ay, 0)))
    return g.sub(g.add(v.outputs["Value"], g.mn(g.mx(ax, ay), 0)), corner)


def merchant_wake(g, ship, folds, lines):
    tex = g.node("TexCoord")
    tex.object = ship
    x, y, z = g.xyz(tex.outputs["Object"])
    x = g.ab(x)
    behind = g.sub(53.0, y)
    tail = g.sub(-51.0, y)
    # Fine V diverges from the bow, broadening into two prop wash seams.
    jitter = g.mul(g.sub(folds, 0.48), 10.0)
    dist = g.add(g.add(x, jitter), g.mul(g.sub(lines, 0.45), 4.0))
    edge = g.add(g.mul(behind, 0.135), g.range(behind, 0, 30, 0.0, 5.4))
    v = g.mul(
        g.range(g.ab(g.sub(dist, edge)), 1.0, g.add(4.0, g.mul(behind, 0.025)), 1, 0),
        g.mul(g.range(behind, -5, 12), g.range(behind, 50, 278, 1, 0)),
    )
    # Limit the central trail to the widening area behind the transom.
    stern = g.mul(
        g.range(dist, 0, g.add(8, g.mul(tail, 0.053)), 1, 0),
        g.mul(g.range(tail, -9, 4), g.range(tail, 26, 330, 1, 0)),
    )
    body_width = g.mul(7.35, g.mul(g.range(behind, -2, 23), g.range(tail, -17, 2, 1, 0)))
    side = g.range(g.ab(g.sub(g.add(x, g.mul(jitter, 0.47)), body_width)), 0.6, 5.0, 1, 0)
    edge_gate = g.mul(g.range(behind, -4, 3), g.range(tail, -13, 10, 1, 0))
    spray = g.mul(side, g.mul(edge_gate, g.range(behind, 14, 75, 1.12, 0.57)))
    main = g.mx(g.mul(stern, 1.22), g.mx(spray, g.mul(v, 0.61)))
    return main


def waves(ships, ice, distant=False, width=2200.0):
    g = Shader("Atlantic | white water" if not distant else "Atlantic | horizon")
    g.set("IOR", 1.337)
    p = g.pos()
    x, y, z = g.xyz(p)
    # Advection is continuous at subframes. Short, staggered ripples move across the longer swell.
    fragments = g.shift(p, (1.5, 0.86, 0))
    folds = g.noise(fragments, 0.134, 4, 0.61, 0.52)
    grain = g.noise(g.vec("MULTIPLY", fragments, (0.68, 1.46, 1)), 1.95, 3.5, 0.63, 0.53)
    bands = g.noise(g.vec("MULTIPLY", p, (0.42, 0.73, 0.18)), 0.029, 3, 0.52)
    chop = g.noise(
        g.vec("MULTIPLY", g.shift(p, (0.84, 0.64, 0)), (1.38, 0.8, 0.6)), 0.66, 4.6, 0.53, 0.28
    )
    # Short wave roughness fluctuates with wind strength. Preserve narrow reflected light.
    bounce = g.add(g.mul(chop, 0.69), g.mul(grain, 0.31))
    ripples = g.add(bounce, g.mul(folds, 1.44))
    large = g.noise(g.vec("MULTIPLY", fragments, (1.6, 0.57, 1)), 0.056, 4, 0.52)
    weight = 1.0 if distant else g.range(g.mx(g.ab(x), g.ab(y)), width * 0.12, width * 0.42)
    ripples = g.add(ripples, g.mul(g.sub(large, 0.5), g.mul(weight, 14.0)))
    sx, sy, sz = g.xyz(fragments)
    inwind = g.add(g.mul(sx, 0.8575), g.mul(sy, 0.5145))
    across = g.sub(g.mul(sy, 0.8575), g.mul(sx, 0.5145))
    texture = g.noise(
        g.combine(g.mul(inwind, 1.2), g.mul(across, 0.4), g.mul(z, 0.4)), 0.81, 3, 0.59, 0.61
    )
    curl = g.noise(g.combine(g.mul(inwind, 0.55), g.mul(across, 0.16), z), 0.67, 3, 0.56, 0.51)
    ripples = g.add(
        ripples,
        g.mul(g.add(g.mul(texture, 0.74), g.mul(curl, 2.8)), g.range(bands, 0.30, 0.66, 0.48, 1.57)),
    )
    foam = g.attribute("foam") if not distant else 0
    base = g.mix((0.0042, 0.014, 0.024), (0.008, 0.038, 0.057), g.range(bands, 0.26, 0.70))
    if not distant:
        streak = g.noise(g.combine(g.mul(inwind, 0.28), g.mul(across, 1.61), z), 0.9, 3, 0.67, 0.83)
        texture = g.add(g.mul(g.sub(streak, 0.5), 1.25), g.mul(g.sub(grain, 0.52), 0.82))
        foam = g.mul(foam, g.range(texture, -0.15, 0.26, 0.08, 2.17))
        foam = g.range(g.add(foam, g.mul(g.sub(folds, 0.59), 0.63)), 0.06, 0.85)
        if ice:
            front = g.range(y, 238.0, 305.0)
            edge = rectangle(g, x, y, g.sub(45.4, g.mul(20.0, g.mul(front, front))), 304.0, 11.0)
            # A broad, submerged shelf pushes the local colour toward glacial green.
            tide = g.add(edge, g.mul(g.sub(folds, 0.5), 25))
            bright = g.mul(g.range(tide, 1.0, 31.0, 1.0, 0.0), g.range(bands, 0.20, 0.75, 0.4, 1))
            base = g.mix(base, (0.024, 0.194, 0.189), bright)
            weight = g.add(g.mul(z, 0.75), g.mul(g.sub(bands, 0.47), 8.0))
            line = g.range(g.sub(tide, weight), -0.55, 8.1, 1.0, 0.0)
            foam = g.mx(foam, g.mul(line, 1.1))
        if ships:
            # One local high-frequency bow wash. Broad, distant wakes ride the mesh.
            foam = g.mx(foam, merchant_wake(g, ships[0], folds, grain))
        # A porous outer edge, with fewer bubbles as the foam dissipates.
        flecks = g.add(g.mul(folds, 0.52), g.mul(grain, 0.48))
        foam = g.mul(foam, g.range(g.add(flecks, g.mul(foam, 0.13)), 0.48, 0.67, 0.02, 1.0))
        foam = g.range(foam, 0.022, 0.78)
        base = g.mix(base, (0.76, 0.86, 0.88), foam)
        ripples = g.add(ripples, g.mul(foam, grain))
    g.set("Base Color", base)
    g.set("Roughness", g.add(g.range(bands, 0.35, 0.65, 0.05, 0.105), g.mul(foam, 0.39)))
    g.bump(ripples, 0.109, 0.72)
    return g.finish()


def extend(size):
    # Extend a curved horizon around a gap, keeping the horizon below close wave troughs.
    verts = []
    for rad, z in [
        (size * 0.50, 0.0),
        (size * 0.51, 0.0),
        (size * 0.67, -0.13),
        (size, 0.0),
        (size * 2, -2.0),
        (10500, -10),
        (22000, -38),
        (42000, -139),
    ]:
        for x, y in [(-1, -1), (1, -1), (1, 1), (-1, 1)]:
            verts.append((x * rad, y * rad, z))
    faces = [
        (r + i, r + i + 4, r + (i + 1) % 4 + 4, r + (i + 1) % 4)
        for r in range(0, len(verts) - 4, 4)
        for i in range(4)
    ]
    return xyz_mesh("Water to horizon", verts, faces, waves([], False, True), True)


def atlantic(ships=(), ice=False, t=0.0, size=2200.0, height=2.0, resolution=980, engine="swell"):
    """Playback time in seconds at the first frame. The ship and water are animated independently."""
    if engine == "swell":
        from swell import build_sea

        plane = build_sea(size=size, resolution=resolution, height=height, start_time=t, wind=12.4)
    elif engine == "native":
        sc = bpy.context.scene
        plane = xyz_mesh(
            "Atlantic | Blender Ocean", [(-1, -1, 0), (1, -1, 0), (1, 1, 0), (-1, 1, 0)], [(0, 1, 2, 3)]
        )
        m = plane.modifiers.new("Wind and spray", "OCEAN")
        m.geometry_mode = "GENERATE"
        m.spatial_size = round(size / 4)
        m.repeat_x = m.repeat_y = 4
        plane.location = (-1.5 * m.spatial_size, -1.5 * m.spatial_size, 0)
        m.resolution = m.viewport_resolution = max(10, round((resolution / 4) ** 0.5))
        m.wind_velocity = 13.0
        m.wave_scale = height * 0.74
        m.choppiness = 1.25
        m.wave_alignment = 0.37
        m.wave_direction = 0.54
        m.use_normals = True
        m.use_foam = True
        m.foam_coverage = -0.82
        m.foam_layer_name = "foam"
        m.random_seed = 1943
        for f in [1, sc.frame_end]:
            m.time = t + (f - 1) / sc.render.fps
            m.keyframe_insert("time", frame=f)
        linear(plane)
    else:
        raise ValueError("Choose native or swell")
    if ships and engine == "swell":
        from wash import ship_wakes

        ship_wakes(plane, ships)
    plane.data.materials.append(waves(ships, ice, width=size))
    extend(size)
    return plane


def surface_haze(sc, depth=6500.0, strength=0.73, colour=AIR):
    """Use camera-path attenuation for scenes containing volumes.

    Blender's mist pass treats a semiopaque cloud in front of the sky like a
    faraway surface. In such scenes apply aerial perspective to opaque surfaces
    and allow the volumes themselves to attenuate incoming light. Call last.
    """
    sc.render.film_transparent = False
    nt = sc.node_tree
    src = next(n for n in nt.nodes if n.type == "R_LAYERS")
    a = next(n for n in nt.nodes if n.type == "SETALPHA")
    nt.links.new(src.outputs["Image"], a.inputs[0])
    sc.view_layers[0].use_pass_mist = False
    sc.view_layers[0].use_pass_environment = False
    for n in list(nt.nodes):
        if n.type in {"MATH", "MIX_RGB"}:
            nt.nodes.remove(n)

    group = bpy.data.node_groups.new("Sea air | camera path", "ShaderNodeTree")
    group.interface.new_socket(name="Shader", in_out="INPUT", socket_type="NodeSocketShader")
    group.interface.new_socket(name="Shaded", in_out="OUTPUT", socket_type="NodeSocketShader")
    g = Shader.__new__(Shader)
    g.mat = group
    g.t = group
    g.out = group.nodes.new("NodeGroupOutput")
    d = g.node("CameraData").outputs["View Distance"]
    falloff = g.math("POWER", e, g.mul(d, -strength / depth))
    blend = g.mul(g.node("LightPath").outputs["Is Camera Ray"], g.sub(1.0, falloff))
    em = g.node("Emission")
    g.feed(em, "Color", colour)
    mix = g.node("MixShader")
    g.feed(mix, 0, blend)
    g.feed(mix, 1, group.nodes.new("NodeGroupInput").outputs[0])
    g.feed(mix, 2, em.outputs[0])
    g.feed(g.out, 0, mix.outputs[0])
    g.finish()
    for mat in bpy.data.materials:
        if not mat.use_nodes or not mat.name.startswith(("Atlantic |", "Merchant •", "Hull variation")):
            continue
        tree = mat.node_tree
        out = next(n for n in tree.nodes if n.type == "OUTPUT_MATERIAL")
        shader = out.inputs["Surface"].links[0].from_socket
        edge = tree.nodes.new("ShaderNodeGroup")
        edge.node_tree = group
        edge.location = out.location.copy()
        out.location.x += 280
        tree.links.new(shader, edge.inputs[0])
        tree.links.new(edge.outputs[0], out.inputs["Surface"])
        if mat.name.startswith("Atlantic |"):
            mat.cycles.emission_sampling = "NONE"
