"""Blender-only process for studio.motion_samples. The scene is never saved."""

from hashlib import sha256
import json
from pathlib import Path
import sys
import tempfile

import numpy as np


def measure(render, reference):
    """Measure RGB errors in eight-bit code values. Report a small area as well as a frame mean."""
    if render.shape != reference.shape or render.ndim != 3 or render.shape[2] != 3:
        raise ValueError("Different frame sizes")
    diff = np.abs(render.astype(np.int16) - reference.astype(np.int16))
    h, w = diff.shape[:2]
    # _png reads from the lower left. Report tile coordinates from the top.
    y, x = np.arange(0, h, 32), np.arange(0, w, 32)
    areas = np.minimum(32, h - y)[:, None] * np.minimum(32, w - x)[None, :]
    tiles = np.add.reduceat(np.add.reduceat(diff[::-1].sum(axis=2), y, axis=0), x, axis=1) / (3 * areas)
    j, i = np.unravel_index(tiles.argmax(), tiles.shape)
    peak = diff.max(axis=2)
    return dict(
        changed_pixels=int(np.count_nonzero(peak)),
        over_two=int(np.count_nonzero(peak > 2)),
        over_eight=int(np.count_nonzero(peak > 8)),
        mean_absolute=float(diff.mean()),
        p99=float(np.percentile(diff, 99)),
        maximum=int(diff.max()),
        worst_tile_mean=float(tiles[j, i]),
        worst_tile_xy=[int(x[i]), int(y[j])] if diff.max() else None,
        rgb_sha256=sha256(render[::-1].astype(np.uint8).tobytes()).hexdigest(),
    )


def main():
    import bpy

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from blender import graphics
    from scene_delivery import _verify_structure, _png

    sep = sys.argv.index("--")
    if "--disable-autoexec" not in sys.argv[:sep]:
        raise ValueError("Start Blender with --disable-autoexec")
    job = json.loads(Path(sys.argv[sep + 1]).read_text())
    bpy.ops.wm.open_mainfile(filepath=job["scene"], load_ui=True, use_scripts=False)
    scene = bpy.context.scene
    initial = _verify_structure(scene)
    if (
        initial["shot"] != job["shot"]
        or scene.render.fps != job["fps"]
        or initial["input_digest"] != job["motion_recipe_sha256"]
    ):
        raise ValueError("Wrong motion scene or clock")
    backend = graphics(scene, job["device"])
    # Match the live driver's proof settings, keeping the packed camera,
    # lighting, shutter, seed and animated scene intact.
    scene.render.resolution_x, scene.render.resolution_y = job["size"]
    cyc = scene.cycles
    cyc.samples = job["samples"]
    cyc.adaptive_threshold = 0.008 if cyc.samples >= 96 else 0.018
    cyc.adaptive_min_samples = min(cyc.samples, 24 if cyc.samples >= 96 else 12)
    rows = []
    first_seeks = {}
    with tempfile.TemporaryDirectory(prefix="pika-rgb-") as work:
        for i, frame in enumerate(job["order"]):
            path = Path(job["stage"]) / f"{frame:04d}.png"
            snap = Path(work) / f"{i}.png"
            scene.frame_set(frame)
            scene.render.filepath = str(snap)
            bpy.ops.render.render(write_still=True)
            rgb = _png(snap)
            result = measure(rgb, _png(path))
            if frame in first_seeks:
                result["repeat"] = measure(rgb, _png(first_seeks[frame]))
            else:
                first_seeks[frame] = snap
            print(
                f"PIKA SEEK {frame} · mean {result['mean_absolute']:.5f} · p99 {result['p99']:.2f}",
                flush=True,
            )
            rows.append(
                dict(frame=frame, reference_sha256=sha256(path.read_bytes()).hexdigest(), **result)
            )
    data = dict(device=backend, blender=bpy.app.version_string, frames=rows)
    Path(job["report"]).write_text(json.dumps(data))


if __name__ == "__main__":
    main()
