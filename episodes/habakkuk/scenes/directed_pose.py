"""Upper-body acting pass for the two figures beside the chocked luggage cart."""

import itertools
from math import cos, sin, sqrt, tau

import crew
from crew import X, Y, Z
from mathutils import Quaternion, Vector

_ARM = Vector((0, 0, -0.316))
_GRIP = Vector((0, 0.003, -0.394))
_EAR = Vector((-0.144, 0, 0.006))


def _carry(i):
    p = crew._carry(i, 0.552, crew.SIZES[1], 1)
    a = tau * (i / 28 + 0.552)
    hip, coat = p["Coat"]
    twist = Quaternion(Z, 0.093 * cos(a - 0.41))
    # Take the weight just after heel strike. Keep the eyes up during the glance.
    delta = (
        twist
        @ Quaternion(Y, 0.024 + 0.023 * sin(a - 0.62))
        @ Quaternion(X, -0.113 - 0.037 * cos(2 * a - 1.34))
    )
    p["Coat"] = hip, delta @ coat
    neck, head = p["Head"]
    p["Head"] = hip + delta @ (neck - hip), Quaternion(X, -0.035) @ head
    for side in (-1, 1):
        sleeve, cuff = f"Sleeve{side}", f"Cuff{side}"
        shoulder, upper = p[sleeve]
        shoulder = hip + delta @ (shoulder - hip)
        fore = p[cuff][1]
        if side < 0:
            upper = twist @ upper
        else:
            upper = Quaternion(X, -0.075 + 0.059 * cos(a - 0.61)) @ upper
            fore = Quaternion(X, -0.033 + 0.05 * cos(a - 0.76)) @ fore
        p[sleeve] = shoulder, upper
        p[cuff] = shoulder + upper @ _ARM, fore

    # Let the canvas follow the grip through a slightly asymmetric arc.
    elbow, fore = p["Cuff1"]
    tilt = 0.129 * cos(a - 1.045) - 0.032 * cos(2 * a - 1.26)
    p["Tool bag"] = elbow + fore @ _GRIP, p["Tool bag"][1] @ Quaternion(X, tilt)
    return p


def _guide(i):
    p = crew._guide(i, 0.892, crew.SIZES[3], 3)
    # Same cue and delayed wrist beats as crew._guide.
    u = (i / 64 + 0.892 - 0.75) % 1
    reach = crew._smooth((u - 0.015) / 0.428) - crew._smooth((u - 0.516) / 0.418)
    wrist = crew._smooth((u - 0.054) / 0.419) - crew._smooth((u - 0.558) / 0.417)
    hip, coat = p["Coat"]
    delta = (
        Quaternion(Z, 0.07 + 0.13 * reach) @ Quaternion(Y, -0.071 * reach) @ Quaternion(X, 0.027 * reach)
    )
    p["Coat"] = hip, delta @ coat
    # Tilt into the listening hand. Solve the elbow again from the glove.
    neck, head = p["Head"]
    neck, head = hip + delta @ (neck - hip), delta @ head
    pivot = neck - head @ (0.144 * Z)
    tilt = Quaternion(Y, -0.175)
    neck, head = pivot + tilt @ (neck - pivot), tilt @ head
    p["Head"] = neck, head
    shoulder = hip + delta @ (p["Sleeve-1"][0] - hip)
    hand = neck + head @ _EAR
    arm = hand - shoulder
    axis = arm.normalized()
    pole = delta @ (p["Cuff-1"][0] - p["Sleeve-1"][0])
    bend = Quaternion(axis, 0.43) @ (pole - axis * axis.dot(pole)).normalized()
    run = (0.316**2 - 0.391**2 + arm.length_squared) / (2 * arm.length)
    elbow = shoulder + axis * run + bend * sqrt(0.316**2 - run**2)
    p["Sleeve-1"] = shoulder, (-Z).rotation_difference(elbow - shoulder)
    p["Cuff-1"] = elbow, (-Z).rotation_difference(hand - elbow)

    # Open the right elbow across the two lines of sight.
    shoulder, upper = p["Sleeve1"]
    shoulder = hip + delta @ (shoulder - hip)
    upper = Quaternion(Z, 0.165 - 0.055 * reach) @ Quaternion(Y, -0.123 + 0.613 * reach) @ upper
    fore = (
        Quaternion(Y, -0.165 + 0.76 * wrist)
        @ Quaternion(X, 0.068 - 0.179 * wrist + 0.33 * (1 - wrist) ** 2)
        @ p["Cuff1"][1]
    )
    p["Sleeve1"] = shoulder, upper
    p["Cuff1"] = shoulder + upper @ _ARM, fore
    return p


def refine(scene):
    """Run after deck_life.refine on the two opening sets. Preserve key times and cycle offsets."""
    for name, pose in (("Apron worker 03", _guide), ("Apron worker 05", _carry)):
        root = scene.objects[name]
        scale = crew.SIZES[root["wardrobe"]]
        poses = [pose(i) for i in range(root["cycle_frames"] + 1)]
        for label in poses[0]:
            if label.startswith(("Thigh", "Calf", "Boot")):
                continue
            ob = scene.objects[f"{name} • {label}"]
            action = ob.animation_data.action
            samples = [(p[label][0] * scale, p[label][1]) for p in poses]
            for (_, prev), (_, q) in itertools.pairwise(samples):
                if prev.dot(q) < 0:
                    q.negate()
            for curve in action.fcurves:
                prop = 0 if curve.data_path == "location" else 1
                for key, sample in zip(curve.keyframe_points, samples, strict=True):
                    key.co.y = sample[prop][curve.array_index]
                curve.update()
            action.update_tag()
