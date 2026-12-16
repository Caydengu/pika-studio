"""Blender 4.2 data-API check for unlinked empties. No scene import, image or file output."""

from pathlib import Path
import sys

import bpy
import numpy as np

parent = Path(__file__).resolve().parent
sys.path[:0] = [str(parent), str(parent.parents[1] / "episodes/habakkuk/scenes")]
from scaled import couple  # noqa: E402
from swell.motion import _footprint  # noqa: E402


class AnalyticSurface:
    def probe(self, time, points):
        return np.cos(2 * np.pi * points[..., 1] / 110)


def handler(*args):
    pass


def check():
    controls = []
    mesh = bpy.data.meshes.new("Coordinate reference")
    sea = bpy.data.objects.new("Unlinked surface", mesh)
    handler.swell = (sea, AnalyticSurface(), 0)
    bpy.app.handlers.frame_change_pre.append(handler)
    expected = []
    try:
        # Intentionally repeat a scale with a different one in between.
        for i, size in enumerate([0.835, 1.085, 0.835, 1.0]):
            root = bpy.data.objects.new(f"Control {i}", None)
            controls.append(root)
            root.scale = (size,) * 3
            points, fit = _footprint(110 * root.scale.y, 15 * root.scale.x)
            expected.append(float(0.95 * (fit @ handler.swell[1].probe(0, points))[0]))
        # A transform can change the basis before the dependency graph updates.
        sea.location.z = 2
        try:
            couple(sea, controls, length=110, beam=15, first=1, last=24)
        except ValueError as err:
            assert "sea" in str(err)
        else:
            raise AssertionError("Transformed sea passed a world-space probe")
        sea.location.z = 0
        keys, response = couple(sea, controls, length=110, beam=15, first=1, last=24)
        np.testing.assert_allclose(response[:, :, 0], np.tile(expected, (len(keys), 1)), atol=1e-10)
        for item, z in zip(controls, expected, strict=True):
            curve = item.animation_data.action.fcurves.find("location", index=2)
            np.testing.assert_allclose([curve.evaluate(int(k)) for k in keys], z, atol=1e-6)
        print("Four controls matched", len(keys), "keys per control")
    finally:
        bpy.app.handlers.frame_change_pre.remove(handler)
        for root in controls:
            bpy.data.objects.remove(root)
        bpy.data.objects.remove(sea)
        bpy.data.meshes.remove(mesh)


if __name__ == "__main__":
    check()
