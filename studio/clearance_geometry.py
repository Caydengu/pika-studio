"""Measure the ideal screen envelope of triangle meshes. Also run by Blender."""

from pathlib import Path
import hashlib
import json
import math
import sys

import numpy as np


def _require(value, message):
    if not value:
        raise ValueError(message)


def _norm2(x):
    return (x * x).sum(axis=-1)


def _cross(x, y):
    return x[..., 0] * y[..., 1] - x[..., 1] * y[..., 0]


def nearest(triangles, box, limit=math.inf):
    """Distance in squared pixels to a filled axis-aligned rectangle.

    Test filled triangles, including long edges that cross the lettering with
    every vertex outside. The returned pair of points witnesses a positive gap.
    Interior overlaps need no witness. A degenerate triangle remains a segment.
    """
    low, high = np.asarray(box, float).reshape(2, 2)
    _require((low < high).all(), "Empty label")
    if not len(triangles):
        return None
    a, b, c = triangles.transpose(1, 0, 2)
    lo = np.minimum(np.minimum(a, b), c)
    hi = np.maximum(np.maximum(a, b), c)
    bound = _norm2(np.maximum(np.maximum(lo - high, low - hi), 0))
    if np.min(bound) >= limit:
        return None
    v = triangles.reshape(-1, 2)
    delta = _norm2(v - np.clip(v, low, high))
    i = int(delta.argmin())
    best = float(delta[i])
    if best == 0:
        return 0, None
    pair = (v[i], np.clip(v[i], low, high))
    # A triangle whose box cannot improve either candidate can be discarded.
    t = triangles[bound < min(limit, best)]
    if len(t):
        centre = (low + high) * 0.5
        half = (high - low) * 0.5
        edges = np.roll(t, -1, axis=1) - t
        if (bound == 0).any():
            # Separating axes of a triangle and rectangle are the two screen
            # axes (already checked in bound) and the three edge normals.
            third = np.roll(t, 1, axis=1) - t
            area = _cross(edges, third)
            proj = _cross(edges, centre - t)
            extent = abs(edges[:, :, 0]) * half[1] + abs(edges[:, :, 1]) * half[0]
            separated = (proj - extent > np.maximum(area, 0)) | (proj + extent < np.minimum(area, 0))
            boxes_touch = ((t.min(axis=1) <= high) & (t.max(axis=1) >= low)).all(axis=1)
            if (boxes_touch & ~separated.any(axis=1)).any():
                return 0, None
        # The remaining minimum lies between a rectangle corner and an edge.
        den = _norm2(edges)
        for q in (low, high, np.array([low[0], high[1]]), np.array([high[0], low[1]])):
            dot = ((q - t) * edges).sum(axis=2)
            weight = np.divide(dot, den, out=np.zeros_like(den), where=den > 0).clip(0, 1)
            pts = t + weight[..., None] * edges
            d = _norm2(q - pts)
            k = np.unravel_index(d.argmin(), d.shape)
            if d[k] < best:
                best, pair = float(d[k]), (pts[k], q)
    if best >= limit:
        return None
    return best, [list(map(float, p)) for p in pair]


def _trim(points, index, sign):
    """Clip one homogeneous polygon against a depth plane before division."""
    out = []
    for i, b in enumerate(points):
        a = points[i - 1]
        x = a[3] + sign * a[index]
        y = b[3] + sign * b[index]
        if (x < 0) != (y < 0):
            out.append(a + (b - a) * (x / (x - y)))
        if y >= 0:
            out.append(b)
    return out


def project_faces(clip, indices, size):
    """Both perspective and orthographic clip coordinates use depth in [-w,+w]."""
    _require(np.isfinite(clip).all(), "Non-finite vertex")
    near = clip[:, 2] >= -clip[:, 3]
    far = clip[:, 2] <= clip[:, 3]
    ok = near & far
    if ok.all():
        p = clip[:, :2] / clip[:, 3, None]
        return ((p * (0.5, -0.5) + 0.5) * size)[indices]
    inside = ok[indices].all(axis=1)
    crosses = near[indices].any(axis=1) & far[indices].any(axis=1) & ~inside
    tris = clip[indices[inside]]
    extra = []
    for tri in clip[indices[crosses]]:
        poly = _trim(_trim(tri, 2, 1), 2, -1)
        extra.extend([poly[0], poly[j - 1], poly[j]] for j in range(2, len(poly)))
    if extra:
        tris = np.concatenate((tris, np.asarray(extra)))
    _require((tris[..., 3] > 0).all(), "Clipped vertex near camera")
    return (tris[..., :2] / tris[..., 3, None] * (0.5, -0.5) + 0.5) * size


def mesh(ob):
    m = ob.data
    m.calc_loop_triangles()
    xyz = np.empty((len(m.vertices), 3), np.float32)
    indices = np.empty((len(m.loop_triangles), 3), np.int32)
    m.vertices.foreach_get("co", xyz.ravel())
    m.loop_triangles.foreach_get("vertices", indices.ravel())
    return np.column_stack((xyz, np.ones(len(xyz)))), indices


def _box_gap(low, high, box):
    a, b = np.asarray(box, float).reshape(2, 2)
    return _norm2(np.maximum(np.maximum(low - b, a - high), 0))


