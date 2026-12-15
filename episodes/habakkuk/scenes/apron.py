"""The turning circle, workers and equipment on the speculative deck.

Props are original civilian period studies. Main and background aircraft share
geometry but have different paint, pose and animation.
"""

from math import radians, pi
from random import Random

import bpy
from airliner import build_airliner
from crew import build_person
from portage import build_tug, build_cart, build_cargo
from scenic import Batch, linear


def place(root, x, y, z, heading=0):
    root.location = (x, y, z)
    root.rotation_euler.z = radians(heading)
    return root


def turn_props(aircraft, clock=0.0, speed=1.0):
    scene = bpy.context.scene
    for item in aircraft.children:
        if " • Prop " not in item.name:
            continue
        first = item.name.endswith("L")
        rate = 2.0 * pi * (10.39 if first else 9.73) * speed
        item.cycles.motion_steps = 4
        for f in (-2, scene.frame_end + 3):
            item.rotation_euler.y = (0.34 if first else 0) + rate * ((f - 1) / scene.render.fps + clock)
            item.keyframe_insert("rotation_euler", index=1, frame=f)
        linear(item)


def paint(root, accent, band, tint):
    # Material overrides are per machine. The tinted metal still reflects
    # the same sky and the navigation lenses retain their own colours.
    paints = {"Transport • Oxide vermilion": accent, "Transport • Petrol enamel": band}
    for obj in root.children:
        obj.color = (*tint, 1.0)
        for slot in obj.material_slots:
            if slot.material and slot.material.name in paints:
                replacement = paints[slot.material.name]
                slot.link = "OBJECT"
                slot.material = replacement


def parked(original, name, turn):
    root = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(root)
    for item in original.children:
        new = item.copy()
        new.name = name + " • " + item.name.split(" • ")[-1]
        bpy.context.scene.collection.objects.link(new)
        new.parent = root
        if " • Prop " in item.name:
            # Different resting angles. Mesh data stay linked.
            new.rotation_euler.y += turn if " R" in item.name else -1.63 * turn
    return root


