"""Prepare a Pika Studio scene on save. Verify it in a fresh Blender process.

    blender -b --factory-startup --disable-autoexec --python-exit-code 1 \
      -P studio/scene_delivery.py -- isolated/ice.blend --reference ice.png --report check.json

The reference is an independently rendered shot-local editorial frame zero
(Blender frame 1), at the same settings. Omit it for a structural audit only.
The validator opens the file with script execution disabled and never resaves it.
"""

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath, PureWindowsPath
import sys
import tempfile

import bpy
import numpy as np

_GUIDE = "00 • START HERE"
_METADATA = "pika_delivery"


def _check(test, message):
    if not test:
        raise ValueError(message)


def _views(screen):
    return [a.spaces.active for a in screen.areas if a.type == "VIEW_3D"]


def _color(material):
    """Approximate the surface in Workbench without changing the shader graph."""
    if not material.use_nodes or material.library or material.animation_data:
        return
    for node in material.node_tree.nodes:
        if node.type != "BSDF_PRINCIPLED":
            continue
        socket = node.inputs["Base Color"]
        rgba = socket.default_value
        if socket.is_linked:
            source = socket.links[0].from_node
            if source.type == "VALTORGB":
                rgba = source.color_ramp.evaluate(0.5)
            elif source.type == "TEX_IMAGE":
                rgba = (0.6, 0.52, 0.38, 1)
        material.diffuse_color = (*rgba[:3], 1)
        return


def _organize(sc):
    """Keep artist collections, instances and any shared membership intact."""
    root = sc.collection
    if len(bpy.data.scenes) != 1 or root.children or any(o.instance_collection for o in sc.objects):
        return
    groups = {}
    for obj in list(root.objects):
        if obj.library or len(obj.users_collection) != 1:
            continue
        if obj.type == "CAMERA":
            name = "01 • Cameras"
        elif obj.type == "LIGHT":
            name = "02 • Lighting"
        elif obj.type in {"EMPTY", "ARMATURE"}:
            name = "03 • Controls and targets"
        else:
            name = "04 • Set and subjects"
        if name not in groups:
            group = bpy.data.collections.new(name)
            root.children.link(group)
            groups[name] = group
        groups[name].objects.link(obj)
        root.objects.unlink(obj)


def _file_images():
    return [
        im
        for im in bpy.data.images
        if im.source in {"FILE", "TILED", "SEQUENCE", "MOVIE"} and im.filepath
    ]


def _texture_path(path):
    name = PurePosixPath(path.replace("\\", "/")).name
    _check(name and name not in {".", ".."}, "Missing image filename")
    return "//textures/" + name


def _browsers():
    for screen in bpy.data.screens:
        for area in screen.areas:
            for space in area.spaces:
                if space.type == "FILE_BROWSER" and space.params:
                    yield space.params


def _paths():
    """Clear old names in fixed-size Blender fields before writing shorter ones.

    A short assignment alone leaves bytes after the string terminator, including
    the factory Shading workspace's home directory and texture source folders.
    """
    for params in _browsers():
        params.directory = b"/" * 768
        params.directory = b"//"
    for image in _file_images():
        _check(image.packed_files, f"Pack before delivery: {image.name}")
        local = _texture_path(image.filepath)
        for part in image.packed_files:
            inner = _texture_path(part.filepath or image.filepath)
            part.filepath = "/" * 1023
            part.filepath = inner
        image.filepath_raw = "/" * 1023
        image.filepath_raw = local


def _clock(sc):
    r = sc.render
    return dict(
        first=sc.frame_start,
        last=sc.frame_end,
        fps=r.fps / r.fps_base,
        size=[r.resolution_x, r.resolution_y],
        percentage=r.resolution_percentage,
        engine=r.engine,
        samples=sc.cycles.samples,
        view=sc.view_settings.view_transform,
        look=sc.view_settings.look,
    )


def _camera(sc):
    camera = sc.camera
    return dict(
        name=camera.name, lens=camera.data.lens, matrix=[v for row in camera.matrix_world for v in row]
    )


