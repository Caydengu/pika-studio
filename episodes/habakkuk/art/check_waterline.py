"""Test the close-water geometry in a relocated print or camera scene.

Run inside Blender with --disable-autoexec. No file or render is saved.
"""

import hashlib
import json
import sys

import bpy
from mathutils.kdtree import KDTree
import numpy as np


def require(ok, explanation):
    if not ok:
        raise ValueError(explanation)


def positions(items):
    a = np.empty((len(items), 3), np.float32)
    items.foreach_get("co", a.ravel())
    require(np.isfinite(a).all(), "Non-finite positions")
    return a


def edge_points(mesh):
    # Extract open mesh edges by counting the number of face loops at each.
    refs = np.empty(len(mesh.loops), "i")
    mesh.loops.foreach_get("edge_index", refs)
    valence = np.bincount(refs, minlength=len(mesh.edges))
    require(1 <= valence.min() <= valence.max() <= 2, "Loose or non-manifold sea edge")
    edge = np.empty((len(mesh.edges), 2), "i")
    mesh.edges.foreach_get("vertices", edge.ravel())
    return np.unique(edge[valence == 1].ravel())


def distance(points, targets):
    tree = KDTree(len(points))
    for i, point in enumerate(points):
        tree.insert(point, i)
    tree.balance()
    return max(tree.find(q)[-1] for q in targets)


def expected_rim(original):
    # Fixed, oriented perimeter of the short-wave quadrant on the original grid.
    g = original.reshape(1221, 1221, 3)
    p = np.concatenate([g[273, 666:775], g[273:395, 775], g[395, 775:666:-1], g[395:273:-1, 666]])
    d = np.roll(p, -1, axis=0) - p
    return np.concatenate([p, *[p + d * i / 8 for i in range(8)]])


def sea_test(mesh, expected, signature):
    require(len(mesh.polygons) == 2_326_174 and len(mesh.vertices) == 2_330_694, "Changed sea topology")
    points = positions(mesh.vertices)
    signature.update(points)
    rim = points[edge_points(mesh)]
    local = rim[(abs(rim[:, 0] - 70) < 70) & (abs(rim[:, 1] + 260) < 100)]
    require(len(local) == len(expected) == 4158, "Missing seam samples")
    gap = max(distance(local, expected), distance(expected, local))
    require(gap < 0.0002, f"Open join in the contact patch at {gap:.6f} m")
    return gap


def spray_test(dg, spray, before, signature):
    center = (before[:, 0] + before[:, 1]) * 0.5
    diam = np.linalg.norm(before[:, 0] - before[:, 1], axis=1)
    # Blender exposes the geometry-node point component through object_instances.
    errors = []
    for instance in dg.object_instances:
        obj = instance.object
        if obj.name != spray.name or obj.type != "POINTCLOUD":
            continue
        points = obj.data.points
        xyz = positions(points).reshape(7, len(center), 3)
        r = np.empty(len(points), "f")
        points.foreach_get("radius", r)
        r = r.reshape(7, len(center))
        signature.update(xyz)
        signature.update(r)
        require(
            np.isfinite(r).all() and (r[:, diam == 0] == 0).all() and (r[:, diam > 0] > 0).all(),
            "Spray activity changed",
        )
        core = np.abs(xyz - center).max(axis=(1, 2))
        require(core.min() < 1.0e-6, "Missing core droplet")
        err = float(abs(xyz.astype(float).mean(axis=0) - center).max())
        require(err < 0.00002, "Displaced spray cluster")
        errors.append(err)
    require(len(errors) == 1, "Missing droplet component")
    return errors[0]


def inspect(scene, frame):
    sea = scene.objects["Atlantic • spectral surface"]
    spray = scene.objects["Falling spray"]
    layers = [sea.modifiers["Alongside | short seas"], spray.modifiers["Spray | brine and fine mist"]]
    require(all(m.show_render and m.show_viewport for m in layers), "Disabled waterline detail")
    scene.frame_set(int(frame), subframe=frame - int(frame))
    # Switch only the two new modifiers. The original displacement and bake stay active.
    try:
        for mod in layers:
            mod.show_viewport = False
        dg = bpy.context.evaluated_depsgraph_get()
        rim = expected_rim(positions(sea.evaluated_get(dg).data.vertices))
        before = positions(spray.evaluated_get(dg).data.vertices).reshape(-1, 6, 3)
    finally:
        for mod in layers:
            mod.show_viewport = True
    signature = hashlib.sha256()
    dg = bpy.context.evaluated_depsgraph_get()
    gap = sea_test(sea.evaluated_get(dg).data, rim, signature)
    drift = spray_test(dg, spray, before, signature)
    return dict(frame=frame, edge_m=gap, center_m=drift, sha256=signature.hexdigest())


def main():
    require("--disable-autoexec" in sys.argv, "Disable script execution")
    s = bpy.context.scene
    if "pika_angles" in s:
        require(s.frame_end == 54, "Check duration")
        frames = [27, 54, 1, 1.25, 8.75, 27.25, 52.75]
        frames += list(range(2, 54)) if "--all" in sys.argv else [9, 27]
    else:
        frames = [1]
    results = {}
    for f in frames:
        report = inspect(s, f)
        if f in results:
            require(report == results[f], "Revisiting a frame changed its geometry")
        print("PIKA WATER", json.dumps(report), flush=True)
        results[f] = report
    require(
        len({r["sha256"] for r in results.values()}) == len(results), "Unexpectedly identical geometry"
    )
    print("PIKA WATER checked", len(frames), "evaluations")


if __name__ == "__main__":
    main()
