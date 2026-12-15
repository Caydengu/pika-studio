"""Proof that a named mesh mask survives shading in the target Cycles build."""

import argparse
import ast
import json
from pathlib import Path
import sys
import os


def names(root):
    """Collect literal uses of the pilot's shader builders without importing scene code."""
    masks = {}
    for path in sorted(root.rglob("*.py")):
        for entry in ast.walk(ast.parse(path.read_text(encoding="utf8"))):
            label, socket = None, "Fac"
            if isinstance(entry, ast.Call) and entry.args:
                if isinstance(entry.func, ast.Attribute) and entry.func.attr == "attribute":
                    label = entry.args[0]
                    if len(entry.args) > 1:
                        socket = ast.literal_eval(entry.args[1])
                elif (
                    isinstance(entry.func, ast.Name)
                    and entry.func.id == "field"
                    and path.stem == "wreck"
                ):
                    label = entry.args[0]
            if isinstance(entry, ast.Assign) and any(
                getattr(k, "attr", "") == "attribute_name" for k in entry.targets
            ):
                label = entry.value
            if isinstance(label, ast.Constant) and isinstance(label.value, str):
                masks[label.value] = socket
    return dict(sorted(masks.items()))


def _draw(values, output):
    """One diffuse-free scalar swatch and one zero control per mask."""
    import bpy

    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = 2
    sc.cycles.use_denoising = False
    sc.render.resolution_x = len(values) * 24
    sc.render.resolution_y = 48
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"
    sc.view_settings.view_transform = "Standard"
    bpy.ops.object.camera_add(location=(0, 0, 4))
    sc.camera = bpy.context.object
    cam = sc.camera.data
    cam.type = "ORTHO"
    cam.ortho_scale = max(len(values), 2)
    for i, (key, socket) in enumerate(values.items()):
        vector = socket == "Vector"
        m = bpy.data.materials.new("Test " + key)
        m.use_nodes = True
        nodes = m.node_tree.nodes
        attr = nodes.new("ShaderNodeAttribute")
        attr.attribute_name = key
        emit = nodes.new("ShaderNodeEmission")
        m.node_tree.links.new(attr.outputs[socket], emit.inputs["Color" if vector else "Strength"])
        m.node_tree.links.new(emit.outputs[0], nodes.get("Material Output").inputs["Surface"])
        for j in range(2):
            bpy.ops.mesh.primitive_plane_add(
                size=0.84, location=(i + 0.5 - len(values) * 0.5, j - 0.5, 0)
            )
            ob = bpy.context.object
            a = ob.data.attributes.new(key, "FLOAT_VECTOR" if vector else "FLOAT", "POINT")
            for p in a.data:
                if vector:
                    p.vector = (j, j, j)
                else:
                    p.value = j
            ob.data.materials.append(m)
    sc.render.filepath = str(output)
    bpy.ops.render.render(write_still=True)


def failures(image, masks):
    """White on the top row, black on the bottom. Ignore antialiased edges."""
    from PIL import Image

    with Image.open(image) as src:
        data = src.convert("RGB")
        if data.size != (24 * len(masks), 48):
            raise ValueError("Unexpected mask target dimensions")
        return [
            name
            for i, name in enumerate(masks)
            if min(data.getpixel((24 * i + 12, 12))) < 242 or max(data.getpixel((24 * i + 12, 36))) > 12
        ]


def run(masks, folder):
    from .renderer import run_blender
    from .project import executable, need, write

    need(bool(masks), "No literal shader masks to test")
    folder = Path(folder).absolute()
    folder.mkdir(parents=True, exist_ok=True)
    spec = folder / "target.json"
    target = folder / "target.png"
    write(spec, masks)
    target.unlink(missing_ok=True)
    run_blender(
        [
            executable("blender"),
            "-b",
            "--factory-startup",
            "--disable-autoexec",
            "-t",
            "2",
            "--python-exit-code",
            "11",
            "-P",
            str(Path(__file__).resolve()),
            "--",
            str(spec),
        ],
        dict(os.environ),
        folder / "process.log",
        [target],
    )
    return failures(target, masks)


def main():
    from .project import Episode

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--episode", default="habakkuk")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    episode = Episode(args.episode)
    if episode.parent:
        parser.error("Run mask checks on the source episode")
    masks = names(episode.home / "scenes")
    bad = run(masks, args.out or episode.path("masks"))
    if bad:
        raise SystemExit("Unexpected Cycles mask response for " + ", ".join(bad))
    print(f"Verified {len(masks)} mask names on CPU. Check target.json and target.png.")


if __name__ == "__main__":
    if "bpy" in sys.modules:
        spec = Path(sys.argv[-1])
        _draw(json.loads(spec.read_text()), spec.with_suffix(".png"))
    else:
        main()
