"""Sensitivity study using the existing fit, synthetic heights and no Blender launch."""

import ast
import json
import math
from types import SimpleNamespace

import numpy as np

from episodes.habakkuk.scenes.swell import motion
from studio.project import ROOT, digest
from .scaled import dimensions


def study():
    # Read the four published scales without loading a renderer or the shot's bpy module.
    path = ROOT / "episodes/habakkuk/scenes/flight.py"
    tree = ast.parse(path.read_text())
    crossing = next(
        node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "_crossing"
    )
    loop = next(node for node in crossing.body if isinstance(node, ast.For))
    scales = [v[-1] for v in ast.literal_eval(loop.iter.args[0])]
    errors = []
    response = []

    def estimate(length, beam, angle, fn):
        pts, fit = motion._footprint(length, beam)
        a = math.radians(angle)
        c, s = math.cos(a), math.sin(a)
        world = pts @ np.array([[c, s], [-s, c]])
        levels = fn(world[:, 0], world[:, 1])
        return fit @ levels

    def curved(x, y):
        return np.cos(2 * np.pi * y / 110)

    base = estimate(110, 15, 0, curved)
    for size in scales:
        dummy = SimpleNamespace(
            scale=(size,) * 3,
            delta_scale=(1,) * 3,
            delta_location=(0,) * 3,
            delta_rotation_euler=(0,) * 3,
            rotation_mode="XYZ",
            parent=None,
            constraints=[],
            animation_data=None,
        )
        dims = dimensions(dummy, 110, 15)
        response.append(estimate(*dims, 0, curved)[0])
        for angle in (0, 39, 90, 179):
            a = math.radians(angle)
            c, s = math.cos(a), math.sin(a)
            for gx, gy in [(0, 0), (0.012, -0.028), (-0.03, 0.03)]:
                raw = estimate(*dims, angle, lambda x, y: 2.4 + gx * x + gy * y)
                expected = [2.4, -s * gx + c * gy, -c * gx - s * gy]
                errors.append(float(np.max(np.abs(raw - expected))))
    return dict(
        scene_sha256=digest(path),
        scales=scales,
        plane_cases=len(errors),
        max_plane_error=max(errors),
        unscaled_metres=float(base[0]),
        heave_metres=[float(x) for x in response],
        rendered_frames=0,
    )


if __name__ == "__main__":
    print(json.dumps(study(), indent=2))
