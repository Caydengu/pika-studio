"""Blender process for authoring or independently testing a portable Pika wave bake."""

import hashlib
import importlib
import json
from pathlib import Path
import sys

import bpy
import numpy as np


def require(test, message):
    if not test:
        raise ValueError(message)


def _array(attr):
    scalar = attr.data_type == "FLOAT"
    values = np.empty(len(attr.data) * (1 if scalar else 3), dtype=np.float32)
    attr.data.foreach_get("value" if scalar else "vector", values)
    return values


def _sample(mesh, points=False):
    data = {}
    for attr in mesh.attributes:
        if (
            attr.domain != "POINT"
            or attr.data_type not in ("FLOAT", "FLOAT_VECTOR")
            or attr.is_internal
            or not len(attr.data)
        ):
            continue
        values = _array(attr)
        require(np.isfinite(values).all(), f"Nonfinite mesh field {mesh.name}, {attr.name}")
        data[attr.name] = {"sha256": hashlib.sha256(values).hexdigest()}
        if points:
            indices = np.linspace(0, len(values) - 1, min(64, len(values)), dtype=int)
            data[attr.name]["probe"] = values[indices].tolist()
    return data


def _scan(sc):
    """Find deformation including secondary spray and mist outside the sea object's list."""
    from mesh_bake import _describe, _handler_errors

    handlers = bpy.app.handlers.frame_change_pre
    require(handlers and not bpy.app.handlers.frame_change_post, "Expected pre-frame mesh updates")
    require(
        all(h.__module__ in {"swell", "breakers", "veil", "wash", "spindrift"} for h in handlers),
        "This writer only covers Pika's ocean callbacks",
    )
    registered = {o.name for h in handlers if hasattr(h, "swell") for o in h.swell[1].motion_meshes}
    meshes = {o.data.name: o for o in sc.objects if o.type == "MESH" and len(o.data.vertices)}
    names = set(registered)
    with _handler_errors():
        sc.frame_set(1)
        start = {name: _sample(ob.data) for name, ob in meshes.items()}
        for frame in sorted({2, max(1, sc.frame_end // 2), sc.get("beat_crest", sc.frame_end)}):
            sc.frame_set(frame)
            for name, ob in meshes.items():
                if ob.name not in names and _sample(ob.data) != start[name]:
                    names.add(ob.name)
        sc.frame_set(1)
    objects = [sc.objects[name] for name in sorted(names)]
    require(objects and registered, "No active spectral ocean")
    rows = [_describe(obj, sc) for obj in objects]
    cost = sum(
        r["vertices"] * (12 + sum(4 if t == "FLOAT" else 12 for t in r["attributes"].values()))
        for r in rows
    ) * (sc.frame_end + 2)
    data = dict(
        animated=rows,
        approx_dynamic_bytes=cost,
        callbacks=[h.__module__ for h in handlers],
        unique_meshes=len(meshes),
    )
    print("PIKA MOTION", json.dumps(data), flush=True)
    return objects, data


def _prepare(job):
    from blender import prepare

    recipe = job["recipe"]
    code = Path(job["home"]) / "scenes"
    sys.path.insert(0, str(code))
    shot = recipe["shot"]
    sc, _ = prepare(recipe, "cpu")
    importlib.import_module(shot["module"]).build(shot["id"])
    require(
        sc.camera and sc.frame_start == 1 and sc.frame_end == shot["end"] - shot["start"],
        "Shot clock or camera differs from the production recipe",
    )
    sc.frame_set(1)
    bpy.context.view_layer.update()
    return sc, code


def _shutter(objects):
    """Preserve which source meshes are sampled for deformation in Cycles 4.2."""
    data = {}
    for obj in objects:
        # A callback alone changes coordinates between frames. The new
        # recording modifier would also start sampling deformation over
        # the exposure. Keep the source stack's motion treatment.
        stack = [m.type for m in obj.modifiers]
        source = obj.cycles.use_deform_motion
        render = bool(stack and source)
        if render != source:
            obj.cycles.use_deform_motion = render
            obj.update_tag()
        data[obj.name] = dict(original_stack=stack, original_setting=source, deformation=render)
    return data


def _check_shutter(obj, row):
    stack = [m.type for m in list(obj.modifiers)[1:]]
    require(
        isinstance(row, dict)
        and row.get("original_stack") == stack
        and type(row.get("original_setting")) is bool
        and row.get("deformation") is bool(stack and row["original_setting"])
        and obj.cycles.use_deform_motion == row["deformation"],
        f"Recorded shutter differs from the source on {obj.name}",
    )


def _pack(sc, code, recipe):
    import scene_delivery as delivery

    for relative in sorted(recipe["hashes"]):
        path = Path(relative)
        if "scenes" not in path.parts or path.suffix not in {".py", ".cpp"}:
            continue
        source = Path(*path.parts[path.parts.index("scenes") + 1 :])
        text = bpy.data.texts.new(source.as_posix())
        text.write((code / source).read_text(encoding="utf-8"))
    bpy.ops.file.pack_all()
    for image in bpy.data.images:
        if image.packed_file:
            image.filepath_raw = "//textures/" + Path(image.filepath).name
    sc.render.filepath = "//renders/" + recipe["shot"]["id"] + "_"
    info = delivery.prepare_for_artist(sc, recipe)
    info.update(rebuild_animation=False, motion="pika-recorded-surface-v1")
    sc[delivery._METADATA] = json.dumps(info, sort_keys=True)
    guide = bpy.data.texts[delivery._GUIDE]
    notes = guide.as_string()
    first, last = notes.index("Saved surface"), notes.index("Bundled scripts")
    guide.clear()
    guide.write(
        notes[:first] + "Recorded surface motion. Keep the cache folder beside this file.\n"
        "The first Geometry Nodes modifier reads baked sea and spray geometry.\n"
        "Camera, transforms, lights and materials remain editable. Use the studio\n"
        "source for wave changes. Subframes interpolate between integer samples.\n"
        "See motion.json for the deformation blur settings of each recorded mesh.\n"
        "The film samples a continuous simulation. Fast spray may differ on subframes.\n" + notes[last:]
    )


def _prepare_bake(job):
    import shutil
    from mesh_bake import install_and_bake, _handler_errors

    sc, code = _prepare(job)
    objects, scan = _scan(sc)
    if job["mode"] == "inspect":
        return scan
    dest = Path(job["destination"])
    require(
        shutil.disk_usage(dest.parent).free > scan["approx_dynamic_bytes"] + job["reserve"],
        "Insufficient working space for geometry cache and requested reserve",
    )
    _pack(sc, code, job["recipe"])
    # Capture the actual source arrays through a separate solve. Retain a small
    # profile for testing interpolation and a full digest for each integer sample.
    reference = {}
    with _handler_errors():
        for f in range(sc.frame_end + 2):
            sc.frame_set(f)
            reference[str(f)] = {obj.name: _sample(obj.data, True) for obj in objects}
            if not f % 8:
                print("PIKA TRUTH", f, flush=True)
        sc.frame_set(1)
    print("PIKA RECORD", dest.name, flush=True)
    shutter = _shutter(objects)
    rows = install_and_bake(sc, objects, dest)
    return dict(
        **scan, recorded=rows, shutter=shutter, reference=reference, blender=bpy.app.version_string
    )


def _review(job):
    import scene_delivery as delivery
    from mesh_bake import _check_cache

    dest = Path(job["destination"])
    data = json.loads((dest.parent / "motion.json").read_text())
    require(
        "FINISHED" in bpy.ops.wm.open_mainfile(filepath=str(dest), load_ui=True, use_scripts=False),
        "Could not open archived blend",
    )
    sc = bpy.context.scene
    report = delivery._verify_structure(sc)
    require(
        not report["rebuild_animation"] and not bpy.app.handlers.frame_change_pre, "A handler is active"
    )
    require(report["motion"] == "pika-recorded-surface-v1", "Not a motion delivery")
    if "shutter" in data:
        require(
            set(data["shutter"]) == {r["name"] for r in data["recorded"]},
            "Missing mesh shutter settings",
        )
    for i, row in enumerate(data["recorded"]):
        obj = sc.objects[row["name"]]
        require(obj.data.name == row["mesh"] and len(obj.modifiers), "Missing surface")
        mod = obj.modifiers[0]
        require(
            mod.type == "NODES"
            and mod.name == row["modifier"]
            and mod.show_render
            and mod.show_viewport
            and mod.bake_directory == row["directory"] == f"//cache/{i:04d}"
            and mod.bakes[0].bake_id == row["bake_id"]
            and row["first"] == 0
            and row["last"] == sc.frame_end + 1,
            "Wrong simulation link",
        )
        if "shutter" in data:
            _check_shutter(obj, data["shutter"][obj.name])
        _check_cache(dest.parent, row)
        # Inspect upstream of any deliberate production modifiers. Never resave.
        for downstream in list(obj.modifiers)[1:]:
            downstream.show_viewport = False
        anim = obj.animation_data
        curve = anim.action.fcurves.find("hide_viewport") if anim and anim.action else None
        if curve:
            curve.mute = True
        obj.hide_viewport = False
    total = sc.frame_end
    # Enter at the last frame and jump back across the cut before checking
    # every integer sample. Include shutter handles and the first/last intervals.
    checks = list(dict.fromkeys([total, 0, 1, 2, total + 1, total // 2, *range(3, total)]))
    half = [0, 1, max(1, total // 2), total - 1, total]
    reference = data["reference"]
    require(set(reference) == {str(f) for f in range(total + 2)}, "Incomplete reference")
    count = 0
    max_error = 0.0
    for f in checks + [x + 0.5 for x in half] + [total, 1]:
        sc.frame_set(int(f), subframe=f - int(f))
        graph = bpy.context.evaluated_depsgraph_get()
        for row in data["recorded"]:
            name = row["name"]
            mesh = sc.objects[name].evaluated_get(graph).data
            require(
                len(mesh.vertices) == row["vertices"] and len(mesh.polygons) == row["polygons"],
                f"Geometry changed at {name} {f}",
            )
            a = reference[str(int(f))][name]
            current = _sample(mesh, True)
            require(
                current.keys() == a.keys() and "position" in current, f"Fields changed at {name} {f}"
            )
            for k, field in current.items():
                if int(f) == f:
                    require(field["sha256"] == a[k]["sha256"], f"Mismatch at {name} {f}, {k}")
                    count += 1
                else:
                    b = reference[str(int(f) + 1)][name][k]["probe"]
                    expect = (np.array(a[k]["probe"]) + np.array(b)) * 0.5
                    measured = np.array(field["probe"])
                    err = float(np.max(np.abs(expect - measured)))
                    max_error = max(max_error, err)
                    require(
                        np.allclose(expect, measured, rtol=2e-6, atol=2e-5),
                        f"Interpolation mismatch {name} {f}, {k} by {err}",
                    )
        if not f % 8:
            print("PIKA CHECK", f, flush=True)
    return dict(
        structure=report,
        integers=checks,
        half_frames=[f + 0.5 for f in half],
        max_probe_abs_error=max_error,
        integer_field_checks=count,
        shutter=data.get("shutter"),
        blender=bpy.app.version_string,
    )


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    task = json.loads(Path(sys.argv[sys.argv.index("--") + 1]).read_text())
    result = _review(task) if task["mode"] == "verify" else _prepare_bake(task)
    Path(task["report"]).write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
