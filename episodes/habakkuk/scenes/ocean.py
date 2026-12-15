"""Original photographic studies of the unrealised proposal at sea.

All coordinates are in metres with vertical 36 mm film gates. The story
cut list supplies the local clock, duration and point of view for each take.
"""

from math import sin, radians, pi
import sys

import bpy
from scenic import V, dolly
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
    import camera

    t0 = sc["start_in_master"] / sc.render.fps
    engine = sea_backend()
    opening = kind in {"threshold", "establish"}
    close = kind in {"flyover", "island"}
    az, alt, power, fill = (
        (85.9, 9.3, 3.124, 0.415)
        if opening
        else (67.15, 10.69, 3.46, 0.451)
        if close
        else (74.0, 9.0, 3.39, 0.395)
    )
    sc.render.motion_blur_shutter = 0.321 if close else 0.368
    mist = 0.735
    sun = water.horizon(
        sc, sky="dusk", az=az, altitude=alt, strength=power, fill=fill, marine_light=mist
    )
    water.air(sc, depth=6150, glow=0.08)
    sea = water.atlantic(
        ice=True, t=3.2 + t0, size=2390, height=2.43, resolution=1260 if close else 1220, engine=engine
    )
    carrier.build(clock=t0, workers=close or opening)
    if engine == "swell":
        if close:
            import breakers

            breakers.ice(sea, y=-244.0, frame=sc["beat_crest"], seed=47)
        else:
            import veil

            veil.build(sea, density=0.613 if opening else 0.524, spray=0.955, seed=61)
    if opening:
        camera.approach(sc, kind == "establish")
    elif close:
        camera.reveal(sc, kind == "flyover")
    elif kind == "long":
        camera.measure(sc, t0)
    else:
        raise ValueError(kind)
    water.surface_haze(sc, depth=6550, sun=sun, marine_light=mist)


def convoy(sc):
    from passage import crossing

    depth = 3900.0
    water.horizon(sc, az=-51.0, sky="dusk", altitude=7.1, strength=2.42, fill=0.30)
    water.air(sc, depth=depth, glow=0.085)
    crossing(
        clock=0,
        resolution=1250,
        height=2.87,
        smoke=True,
        engine=sea_backend(),
    )
    water.surface_haze(sc, depth=depth)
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


def build(kind):
    sc = bpy.context.scene
    if kind == "convoy":
        convoy(sc)
    elif kind == "flight":
        import flight

        flight.wings(sc)
    else:
        proposal(sc, kind)
