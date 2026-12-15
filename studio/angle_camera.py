"""Animate a new set of lenses on a copy of an existing Pika motion package."""

import json
from math import radians
from pathlib import Path
import sys
from time import perf_counter
import hashlib
import bpy
from mathutils import Vector, Quaternion

sys.path.insert(0, str(Path(__file__).resolve().parent))
from scene_delivery import _GUIDE, _METADATA, _verify_structure, _check, _paths, _views
from blender import graphics

HERE = Path(__file__).resolve().parent


def chord(p, u):
    first, last, arch = p
    return Vector(first).lerp(Vector(last), u) + Vector(arch) * (4 * u * (1 - u))


def at(r, f, end):
    t = (f - 1) / (end - 1)
    s = t * t * (3 - 2 * t)
    u = t + (s - t) * r["ease"]
    eye = chord(r["eye"], u)
    aim = chord(r["aim"], u)
    if "focus" in r:
        target = chord(r["focus"], t + (s - t) * 0.62)
    else:
        target = aim
    ray = aim - eye
    _check(ray.length > 0.001 and abs(ray.normalized().z) < 0.999999, "Degenerate framing")
    start, end, middle = r["roll"]
    bank = start + (end - start) * u + middle * 4 * u * (1 - u)
    pose = ray.to_track_quat("-Z", "Y") @ Quaternion((0, 0, 1), radians(bank))
    return eye, pose, ray.normalized().dot(target - eye)


def rig(scene, cam, r):
    d = cam.data
    d.sensor_fit = "HORIZONTAL"
    d.sensor_width = d.sensor_height = 36
    d.dof.use_dof = True
    d.dof.aperture_blades = 9
    d.clip_start = 0.01 if r["lens"] > 70 else 0.12
    d.clip_end = 7500
    d.lens = r["lens"]
    d.shift_x, d.shift_y = r["shift"]
    d.dof.aperture_fstop = r["fstop"]
    last = None
    for f in range(0, scene.frame_end + 2):
        eye, pose, focus = at(r, f, scene.frame_end)
        _check(focus > d.clip_start and focus < d.clip_end, "Focus plane outside working range")
        cam.location = eye
        angles = pose.to_euler("XYZ", last) if last else pose.to_euler("XYZ")
        last = angles
        cam.rotation_euler = angles
        d.dof.focus_distance = focus
        cam.keyframe_insert("location", frame=f)
        cam.keyframe_insert("rotation_euler", frame=f)
        d.keyframe_insert("dof.focus_distance", frame=f)
    for ob in [cam, d]:
        for fc in ob.animation_data.action.fcurves:
            for k in fc.keyframe_points:
                k.interpolation = "LINEAR"
    scene.camera = cam
    scene.frame_set(1)


def open_file(path):
    done = bpy.ops.wm.open_mainfile(filepath=path, load_ui=True, use_scripts=False)
    _check("FINISHED" in done, "Could not open source")
    return bpy.context.scene


def _angle(row):
    return "View | " + row["id"]


def setup(job):
    plan = job["plan"]
    scene = open_file(job["source"])
    metadata = _verify_structure(scene)
    _check(
        metadata["input_digest"] == job["recipe"]
        and metadata["shot"] == plan["source"]
        and metadata.get("motion") == "pika-recorded-surface-v1"
        and not metadata["rebuild_animation"],
        "Wrong source scene",
    )
    _check(
        scene.frame_end == plan["frames"] and scene.render.fps / scene.render.fps_base == plan["fps"],
        "Clock mismatch",
    )
    if plan["preset"] == "wet_deck":
        sys.path.insert(0, str(HERE.parent / "episodes" / "habakkuk" / "art"))
        from wet_deck import embellish

        embellish(scene)
        sys.path.pop(0)
    collection = bpy.data.collections.new("Moving cameras")
    scene.collection.children.link(collection)
    for r in plan["angles"]:
        name = _angle(r)
        _check(name not in scene.objects, "Camera name collision")
        cam = bpy.data.objects.new(name, bpy.data.cameras.new(name))
        collection.objects.link(cam)
        rig(scene, cam, r)
        cam["angle"] = r["id"]
        cam["description"] = r["title"]
    active = plan["angles"][0]
    scene.camera = scene.objects[_angle(active)]
    scene.render.resolution_x, scene.render.resolution_y = 3840, 1920
    scene.render.resolution_percentage = 100
    scene.render.filepath = "//renders/"
    scene.cycles.samples = active["samples"]
    scene.frame_set(1)
    for screen in bpy.data.screens:
        for v in _views(screen):
            v.camera = scene.camera
    scene["pika_source_shutter"] = float(scene.render.motion_blur_shutter)
    scene["pika_motion_source"] = scene[_METADATA]
    del scene[_METADATA]
    scene["pika_angles"] = json.dumps(plan, sort_keys=True)
    guide = bpy.data.texts[_GUIDE]
    guide.clear()
    guide.write(
        "PIKA STUDIO  /  "
        + plan["title"]
        + "\n\n"
        + plan["note"]
        + "\n\nEach camera covers the same "
        + str(scene.frame_end)
        + " frames at "
        + str(plan["fps"])
        + " fps. The ocean replays from the adjacent cache. Keep that folder with the file. No scripts need to run.\n\nOpen Moving cameras in the Outliner. Select a camera and press Ctrl Numpad 0 to make it active. F12 renders. Try a lower resolution percentage first.\n\n"
        + "\n".join(_angle(r) + "    " + r["title"] for r in plan["angles"])
        + "\n"
    )
    _paths()
    bpy.context.preferences.filepaths.save_version = 0
    result = bpy.ops.wm.save_as_mainfile(
        filepath=job["destination"], compress=True, relative_remap=False, check_existing=False
    )
    _check("FINISHED" in result, "Could not save the camera copy")


