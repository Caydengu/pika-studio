"""The return of the two aircraft on an illustrative North Atlantic chart.

The painted piece is a proposal-sized token. Its position is a visual metaphor.
The staging uses the authored chart keys before timing the actions to the narration.
"""

from math import cos, pi, radians, sin

import bpy
from chart import add, cutout, key, lamp, point, simple
from chart import build as original


def protect_earlier_keys():
    # Blender's auto handles anticipate newly added keys. Keep the exact existing
    # left and right tangents, including those on the old tail key at frame 69.
    for action in bpy.data.actions:
        for curve in action.fcurves:
            saved = [(p.handle_left.copy(), p.handle_right.copy()) for p in curve.keyframe_points]
            for p, (left, right) in zip(curve.keyframe_points, saved):
                p.handle_left_type = "FREE"
                p.handle_right_type = "FREE"
                p.handle_left = left
                p.handle_right = right


def painted_piece():
    root = add("Proposed • painted wooden runway", None)
    root.empty_display_size = 0.1
    edge = simple("Coaming • satin gold", (0.52, 0.247, 0.069), 0.74, 0.28)
    hull = simple("Hull • blue-white lacquer", (0.535, 0.697, 0.713), 0.18, 0.33)
    base = simple("Deck • indigo blue", (0.022, 0.049, 0.065), 0.31, 0.47)
    enamel = simple("Ivory • stencil", (0.763, 0.728, 0.573), 0.12, 0.36)
    ink = simple("Deck • panel groove", (0.006, 0.009, 0.012), 0.21, 0.55)
    amber = simple("Ivory • ochre edge", (0.71, 0.322, 0.041), 0.24, 0.32)

    # A tapered end, rounded heel and hand-painted runway bars echo the hero.
    half = [
        (0.137, -0.904),
        (0.16, -0.899),
        (0.182, -0.881),
        (0.19, -0.859),
        (0.19, 0.665),
        (0.179, 0.739),
        (0.138, 0.858),
        (0.119, 0.883),
        (0.092, 0.894),
    ]
    outline = half + [(-x, y) for x, y in half[::-1]]

    def layer(name, points, z, d, material, r=0.0015):
        obj = cutout(name, [points], d, [material, material])
        obj.location.z = z
        obj.parent = root
        if r:
            b = obj.modifiers.new("Rounded by hand", "BEVEL")
            b.width = r
            b.segments = 3
            b.harden_normals = True
            obj.modifiers.new("Weighted highlights", "WEIGHTED_NORMAL")
        return obj

    def slab(name, s, z, d, material, r):
        return layer(name, [(x * s, y * s) for x, y in outline], z, d, material, r)

    def bar(name, x, y, w, h, m, z=0.166, d=0.0016):
        ring = [
            (x - w / 2, y - h / 2),
            (x + w / 2, y - h / 2),
            (x + w / 2, y + h / 2),
            (x - w / 2, y + h / 2),
        ]
        return layer(name, ring, z, d, m, 0)

    slab("Underside • blue enamel", 0.956, 0, 0.022, base, 0.005)
    slab("Gold • foot", 0.975, 0.019, 0.014, edge, 0.004)
    slab("Ice • hand-carved core", 0.986, 0.029, 0.105, hull, 0.01)
    slab("Shoulder • lacquer", 0.997, 0.122, 0.017, ink, 0.004)
    slab("Gold • crown", 1.009, 0.138, 0.016, edge, 0.0034)
    slab("Runway • blue", 1.0, 0.153, 0.013, base, 0.0027)
    for sign in [-1, 1]:
        bar("Edge • ochre", 0.151 * sign, -0.045, 0.005, 1.52, amber)
        bar("Edge • ivory", 0.118 * sign, -0.012, 0.008, 1.48, enamel)
        bar("Threshold", 0, sign * 0.741 - 0.025, 0.245, 0.012, enamel)
        for i in range(4):
            for half in (-1, 1):
                bar("Stencil", half * (0.022 + i * 0.0255), sign * 0.659 - 0.025, 0.012, 0.095, enamel)
        for i in range(8):
            x = sign * 0.174
            y = -0.785 + i * 0.199
            ring = [(x + 0.0055 * cos(k * pi / 6), y + 0.0055 * sin(k * pi / 6)) for k in range(12)]
            layer("Inlaid pin", ring, 0.166, 0.0025, edge, 0.001)
    for i in range(-4, 5):
        bar("Broken centre", 0, i * 0.127 - 0.025, 0.013, 0.072, enamel)
    for i in range(-8, 9):
        bar("Plate seam", 0.0, i * 0.078 - 0.042, 0.352, 0.0016, ink, z=0.166, d=0.00035)
    # One matching enamel keeps the scale of the deck easy to read at a glance.
    # A small red band rhymes with the ship's funnel in the preceding close-up.
    charm = bpy.data.objects["West • ivory token"]
    small = charm.copy()
    small.animation_data_clear()
    small.name = "Airfield • raised enamel"
    bpy.context.scene.collection.objects.link(small)
    small.parent = root
    small.location = (0.0, -0.187, 0.186)
    small.scale = (0.365,) * 3
    small.rotation_euler = (0, 0, pi * 0.50)
    for part in charm.children:
        duplicate = part.copy()
        duplicate.parent = small
        bpy.context.scene.collection.objects.link(duplicate)
    red = simple("Funnel • vermilion detail", (0.68, 0.047, 0.012), 0.18, 0.324)
    for sign in (-1, 1):
        bar("Band • red lacquer", 0.135 * sign, -0.14, 0.026, 0.041, red, z=0.200, d=0.001)
    return root


