"""Screen three ways to suggest air in the cutaway without editing the saved scene."""

import argparse
import hashlib
import json
import math
from pathlib import Path
import sys
import time

import bpy


def _check(ok, message):
    if not ok:
        raise ValueError(message)


def _sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def _node(tree, kind, name):
    node = tree.nodes.new("ShaderNode" + kind)
    node.label = name
    return node


def _math(tree, op, a, b):
    node = _node(tree, "Math", "Study · " + op.lower())
    node.operation = op
    for socket, value in zip(list(node.inputs)[:2], (a, b), strict=True):
        if isinstance(value, (int, float)):
            socket.default_value = value
        else:
            tree.links.new(value, socket)
    return node.outputs[0]


def _source(socket):
    _check(len(socket.links) == 1, "Check the duct material in the source file")
    return socket.links[0].from_socket


def _animate(tree, name, points):
    socket = _node(tree, "Value", name).outputs[0]
    for frame, val in points:
        socket.default_value = val
        socket.keyframe_insert("default_value", frame=frame)
    for curve in tree.animation_data.action.fcurves:
        if curve.data_path == socket.path_from_id("default_value"):
            for key in curve.keyframe_points:
                key.interpolation = "LINEAR"
    return socket


def reduce_mist():
    tree = bpy.data.materials["Illustration • flow inside the return"].node_tree
    volume = next(n for n in tree.nodes if n.type == "PRINCIPLED_VOLUME")
    density = volume.inputs["Density"]
    body = _source(density)
    light = _source(volume.inputs["Emission Strength"]).node
    _check(
        light.operation == "MULTIPLY" and _source(light.inputs[0]) == body,
        "Expected one common density driver",
    )
    weak = _math(tree, "MULTIPLY", body, 0.5)
    tree.links.new(weak, density)
    tree.links.new(weak, light.inputs[0])
    _check(
        _source(density) == _source(light.inputs[0]) == weak,
        "Mist pass must affect density and emission",
    )
    return tuple(tree.nodes["Vector Math.001"].inputs[1].default_value)


def reflected_light(axis):
    # This is a diagrammatic guide inside a sectioned wall. Position it
    # in world space so the angle and the pipe's moving aperture still count.
    tree = bpy.data.materials["Dull inner skin"].node_tree
    metal = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
    dot = tree.nodes["Vector Math.001"]
    _check(
        dot.operation == "DOT_PRODUCT" and tuple(dot.inputs[1].default_value) == axis,
        "Match the direction of the flow",
    )
    centre = _animate(tree, "Along bore", [(51, -0.13), (98, 0.39), (108, 0.50)])
    fade = _animate(tree, "Soft glint", [(51, 0.0), (61, 1.0), (98, 1.0), (108, 0.0)])
    delta = _math(tree, "SUBTRACT", dot.outputs["Value"], centre)
    dist = _math(tree, "MULTIPLY", delta, delta)
    bell = _math(tree, "POWER", math.e, _math(tree, "MULTIPLY", dist, -1 / (0.112**2)))
    gated = _math(tree, "MULTIPLY", fade, bell)
    ray = _node(tree, "LightPath", "Visible surface only")
    value = _math(tree, "MULTIPLY", gated, ray.outputs["Is Camera Ray"])
    metal.inputs["Emission Color"].default_value = (0.42, 0.71, 0.84, 1)
    tree.links.new(_math(tree, "MULTIPLY", value, 0.31), metal.inputs["Emission Strength"])


def run(argv):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=["original", "thin", "light", "clear"])
    p.add_argument("folder", type=Path)
    p.add_argument("--frames", type=int, nargs=2, metavar=("FIRST", "LAST"), default=(51, 128))
    p.add_argument("--width", type=int, default=360, choices=(270, 288, 360, 432, 540, 720, 1080))
    p.add_argument("--samples", type=int, default=16)
    args = p.parse_args(argv)
    sc = bpy.context.scene
    first, last = args.frames
    _check(
        sc.name == "pipes" and sc.frame_start == 1 and sc.frame_end == 128 and sc.render.fps == 24,
        "Use the 128-frame cutaway",
    )
    _check(1 <= first <= last <= sc.frame_end and 0 < args.samples <= 512, "Check range and samples")
    path = Path(bpy.data.filepath)
    before = _sha(path)
    folder = args.folder.absolute()
    folder.mkdir(parents=True, exist_ok=False)
    sc.cycles.device = "CPU"
    sc.cycles.samples = args.samples
    sc.cycles.denoiser = "OPENIMAGEDENOISE"
    sc.cycles.denoising_use_gpu = False
    sc.render.resolution_percentage = 100
    sc.render.resolution_x = args.width
    sc.render.resolution_y = args.width * 16 // 9
    sc.render.use_persistent_data = True
    if args.mode != "original":
        axis = reduce_mist()
        if args.mode in ("light", "clear"):
            reflected_light(axis)
        if args.mode == "clear":
            # Suppress the explanatory volume and retain only the travelling reflection.
            sc.objects["Window • circulation"].hide_render = True
    details = dict(
        source=before,
        script=_sha(Path(__file__)),
        blender=bpy.app.version_string,
        mode=args.mode,
        width=args.width,
        height=sc.render.resolution_y,
        samples=args.samples,
        frames=[],
    )
    for n in range(first, last + 1):
        sc.frame_set(n)
        start = time.perf_counter()
        out = folder / f"{n:04d}.png"
        sc.render.filepath = str(out)
        _check("FINISHED" in bpy.ops.render.render(write_still=True), "Failed frame")
        row = dict(frame=n, sha256=_sha(out), seconds=round(time.perf_counter() - start, 3))
        details["frames"].append(row)
        print("PIKA", args.mode, row, flush=True)
    _check(_sha(path) == before, "The packed source changed")
    (folder / "study.json").write_text(json.dumps(details, indent=2) + "\n")


if __name__ == "__main__":
    run(sys.argv[sys.argv.index("--") + 1 :])
