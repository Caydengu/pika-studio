"""Write relocatable mesh animation using Blender 4.2's native simulation cache."""

from contextlib import contextmanager
from pathlib import Path
import json
import sys

import bpy


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _describe(obj, scene):
    name = obj.name
    _require(obj.type == "MESH" and scene.objects.get(name) == obj, f"Expected a scene mesh: {name}")
    mesh = obj.data
    _require(obj.mode == "OBJECT" and not obj.library and not mesh.library, f"Need local object: {name}")
    _require(mesh.users == 1 and mesh.vertices and mesh.polygons, f"Need independent mesh faces: {name}")
    _require(not mesh.shape_keys and not mesh.animation_data, f"Animated mesh datablock: {name}")
    _require(not obj.vertex_groups and not mesh.has_custom_normals, f"Weights or custom normals: {name}")
    _require(len(mesh.uv_layers) <= 1, f"Multiple UV layers: {name}")
    _require(not any(m.type == "NODES" for m in obj.modifiers), f"Existing Geometry Nodes: {name}")
    fields = {}
    for a in mesh.attributes:
        if a.is_required or a.is_internal or a.name in {"material_index", "sharp_face", "sharp_edge"}:
            continue
        if a.domain == "CORNER" and a.name in mesh.uv_layers:
            continue
        _require(
            a.domain == "POINT" and a.data_type in {"FLOAT", "FLOAT_VECTOR"},
            f"Unsupported mesh attribute on {name}: {a.name} ({a.domain}, {a.data_type})",
        )
        fields[a.name] = a.data_type
    return dict(
        name=name,
        mesh=mesh.name,
        vertices=len(mesh.vertices),
        edges=len(mesh.edges),
        loops=len(mesh.loops),
        polygons=len(mesh.polygons),
        attributes=fields,
        first=0,
        last=scene.frame_end + 1,
    )


def _group():
    """Both entry and update receive this frame's input. No previous state feeds back."""
    group = bpy.data.node_groups.new("Pika • Recorded surface", "GeometryNodeTree")
    for direction in ("INPUT", "OUTPUT"):
        group.interface.new_socket(name="Geometry", in_out=direction, socket_type="NodeSocketGeometry")
    source = group.nodes.new("NodeGroupInput")
    initial = group.nodes.new("GeometryNodeSimulationInput")
    record = group.nodes.new("GeometryNodeSimulationOutput")
    output = group.nodes.new("NodeGroupOutput")
    initial.pair_with_output(record)
    for node, xy in zip((source, initial, record, output), ((-540, 0), (-260, -140), (60, 0), (330, 0))):
        node.location = xy
    group.links.new(source.outputs["Geometry"], initial.inputs["Geometry"])
    group.links.new(source.outputs["Geometry"], record.inputs["Geometry"])
    group.links.new(record.outputs["Geometry"], output.inputs["Geometry"])
    return group


@contextmanager
def _select(objects):
    """Only the requested objects participate in Blender's batch operator."""
    layer = bpy.context.view_layer
    active = layer.objects.active
    selected = list(bpy.context.selected_objects)
    visibility = []
    try:
        for obj in selected:
            obj.select_set(False)
        for obj in objects:
            anim = obj.animation_data
            curve = anim.action.fcurves.find("hide_viewport") if anim and anim.action else None
            if curve:
                visibility.append((obj, obj.hide_viewport, curve, curve.mute))
                curve.mute = True
                obj.hide_viewport = False
        layer.update()
        for obj in objects:
            _require(obj.visible_get() and not obj.hide_select, f"Cannot select for bake: {obj.name}")
            obj.select_set(True)
        layer.objects.active = objects[0]
        _require(set(bpy.context.selected_objects) == set(objects), "Incomplete bake selection")
        yield
    finally:
        for obj in bpy.context.selected_objects:
            obj.select_set(False)
        for obj, hidden, curve, muted in reversed(visibility):
            curve.mute = muted
            obj.hide_viewport = hidden
        for obj in selected:
            obj.select_set(True)
        layer.objects.active = active


@contextmanager
def _handler_errors():
    # Blender prints handler exceptions via sys.excepthook and can still return FINISHED.
    errors = []
    previous = sys.excepthook

    def capture(kind, exc, tb):
        if not errors:
            errors.append(exc)
        previous(kind, exc, tb)

    sys.excepthook = capture
    try:
        yield
        if errors:
            raise RuntimeError("A Blender callback failed during the mesh bake") from errors[0]
    finally:
        sys.excepthook = previous