def aircraft_turn():
    for side in [-1, 1]:
        o = bpy.data.objects["West • ivory token" if side < 0 else "East • ivory token"]
        hold = 2 if side == 1 else 0
        for f, x, y, h, angle, bank in [
            (68, 0.97, 0, 0.164, 0, 0.02),
            (75, 0.942, 0.104, 0.215, 51, 0.36),
            (81, 0.974, 0.265, 0.226, 104, 0.49),
            (89, 1.185, 0.433, 0.194, 166, 0.174),
            (100, 1.48, 0.472, 0.134, 181, 0.015),
            (121, 1.79, 0.482, 0.112, 183, 0.0),
        ]:
            key(o, "location", f + hold, (side * x, side * 0.97 * 0.137 - 0.186 + y, h))
            key(
                o,
                "rotation_euler",
                f + hold,
                (side * bank, 0.012, pi * (side > 0) + 0.137 - side * radians(angle)),
            )


def passage():
    o = bpy.data.objects["Convoy • pewter miniature"]
    # Match the angle of the preceding ship on entry. Turn the miniature as the atlas
    # comes into view so it travels along the line between the two planes.
    for f, angle in [
        (1, radians(-42)),
        (3, radians(-42)),
        (9, radians(-24)),
        (18, radians(5.5)),
        (25, 0.137),
    ]:
        key(o, "rotation_euler", f, (0.0, 0.0, angle))
    for f, d in [(67, 0.0), (81, 0.319), (105, 0.625), (126, 0.784)]:
        key(o, "location", f, (d, -0.186 + 0.137 * d, 0.003))


def descend():
    piece = painted_piece()
    for f, x, y, z, yaw, pitch, bank in [
        (74, -0.38, -0.09, 10.0, -25, 4, -13),
        (83, -0.286, -0.09, 5.46, -23, 3, -9),
        (90, -0.218, -0.12, 2.74, -19, 1.7, -6),
        (96, -0.125, -0.15, 0.898, -16, 1.5, -4),
        (100, -0.082, -0.17, 0.005, -15, 0, -1.2),
        (102, -0.077, -0.171, 0.012, -14.9, 0.37, 0.8),
        (105, -0.076, -0.172, 0.001, -14.8, 0, 0),
        (129, -0.074, -0.174, 0.001, -14.63, 0, 0),
    ]:
        key(piece, "location", f, (x, y, z))
        key(piece, "rotation_euler", f, (radians(pitch), radians(bank), radians(yaw)))
    rim = lamp("Cool • edge", (-0.885, -0.94, 0.331), (-0.16, -0.21, 0.08), 0, (0.61, 0.849, 1.0), 0.46)
    rim.data.shape = "RECTANGLE"
    rim.data.size_y = 0.24
    for frame, power in [(91, 0), (100, 3.2), (126, 4.3)]:
        key(rim.data, "energy", frame, power)
    keylight = lamp(
        "Gilded edge • proposal", (0.6, -0.76, 1.06), (-0.08, -0.16, 0), 0, (0.92, 0.806, 0.602), 0.82
    )
    keylight.data.shape = "RECTANGLE"
    keylight.data.size_y = 0.28
    for frame, power in [(83, 0.0), (96, 3.3), (102, 10.8), (126, 13.4)]:
        key(keylight.data, "energy", frame, power)