def equipment(p, z):
    for i, (x, y, yaw) in enumerate(
        [(32.2, -200, 5), (-40.1, -100, -22), (-39.4, 136, 12), (41.35, 105, -11)]
    ):
        tug = place(build_tug("Field tractor " + str(i + 1)), x, y, z, yaw)
        if i in [0, 2]:
            c = build_cart("Canvas bags " + str(i + 1))
            c.parent = tug
            c.location = (0, -3.20, 0)
    for i, (x, y, yaw) in enumerate(
        [
            (39.34, -208, -9),
            (40.2, -204.7, -23),
            (-37.84, -238, -81),
            (-35.5, -242, 9),
            (-39.0, -134, 14),
            (-38.6, -152.67, -41),
            (29.31, -134.52, 84),
            (28.62, -136.17, 96),
            (-39.0, 88.0, 19),
            (39.4, 93, -64),
            (32.0, 94.0, 0),
            (39.1, -53.8, 7),
        ]
    ):
        place(build_cargo("Canvas and timber " + str(i + 1)), x, y, z, yaw)

    # Small ground features in irregular groups. Keep large areas of the runway empty.
    b = Batch()
    rnd = Random(993)
    for q in [-1, 1]:
        for y in [-268, -174, -164, -86, -78, -71, 123, 127, 128, 155, 202, 212]:
            if rnd.random() < 0.23:
                continue
            for j in range(rnd.randint(2, 5)):
                x = q * (42.71 + (0.55 if j % 2 else -0.16))
                t = y + 0.62 * (j // 2)
                radius = 0.288
                b.rod(
                    (x, t, 0), (x, t, 0.856), radius, p["red" if rnd.random() < 0.21 else "lead0"], n=14
                )
                for h in [0.021, 0.305, 0.59, 0.844]:
                    b.rod((x, t, h - 0.014), (x, t, h + 0.014), radius + 0.017, p["edge"], n=14)
            for i in range(2):
                x = q * (40.8 + i * 0.873)
                b.box((x, y + 0.36, 0.317), (0.83, 1.46, 0.63), p["wood"])
                for dy in [-0.56, 0.56]:
                    b.box((x, y + 0.36 + dy, 0.329), (0.896, 0.10, 0.667), p["lead0"])
    obj = b.obj("Service stacks | winter storage", 0.015)
    obj.location.z = z


def figures(z, clock):
    marks = [
        # x, y, heading, pose, wardrobe
        (-19.0, -207.0, -131, "signal", 0),
        (-19.9, -210.4, -93, "stand", 2),
        # Keep the wingtip visible. One blue-coated signaler beyond the
        # wing and one oilskin-clad fitter crossing on the camera side.
        (17.66, -220.14, 68, "guide", 3),
        (38.1, -132.2, 34, "walk", 5),
        (18.1, -225.95, -28, "carry", 1),
        (32.1, -197.8, 151, "stand", 0),
        (31.0, -198.0, -70, "stand", 4),
        (37.3, -206.6, -93, "walk", 2),
        (-33.1, -241.0, 98, "stand", 5),
        (-33.8, -242.0, 14, "stand", 0),
        (-29.2, -160.0, -125, "walk", 2),
        (-32.5, -138.0, -15, "stand", 1),
        (26.6, -101.0, 45, "walk", 5),
        (35.26, -111.0, 148, "stand", 0),
        (23.4, -20.0, 11, "walk", 3),
        (37.0, 3.0, 159, "stand", 1),
        (-31.0, 53.0, 39, "walk", 2),
        (-32.4, 54.0, 39, "walk", 3),
        (-37.6, -150.7, -14, "stand", 0),
        (-36.5, -151, 87, "stand", 1),
        (28.94, -132.6, 103, "stand", 4),
        (28.01, -134.1, 76, "walk", 2),
        (35.8, -202.64, -18, "carry", 2),
        (-33.91, -235.8, 115, "stand", 4),
        (-35.3, 133.0, 107, "stand", 4),
        (34.3, 114.0, -15, "walk", 0),
    ]
    # The close-up is posed at a common time. Walkers on the wide
    # approach follow the same path continuously across the cut.
    offset = round((clock - 2.25) * 24)
    rnd = Random(224)
    for i, (x, y, h, pose, variant) in enumerate(marks):
        phase = rnd.random()
        if pose == "carry":
            # Transfer on the first frame. Clear the passing boot on the next step.
            phase = 0.552
        elif pose == "guide":
            phase = 0.892
        person = build_person("Apron worker %02d" % (i + 1), variant, pose, phase=phase, offset=offset)
        place(person, x, y, z, h)


def ground_haze(clock, z):
    """Cold exhaust just after starting. Loose wisps cross under the wing."""
    from scenic import Shader

    sc = bpy.context.scene
    for side in [-1, 1]:
        g = Shader("Apron | condensation " + ("east" if side > 0 else "west"))
        g.t.links.remove(g.out.inputs["Surface"].links[0])
        flow = g.node("Value")
        for n in (0, sc.frame_end + 1):
            flow.outputs[0].default_value = (n - 1) / sc.render.fps + clock
            flow.outputs[0].keyframe_insert("default_value", frame=n)
        for curve in g.t.animation_data.action.fcurves:
            for pt in curve.keyframe_points:
                pt.interpolation = "LINEAR"
        now = flow.outputs[0]
        source = (4.334 * side, -213.572, z + 1.875)
        x, y, h = g.xyz(g.vec("SUBTRACT", g.pos(), source))
        down = g.mul(y, -1.0)
        travel = g.add(y, g.mul(now, 5.71 if side > 0 else 6.25))
        p = g.combine(g.mul(x, 1.22), g.mul(travel, 0.721), g.mul(h, 1.26))
        wake = g.noise(p, 1.128, 4.1, 0.57, 0.75)
        cloud = g.noise(p, 0.453, 3.22, 0.46, 0.36)
        # The expanding stream is carried aft and drifts across the deck.
        swirl = g.mul(g.sub(cloud, 0.46), g.mn(g.mul(down, 0.617), 3.11))
        v = g.sub(h, g.add(g.mul(y, 0.059), g.mul(swirl, 0.714)))
        drift = g.add(g.mul(y, 0.085), g.mul(swirl, 0.776))
        u = g.sub(x, drift)
        k = g.add(0.134, g.mul(down, 0.129))
        rr = g.add(g.mul(u, u), g.mul(v, v))
        bell = g.range(g.math("DIVIDE", rr, g.add(g.mul(k, k), 0.017)), 0.047, 1.0, 1.0, 0.0)
        spread = g.range(down, 0.27, 12.56, 1.0, 0.0)
        amount = g.mul(g.mul(g.range(down, -0.05, 0.257), bell), g.mul(spread, spread))
        shape = g.range(g.add(g.mul(wake, 0.68), g.mul(cloud, 0.32)), 0.386, 0.647, 0.02, 1.0)
        dx = g.range(g.ab(x), 2.14, 3.05, 1.0, 0.0)
        limit = g.mul(dx, g.range(g.ab(h), 1.34, 1.726, 1.0, 0.0))
        fog = g.node("VolumeScatter")
        g.feed(fog, "Density", g.mul(g.mul(limit, amount), g.mul(shape, 0.356)))
        g.feed(fog, "Anisotropy", 0.23)
        g.feed(fog, "Color", (0.796, 0.866, 0.987))
        g.feed(g.out, "Volume", fog.outputs[0])
        m = g.finish()
        m.cycles.volume_sampling = "DISTANCE"
        m.cycles.volume_step_rate = 0.62
        b = Batch()
        b.box((source[0], source[1] - 6.35, source[2]), (6.2, 13.01, 3.51), m)
        b.obj("Low condensation | " + str(side))


def populate(p, z, clock=0.0, workers=True):
    lead = place(build_airliner("Dawn transport", occupied=True), 0.0, -217.0, z)
    hangar = place(build_airliner("Blue tail"), -33.11, -143.5, z, -86.0)
    # A mix of faded and recently polished transports on the same apron.
    # Vary the parking angles inside the shoulders and leave the two service
    # groups beside the near pair of aircraft in the clear.
    for i, (x, y, angle, edge, band, tint, turn) in enumerate(
        [
            (33.6, -128.0, 104.0, "gold", "gold", (0.63, 0.61, 0.56), 0.33),
            (-33.69, -5.44, -57.0, "lead0", "white", (0.83, 0.88, 0.89), 1.22),
            (-33.60, 33.1, -98.0, "white", "red", (0.56, 0.59, 0.59), 0.74),
            (33.65, 156.0, 68.0, "red", "white", (0.90, 0.86, 0.78), -0.45),
        ]
    ):
        plane = parked(hangar, f"Parking {i + 1:02d}", turn)
        paint(plane, p[edge], p[band], tint)
        place(plane, x, y, z, angle)
    # This machine is also visible behind the lead during the reveal.
    paint(hangar, p["white"], p["lead0"], (0.76, 0.81, 0.84))
    turn_props(lead, clock)
    equipment(p, z)
    if workers:
        figures(z, clock)
        ground_haze(clock, z)
    return lead