def prepare_for_artist(sc, recipe):
    """Call on the save path after packing and setting the relative output path."""
    shot = recipe["shot"]
    _check(sc.camera and sc.camera.type == "CAMERA", "A camera is required")
    _check(sc.frame_current == sc.frame_start == 1, "Save at Blender frame 1")
    _paths()
    sc["start_in_master"] = shot["start"]
    # A Python handler is process state. It cannot travel in a passive source file.
    callbacks = list(bpy.app.handlers.frame_change_pre) + list(bpy.app.handlers.frame_change_post)
    rebuild = bool(callbacks) or any("swell" in Path(p).parts for p in shot.get("inputs", []))
    _organize(sc)
    for mat in bpy.data.materials:
        _color(mat)
    bpy.context.view_layer.update()
    for obj in bpy.context.selected_objects:
        obj.select_set(False)
    for space in _views(bpy.context.screen):
        space.use_local_camera = False
        space.camera = sc.camera
        space.lock_camera = False
        space.overlay.show_overlays = False
        space.show_gizmo = False
        space.shading.type = "SOLID"
        space.shading.color_type = "MATERIAL"
        space.shading.light = "STUDIO"
        space.region_3d.view_perspective = "CAMERA"
        space.region_3d.view_camera_offset = (0, 0)
        space.region_3d.view_camera_zoom = -7
        space.clip_end = max(space.clip_end, sc.camera.data.clip_end)
        space.clip_start = min(space.clip_start, sc.camera.data.clip_start)
    info = dict(
        shot=shot["id"],
        start_in_master=shot["start"],
        presentation=shot["kind"],
        camera=_camera(sc),
        clock=_clock(sc),
        objects=len(sc.objects),
        action_count=len(bpy.data.actions),
        rebuild_animation=rebuild,
        input_digest=hashlib.sha256(json.dumps(recipe, sort_keys=True).encode()).hexdigest(),
    )
    sc[_METADATA] = json.dumps(info, sort_keys=True)
    for text in bpy.data.texts:
        text.use_module = False
    guide = bpy.data.texts.get(_GUIDE) or bpy.data.texts.new(_GUIDE)
    guide.clear()
    message = (
        "Saved surface is a snapshot. Motion driven by Python handlers, including ocean waves, "
        "requires a rebuild from the studio repository. Native keyframes can still play."
        if rebuild
        else "Native Blender animation is available on the timeline."
    )
    guide.write(
        f"PIKA STUDIO  /  {shot['id']}  /  {shot['kind']}\n\n"
        f"{shot['purpose']}\n\n"
        f"Local Blender frame 1 is shot frame 0 and master frame {shot['start']}.\n"
        f"Frames 1 through {sc.frame_end} at {info['clock']['fps']:g} fps. "
        f"{sc.render.resolution_x} × {sc.render.resolution_y}, {sc.render.engine}, "
        f"{sc.cycles.samples} samples, {sc.view_settings.view_transform}.\n\n"
        "The camera opens in a lightweight solid preview. F12 renders the lighting and materials.\n"
        "Numpad 0 leaves camera view. Shift Alt Z toggles overlays.\n"
        "Output goes to the renders folder beside this file. Select a writable location before rendering.\n\n"
        f"{message}\n"
        "Bundled scripts are source references only. Leave automatic execution off.\n"
        f"Builder in the repository: scenes/{shot['module']}.py\n"
    )
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == "TEXT_EDITOR":
                area.spaces.active.text = guide
                area.spaces.active.show_word_wrap = True
    return info


def _relative(path):
    if not path.startswith("//"):
        return False
    rest = path[2:]
    return (
        bool(rest)
        and not PurePosixPath(rest).is_absolute()
        and not PureWindowsPath(rest).drive
        and "\\" not in rest
        and ".." not in PurePosixPath(rest).parts
    )


