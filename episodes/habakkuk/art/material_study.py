"""One factor at a time on the packed Atlantic set. This script runs inside Blender."""

import argparse
from collections import Counter
from contextlib import contextmanager
import json
from pathlib import Path
import sys
from time import perf_counter

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "studio"))
from still_cameras import _digest, _check, _inspect, _switch, graphics

SEA = "Atlantic | white water"
ICE = "Frozen section | air, frozen pulp, melt channels"
DECK = "Apron | sealed joints, slush and abraded paint"
TESTS = {
    "waterline": ["ripples", "foam", "scatter", "ledges"],
    "ground": ["wet", "air"],
    "aircraft": ["metal"],
}


def _camera(sc):
    # Inactive linked scenes can return a stale matrix_world. These particular
    # print cameras are unparented with no constraints, so the basis is exact.
    cam = sc.camera
    _check(
        cam.parent is None and not cam.constraints and not cam.animation_data,
        "Use the locked print cameras",
    )
    basis = cam.matrix_basis
    _check(
        (basis.translation - cam.location).length < 1e-5 and cam.location.length > 0.1,
        "Check camera basis",
    )
    return dict(
        name=cam.name,
        lens=cam.data.lens,
        shift=[cam.data.shift_x, cam.data.shift_y],
        focus=cam.data.dof.focus_distance,
        fstop=cam.data.dof.aperture_fstop,
        matrix=[v for row in basis for v in row],
    )


def inventory(sc):
    """Count upstream nodes in the outer tree, with material slots counted only once."""
    mats = {slot.material for ob in sc.objects for slot in ob.material_slots if slot.material}
    rows = {}
    for mat in sorted(mats, key=lambda m: m.name):
        tree = mat.node_tree
        _check(tree and mat.use_nodes, "Expected material nodes")
        pending = [
            n
            for n in tree.nodes
            if n.type == "OUTPUT_MATERIAL" and n.is_active_output and n.target in {"ALL", "CYCLES"}
        ]
        _check(len(pending) == 1, "Check Cycles output on " + mat.name)
        linked = set()
        while pending:
            node = pending.pop()
            if node in linked:
                continue
            linked.add(node)
            pending.extend(link.from_node for s in node.inputs for link in s.links)
        rows[mat.name] = dict(
            outer_nodes=len(linked),
            shaders=sorted(
                {
                    n.type
                    for n in linked
                    if "BSDF" in n.type
                    or "VOLUME" in n.type
                    or n.type in {"EMISSION", "MIX_SHADER", "ADD_SHADER"}
                }
            ),
            attributes=sorted({n.attribute_name for n in linked if n.type == "ATTRIBUTE"}),
            sampled_images=sorted({n.image.name for n in linked if n.type == "TEX_IMAGE" and n.image}),
            groups=sorted({n.node_tree.name for n in linked if n.type == "GROUP"}),
        )
    return rows


def _pin(mat):
    (shader,) = (node for node in mat.node_tree.nodes if node.type == "BSDF_PRINCIPLED")
    return shader