def _digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def probe(job):
    import bpy
    from mathutils import Vector
    from bpy_extras.object_utils import world_to_camera_view

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from scene_delivery import _verify_structure

    file = Path(job["file"])
    _require(_digest(file) == job["sha256"], "Source file changed before projection")
    bpy.ops.wm.open_mainfile(filepath=str(file), use_scripts=False, load_ui=True)
    sc = bpy.context.scene
    info = _verify_structure(sc)
    _require(
        info["shot"] == job["shot"] and info["input_digest"] == job["recipe"], "Different shot or recipe"
    )
    objects = [o for o in sc.objects if o.type == "MESH" and job["match"] in o.name]
    _require(objects, "No matching mesh in " + sc.name)
    if job.get("siblings"):
        parents = {o.parent for o in objects if o.parent is not None}
        _require(parents, "Sibling selection needs a parent")
        objects.extend(
            o
            for o in sc.objects
            if o.type == "MESH" and o.parent in parents and job["match"] not in o.name
        )
    render = sc.render
    _require(
        render.pixel_aspect_x == render.pixel_aspect_y and not render.use_border, "Check camera gate"
    )
    _require(
        all(render.resolution_x * h == render.resolution_y * w for w, h, _ in job["sizes"]),
        "Different camera aspect ratio",
    )
    shutter = render.motion_blur_shutter if render.use_motion_blur else 0.0
    _require(
        not shutter or getattr(render, "motion_blur_position", "CENTER") == "CENTER", "Use centred blur"
    )
    offsets = (-shutter / 2, 0.0, shutter / 2) if shutter else (0.0,)
    out = dict(
        shot=sc.name,
        scene=job["sha256"],
        recipe=job["recipe"],
        camera=sc.camera.name,
        objects=sorted(o.name for o in objects),
        shutter=shutter,
        rows=[],
    )
    highest = 0
    for local in job["frames"]:
        _require(sc.frame_start <= local <= sc.frame_end, "Outside shot clock")
        for offset in offsets:
            t = local + offset
            sc.frame_set(math.floor(t), subframe=t - math.floor(t))
            graph = bpy.context.evaluated_depsgraph_get()
            cam = sc.camera.evaluated_get(graph)
            _require(cam.data.type in {"PERSP", "ORTHO"}, "Use rectilinear cameras")
            P = cam.calc_matrix_camera(graph, x=render.resolution_x, y=render.resolution_y)
            camera = np.asarray(P, float) @ np.asarray(cam.matrix_world.normalized().inverted(), float)
            results = [None] * len(job["sizes"])
            count = 0
            for ob in objects:
                current = ob.evaluated_get(graph)
                if current.hide_render:
                    continue
                v, ix = mesh(current)
                if not len(ix):
                    continue
                tr = camera @ np.asarray(current.matrix_world, float)
                clip = v @ tr.T
                count += len(v)
                # Check against the separate Blender projection helper on
                # a real mesh point. Reject a sign or lens-shift disagreement.
                j = int(np.argmax(clip[:, 3]))
                if clip[j, 3] > 0.2:
                    ref = world_to_camera_view(sc, cam, current.matrix_world @ Vector(v[j, :3]))
                    k = clip[j, :2] / clip[j, 3] * 0.5 + 0.5
                    error = float(
                        np.max(np.abs(k - np.asarray(ref[:2])))
                        * max(render.resolution_x, render.resolution_y)
                    )
                    highest = max(highest, error)
                    _require(error < 0.4, "Different Blender projections")
                # If the entire mesh is in front of the eye, the projected
                # points bound every projected triangle, even after depth clipping.
                if all(r is not None for r in results) and (clip[:, 3] > 0).all():
                    uv = clip[:, :2] / clip[:, 3, None] * (0.5, -0.5) + 0.5
                    low, high = uv.min(axis=0), uv.max(axis=0)
                    if all(
                        _box_gap(low * (w, h), high * (w, h), box) > results[k][0]
                        for k, (w, h, box) in enumerate(job["sizes"])
                    ):
                        continue
                tris = project_faces(clip, ix, (1.0, 1.0))
                for idx, (w, h, box) in enumerate(job["sizes"]):
                    previous = results[idx]
                    hit = nearest(tris * (w, h), box, previous[0] if previous else math.inf)
                    if hit is not None:
                        results[idx] = (hit[0], current.name, hit[1])
            measures = [
                dict(gap=round(math.sqrt(r[0]), 5), name=r[1], pair=r[2]) if r else None for r in results
            ]
            out["rows"].append(dict(local=local, offset=offset, vertices=count, results=measures))
    out["max_reference_error"] = highest
    _require(_digest(file) == job["sha256"], "Source file changed during projection")
    return out


if __name__ == "__main__":
    src, dst = map(Path, sys.argv[sys.argv.index("--") + 1 :])
    jobs = json.loads(src.read_text())
    result = []
    for job in jobs:
        out = probe(job)
        result.append(out)
        print("CHECK", job["shot"], len(out["rows"]), out["max_reference_error"], flush=True)
    with dst.open("x") as f:
        json.dump(result, f, allow_nan=False)
