"""Blender-only companion for a reversible lighting study. The edit cache is never written."""

import hashlib
import importlib
import json
import os
from pathlib import Path
import sys

import bpy
import numpy as np


def check(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    value = hashlib.sha256()
    with path.open("rb") as src:
        for part in iter(lambda: src.read(1024 * 1024), b""):
            value.update(part)
    return value.hexdigest()


def runtime(backend):
    check(not os.environ.get("OCIO"), "Use the bundled Blender colour configuration for this study")
    folder = Path(bpy.utils.system_resource("DATAFILES", path="colormanagement"))
    config = folder / "config.ocio"
    check(config.is_file(), "Cannot identify the bundled colour configuration")
    files = {
        p.relative_to(folder).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(folder.rglob("*"))
        if p.is_file()
    }
    return dict(
        blender=bpy.app.version_string,
        build=bpy.app.build_hash.decode(),
        compute=backend,
        config_sha256=files["config.ocio"],
        colour_folder_sha256=hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest(),
    )


def save(sc, image, directory, frame, bracket, expected, *, calibration=False):
    """Read the saved EXR before making either display proof. Never invert an 8-bit file."""
    base = directory / f"{frame:04d}"
    settings = sc.render.image_settings
    view = sc.view_settings
    exposure = view.exposure
    original = {
        k: getattr(settings, k)
        for k in ("file_format", "color_mode", "color_depth", "color_management", "exr_codec")
    }
    reloaded = None
    try:
        settings.file_format = "OPEN_EXR"
        settings.color_mode = "RGBA"
        settings.color_depth = "16"
        settings.exr_codec = "ZIP"
        settings.color_management = "FOLLOW_SCENE"
        linear = base.with_suffix(".exr")
        image.save_render(str(linear), scene=sc)
        hashes = {linear.name: digest(linear)}
        reloaded = bpy.data.images.load(str(linear), check_existing=False)
        check(
            reloaded.is_float and list(reloaded.size) == expected,
            "Bad EXR picture dimensions or precision",
        )
        check(reloaded.colorspace_settings.name == "Linear Rec.709", "Expected scene-linear Rec.709")
        reloaded.use_view_as_render = True
        width, height = expected
        values = np.empty(width * height * 4, dtype=np.float32)
        reloaded.pixels.foreach_get(values)
        check(digest(linear) == hashes[linear.name], "Linear file changed during reload")
        rgb = values.reshape(height, width, 4)[:, :, :3]
        check(
            np.isfinite(rgb).all(),
            "Non-finite scene colour. Inspect outliers before saving half precision",
        )
        alpha = values[3::4]
        stats = dict(
            alpha_range=[float(alpha.min()), float(alpha.max())],
            max_rgb=float(np.max(rgb)),
            min_rgb=float(np.min(rgb)),
            above_one=int(np.any(rgb > 1, axis=2).sum()),
            negative=int(np.any(rgb < 0, axis=2).sum()),
            at_half_limit=int(np.any(np.abs(rgb) >= 65504, axis=2).sum()),
        )
        if calibration:
            stats["reloaded_values"] = [float(c) for c in rgb[0, 2::4, 0]]
            control = np.repeat(stats["reloaded_values"], 4)[None, :, None]
            check(
                np.all(rgb == control), "Calibration patches must agree across all pixels and channels"
            )
        settings.file_format = "PNG"
        settings.color_mode = "RGB"
        settings.color_depth = "8"
        settings.color_management = "FOLLOW_SCENE"
        for stop, suffix in ((exposure, ".png"), (exposure + bracket, ".low.png")):
            view.exposure = stop
            check(abs(view.exposure - stop) < 1e-5, "Exposure is outside Blender’s range")
            path = base.with_suffix(suffix)
            reloaded.save_render(str(path), scene=sc)
            hashes[path.name] = digest(path)
        return dict(
            frame=frame,
            sha256=hashes,
            stats=stats,
            colour=dict(
                transparent_pass=sc.render.film_transparent,
                linear=reloaded.colorspace_settings.name,
                display=sc.display_settings.display_device,
                view=view.view_transform,
                look=view.look,
                exposure=exposure,
                bracket=bracket,
                gamma=view.gamma,
                dither=sc.render.dither_intensity,
            ),
        )
    finally:
        view.exposure = exposure
        if reloaded is not None:
            bpy.data.images.remove(reloaded)
        for key, value in original.items():
            setattr(settings, key, value)


def check_settings(sc, backend, samples):
    """Check configured Cycles settings after handlers and again before accepting a frame."""
    check(
        bpy.context.scene == sc
        and sc.render.engine == "CYCLES"
        and sc.cycles.samples == samples
        and sc.cycles.device == ("CPU" if backend == "CPU" else "GPU"),
        "Scene, engine, samples or configured device changed during the study",
    )
    if backend != "CPU":
        prefs = bpy.context.preferences.addons["cycles"].preferences
        check(
            prefs.compute_device_type == backend
            and {device.type for device in prefs.devices if device.use} == {backend},
            "Active Cycles devices changed during the study",
        )


def run(path):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from blender import prepare, project

    job = json.loads(path.read_text())
    spec = job["plan"]
    recipe = spec["recipe"]
    sc, backend = prepare(recipe, spec["device"])
    check_settings(sc, backend, recipe["samples"])
    report = dict(runtime=runtime(backend), frames=[], render_calls=0)
    if spec["operation"] == "calibrate":
        # A known linear signal, kept in memory. No camera, objects or render operation.
        sc.render.dither_intensity = 0
        sc.render.film_transparent = True  # The sky is often added back at the composite stage
        w, h = recipe["size"]
        image = bpy.data.images.new("linear-control", width=w, height=h, alpha=True, float_buffer=True)
        image.colorspace_settings.name = "Linear Rec.709"
        rgba = np.ones((h, w, 4), dtype=np.float32)
        rgba[:, :, :3] = np.repeat(np.asarray(spec["signal"], dtype=np.float32), 4)[None, :, None]
        image.pixels.foreach_set(rgba.ravel())
        image.update()
        report["frames"].append(
            save(sc, image, path.parent, 1, spec["bracket_ev"], [w, h], calibration=True)
        )
        bpy.data.images.remove(image)
    else:
        check(spec["operation"] == "capture", "Invalid linear job")
        shot = recipe["shot"]
        sys.path.insert(0, str(Path(job["home"]) / "scenes"))
        importlib.import_module(shot["module"]).build(shot["id"])
        check(
            sc.camera is not None
            and sc.frame_start == 1
            and sc.frame_end == shot["end"] - shot["start"],
            "Scene changed the shot or lacks a camera",
        )
        check_settings(sc, backend, recipe["samples"])
        for frame in spec["frames"]:
            sc.frame_set(frame)
            bpy.context.view_layer.update()
            check_settings(sc, backend, recipe["samples"])
            marks = project(sc, shot["locators"]) if shot.get("locators") else {}
            result = bpy.ops.render.render(write_still=False)
            check("FINISHED" in result, "Cycles stopped before the requested picture")
            check_settings(sc, backend, recipe["samples"])
            report["render_calls"] += 1
            row = save(
                sc,
                bpy.data.images["Render Result"],
                path.parent,
                frame,
                spec["bracket_ev"],
                recipe["size"],
            )
            row["points"] = marks
            report["frames"].append(row)
            print("PIKA linear", shot["id"], frame, flush=True)
    (path.parent / "probe.json").write_text(json.dumps(report, allow_nan=False) + "\n")


if __name__ == "__main__":
    run(Path(sys.argv[sys.argv.index("--") + 1]))
