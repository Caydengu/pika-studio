"""Original photographic studies of the unrealised proposal at sea.

All coordinates are in metres with vertical 36 mm film gates. The story
cut list supplies the local clock, duration and point of view for each take.
"""

from math import sin, cos, radians, pi
import sys

import bpy
from scenic import V, dolly, move
import water


def steps():
    return [i / (bpy.context.scene.frame_end - 1) for i in range(bpy.context.scene.frame_end)]


def flight_camera(
    name,
    a,
    b,
    target,
    destination,
    focal,
    roll=(0.0, 0.0),
    offset=(0.0, 0.0),
    arc=(0.0, 0.0, 0.0),
    fstop=5.6,
):
    """Sample each pose so that a curving track and a fixed lens can coexist."""
    poses, looks, bank = [], [], []
    for u in steps():
        poses.append(V(a).lerp(V(b), u) + V(arc) * sin(u * pi))
        looks.append(V(target).lerp(V(destination), u))
        bank.append(radians(roll[0] * (1.0 - u) + roll[1] * u))
    return dolly(name, poses, looks, lens=focal, bank=bank, offset=offset, fstop=fstop)


def sea_backend():
    # The C++17/OpenMP extension is tested on Linux. Elsewhere a native
    # Blender ocean keeps the scene editable without loading a shared binary.
    return "swell" if sys.platform.startswith("linux") else "native"


def proposal(sc, kind):
    import carrier
    import spindrift
    from airliner import build_airliner
    from apron import turn_props

    t0 = sc["start_in_master"] / sc.render.fps
    engine = sea_backend()
    if kind in {"flyover", "establish"}:
        water.horizon(sc, sky="dusk", az=30.0, altitude=7.5, strength=2.56, fill=0.306)
    elif kind in {"threshold", "island"}:
        water.horizon(sc, sky="dusk", az=-14.0, altitude=8.0, strength=2.8, fill=0.304)
    else:
        water.horizon(sc, sky="dusk", az=55.0, altitude=7.0, strength=2.35, fill=0.32)
    water.air(sc, depth=4700, glow=0.080)
    close = kind in {"threshold", "flyover"}
    sea = water.atlantic(
        ice=True, t=3.2 + t0, size=2390.0, height=2.28, resolution=1260 if close else 1170, engine=engine
    )
    carrier.build(clock=t0, workers=kind in {"threshold", "island", "establish", "flyover", "match"})
    if kind in {"island", "flyover", "match"} and engine == "swell":
        spindrift.ice(sea)
    if kind == "threshold":
        # A human on the landing field gives us a scale before the cut.
        flight_camera(
            "Apron | crane back",
            (41.3, -229.4, 20.7),
            (47.1, -264.9, 29.3),
            (0, -216.8, 17.12),
            (0, -210.4, 16.0),
            36.7,
            (0.0, -0.67),
            arc=(1.65, 1.31, -0.77),
            fstop=3.1,
        )
    elif kind == "island":
        flight_camera(
            "The proposal | reveal",
            (97.0, -609.0, 234.0),
            (156.0, -645.0, 157.0),
            (-16.0, -119.0, -22.0),
            (-14.0, -142.0, -24.0),
            43.4,
            (-0.67, 1.4),
            arc=(2.0, -6.0, -4.0),
        )
    elif kind == "establish":
        flight_camera(
            "The proposal | from astern",
            (69.0, -590.0, 241.0),
            (99.0, -567.0, 206.0),
            (-13.0, -114.0, -47.0),
            (-16.0, -118.0, -39.0),
            42.7,
            (0.4, 1.21),
            arc=(0.4, -1.8, 2.0),
        )
    elif kind == "flyover":
        flight_camera(
            "Above the swell | side wall",
            (117.0, -362.0, 32.1),
            (75.0, -316.0, 18.94),
            (20.0, -241.0, 9.43),
            (22.0, -228.0, 10.1),
            40.0,
            (0.91, 0.17),
            arc=(-3.0, -2.0, -1.9),
        )
    elif kind == "long":
        # The aircraft's size in a different depth plane is deliberately visible.
        plane = build_airliner("Crossing | foreground transport", flying=True)
        move(plane, "location", [(22.2, -184.9, 523.0), (8.3, 41.4, 532.0)])
        move(
            plane,
            "rotation_euler",
            [(0.033, -0.11, 0.061), (0.037, 0.047, 0.062), (0.042, 0.061, 0.064)],
        )
        turn_props(plane, t0, 0.117)
        flight_camera(
            "Six hundred metres | near overhead",
            (56.0, -215.0, 715.0),
            (24.0, -119.0, 682.0),
            (-12.0, -10.0, -3.0),
            (-14.0, 32.0, -2.0),
            34.0,
            (3.0, -0.9),
            arc=(1.2, 0.0, 1.1),
        )
    elif kind == "match":
        flight_camera(
            "What was planned | roof match",
            (228.0, -603.0, 128.0),
            (260.0, -657.0, 87.0),
            (-18.0, -100.0, 1.0),
            (-18.0, -95.0, 13.0),
            34.6,
            (-0.9, 0.03),
            arc=(1.1, 0.2, 0.48),
        )
    else:
        raise ValueError(kind)


