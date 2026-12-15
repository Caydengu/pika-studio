"""Original moving camera studies for the proposed ice carrier.

The first cut shares a visual axis and ground crew clock across two scales.
The high measuring camera is independent of the two runway locators.
"""

import math
from scenic import V, dolly


def spline(keys, n):
    if n <= keys[0][0]:
        return V(keys[0][1])
    if n >= keys[-1][0]:
        return V(keys[-1][1])
    j = next(k for k in range(1, len(keys)) if keys[k][0] >= n)
    t0, before = keys[max(0, j - 2)]
    t1, p0 = keys[j - 1]
    t2, p1 = keys[j]
    t3, after = keys[min(len(keys) - 1, j + 1)]
    d = t2 - t1
    t = (n - t1) / d
    p0, p1 = V(p0), V(p1)
    v0 = (p1 - V(before)) * (d / (t2 - t0))
    v1 = (V(after) - p0) * (d / (t3 - t1))
    return (
        p0 * ((1 + 2 * t) * (1 - t) ** 2)
        + p1 * ((3 - 2 * t) * t**2)
        + v0 * (t * (1 - t) ** 2)
        + v1 * ((t - 1) * t**2)
    )


def reveal(sc, alternate=False):
    eye = [
        (1, (34.26, -231.0, 19.57)),
        (21, (56.4, -244.1, 23.75)),
        (42, (76.8, -256.5, 19.3)),
        (59, (85.3, -262.5, 13.44)),
        (72, (88.8, -268.6, 9.37)),
    ]
    aim = [
        (1, (0, -217, 18.65)),
        (12, (1.12, -217.66, 17.6)),
        (21, (7, -218.1, 14.79)),
        (35, (24.4, -229.0, 6.85)),
        (46, (35.4, -234.5, 4.16)),
        (60, (41.34, -237.7, 4.497)),
        (72, (45.3, -238.68, 6.25)),
    ]
    # Put the wall in view a few frames before the word. The wave takes
    # the word itself. A second camera lingers closer to the aircraft.
    beat = sc.get("beat_crest", 46)

    def clock(f):
        if f <= beat:
            u = (f - 1) / (beat - 1)
            return 1 + 45 * (u + u * (1 - u) * (-0.247 + 0.127 * u))
        u = (f - beat) / (sc.frame_end - beat)
        # Match velocity on the way past the fixed impact beat.
        enter = 45 * 1.12 / (beat - 1) * (sc.frame_end - beat) / 26
        return 46 + 26 * (u + u * (1 - u) * (enter - 1))

    times = [clock(f) for f in range(1, sc.frame_end + 1)]
    poses = [spline(eye, n) for n in times]
    if alternate:
        poses = [v + V((-1.72, 1.93, 2.74)) for v in poses]
    else:
        # Start low so the people clear the type. Carry the camera higher
        # later to hold the wheels just above the rim during the ice reveal.
        lift = [min(1.0, max(0.0, (n - 8.0) / 41.5)) for n in times]
        poses = [v + V((-0.76, 0.83, 2.67)) * (a * a * (3.0 - 2.0 * a)) for v, a in zip(poses, lift)]
    looks = [spline(aim, n) for n in times]
    roll = [math.radians(0.271 - 1.45 * math.sin(math.pi * (n - 0.8) / 71)) for n in times]
    sc.render.motion_blur_shutter = 0.265
    return dolly("Following the rim", poses, looks, 32.56 if not alternate else 34.1, 8.6, bank=roll)


def approach(sc, wide=False):
    if wide:
        a, b = (70, -532, 219), (44, -465, 166)
        look0, look1 = (-8, -139, 4), (-8, -160, 4)
        lens, offset = 32.2, (-0.022, -0.115)
        start, end = 0.3, 1.65
    else:
        a, b = (55.2, -516, 231), (46.3, -422, 137.0)
        look0, look1 = (-6.7, -126.4, 8.72), (-11.8, -180, 5.6)
        lens, offset = 30.41, (-0.029, -0.149)
        start, end = 0.2, 0.14
    path, looks, angle = [], [], []
    for f in range(sc.frame_end):
        t = f / (sc.frame_end - 1)
        s = math.sin(math.pi * t)
        path.append(V(a).lerp(V(b), t) + V((1.7, -0.83, 1.14)) * s)
        looks.append(V(look0).lerp(V(look1), t) + V((0.07, -1.66, 2.5)) * s)
        angle.append(
            math.radians(start + t * (end - start) + 0.421 * s + 0.046 * math.sin(4.65 * math.pi * t))
        )
    return dolly("Cold dawn | crossing the stern", path, looks, lens, 5.6, bank=angle, offset=offset)


def measure(sc, time):
    name = "Six hundred metres | crossing flight"
    # Let the plane exit in the gap between the label and the right edge.
    # Leave water above the bow, then a margin under the stern for the rule.
    c = {
        "cam": [[-139, -496, 514], [0, -73, 3], 26.17, 0.5, -0.0102, -0.112],
        "dEye": [-21, 51, 10],
        "dAim": [2, 12, -1],
        "dBank": -2.2,
        "origin": [-117.87, -466.8, 451.85],
        "slope": 0.257,
    }
    eye, aim, lens, bank, dx, dy = c["cam"]
    de, da, db = V(c["dEye"]), V(c["dAim"]), c["dBank"]
    import apron
    import airliner
    from scenic import move

    slope = c["slope"]
    plane = airliner.build_airliner("Overhead | crossing transport", flying=True, occupied=True)
    t = (sc.frame_end - 1) / sc.render.fps
    vel = V((slope, 1, 0.006)) * 74
    move(plane, "location", [V(c["origin"]), V(c["origin"]) + vel * t])
    a = -math.atan(slope)
    move(
        plane,
        "rotation_euler",
        [(0.033, -0.158, a - 0.012), (0.015, 0.034, a), (0.025, 0.066, a + 0.007)],
    )
    apron.turn_props(plane, time, 0.149)
    path = []
    target = []
    angle = []
    for n in range(sc.frame_end):
        f = n / (sc.frame_end - 1)
        s = math.sin(math.pi * f)
        path.append(V(eye) + de * f + V((1.25, -1.9, -1.45)) * s)
        target.append(V(aim) + da * f + V((0.21, 1.88, -0.58)) * s)
        angle.append(math.radians(bank + db * f + 0.54 * s))
    return dolly(name, path, target, lens, 5.6, bank=angle, offset=(dx, dy))