def _verify_structure(sc):
    _check(_METADATA in sc, "Missing delivery metadata")
    info = json.loads(sc[_METADATA])
    _check(sc.frame_current == sc.frame_start == 1 and sc.frame_subframe == 0, "Not on shot frame zero")
    _check(
        sc.camera and sc.camera.name in sc.objects and sc.camera.type == "CAMERA", "Missing scene camera"
    )
    _check(sc.camera.data in bpy.data.cameras.values(), "Camera data link is broken")
    current = _camera(sc)
    expected = info["camera"]
    _check(
        current["name"] == expected["name"]
        and current["lens"] == expected["lens"]
        and np.allclose(current["matrix"], expected["matrix"], atol=1e-6, rtol=1e-6),
        "Changed opening camera",
    )
    _check(_clock(sc) == info["clock"], "Render settings or shot clock changed")
    _check(sc.get("start_in_master") == info["start_in_master"], "Shot origin mismatch")
    _check(len(sc.objects) == info["objects"], "Scene object count changed")
    _check(
        _GUIDE in bpy.data.texts and bpy.data.texts[_GUIDE].as_string().strip(), "Missing artist notes"
    )
    _check(not any(t.use_module for t in bpy.data.texts), "Text registered for execution")
    _check(not bpy.data.libraries, "External library link")
    _check(all(p.directory == b"//" for p in _browsers()), "Absolute file browser start directory")
    _check(_relative(sc.render.filepath), "Output must be relative to the blend")
    for path in bpy.utils.blend_paths(packed=True):
        _check(not path or _relative(path), "Nonportable datablock path")
    _check(not any(bpy.utils.blend_paths()), "Unpacked dependency")
    _check(not any(t.filepath for t in bpy.data.texts), "External text path")
    names = []
    for image in _file_images():
        _check(image.packed_files and _relative(image.filepath), f"Missing packed image {image.name}")
        for part in image.packed_files:
            _check(
                part.packed_file.size > 0 and _relative(part.filepath),
                f"Bad packed path for {image.name}",
            )
            names.append(part.filepath)
        _check(min(image.size) > 0, f"Could not decode {image.name}")
    views = _views(bpy.context.screen)
    _check(views, "No 3D view on opening workspace")
    for v in views:
        _check(
            v.region_3d.view_perspective == "CAMERA"
            and v.camera == sc.camera
            and not v.lock_camera
            and v.shading.type == "SOLID"
            and v.shading.color_type == "MATERIAL"
            and not v.overlay.show_overlays
            and not v.show_gizmo,
            "Opening viewport changed",
        )
    return dict(
        **info,
        packed_images=names,
        texts=len(bpy.data.texts),
        collections=[c.name for c in sc.collection.children],
        workspace=bpy.context.screen.name,
        actions_after_open=len(bpy.data.actions),
        opening_frame=sc.frame_current,
        verified_views=len(views),
    )


def _png(path):
    image = bpy.data.images.load(str(path), check_existing=False)
    try:
        image.colorspace_settings.name = "Non-Color"
        w, h = image.size
        _check(w * h > 0 and image.file_format == "PNG", "A readable PNG is required")
        data = np.empty(w * h * 4, dtype=np.float32)
        image.pixels.foreach_get(data)
        return np.rint(data.reshape(h, w, 4)[:, :, :3] * 255).astype(np.int16)
    finally:
        bpy.data.images.remove(image)


def _compare(scene, reference, device):
    # Match the render driver's backend selection in this new process.
    from blender import graphics

    backend = graphics(scene, device)
    with tempfile.TemporaryDirectory() as work:
        render = Path(work) / "reopened.png"
        scene.render.filepath = str(render)
        bpy.ops.render.render(write_still=True)
        a, b = _png(reference), _png(render)
        _check(a.shape == b.shape, "Reference and reopened render have different dimensions")
        delta = np.abs(a - b)
        return dict(
            device=backend,
            reference=reference.name,
            width=a.shape[1],
            height=a.shape[0],
            mean_absolute=float(delta.mean()),
            p99=float(np.percentile(delta, 99)),
            maximum=int(delta.max()),
            identical_rgb=bool(delta.max() == 0),
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("blend", type=Path)
    parser.add_argument("--reference", type=Path)
    parser.add_argument("--report", type=Path)
    parser.add_argument("--device", default="auto")
    parser.add_argument("--mean-tolerance", type=float, default=0.1)
    parser.add_argument("--p99-tolerance", type=float, default=1.0)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    blend = args.blend.resolve()
    reference = args.reference.resolve() if args.reference else None
    report = args.report.resolve() if args.report else None
    _check(blend.is_file() and blend.suffix.lower() == ".blend", "Choose a saved Blender scene")
    _check(
        not report or (report.suffix == ".json" and report not in (reference, blend)),
        "Choose a JSON report path",
    )
    _check(
        "--disable-autoexec" in sys.argv[: sys.argv.index("--")], "Start Blender with --disable-autoexec"
    )
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    bpy.ops.wm.open_mainfile(filepath=str(blend), load_ui=True, use_scripts=False)
    sc = bpy.context.scene
    result = _verify_structure(sc)
    result.update(file=blend.name, comparison=None, verified=True)
    if reference:
        comparison = _compare(sc, reference, args.device)
        result["comparison"] = comparison
        result["verified"] = (
            comparison["mean_absolute"] <= args.mean_tolerance
            and comparison["p99"] <= args.p99_tolerance
        )
    payload = json.dumps(result, indent=2, ensure_ascii=False)
    if report:
        report.parent.mkdir(exist_ok=True, parents=True)
        report.write_text(payload + "\n", encoding="utf-8")
    print(payload, flush=True)
    _check(result["verified"], "Inspect the shot-local frame-zero difference")


if __name__ == "__main__":
    main()