def convoy(sc, kind):
    from passage import crossing

    depth = 3900.0 if kind == "convoy" else 5700.0
    water.horizon(sc, az=-51.0, sky="dusk", altitude=7.1, strength=2.42, fill=0.30)
    water.air(sc, depth=depth, glow=0.085)
    start = 0 if kind == "convoy" else 3.25
    crossing(
        clock=start,
        resolution=1250 if not start else 1030,
        height=2.87,
        smoke=True,
        engine=sea_backend(),
    )
    water.surface_haze(sc, depth=depth)
    if kind == "convoy":
        # An oblique track shows the water moving one way, the mast another.
        flight_camera(
            "On the crossing",
            (33.0, 136.0, 16.7),
            (54.0, 143.0, 35.5),
            (3.0, 7.0, 5.62),
            (7.1, 31.0, 6.0),
            40.2,
            (0.85, -1.07),
            arc=(1.9, 3.0, 1.8),
        )
    else:
        flight_camera(
            "Mid ocean",
            (122.0, -341.0, 1044.0),
            (78.0, -287.0, 1299.0),
            (-45.0, 4.0, 3.0),
            (-27.0, 66.0, 3.0),
            28.0,
            (0.19, -1.07),
        )


def wings(sc):
    import cloudbank
    from airliner import build_airliner
    from apron import turn_props

    water.horizon(sc, sky="dusk", az=55.0, altitude=6.0, strength=2.35, fill=0.32)
    water.air(sc, depth=6500, glow=0.083)
    water.extend(250.0)
    cloudbank.build()
    a = build_airliner("Long range | Atlantic passage", True)
    pos, aim, locations, rotation, bank = [], [], [], [], []
    for u in steps():
        p = V((0.0, -160.0 + 321.0 * u, 640.0 + 17.0 * u + 0.48 * sin(pi * u)))
        camera = V(
            (
                21.0 + 17.5 * u + 1.13 * sin(pi * u),
                -42.4 + 25.6 * u - 2.45 * sin(pi * u),
                6.7 + 9.0 * u + 1.79 * sin(1.3 * pi * u),
            )
        )
        locations.append(p)
        pos.append(p + camera)
        aim.append(p + V((0.41, 0.75 + 1.12 * u, -1.69)))
        rotation.append(
            (
                0.053 + 0.006 * cos(2 * pi * u),
                -0.065 + 0.184 * sin(1.29 * pi * u),
                -0.018 + 0.026 * sin(1.69 * pi * u),
            )
        )
        bank.append(radians(1.42 * sin(1.2 * pi * u) - 0.53))
    move(a, "location", locations)
    move(a, "rotation_euler", rotation)
    turn_props(a, 0.0, 0.13)
    dolly("Above the clouds", pos, aim, 26.3, 4.0, bank=bank)
    water.surface_haze(sc, depth=6500.0)


def build(kind):
    sc = bpy.context.scene
    if kind in ("convoy", "gap"):
        convoy(sc, kind)
    elif kind == "flight":
        wings(sc)
    else:
        proposal(sc, kind)
