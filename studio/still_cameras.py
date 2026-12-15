"""Build a linked set of print cameras from a packed shot.

Run inside Blender with automatic execution disabled. See docs/STILLS.md.
The source is a local build produced by the studio and is never overwritten.
"""

import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from blender import graphics
from scene_delivery import (
    _GUIDE,
    _METADATA,
    _camera,
    _check,
    _clock,
    _paths,
    _verify_structure,
    _views,
)

TAG = "pika_still_set"


def _digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _vector(value, length):
    _check(isinstance(value, list) and len(value) == length, "Check vector length")
    _check(
        all(type(q) in (float, int) and math.isfinite(q) for q in value), "Expected finite coordinates"
    )
    return Vector(value)


def validate(config, shot):
    _check(
        set(config) == {"title", "shot", "notes", "views"} and config["shot"] == shot,
        "Use the camera list for this shot",
    )
    _check(
        all(isinstance(config[k], str) and config[k].strip() for k in ("title", "notes")),
        "Supply the set notes",
    )
    seen = set()
    _check(isinstance(config["views"], list) and 0 < len(config["views"]) <= 12, "Supply 1–12 views")
    for row in config["views"]:
        _check(
            set(row) == {"id", "title", "size", "eye", "target", "lens", "shift", "fstop", "samples"},
            "Invalid camera fields",
        )
        _check(
            re.fullmatch("[a-z][a-z_0-9]{0,26}", row["id"]) and row["id"] not in seen,
            "Use distinct camera IDs",
        )
        seen.add(row["id"])
        _check(
            isinstance(row["title"], str) and 0 < len(row["title"].encode()) <= 40,
            "Use a short camera title",
        )
        _check(
            len(row["size"]) == 2 and all(type(x) is int and 16 <= x <= 16384 for x in row["size"]),
            "Check pixel dimensions",
        )
        _check(type(row["samples"]) is int and 1 <= row["samples"] <= 4096, "Check sample budget")
        ray = _vector(row["target"], 3) - _vector(row["eye"], 3)
        _check(ray.length > 0.001 and ray.xy.length > 0.0001, "Choose a distinct, off-axis target")
        _check(max(map(abs, _vector(row["shift"], 2))) <= 1, "Check lens shift")
        _check(1 <= row["lens"] <= 1000 and 0.2 <= row["fstop"] <= 128, "Check camera settings")


def _scene_name(idx, row):
    return f"{idx:02d} · {row['title']}"


def _shoot(original, idx, row):
    scene = original.copy()
    scene.name = _scene_name(idx, row)
    data = bpy.data.cameras.new(scene.name)
    camera = bpy.data.objects.new(scene.name, data)
    scene.collection.objects.link(camera)
    scene.camera = camera
    camera.location = row["eye"]
    ray = Vector(row["target"]) - camera.location
    camera.rotation_euler = ray.to_track_quat("-Z", "Y").to_euler()
    # A linked scene may be inactive until the file is reopened. This is
    # an unparented camera with no constraints, so its basis is its world pose.
    camera.matrix_world = camera.matrix_basis
    data.dof.use_dof = True
    data.dof.focus_distance = ray.length
    data.dof.aperture_fstop = row["fstop"]
    data.dof.aperture_blades = 9
    w, h = row["size"]
    data.sensor_width = data.sensor_height = 36
    data.sensor_fit = "HORIZONTAL" if w >= h else "VERTICAL"
    data.lens = row["lens"]
    data.shift_x, data.shift_y = row["shift"]
    data.clip_start = min(original.camera.data.clip_start, ray.length * 0.01)
    data.clip_end = max(original.camera.data.clip_end, ray.length * 10)
    scene.frame_start = scene.frame_end = 1
    scene.frame_set(1)
    scene.render.resolution_x = w
    scene.render.resolution_y = h
    scene.render.resolution_percentage = 100
    scene.render.use_motion_blur = False
    scene.cycles.samples = row["samples"]
    scene.cycles.adaptive_threshold = 0.006
    scene.cycles.adaptive_min_samples = min(32, row["samples"])
    scene.render.filepath = "//renders/" + row["id"]
    scene.render.image_settings.color_depth = "16"
    scene.render.image_settings.compression = 25
    # Scene copies can retain a link to the source's compositor inputs.
    if scene.use_nodes:
        for node in scene.node_tree.nodes:
            if node.type == "R_LAYERS":
                node.scene = scene
    scene["print_camera"] = row["id"]
    return scene


def _switch(scene):
    bpy.context.window.scene = scene
    scene.view_layers[0].update()
    for v in _views(bpy.context.screen):
        v.use_local_camera = False
        v.camera = scene.camera
        v.region_3d.view_perspective = "CAMERA"
        v.region_3d.view_camera_zoom = -8
        v.region_3d.view_camera_offset = (0, 0)


