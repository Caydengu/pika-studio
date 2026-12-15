"""Blender-only entry point. Run via the studio render command."""

import hashlib
import importlib
import json
from pathlib import Path
import sys
import time
import bpy


def graphics(scene, choice):
    prefs = bpy.context.preferences.addons["cycles"].preferences
    backends = ("OPTIX", "CUDA", "METAL", "HIP", "ONEAPI") if choice == "auto" else (choice.upper(),)
    for backend in backends:
        if backend == "CPU":
            break
        try:
            prefs.compute_device_type = backend
            prefs.refresh_devices()
        except (TypeError, RuntimeError):
            continue
        if any(d.type == backend for d in prefs.devices):
            for d in prefs.devices:
                d.use = d.type == backend
            scene.cycles.device = "GPU"
            scene.cycles.denoiser = "OPTIX" if backend == "OPTIX" else "OPENIMAGEDENOISE"
            if hasattr(scene.cycles, "denoising_use_gpu"):
                scene.cycles.denoising_use_gpu = True
            return backend
    if choice not in {"auto", "cpu"}:
        raise RuntimeError(f"Requested compute device unavailable: {choice}")
    scene.cycles.device = "CPU"
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    return "CPU"


def prepare(recipe, device):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    sh = recipe["shot"]
    scene.name = sh["id"]
    scene.render.engine = "CYCLES"
    scene.render.resolution_x, scene.render.resolution_y = recipe["size"]
    scene.render.resolution_percentage = 100
    scene.render.fps = recipe["fps"]
    scene.render.fps_base = 1.0
    scene.render.use_persistent_data = True
    scene.render.use_motion_blur = True
    scene.render.motion_blur_shutter = 0.46
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.color_depth = "8"
    scene.render.image_settings.compression = 14
    scene.render.film_transparent = False
    scene.render.dither_intensity = 0.85
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    cyc = scene.cycles
    cyc.use_denoising = True
    cyc.samples = recipe["samples"]
    cyc.use_adaptive_sampling = True
    # Keep sparse sky samples in proofs. Production keeps more samples
    # before convergence so moving highlights and clouds stay stable.
    cyc.adaptive_threshold = 0.008 if cyc.samples >= 96 else 0.018
    cyc.adaptive_min_samples = min(cyc.samples, 24 if cyc.samples >= 96 else 12)
    cyc.max_bounces = 10
    cyc.diffuse_bounces = 2
    cyc.glossy_bounces = 4
    cyc.transmission_bounces = 8
    cyc.transparent_max_bounces = 10
    cyc.volume_bounces = 1
    cyc.sample_clamp_indirect = 4.5
    cyc.seed = 1943
    scene.frame_start = 1
    scene.frame_end = sh["end"] - sh["start"]
    scene.frame_set(1)
    scene["presentation"] = sh["kind"]
    scene["purpose"] = sh["purpose"]
    scene["start_in_master"] = sh["start"]
    for name, local in recipe.get("beats", {}).items():
        scene["beat_" + name] = local
    scene["timebase"] = f"{recipe['fps']} fps, editorial frame zero equals Blender frame one"
    return scene, graphics(scene, device)


def project(sc, locators):
    """Project the requested world points through this evaluated camera at shutter centre."""
    from bpy_extras.object_utils import world_to_camera_view
    from mathutils import Vector

    graph = bpy.context.evaluated_depsgraph_get()
    camera = sc.camera.evaluated_get(graph)
    result = {}
    for name, pos in locators.items():
        u, v, depth = world_to_camera_view(sc, camera, Vector(pos))
        result[name] = [u, 1.0 - v, depth]
    return result


def save_projection(dest, shot, frame, marks):
    with dest.open("rb") as src:
        digest = hashlib.sha256(src.read()).hexdigest()
    info = dict(frame=frame, shot=shot["id"], points=marks, sha256=digest)
    tmp = dest.with_suffix(".part.json")
    tmp.write_text(json.dumps(info, allow_nan=False) + "\n")
    tmp.replace(dest.with_suffix(".projection.json"))


def run():
    started = time.monotonic()
    spec_path = Path(sys.argv[sys.argv.index("--") + 1])
    job = json.loads(spec_path.read_text())
    stage = spec_path.parent
    code = Path(job["home"]) / "scenes"
    sys.path.insert(0, str(code))
    recipe = job["recipe"]
    shot = recipe["shot"]
    sc, backend = prepare(recipe, job["device"])
    module = importlib.import_module(shot["module"])
    module.build(shot["id"])
    if sc.camera is None:
        raise RuntimeError("A scene must supply an active camera")
    if sc.frame_start != 1 or sc.frame_end != shot["end"] - shot["start"]:
        raise RuntimeError("A scene changed its duration")
    sc.frame_set(1)
    bpy.context.view_layer.update()
    if job["save"]:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from scene_delivery import prepare_for_artist

        # Pack images and scripts so stills can be re-lit away from the checkout.
        for relative in sorted(recipe["hashes"]):
            path = Path(relative)
            if "scenes" not in path.parts or path.suffix not in {".py", ".cpp"}:
                continue
            source_path = Path(*path.parts[path.parts.index("scenes") + 1 :])
            file = code / source_path
            text = bpy.data.texts.new(source_path.as_posix())
            text.write(file.read_text(encoding="utf-8"))
        if bpy.data.images:
            bpy.ops.file.pack_all()
        for image in bpy.data.images:
            if image.packed_file:
                image.filepath_raw = "//textures/" + Path(image.filepath).name
        sc.render.filepath = "//renders/" + shot["id"] + "_"
        prepare_for_artist(sc, recipe)
        bpy.context.preferences.filepaths.save_version = 0
        bpy.ops.wm.save_as_mainfile(
            filepath=str(stage / (shot["id"] + ".blend")), compress=True, relative_remap=False
        )
    info = dict(
        version=bpy.app.version_string,
        compute=backend,
        objects=len(sc.objects),
        build_seconds=round(time.monotonic() - started, 3),
    )
    (stage / "blender.json").write_text(json.dumps(info, indent=2) + "\n")
    with (stage / "timing.jsonl").open("a") as receipt:
        for frame in job["frames"]:
            before = time.monotonic()
            sc.frame_set(frame)
            points = project(sc, shot["locators"]) if shot.get("locators") else {}
            partial = stage / f".{frame:04d}.part.png"
            sc.render.filepath = str(partial)
            bpy.ops.render.render(write_still=True)
            dest = stage / f"{frame:04d}.png"
            partial.replace(dest)
            if points:
                save_projection(dest, shot, frame, points)
            item = dict(
                frame=frame, seconds=round(time.monotonic() - before, 3), bytes=dest.stat().st_size
            )
            print("PIKA", shot["id"], item, flush=True)
            receipt.write(json.dumps(item) + "\n")
            receipt.flush()


if __name__ == "__main__":
    run()