@contextmanager
def omit(key):
    """Always restore every connection before moving to the next comparison."""
    fixes = []
    changes = []

    def replace(name, slot, value):
        mat = bpy.data.materials[name]
        sock = _pin(mat).inputs[slot]
        (link,) = sock.links
        upstream = link.from_socket
        mat.node_tree.links.remove(link)

        def restore():
            mat.node_tree.links.new(upstream, sock)

        fixes.append(restore)
        if value is not None:
            prior = sock.default_value
            if hasattr(prior, "__iter__"):
                prior = list(prior)
            fixes.append(lambda: setattr(sock, "default_value", prior))
            sock.default_value = value
        changes.append([name, slot, value])

    def zero_fields(name, attr_names):
        mat = bpy.data.materials[name]
        # Route each scalar field to a literal zero in the graph. Retain the
        # exact mesh, its attributes and every separate spray object.
        counts = Counter()
        for node in list(mat.node_tree.nodes):
            if node.type != "ATTRIBUTE" or node.attribute_name not in attr_names:
                continue
            for socket in node.outputs:
                for link in list(socket.links):
                    _check(
                        socket.type == "VALUE" and link.to_socket.type == "VALUE",
                        "Check how the attribute is read",
                    )
                    dest = link.to_socket
                    old = dest.default_value
                    mat.node_tree.links.remove(link)

                    def restore(s=socket, d=dest, v=old):
                        d.default_value = v
                        mat.node_tree.links.new(s, d)

                    fixes.append(restore)
                    dest.default_value = 0.0
                    counts[node.attribute_name] += 1
        _check(set(counts) == set(attr_names), "Check the exposed fields")
        changes.extend([[name, a, n] for a, n in sorted(counts.items())])

    try:
        if key == "ripples":
            replace(SEA, "Normal", None)
        elif key == "foam":
            zero_fields(SEA, {"foam", "Wash | entrained air"})
        elif key == "scatter":
            replace(ICE, "Subsurface Weight", 0.0)
        elif key == "ledges":
            zero_fields(ICE, {"Draining ledges"})
        elif key == "wet":
            replace(DECK, "Roughness", 0.68)
            replace(DECK, "Coat Weight", 0.0)
        elif key == "air":
            for side in (-1, 1):
                ob = bpy.data.objects["Low condensation | " + str(side)]
                _check(not ob.hide_render, "Check the low condensation objects")
                fixes.append(lambda o=ob: setattr(o, "hide_render", False))
                ob.hide_render = True
                changes.append([ob.name, "hide_render", True])
        elif key == "metal":
            for i in range(4):
                name = "Transport • Clad " + str(i)
                replace(name, "Base Color", list(bpy.data.materials[name].diffuse_color))
                replace(name, "Metallic", 0.952)
                replace(name, "Roughness", 0.21)
                replace(name, "Normal", None)
        else:
            _check(key == "finished", "Choose a comparison")
        yield changes
    finally:
        for restore in reversed(fixes):
            restore()


def run(argv):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("--device", default="auto")
    p.add_argument("--samples", type=int, default=64)
    p.add_argument("--percent", type=int, default=40)
    p.add_argument("--inspect", action="store_true")
    args = p.parse_args(argv)
    src = Path(bpy.data.filepath)
    before = _digest(src)
    info = _inspect()
    _check("waterline" in info and "crew" in info, "Use the prepared print scene")
    _check(1 <= args.percent <= 100 and 1 <= args.samples <= 1024, "Check scale and samples")
    folder = args.folder.absolute()
    folder.mkdir(parents=True, exist_ok=False)
    report = dict(
        source_sha256=before,
        script_sha256=_digest(Path(__file__)),
        version=bpy.app.version_string,
        percent=args.percent,
        samples=args.samples,
        views={},
        renders={},
    )
    for view, tests in TESTS.items():
        (sc,) = (s for s in bpy.data.scenes if s.get("print_camera") == view)
        _switch(sc)
        sc.frame_set(1)
        if "materials" not in report:
            report["materials"] = inventory(sc)
        _check(
            sc.render.engine == "CYCLES" and not sc.render.use_motion_blur and not sc.render.use_border,
            "Check print setup",
        )
        backend = graphics(sc, args.device)
        sc.render.resolution_percentage = args.percent
        sc.cycles.use_adaptive_sampling = False
        sc.cycles.samples = args.samples
        sc.cycles.use_animated_seed = False
        sc.cycles.seed = 1943
        sc.render.use_persistent_data = True
        sc.render.image_settings.color_depth = "16"
        sc.render.image_settings.file_format = "PNG"
        sc.render.image_settings.color_mode = "RGB"
        view_info = dict(
            camera=_camera(sc),
            transform=sc.view_settings.view_transform,
            look=sc.view_settings.look,
            seed=sc.cycles.seed,
            size=[n * args.percent // 100 for n in (sc.render.resolution_x, sc.render.resolution_y)],
            backend=backend,
        )
        report["views"][view] = view_info
        for test in ["finished"] + tests:
            with omit(test) as changed:
                label = view + "-" + test
                result = dict(view=view, test=test, changes=changed)
                report["renders"][label] = result
                if not args.inspect:
                    path = folder / (label + ".png")
                    sc.render.filepath = str(path)
                    a = perf_counter()
                    _check(
                        "FINISHED" in bpy.ops.render.render(write_still=True, scene=sc.name),
                        "Failed render",
                    )
                    result.update(seconds=round(perf_counter() - a, 3), sha256=_digest(path))
                print("PIKA STUDY " + label + " " + json.dumps(result, sort_keys=True), flush=True)
            _check(
                _camera(sc) == view_info["camera"] and inventory(sc) == report["materials"],
                "Changed view or shader setup",
            )
        sc.render.use_persistent_data = False
    _check(_digest(src) == before, "Print source changed")
    (folder / "study.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    run(sys.argv[sys.argv.index("--") + 1 :])