def _detail(sc, layer, action):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "episodes" / "habakkuk" / "art"))
    try:
        if layer == "crew":
            import portraits as unit
        elif layer == "waterline":
            import near_sea as unit
        else:
            raise ValueError("Unrecognized surface treatment")
        return unit.record(sc) if action == "inspect" else unit.refine(sc)
    finally:
        sys.path.pop(0)


def _create(path, config, destination, close_crew=False, waterline=False):
    _check(not destination.exists() and destination.suffix.lower() == ".blend", "Choose a new .blend")
    scene = bpy.context.scene
    original = _verify_structure(scene)
    _check(len(bpy.data.scenes) == 1, "Start with the original packed single scene")
    validate(config, original["shot"])
    scene.name = "90 · Film camera"
    report = dict(views=config, source_sha256=_digest(path), document="Pika Studio print cameras v1")
    if close_crew:
        _check(original["shot"] == "threshold", "The optional crew pass requires the approach scene")
        report["crew"] = _detail(scene, "crew", "apply")
    if waterline:
        _check(
            original["shot"] == "threshold", "The waterline pass requires the original approach scene"
        )
        report["waterline"] = _detail(scene, "waterline", "apply")
    views = []
    for i, row in enumerate(config["views"], 1):
        sc = _shoot(scene, i, row)
        _switch(sc)
        info = json.loads(scene[_METADATA])
        info.update(camera=_camera(sc), clock=_clock(sc), objects=len(sc.objects))
        sc[_METADATA] = json.dumps(info, sort_keys=True)
        views.append(sc)
    guide = bpy.data.texts[_GUIDE]
    before = guide.as_string()
    guide.clear()
    guide.write(config["title"] + "\n\n" + config["notes"] + "\n\n")
    guide.write("Choose a scene in the top bar. Each print camera has its own frame size.\n")
    for sc in views:
        guide.write(
            f"{sc.name}    {sc.render.resolution_x} × {sc.render.resolution_y}    {sc.camera.data.lens:g} mm\n"
        )
    guide.write(
        "\nF12 renders the active view at full size. Set the resolution percentage to 25 for a proof.\n"
        "Lights, materials and the set are shared. Cameras and output dimensions are independent.\n"
        "Use the film camera scene for the original animation settings.\n\n"
    )
    if close_crew:
        guide.write(
            "These cameras share two close-up crew models. Their expressions and gloves are fixed.\n\n"
        )
    if waterline:
        guide.write(
            "The low camera shares a patch of fine wind waves, spot frost and fresh foam with the other views.\n"
            "Falling spray and the fine mist render as native point clouds. Keep these components on export.\n\n"
        )
    guide.write(before)
    _switch(views[0])
    _paths()
    for sc in [scene, *views]:
        # Scenes without a compositor can have no users after switching view.
        sc.use_fake_user = True
        sc[TAG] = json.dumps(report, sort_keys=True)
    destination.parent.mkdir(exist_ok=True, parents=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(destination), compress=True, relative_remap=False)


def _verify_linked(sc):
    # In headless Blender an inactive scene can expose the identity matrix
    # on the original ID even when the evaluated camera is in position.
    # Compare what Blender would render after a scene change.
    info = json.loads(sc[_METADATA])
    _check(_clock(sc) == info["clock"] and sc.frame_current == 1, "Changed scene clock")
    _check(len(sc.objects) == info["objects"], "Changed number of objects")
    _check(sc.camera and sc.objects.get(sc.camera.name) == sc.camera, "Unlinked camera")
    expected = info["camera"]
    with bpy.context.temp_override(scene=sc, view_layer=sc.view_layers[0]):
        graph = bpy.context.evaluated_depsgraph_get()
        graph.update()
        live = sc.camera.evaluated_get(graph)
        _check(graph.scene.name == sc.name and live.name == expected["name"], "Wrong camera in scene")
        _check(abs(live.data.lens - expected["lens"]) < 1e-4, "Changed focal length")
        matrix = [q for row in live.matrix_world for q in row]
        _check(
            all(
                math.isclose(v, ref, rel_tol=1e-6, abs_tol=1e-6)
                for v, ref in zip(matrix, expected["matrix"], strict=True)
            ),
            "Changed evaluated camera",
        )


