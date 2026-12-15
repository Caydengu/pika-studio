"""A longer take of the measuring pass. Join after local frame 114.

The carrier and light are from the source take. Keep the original seconds
per metre and the same wave epoch, even if the edit only needs one second.
"""

from math import pi, radians, sin

import bpy
from scenic import V, dolly

import ocean


def build(shot):
    if shot != "afterspan":
        raise ValueError(shot)
    sc = bpy.context.scene
    # Preserve the timestamp of the parent pass on the original source clock.
    old = sc["start_in_master"]
    sc["start_in_master"] = 584
    try:
        ocean.proposal(sc, "long")
    finally:
        sc["start_in_master"] = old
    # The existing camera spans the longer take. Replace it with one whose
    # centre, lens, bank and velocity agree with the original at the join.
    original = sc.camera
    path, target, bank = [], [], []
    for i in range(sc.frame_end):
        t = i / 113
        arc = sin(pi * t)
        path.append(V((-139, -496, 514)) + V((-21, 51, 10)) * t + V((1.25, -1.9, -1.45)) * arc)
        target.append(V((0, -73, 3)) + V((2, 12, -1)) * t + V((0.21, 1.88, -0.58)) * arc)
        bank.append(radians(0.5 - 2.2 * t + 0.54 * arc))
    dolly("Extended crossing", path, target, 26.17, 5.6, bank=bank, offset=(-0.0102, -0.112))
    bpy.data.objects.remove(original, do_unlink=True)
