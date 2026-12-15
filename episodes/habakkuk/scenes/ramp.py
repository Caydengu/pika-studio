"""The wet deck, in world metres. Reuses the existing asphalt and snow images."""

from scenic import Shader


def deck_shader():
    g = Shader("Apron | sealed joints, slush and abraded paint")
    pos = g.pos()
    x, y, _ = g.xyz(pos)
    X, Y = g.ab(x), g.ab(y)

    def repeat(t, period):
        half = period * 0.5
        return g.ab(g.sub(g.math("FLOORED_MODULO", g.add(t, half), period), half))

    def below(t, n, s=0.042):
        return g.range(t, n - s, n + s, 1.0, 0.0)

    def field(u, v, depth=3):
        return g.noise(g.vec("MULTIPLY", pos, (u, v, 1)), 1, depth, 0.61)

    # Staggered patches of aggregate. The faint strip beside each joint is damp.
    width = 4.65
    sx = g.add(x, 2.325)
    course = g.math("FLOOR", g.mul(sx, 1 / width))
    sy = g.add(y, g.mul(course, 3.78))
    cell = g.combine(course, g.math("FLOOR", g.mul(sy, 1 / 12.5)))
    patch = g.node("TexWhiteNoise")
    g.feed(patch, "Vector", cell)
    repair = patch.outputs["Value"]
    joint = g.mn(repeat(sx, width), repeat(sy, 12.5))
    seams = below(joint, 0.036, 0.032)
    fringe = g.range(joint, 0.02, 0.32, 1, 0)
    grain = field(5.7, 4.4)
    rub = field(3.9, 0.058, 4)
    swath = field(0.72, 0.086)
    trough = field(0.22, 0.049, 2)
    # A shallow wet film over most of the aggregate. Still water collects
    # selectively in linear hollows and around sunken edges of old panels.
    low = g.add(g.mul(trough, 0.39), g.mul(swath, 0.355))
    low = g.add(low, g.add(g.mul(rub, 0.14), g.mul(grain, 0.11)))
    low = g.add(low, g.add(g.mul(fringe, 0.025), g.mul(g.sub(repair, 0.5), 0.032)))

    # Two depressions in the foreground. Break the shoreline with grit.
    def hollow(cx, cy, dx, dy):
        u, v = g.mul(g.sub(x, cx), 1 / dx), g.mul(g.sub(y, cy), 1 / dy)
        return g.range(g.add(g.mul(u, u), g.mul(v, v)), 0, 1, 1, 0)

    back = hollow(18.1, -220.2, 1.68, 3.84)
    front = hollow(23.24, -226.7, 1.38, 3.95)
    dip = g.mx(g.mul(back, 0.194), g.mul(front, 0.15))
    low = g.add(low, g.mul(dip, g.range(field(1.8, 1.07), 0.28, 0.72, 0.36, 1.18)))
    # Wind-driven film peels off in patches large enough to read from the air.
    # Tie the roughness to the damp colour instead of painting a highlight.
    crosswind = g.combine(g.add(x, g.mul(y, -0.21)), y)
    groundswell = g.noise(g.vec("MULTIPLY", crosswind, (0.035, 0.010, 1)), 1, 4, 0.59, 0.3)
    windward = g.noise(g.vec("MULTIPLY", crosswind, (0.146, 0.029, 1)), 1, 3, 0.64)
    air = g.add(g.mul(g.sub(groundswell, 0.525), 0.412), g.mul(g.sub(windward, 0.5), 0.147))
    # Water left in the lower part of the forecourt. Pool edges break
    # along the tooling lines and reflect the feet as they move overhead.
    grade = hollow(18.67, -223.6, 11.16, 17.71)
    bed = g.mul(grade, g.range(trough, 0.33, 0.625, 0.011, 0.045))
    low = g.add(low, g.add(air, bed))
    wet = g.range(low, 0.355, 0.658)
    pool = g.range(low, 0.552, 0.668)
    uv = g.vec("MULTIPLY", pos, (0.097, 0.097, 0.097))
    gravel = g.image("asphalt_02_diff_2k.jpg", uv)
    rough = g.image("asphalt_02_rough_2k.jpg", uv, True)
    shoulder = g.range(X, 30.0, 30.13)
    base = g.mix((0.064, 0.073, 0.078), (0.143, 0.122, 0.094), shoulder)
    base = g.mix(base, gravel, 0.52, "MULTIPLY")
    value = g.add(g.mul(repair, 0.35), g.mul(rub, 0.29))
    value = g.sub(g.add(value, 0.84), g.mul(wet, 0.31))
    base = g.vec("MULTIPLY", base, value)

    # Rubber polished into the surface. Uneven runs, occasional oblique scuffs.
    runs = g.range(g.ab(g.sub(X, 4.3)), 0.7, 7.2, 1, 0)
    rubs = g.mul(g.range(rub, 0.48, 0.69), g.range(swath, 0.28, 0.63))
    tracks = g.mul(g.add(g.mul(runs, 0.474), 0.17), rubs)
    cross = g.combine(g.add(x, g.mul(y, 0.26)), y)
    scuff = g.noise(g.vec("MULTIPLY", cross, (5.1, 0.19, 1)), 1, 2)
    tracks = g.mx(tracks, g.mul(g.range(scuff, 0.572, 0.736), g.range(swath, 0.43, 0.66)))
    # The centre receives several overlapping, irregular streaks. Leave
    # isolated dry stretches and a less abraded far half in the glare.
    centre = g.range(g.ab(g.sub(X, 4.63)), 1.4, 5.28, 1, 0)
    reach = g.mul(g.range(y, -291, -234), g.range(y, 101.0, -123, 0, 1))
    bands = g.noise(g.vec("MULTIPLY", pos, (1.02, 0.014, 1)), 1, 3, 0.74)
    skid = g.mul(centre, g.mul(reach, g.range(g.add(g.mul(rub, 0.3), bands), 0.44, 0.8)))
    tracks = g.add(tracks, g.mul(skid, 0.563))
    # A pair of fading tire rubs from a cart turning across the foreground.
    wheel_path = g.node("VectorMath")
    wheel_path.operation = "DISTANCE"
    g.feed(wheel_path, 0, pos)
    g.feed(wheel_path, 1, (15.5, -220.9, 15.8))
    arc = wheel_path.outputs["Value"]
    wheel = g.ab(g.sub(g.ab(g.sub(arc, 7.38)), 0.605))
    fade = g.mul(g.range(x, 16, 21), g.range(y, -222, -225))
    sweep = g.mul(g.range(wheel, 0.028, 0.139, 1, 0), fade)
    sweep = g.mul(sweep, g.range(grain, 0.21, 0.68, 0.04, 0.93))
    tracks = g.mx(g.mul(tracks, 0.74), sweep)
    base = g.mix(base, (0.008, 0.011, 0.014), tracks)
    base = g.mix(base, (0.010, 0.012, 0.015), g.add(g.mul(seams, 0.72), g.mul(fringe, 0.18)))

    # Keep the illustrated end stripes on the authored 600 m span. Narrow
    # the paint over the short nose taper. These speculative graphic marks
    # only establish scale, not a period flight diagram.
    paint_x = g.mul(X, g.add(1.0, g.range(y, 249.0, 300.0, 0.0, 0.418)))
    dash = g.mul(below(X, 0.54), below(repeat(y, 23), 6.4))
    border = below(g.ab(g.sub(paint_x, 28.1)), 0.325)
    threshold = below(g.ab(g.sub(Y, 298.89)), 1.05)
    bar = g.mul(
        below(g.ab(g.sub(Y, 285.0)), 7.85),
        g.mul(below(repeat(paint_x, 4.6), 1.12), g.range(X, 2.5, 2.6)),
    )
    marking = g.mx(g.mx(dash, border), g.mx(threshold, bar))
    marking = g.mul(marking, g.mul(below(Y, 300.0), below(paint_x, 28.4)))
    safety = below(g.ab(g.sub(X, 36.84)), 0.165, 0.025)
    weather = g.add(g.mul(grain, 0.65), g.mul(rub, 0.35))
    worn = g.add(g.mul(seams, 0.18), g.mul(tracks, 0.24))
    chipped = g.range(g.sub(weather, worn), 0.335, 0.55, 0.05, 0.93)
    paint = g.mix((0.54, 0.52, 0.43), (0.77, 0.738, 0.64), weather)
    base = g.mix(base, paint, g.mul(marking, chipped))
    base = g.mix(base, (0.65, 0.36, 0.078), g.mul(safety, chipped))
    drift = g.add(g.mul(g.sub(field(0.38, 0.25), 0.55), 13.0), g.mul(g.sub(grain, 0.5), 4.5))
    snow = g.range(g.add(g.mx(X, g.sub(Y, 261.0)), drift), 41.85, 43.58)
    ice_grain = g.image("snow_02_diff_2k.jpg", g.vec("MULTIPLY", pos, (0.08, 0.08, 0.08)))
    # Interrupted bruised slush at the inside margin of the cleared strip.
    shoulder_wind = g.range(g.add(X, g.add(g.mul(air, 31.0), drift)), 32.0, 41.0)
    thaw = g.range(g.add(field(0.68, 0.122), g.mul(field(3.61, 0.87), 0.47)), 0.694, 0.842)
    cloudy = g.mul(g.mul(shoulder_wind, thaw), 0.327)
    snow = g.mx(snow, cloudy)
    g.set("Base Color", g.mix(base, ice_grain, snow))

    film = g.add(g.mul(wet, 0.36), g.mul(pool, 0.64))
    film = g.mul(film, g.sub(1, snow))
    finish = g.range(film, 0, 1, 0.46, 0.158)
    finish = g.add(finish, g.mul(rough, 0.115))
    finish = g.add(finish, g.mul(g.sub(repair, 0.5), 0.056))
    texture = g.add(g.mul(g.sub(grain, 0.5), 0.36), g.mul(g.sub(rub, 0.5), 0.13))
    finish = g.add(finish, g.mul(texture, g.sub(1, pool)))
    g.set("Roughness", g.add(g.add(finish, g.mul(snow, 0.29)), g.mul(tracks, -0.08)))
    g.set("Coat Weight", g.mul(film, 0.307))
    g.set("Coat Roughness", 0.128)
    g.set("Coat IOR", 1.333)
    chips = g.image("asphalt_02_nor_gl_2k.jpg", uv, True)
    normals = g.node("NormalMap")
    normals.space = "OBJECT"
    g.feed(normals, "Strength", g.range(g.mx(film, snow), 0, 1, 0.49, 0.021))
    g.feed(normals, "Color", chips)
    tooth = g.mul(g.add(rough, g.mul(grain, 0.54)), g.sub(1, g.mul(pool, 0.66)))
    bump = g.bump(g.sub(tooth, g.mul(seams, 0.51)), 0.032, 0.65)
    g.feed(bump, "Normal", normals.outputs[0])
    return g.finish()