def _inspect():
    scene = bpy.context.scene
    _check(TAG in scene, "This is not a camera set")
    info = json.loads(scene[TAG])
    rows = info["views"]["views"]
    _check(len(bpy.data.scenes) == len(rows) + 1, "Missing view in set")
    _check(scene.name == _scene_name(1, rows[0]), "Check the opening scene")
    _verify_structure(scene)
    source = bpy.data.scenes["90 · Film camera"]
    validate(info["views"], json.loads(source[_METADATA])["shot"])
    if "crew" in info:
        _check(info["crew"]["parts"] == _detail(source, "crew", "inspect"), "Changed portrait geometry")
    if "waterline" in info:
        _check(
            info["waterline"]["layers"] == _detail(source, "waterline", "inspect"),
            "Changed waterline settings",
        )
    for i, row in enumerate(rows, 1):
        sc = bpy.data.scenes[_scene_name(i, row)]
        cam = sc.camera
        _check(sc[TAG] == source[TAG] and sc["print_camera"] == row["id"], "Changed camera identity")
        _check(sc.frame_end == 1 and not sc.render.use_motion_blur, "Use a single sharp frame")
        _check([sc.render.resolution_x, sc.render.resolution_y] == row["size"], "Changed resolution")
        _check(
            sc.cycles.samples == row["samples"] and sc.render.resolution_percentage == 100,
            "Changed detail",
        )
        _check((cam.location - Vector(row["eye"])).length < 0.001, "Moved camera")
        aimed = Vector(row["target"]) - cam.location
        seen = cam.rotation_euler.to_matrix() @ Vector((0, 0, -1))
        _check(aimed.normalized().dot(seen) > 0.999999, "Changed aim")
        _check(abs(aimed.length - cam.data.dof.focus_distance) < 0.001, "Changed focus")
        _check(abs(cam.data.dof.aperture_fstop - row["fstop"]) < 1e-4, "Changed aperture")
        _check(abs(cam.data.lens - row["lens"]) < 1e-4, "Changed lens")
        _check(
            (Vector((cam.data.shift_x, cam.data.shift_y)) - Vector(row["shift"])).length < 1e-5,
            "Changed lens shift",
        )
        _check(all(sc.objects.get(ob.name) == ob for ob in source.objects), "Set geometry not linked")
        _switch(sc)
        _verify_linked(sc)
    _switch(source)
    _verify_linked(source)
    _switch(scene)
    return info


def main(argv):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("scene", type=Path)
    action = p.add_mutually_exclusive_group(required=True)
    action.add_argument("--build", type=Path, metavar="CAMERAS.json")
    action.add_argument("--render", metavar="VIEW")
    action.add_argument("--inspect", action="store_true")
    p.add_argument("--output", type=Path)
    p.add_argument(
        "--close-crew", action="store_true", help="Add portrait detail to the Habakkuk approach set"
    )
    p.add_argument(
        "--waterline",
        action="store_true",
        help="Add short waves, wet facets and suspended droplets to the approach set",
    )
    p.add_argument("--lenses", type=Path, help="Try a separate print view without saving the set")
    p.add_argument("--device", default="auto")
    p.add_argument("--scale", type=int, default=100)
    p.add_argument("--samples", type=int)
    a = p.parse_args(argv)
    _check(not a.close_crew or a.build, "--close-crew is only for --build")
    _check(not a.waterline or a.build, "--waterline is only for --build")
    _check(not a.lenses or a.render, "Use --lenses with --render")
    path = a.scene.resolve(strict=True)
    dest = a.output.absolute() if a.output else None
    if a.build or a.render:
        _check(dest and not dest.exists() and not dest.is_symlink(), "Supply an unused --output path")
    bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=True, use_scripts=False)
    if a.build:
        _create(path, json.loads(a.build.read_text(encoding="utf-8")), dest, a.close_crew, a.waterline)
        return
    info = _inspect()
    if a.inspect:
        print("PIKA STILLS " + json.dumps(info, sort_keys=True))
        return
    _check(dest.suffix.lower() == ".png", "Choose PNG output")
    _check(1 <= a.scale <= 100 and (a.samples is None or a.samples >= 1), "Check scale and samples")
    if a.lenses:
        # Build an in-memory scene after checking the packed print set. Only the
        # camera is new. Retain the finished geometry, sea, light and compositor.
        options = json.loads(a.lenses.read_text(encoding="utf-8"))
        validate(options, info["views"]["shot"])
        selected = next((row for row in options["views"] if row["id"] == a.render), None)
        _check(selected, "Unknown camera in the external list")
        sc = _shoot(bpy.data.scenes["90 · Film camera"], 91, selected)
    else:
        sc = next((s for s in bpy.data.scenes if s.get("print_camera") == a.render), None)
        _check(sc, "Unknown camera")
    _switch(sc)
    backend = graphics(sc, a.device)
    sc.render.resolution_percentage = a.scale
    if a.samples is not None:
        sc.cycles.samples = a.samples
        sc.cycles.adaptive_min_samples = min(a.samples, sc.cycles.adaptive_min_samples)
    sc.render.filepath = str(dest)
    dest.parent.mkdir(exist_ok=True, parents=True)
    bpy.ops.render.render(write_still=True, scene=sc.name)
    picture = dict(
        camera=a.render,
        size=[k * a.scale // 100 for k in (sc.render.resolution_x, sc.render.resolution_y)],
        samples=sc.cycles.samples,
        scale=a.scale,
        backend=backend,
        version=bpy.app.version_string,
    )
    if a.lenses:
        picture["lenses_sha256"] = _digest(a.lenses)
        picture["pose"] = selected
    print("PIKA PRINT " + json.dumps(picture, sort_keys=True), flush=True)


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1 :])
