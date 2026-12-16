"""Read a verified moving camera, export its keys and reopen the FBX in a blank scene."""

from pathlib import Path
import math
import sys
import json
import hashlib

import bpy
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view

sys.path.insert(0, str(Path(__file__).resolve().parent))
from angle_camera import _angle, check_camera, ready
from scene_delivery import _check


def _sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def gate(sc):
    r = sc.render
    _check(
        r.pixel_aspect_x == r.pixel_aspect_y and not r.use_border,
        "Choose a full gate with square pixels",
    )
    return [r.resolution_x, r.resolution_y]


def controls(sc, cam):
    # Pick virtual landmarks once from the first camera, then keep them fixed
    # in the world, including on the return through the FBX importer.
    gate_w, gate_h = gate(sc)
    d = cam.data
    _check(
        d.sensor_fit == "HORIZONTAL" and gate_w >= gate_h and d.type == "PERSP",
        "Use a horizontal filmback",
    )
    pp = (0.5 - d.shift_x, 0.5 + d.shift_y * gate_w / gate_h)
    foc = d.lens * gate_w / d.sensor_width
    keys = [
        (0.20, 0.25, 99),
        (0.48, 0.245, 147),
        (0.75, 0.23, 121),
        (0.32, 0.52, 76),
        (0.68, 0.53, 180),
        (0.19, 0.74, 122),
        (0.51, 0.77, 156),
        (0.82, 0.74, 107),
    ]
    points = []
    for u, v, z in keys:
        obj = Vector(((u - pp[0]) * gate_w * z / foc, (pp[1] - v) * gate_h * z / foc, -z))
        points.append(list(cam.matrix_world @ obj))
    return points


def capture(sc, cam, pts, frame):
    w, h = gate(sc)
    d = cam.data
    pixels = []
    for p in pts:
        q = world_to_camera_view(sc, cam, Vector(p))
        _check(q.z > 0 and 0 < q.x < 1 and 0 < q.y < 1, "Choose camera controls inside the frame")
        pixels.append([w * q.x, h * (1 - q.y)])
    return dict(
        frame=frame,
        position=list(cam.matrix_world.translation),
        rotation_xyz=list(cam.rotation_euler),
        world=[list(r) for r in cam.matrix_world],
        focus_m=d.dof.focus_distance,
        lens_mm=d.lens,
        shift=[d.shift_x, d.shift_y],
        targets_px=pixels,
    )


def blank(data):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.frame_start, sc.frame_end = 1, len(data["frames"])
    sc.render.resolution_x, sc.render.resolution_y = data["size_px"]
    sc.render.resolution_percentage = 100
    sc.render.fps = data["fps"]
    sc.render.fps_base = 1.0
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 1.0
    return sc


def export(data, dst):
    sc = blank(data)
    d = bpy.data.cameras.new(data["camera"])
    cam = bpy.data.objects.new(data["camera"], d)
    sc.collection.objects.link(cam)
    sc.camera = cam
    d.type = "PERSP"
    d.sensor_fit = "HORIZONTAL"
    d.sensor_width, d.sensor_height = data["gate_mm"]
    d.clip_start, d.clip_end = data["near_far_m"]
    d.dof.use_dof = True
    d.dof.aperture_fstop = data["fstop"]
    for frame in data["frames"]:
        k = frame["frame"]
        cam.location = frame["position"]
        cam.rotation_euler = frame["rotation_xyz"]
        d.shift_x, d.shift_y = frame["shift"]
        d.lens = frame["lens_mm"]
        d.dof.focus_distance = frame["focus_m"]
        for o, key in [
            (cam, "location"),
            (cam, "rotation_euler"),
            (d, "dof.focus_distance"),
            (d, "lens"),
        ]:
            o.keyframe_insert(key, frame=k)
    for o in [cam, d]:
        for curve in o.animation_data.action.fcurves:
            for key in curve.keyframe_points:
                key.interpolation = "LINEAR"
    sc.frame_set(1)
    _check(not bpy.data.filepath and len(sc.objects) == 1, "Only the camera may leave this scene")
    result = bpy.ops.export_scene.fbx(
        filepath=str(dst),
        use_selection=False,
        object_types={"CAMERA"},
        use_custom_props=False,
        bake_anim=True,
        bake_anim_use_all_actions=False,
        bake_anim_use_nla_strips=False,
        bake_anim_force_startend_keying=True,
        bake_anim_step=1.0,
        bake_anim_simplify_factor=0.0,
        axis_forward="-Z",
        axis_up="Y",
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_UNITS",
    )
    _check("FINISHED" in result and dst.is_file(), "Could not export camera")