def check_camera(sc, r, f):
    cam = sc.objects[_angle(r)]
    eye, pose, focus = at(r, f, sc.frame_end)
    loc, angle, _ = cam.matrix_world.decompose()
    d = cam.data
    _check((loc - eye).length < 0.0004 and abs(pose.dot(angle)) > 0.999999, "Camera moved")
    _check(
        d.dof.use_dof
        and abs(d.dof.focus_distance - focus) < 0.001
        and abs(d.dof.aperture_fstop - r["fstop"]) < 1e-4,
        "Focus changed",
    )
    _check(
        abs(d.lens - r["lens"]) < 1e-4
        and d.sensor_fit == "HORIZONTAL"
        and d.sensor_width == 36
        and (Vector((d.shift_x, d.shift_y)) - Vector(r["shift"])).length < 1e-5,
        "Lens changed",
    )
    return cam


def ready(job):
    sc = open_file(job["scene"])
    plan = job["plan"]
    _check(
        json.loads(sc["pika_angles"]) == plan
        and sc.frame_end == plan["frames"]
        and sc.render.fps / sc.render.fps_base == plan["fps"],
        "Review camera plan and clock",
    )
    _check(
        not bpy.app.handlers.frame_change_pre
        and not bpy.app.handlers.frame_change_post
        and not any(t.use_module for t in bpy.data.texts),
        "Unexpected live callback",
    )
    _check(
        sc.render.use_motion_blur and float(sc.render.motion_blur_shutter) == sc["pika_source_shutter"],
        "Exposure changed",
    )
    for row in job["links"]:
        mod = sc.objects[row["name"]].modifiers[0]
        _check(
            mod.type == "NODES"
            and mod.show_render
            and mod.show_viewport
            and mod.bake_directory == row["directory"]
            and mod.bakes[0].bake_id == row["bake_id"],
            "Check the motion links",
        )
        _check(Path(bpy.path.abspath(mod.bake_directory)).is_dir(), "Missing motion directory")
    return sc


def check(job):
    sc = ready(job)
    _check(sc.camera == sc.objects[_angle(job["plan"]["angles"][0])], "Wrong opening view")
    for f in range(1, sc.frame_end + 1):
        sc.frame_set(f)
        for r in job["plan"]["angles"]:
            check_camera(sc, r, f)
    print("PIKA verified", sc.frame_end, "frames for", len(job["plan"]["angles"]), "cameras", flush=True)


def render(job):
    sc = ready(job)
    row = job["angle"]
    sc.camera = sc.objects[_angle(row)]
    width = job["width"]
    sc.render.resolution_x, sc.render.resolution_y = width, width // 2
    sc.render.resolution_percentage = 100
    sc.render.use_persistent_data = True
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"
    sc.render.image_settings.color_depth = "8"
    dev = graphics(sc, job["device"])
    cy = sc.cycles
    cy.samples = job["samples"]
    cy.adaptive_min_samples = min(cy.samples, 28 if cy.samples >= 96 else 12)
    cy.adaptive_threshold = 0.007 if cy.samples >= 96 else 0.018
    for f in job["frames"]:
        start = perf_counter()
        sc.frame_set(f)
        _check(check_camera(sc, row, f) == sc.camera, "Camera was replaced")
        frame = Path(job["target"]) / f"{f:04d}.png"
        temp = frame.with_name("." + frame.name)
        sc.render.filepath = str(temp)
        _check("FINISHED" in bpy.ops.render.render(write_still=True), "Render failed")
        elapsed = round(perf_counter() - start, 3)
        result = dict(
            frame=f,
            seconds=elapsed,
            backend=dev,
            version=bpy.app.version_string,
            recipe_sha256=job["recipe_sha256"],
            sha256=hashlib.sha256(temp.read_bytes()).hexdigest(),
        )
        temp.replace(frame)
        receipt = frame.with_suffix(".json")
        tmp = receipt.with_name("." + receipt.name)
        tmp.write_text(json.dumps(result, sort_keys=True) + "\n")
        tmp.replace(receipt)
        print("PIKA", row["id"], result, flush=True)


def main():
    cut = sys.argv.index("--")
    _check("--disable-autoexec" in sys.argv[:cut], "Use --disable-autoexec")
    data = json.loads(Path(sys.argv[cut + 1]).read_text())
    {"setup": setup, "check": check, "render": render}[data["mode"]](data)


if __name__ == "__main__":
    main()
