"""A brief shower crossing the foreground of the last Patricia Lake shot.

Damped travelling waves approximate the appearance of light rain.
The weather in this sequence is an artistic choice.
"""

from math import sqrt, tau

import bpy
import patricia as lake


def rain(g, position, t, base, wind):
    op = g.math
    intensity = 0.0

    def mul(a, b):
        return op("MULTIPLY", a, b)

    def plus(a, b):
        return op("ADD", a, b)

    y = g.xyz(position)[1]
    # A little surface drift bends the rings. Impact positions live in metres.
    drift = g.vec("ADD", position, g.vec("MULTIPLY", t, (0.036, -0.019, 0.15)))
    drift_noise = g.noise(drift, 3.18, 1.33, 0.47, 0.19)
    field = g.vec("ADD", position, g.vec("MULTIPLY", drift_noise, (0.016, 0.009, 0.0)))
    # Each layer has one arrival per site over a window longer than this shot.
    # Short packets fade sooner. Independent layers let neighbouring rain
    # waves overlap. A single layer still selects the closest arrival site.
    scales = (0.811, 1.161, 1.59, 1.996, 2.175, 1.43)
    waves = (0.068, 0.056, 0.044, 0.052, 0.034, 0.042)
    for i, (density, wavelength) in enumerate(zip(scales, waves)):
        cell = g.node("TexVoronoi")
        cell.voronoi_dimensions = "2D"
        q = g.vec("ADD", field, (10.734 * i + 29.64, 31.839 * i - 76.6, 0))
        g.feed(cell, "Vector", q)
        g.feed(cell, "Scale", density)
        distance = mul(cell.outputs["Distance"], 1 / density)
        seed, drop, kind = g.xyz(cell.outputs["Color"])
        age = op("SUBTRACT", t, g.range(seed, 0, 1, -1.04, 2.72))
        # Short deep-water gravity-capillary waves. Each layer follows its
        # own phase and group speed. Limit the live band around the peak.
        k = tau / wavelength
        omega = sqrt(9.81 * k + 0.000073 * k**3)
        speed = (9.81 + 3 * 0.000073 * k * k) / (2 * omega)
        width = g.range(kind, 0.0, 1.0, 0.046, 0.085)
        front = op("SUBTRACT", distance, mul(age, speed))
        norm = op("DIVIDE", front, width)
        env = op("EXPONENT", mul(mul(norm, norm), -1.20))
        phase = op("SUBTRACT", mul(distance, k), mul(age, omega))
        pulse = op("SINE", plus(phase, mul(kind, 3.14)))
        birth = g.range(age, 0.006, 0.101)
        fade = g.range(age, 0.143, 1.22 - 0.068 * i, 1, 0)
        amp = mul(
            mul(birth, mul(fade, plus(mul(fade, 0.54), 0.46))), g.range(drop, 0.12, 0.95, 0.23, 1.23)
        )
        # Suppress the large gradients at a change of nearest site.
        disk = g.range(distance, 0.237 / density, 0.419 / density, 1, 0)
        # Suppress the centre while the first crest forms. Cut the amplitude
        # of the shorter waves so they do not read as ink spots at a distance.
        centre = g.range(distance, 0.002, 0.049, 0.29, 1.0)
        height = mul(centre, (wavelength / 0.054) ** 0.72)
        intensity = plus(intensity, mul(mul(amp, disk), mul(height, mul(env, pulse))))
    near = g.range(y, -13, -38)
    height = mul(mul(near, intensity), wind)
    ring = g.bump(height, 0.00212, 0.74)
    g.feed(ring, "Normal", base.outputs[0])


def surface(sc):
    g = lake.Graph("Silver rain • foreground", (0.002, 0.014, 0.015), 0.038)
    g.feed(g.bs, "IOR", 1.334)
    g.feed(g.bs, "Emission Color", (0.001, 0.017, 0.018))
    g.feed(g.bs, "Emission Strength", 0.75)
    p = g.node("NewGeometry").outputs["Position"]
    clock = g.node("Value")
    lake.keys(clock.outputs[0], "default_value", [0, (sc.frame_end - 1) / 24], sc.frame_end)
    lake.linear(g.t)
    t = clock.outputs[0]

    def move(velocity, scale):
        return g.vec("MULTIPLY", g.vec("ADD", p, g.vec("MULTIPLY", t, velocity)), scale)

    long = g.noise(move((0.07, -0.34, 0.028), (0.22, 0.48, 0.22)), 1.0, 1.64, 0.37, 0.245)
    broken = g.noise(move((0.21, -0.18, 0.061), (0.76, 1.96, 1)), 1, 2.07, 0.47, 0.24)
    crossing = g.noise(move((-0.16, -0.11, 0.022), (2.85, 4.35, 1.29)), 1, 1.89, 0.51, 0.085)
    wind = g.noise(move((0.25, 0.26, 0.06), (0.218, 0.372, 0.124)), 1, 2.19, 0.58, 0.37)
    rough = g.range(wind, 0.23, 0.67, 0.021, 0.053)
    g.feed(g.bs, "Roughness", rough)
    ripple = g.math(
        "ADD", g.math("MULTIPLY", long, 1.41), g.math("ADD", broken, g.math("MULTIPLY", crossing, 0.139))
    )
    breeze = g.range(wind, 0.25, 0.68, 0.19, 1.02)
    base = g.bump(ripple, 0.026, 1)
    g.feed(base, "Strength", breeze)
    rain(g, p, t, base, g.range(wind, 0.27, 0.68, 1.29, 0.61))
    lake.floodwater(sc, g.finish())


def build(shot):
    if shot != "lake_end":
        raise ValueError(shot)
    sc = bpy.context.scene
    lake.sky(sc, True)
    lake.boathouse(sc, True)
    surface(sc)
    lake.camera(sc, True)
    lake.mountain()
    lake.ground_fog(sc, True)
    lake.woods(lake.foothills())