def _check_cache(folder, row):
    """Check Blender 4.2 cache coverage and fixed topology without reloading the animation."""
    base = folder / row["directory"][2:] / str(row["bake_id"])
    expected = {"position": "FLOAT_VECTOR", **row["attributes"]}
    static = None
    for frame in range(row["first"], row["last"] + 1):
        path = base / "meta" / f"{frame:05d}_00000.json"
        data = json.loads(path.read_text(encoding="utf8"))["items"]["0"]["data"]
        _require("mesh" in data, f"Empty simulation sample: {path}")
        mesh = data["mesh"]
        for key, count in (
            ("vertices", "vertices"),
            ("edges", "edges"),
            ("corners", "loops"),
            ("polygons", "polygons"),
        ):
            _require(mesh[f"num_{key}"] == row[count], f"Changed {key}: {path}")
        attrs = {a["name"]: a for a in mesh["attributes"]}
        for key, kind in expected.items():
            attr = attrs.pop(key, {})
            _require(attr.get("domain") == "POINT" and attr["type"] == kind, f"Missing {key}: {path}")
            blob = attr["data"]
            _require(
                isinstance(blob.get("name"), str)
                and blob["name"].endswith(".blob")
                and not any(x in blob["name"] for x in ["/", "\\", ":"]),
                f"Invalid cache filename: {path}",
            )
            _require(
                blob["size"] == row["vertices"] * (4 if kind == "FLOAT" else 12),
                f"Wrong {key} size: {path}",
            )
            _require(
                (base / "blobs" / blob["name"]).stat().st_size >= blob["start"] + blob["size"],
                f"Short {key}: {path}",
            )
        # Fixed arrays are shared by Blender across samples. Reject rewrites, even at equal counts.
        current = (mesh["poly_offsets"], mesh["materials"], attrs)
        if static is None:
            static = current
        _require(current == static, f"Topology or static mesh layers were rewritten: {path}")


def install_and_bake(scene, objects, destination: Path):
    """Bake all prepared mesh callbacks in one pass. See docs/MESH_BAKE.md for the contract."""
    _require(bpy.app.version[:2] == (4, 2), "This cache writer targets Blender 4.2")
    _require(
        scene == bpy.context.scene and scene.frame_start == 1, "Expected active scene starting at 1"
    )
    _require(scene.render.frame_map_old == scene.render.frame_map_new, "Time remapping is unsupported")
    _require(destination.is_absolute() and destination.suffix == ".blend", "Need absolute .blend path")
    _require(
        destination.parent.is_dir() and not any(destination.parent.iterdir()), "Need an empty folder"
    )
    objects = list(objects)
    _require(objects and len(set(objects)) == len(objects), "Expected distinct input meshes")
    handlers = bpy.app.handlers.frame_change_pre
    callbacks = list(handlers)
    _require(callbacks, "Missing frame_change_pre simulation callbacks")
    rows = [_describe(obj, scene) for obj in objects]
    group = _group()
    for i, obj in enumerate(objects):
        mod = obj.modifiers.new("Recorded motion", "NODES")
        obj.modifiers.move(len(obj.modifiers) - 1, 0)
        mod.node_group = group
        mod.bake_directory = f"//cache/{i:04d}"
    bpy.context.view_layer.update()
    for obj, row in zip(objects, rows):
        mod = obj.modifiers[0]
        bake = mod.bakes[0]
        bake.use_custom_simulation_frame_range = True
        bake.frame_start = row["first"]
        bake.frame_end = row["last"]
        row.update(modifier=mod.name, bake_id=bake.bake_id, directory=mod.bake_directory)

    def save(path, compress):
        result = bpy.ops.wm.save_as_mainfile(filepath=str(path), relative_remap=False, compress=compress)
        _require(result == {"FINISHED"}, "Blender failed to save the scene")

    staging = destination.with_suffix(".partial.blend")
    prefs = bpy.context.preferences.filepaths
    versions = prefs.save_version
    prefs.save_version = 0
    try:
        # Blender resolves // against the current blend file during the bake.
        save(staging, False)
        with _handler_errors():
            with _select(objects):
                result = bpy.ops.object.simulation_nodes_cache_bake(selected=True)
                _require(result == {"FINISHED"}, "Blender failed to bake the selected meshes")
            # Restore the editable base meshes as well as the evaluated view.
            scene.frame_set(1)
        _require(list(handlers) == callbacks, "Frame callbacks changed during the bake")
        for row in rows:
            _check_cache(destination.parent, row)
        for callback in callbacks:
            handlers.remove(callback)
        save(destination, True)
    finally:
        prefs.save_version = versions
        staging.unlink(missing_ok=True)
    return rows