def close(sc, show_deck):
    cam = sc.camera
    data = cam.data
    ending = (
        [
            (92, 3.63, 31, 2, 2, 0.213, -0.535, 0.055, 0.211),
            (109, 2.57, 35, 1, 1, 0.302, -0.431, 0.091, 0.33),
            (127, 2.17, 39, 2, 0, 0.339, -0.414, 0.124, 0.43),
        ]
        if show_deck
        else [
            (92, 4.15, 30, 3, 2, 0.23, -0.793, 0, 0.231),
            (110, 3.55, 36, 4, 2, 0.55, -1.13, 0, 0.206),
            (127, 2.45, 44, 5, 1, 0.926, -1.415, 0.027, 0.321),
        ]
    )
    for f, width, angle, yaw, roll, x, y, z, stop in [
        (77, 4.166, 27.5, 2, 2, 0.036, -0.605, 0, 0.238),
        *ending,
    ]:
        inc = radians(angle)
        az = radians(yaw)
        distance = width * 51 / 24
        cam.location = (
            x + distance * sin(inc) * sin(az),
            y - distance * sin(inc) * cos(az),
            z + distance * cos(inc),
        )
        point(cam, (x, y, z), radians(roll))
        cam.keyframe_insert(data_path="location", frame=f)
        cam.keyframe_insert(data_path="rotation_euler", frame=f)
        key(data.dof, "focus_distance", f, distance + 0.31 * sin(inc) - 0.05)
        key(data.dof, "aperture_fstop", f, stop)


def warp(curve, anchors):
    """Retime the authored curves, keeping the handles in scene time.

    On an interval between markers this is an affine change of the
    time axis. Each cubic's outgoing and incoming handles are scaled
    with that particular interval. No object hierarchy is flattened.
    """

    def clock(t):
        j = next((i for i in range(1, len(anchors) - 1) if anchors[i][0] >= t), len(anchors) - 1)
        a, left = anchors[j - 1]
        b, right = anchors[j]
        return left + (t - a) * (right - left) / (b - a)

    points = curve.keyframe_points
    source = [(p.co.copy(), p.handle_left.copy(), p.handle_right.copy()) for p in points]
    times = [clock(p[0].x) for p in source]
    for i, p in enumerate(points):
        v, left, right = source[i]
        a, b = times[i], v.x
        p.handle_left_type = p.handle_right_type = "FREE"
        if i:
            left.x = a + (left.x - b) * (a - times[i - 1]) / (b - source[i - 1][0].x)
        else:
            left.x = clock(left.x)
        if i + 1 < len(source):
            right.x = a + (right.x - b) * (times[i + 1] - a) / (source[i + 1][0].x - b)
        else:
            right.x = clock(right.x)
        p.co.x = a
        p.handle_left = left
        p.handle_right = right
    curve.update()


def score(sc):
    turn = sc.get("beat_turn", 68)
    ship = sc.get("beat_sailing", 81)
    contact = sc.get("beat_touch", 100)
    end = sc.frame_end
    if not (1 < turn < ship < contact < end):
        raise ValueError("Check chart turn, continuing ship and airfield contact times")
    for action in bpy.data.actions:
        # Let the two planes complete their turn before the runway arrives.
        # The ship continues throughout the second phrase.
        if "ivory token" in action.name:
            knots = [
                (1, 1),
                (68, turn),
                (89, ship + 5),
                (100, ship + (contact - ship) * 0.52),
                (126, end),
            ]
        elif "pewter miniature" in action.name:
            knots = [(1, 1), (67, turn), (81, ship), (105, contact), (126, end)]
        else:
            knots = [(1, 1), (67, turn), (77, ship), (89, contact - 21), (100, contact), (126, end)]
        for curve in action.fcurves:
            warp(curve, knots)
    sc.frame_set(1)


def build(shot_id):
    original("chart")
    sc = bpy.context.scene
    if sc.frame_end <= 66:
        return
    protect_earlier_keys()
    passage()
    show_deck = shot_id != "away"
    if shot_id != "hold":
        aircraft_turn()
    if show_deck:
        descend()
    close(sc, show_deck)
    if "beat_turn" in sc:
        score(sc)