def check(data, src):
    sc = blank(data)
    result = bpy.ops.import_scene.fbx(
        filepath=str(src), use_anim=True, anim_offset=0.0, use_image_search=False
    )
    _check("FINISHED" in result and len(sc.objects) == 1, "Reimport just the camera")
    cam = next(iter(sc.objects))
    _check(
        cam.type == "CAMERA" and cam.animation_data and sc.render.fps == data["fps"],
        "Missing camera action or wrong rate",
    )
    sc.camera = cam
    d = cam.data
    print(
        "IMPORT",
        d.sensor_fit,
        d.sensor_width,
        d.sensor_height,
        d.shift_x,
        d.shift_y,
        sc.render.fps,
        cam.animation_data.action.frame_range[:],
        flush=True,
    )
    worst = {}

    def error(key, score, frame):
        if key not in worst or score > worst[key]["error"]:
            worst[key] = dict(frame=frame, error=score)

    for q in data["frames"]:
        n = q["frame"]
        sc.frame_set(n)
        got = capture(sc, cam, data["targets_m"], n)
        error("position_m", math.dist(q["position"], got["position"]), n)
        error("focus_m", abs(q["focus_m"] - got["focus_m"]), n)
        error("lens_mm", abs(q["lens_mm"] - got["lens_mm"]), n)
        error("shift", math.dist(q["shift"], got["shift"]), n)
        error(
            "rotation_axis",
            max(abs(q["world"][r][c] - got["world"][r][c]) for r in range(3) for c in range(3)),
            n,
        )
        error(
            "target_px",
            max(math.dist(a, b) for a, b in zip(q["targets_px"], got["targets_px"], strict=True)),
            n,
        )
    print("ROUNDTRIP", json.dumps(worst), flush=True)
    return dict(
        blender=bpy.app.version_string,
        fbx_sha256=_sha(src),
        compared_frames=len(data["frames"]),
        filmback=[d.sensor_width, d.sensor_height],
        worst=worst,
    )


def run(job, out):
    k = job["camera"]
    sc = ready(job)
    (row,) = (r for r in job["plan"]["angles"] if r["id"] == k)
    sc.camera = cam = sc.objects[_angle(row)]
    sc.frame_set(1)
    check_camera(sc, row, 1)
    d = cam.data
    pts = controls(sc, cam)
    w, h = gate(sc)
    _check(
        sc.render.resolution_percentage == 100
        and not cam.parent
        and not cam.constraints
        and sc.render.fps_base == 1.0,
        "Check transform and rate",
    )
    data = dict(
        schema="pika-lens-v1",
        camera=k,
        scene_sha256=job["hash"],
        size_px=[w, h],
        fps=sc.render.fps,
        gate_mm=[d.sensor_width, d.sensor_width * h / w],
        fstop=d.dof.aperture_fstop,
        near_far_m=[d.clip_start, d.clip_end],
        shutter_frames=sc.render.motion_blur_shutter,
        colour=[sc.view_settings.view_transform, sc.view_settings.look],
        targets_m=pts,
        frames=[],
    )
    for n in range(1, sc.frame_end + 1):
        sc.frame_set(n)
        check_camera(sc, row, n)
        data["frames"].append(capture(sc, cam, pts, n))
    print("SOURCE", data["frames"][0]["position"], data["frames"][0]["targets_px"], flush=True)
    _check(_sha(Path(job["scene"])) == data["scene_sha256"], "Source changed")
    src = out / (k + ".fbx")
    (out / (k + ".json")).write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")
    export(data, src)
    record = check(data, src)
    (out / "roundtrip.json").write_text(json.dumps(record, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    path = Path(sys.argv[sys.argv.index("--") + 1])
    run(json.loads(path.read_text()), path.parent)
