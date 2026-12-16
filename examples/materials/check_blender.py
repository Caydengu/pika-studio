"""Check a declared planar sample against Blender's own pinhole. No frame, render or scene build."""

import json
import math
from pathlib import Path
import sys

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Euler, Matrix, Vector
import numpy as np


def check(doc, report):
    scene = bpy.context.scene
    c = doc["camera"]
    data = bpy.data.cameras.new("Unlinked sampling test")
    cam = bpy.data.objects.new("Sampling check", data)
    try:
        data.sensor_fit = "VERTICAL"
        data.sensor_height = c["height_mm"]
        data.lens = c["lens_mm"]
        origin = Vector(c["eye"])
        view = (Vector(c["aim"]) - origin).to_track_quat("-Z", "Y")
        roll = Euler((0, 0, math.radians(c["roll_deg"]))).to_quaternion()
        cam.matrix_world = Matrix.Translation(origin) @ (view @ roll).to_matrix().to_4x4()

        def pixels(p):
            x, y, z = world_to_camera_view(scene, cam, p)
            if z <= 0:
                raise ValueError("Point behind the camera")
            return np.array([x, 1 - y]) * [scene.render.resolution_x, scene.render.resolution_y]

        count = 0
        errors = []
        for spot, sample in zip(doc["samples"], report["samples"], strict=True):
            point = Vector(spot["point"])
            for mode in ("source", "master"):
                row = sample[mode]
                scene.render.resolution_x, scene.render.resolution_y = row["size"]
                centre = pixels(point)
                np.testing.assert_allclose(centre, row["at_px"], atol=0.02)
                diffs = []
                for axis in ("u", "v"):
                    # A 10 cm chord limits cancellation in Blender's single-precision world coordinates.
                    d = Vector(doc[axis]) * 0.05
                    diffs.append((pixels(point + d) - pixels(point - d)) / 0.1)
                jac = np.stack(diffs, axis=1)
                lengths = np.linalg.norm(jac, axis=0)
                np.testing.assert_allclose(lengths, row["pixels_per_m"], rtol=0.001)
                scale = np.linalg.svd(jac / report["density"], compute_uv=False)
                np.testing.assert_allclose(
                    scale, [row["max_px_per_texel"], row["min_px_per_texel"]], rtol=0.001
                )
                errors.append(max(abs(centre - np.asarray(row["at_px"]))))
                count += 1
        print(f"{count} projections · maximum centre difference {max(errors):.6f} px")
    finally:
        bpy.data.objects.remove(cam)
        bpy.data.cameras.remove(data)


if __name__ == "__main__":
    probe, measure = (json.loads(Path(p).read_text()) for p in sys.argv[sys.argv.index("--") + 1 :])
    check(probe, measure)
