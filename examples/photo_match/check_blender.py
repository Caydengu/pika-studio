"""Check solved pinholes with Blender's own projection. No rendering or saving."""

import json
import math
from pathlib import Path
import sys

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Matrix, Vector


def install(scene, report):
    """Add a camera to an empty working scene and set its resolution and active gate."""
    if report["schema"] != "pika-photo-pose-v1" or report["status"] != "pass":
        raise ValueError("Use a passing camera report")
    c = report["camera"]
    r = scene.render
    r.resolution_x, r.resolution_y = c["size_px"]
    r.resolution_percentage = 100
    r.pixel_aspect_x, r.pixel_aspect_y = c["pixel_aspect"]
    r.use_border = False
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1
    lens = bpy.data.cameras.new("Matched")
    lens.type = c["type"]
    lens.sensor_fit = c["sensor_fit"]
    lens.sensor_width = c["gate_mm"][0]
    lens.lens = c["lens_mm"]
    lens.shift_x, lens.shift_y = c["shift"]
    depths = [q["depth_m"] for q in report["residuals"]]
    lens.clip_start, lens.clip_end = min(depths) / 2, max(depths) * 2
    obj = bpy.data.objects.new("Matched", lens)
    scene.collection.objects.link(obj)
    obj.matrix_world = Matrix(c["world"])
    scene.camera = obj
    return obj


def check(report):
    scene = bpy.data.scenes.new("Calibration check")
    camera = install(scene, report)
    # Read the evaluated transform after Blender decomposes the assigned matrix.
    scene.view_layers[0].update()
    pose = report["camera"]
    if camera.matrix_world.translation != Vector(pose["position"]):
        raise ValueError("Camera position and world matrix disagree")
    basis = camera.matrix_world.to_3x3().normalized()
    axis_error = max(abs(basis[i][j] - pose["world"][i][j]) for i in range(3) for j in range(3))
    if not axis_error < 1e-5:
        raise ValueError("Check evaluated camera axes")
    w, h = report["size_px"]
    errors = []
    for point in report["residuals"]:
        p = world_to_camera_view(scene, camera, Vector(point["world_m"]))
        if not (camera.data.clip_start < p.z < camera.data.clip_end):
            raise ValueError(f"Control {point['id']} outside clip range")
        error = math.dist([p.x * w, (1 - p.y) * h], point["ideal_px"])
        if not error < 0.01:
            raise ValueError(f"Control {point['id']} differs by {error:g} px")
        errors.append(error)
    return dict(
        blender=bpy.app.version_string,
        controls=len(errors),
        max_ideal_error_px=max(errors),
        max_axis_element_error=axis_error,
    )


if __name__ == "__main__":
    inputs = sys.argv[sys.argv.index("--") + 1 :]
    if not inputs:
        raise ValueError("Supply one or more camera reports")
    for path in inputs:
        stats = check(json.loads(Path(path).read_text(encoding="utf-8")))
        print("CHECK", json.dumps(stats))
