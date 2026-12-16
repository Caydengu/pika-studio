"""Measure silhouette overlap in the runway cut. Use Blender with Views.blend open.

The hulls include gaps between fingers. This deliberately ignores depth ordering,
other objects, shading, motion blur and defocus. Use it to locate frames to watch.
"""

from pathlib import Path
import json
import sys

import numpy as np


def _side(a, b, p):
    return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])


def outline(points):
    """Convex outline, counterclockwise. Merge duplicate and collinear samples."""
    pts = sorted(set(map(tuple, points)))

    def chain(samples):
        result = []
        for p in samples:
            while len(result) > 1 and _side(result[-2], result[-1], p) <= 0:
                result.pop()
            result.append(p)
        return result[:-1]

    out = chain(pts) + chain(reversed(pts))
    if len(out) < 3:
        raise ValueError("Silhouette needs a nondegenerate projection")
    return out


def area(hull):
    return abs(sum(_side(hull[0], hull[i - 1], hull[i]) for i in range(2, len(hull)))) * 0.5


def overlap(part, other):
    """Clip part to the left half-plane of each directed edge of other."""
    hull = part
    for a, b in zip(other[-1:] + other[:-1], other, strict=True):
        if not hull:
            return 0.0
        kept = []
        p = hull[-1]
        dp = _side(a, b, p)
        for q in hull:
            dq = _side(a, b, q)
            if (dq < 0) != (dp < 0):
                u = dp / (dp - dq)
                kept.append((p[0] + (q[0] - p[0]) * u, p[1] + (q[1] - p[1]) * u))
            if dq >= 0:
                kept.append(q)
            p, dp = q, dq
        hull = kept
    return area(hull) / area(part)


def vertices(scene, part, accept):
    obj = scene.objects["Apron worker 03 • " + part]
    mesh = obj.data
    ids = sorted(
        {
            i
            for face in mesh.polygons
            if accept(mesh.materials[face.material_index].name)
            for i in face.vertices
        }
    )
    if not ids:
        raise ValueError("Check the materials on " + part)
    return obj, np.array([(*mesh.vertices[i].co, 1) for i in ids])


def project(matrix, region):
    obj, points = region
    clip = points @ np.array(matrix @ obj.matrix_world).T
    if not np.isfinite(clip).all() or np.any(clip[:, 3] <= 0):
        raise ValueError("Region behind camera or invalid coordinate")
    xy = clip[:, :2] / clip[:, 3:]
    if np.any(np.abs(xy) > 1):
        raise ValueError("A region extends outside the picture")
    return outline(xy.tolist())


def scan(scene, plan):
    import bpy

    sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "studio"))
    import angle_camera

    cam = scene.objects["View | ground"]
    row = plan.get("reframes", {}).get("ground")
    if row:
        if row["id"] != "ground":
            raise ValueError("Match the camera to its path")
        angle_camera.rig(scene, cam, row)
    glove = vertices(
        scene,
        "Cuff1",
        lambda m: m.startswith(
            ("Deck hand / Glove", "Deck hand / Burnished glove", "Deck hand / Boot leather")
        ),
    )
    cap = vertices(scene, "Head", lambda m: "Fulled crown" in m or "Folded rib" in m)
    head = vertices(scene, "Head", lambda m: True)
    slot = 0
    for shot in plan["shots"]:
        for f in range(shot["first"], shot["last"] + 1):
            if shot["camera"] == "ground":
                scene.frame_set(f)
                if row:
                    angle_camera.check_camera(scene, row, f)
                matrix = (
                    cam.calc_matrix_camera(bpy.context.evaluated_depsgraph_get(), x=3840, y=1920)
                    @ cam.matrix_world.normalized().inverted()
                )
                g = project(matrix, glove)
                yield slot, f, overlap(g, project(matrix, cap)), overlap(g, project(matrix, head))
            slot += 1


if __name__ == "__main__":
    import bpy

    source, output = map(Path, sys.argv[sys.argv.index("--") + 1 :])
    rows = list(scan(bpy.context.scene, json.loads(source.read_bytes())))
    if not rows:
        raise ValueError("No ground camera in this edit")
    with output.open("x", encoding="utf8") as stream:
        print("film_frame,blender_frame,glove_cap_percent,glove_head_percent", file=stream)
        for slot, f, cap, head in rows:
            print(f"{slot},{f},{100 * cap:.2f},{100 * head:.2f}", file=stream)
