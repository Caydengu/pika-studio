"""Project a measured planar material in an authored perspective view, without a render."""

import math
import numpy as np

from .material_check import _bindings, _number, _text
from .project import fingerprint, need


def _point(values):
    need(
        isinstance(values, list)
        and len(values) == 3
        and all(_number(v) and abs(v) <= 1e9 for v in values),
        "Use three finite coordinates in metres",
    )
    return np.array(values, dtype=float)


def _unit(x):
    length = float(np.linalg.norm(x))
    need(length > 1e-8, "Choose a nonvertical view with a distinct aim point")
    return x / length


def project(camera, size, point, axes):
    """Centred, vertical gate, square pixels, world Z up. Return pixel position and local derivative."""
    need(
        isinstance(camera, dict) and camera.keys() == {"eye", "aim", "roll_deg", "lens_mm", "height_mm"},
        "Use a centred pinhole with a vertical gate",
    )
    need(
        all(_number(camera[k]) and 0.001 <= camera[k] <= 1e5 for k in ("height_mm", "lens_mm"))
        and _number(camera["roll_deg"])
        and abs(camera["roll_deg"]) <= 360,
        "Check focal length, active gate and roll",
    )
    eye = _point(camera["eye"])
    forward = _unit(_point(camera["aim"]) - eye)
    right = _unit(np.cross(forward, [0.0, 0.0, 1.0]))
    up = np.cross(right, forward)
    a = math.radians(camera["roll_deg"])
    c, s = math.cos(a), math.sin(a)
    # The camera looks down local -Z. A positive local roll turns right towards up.
    basis = np.stack([c * right + s * up, s * right - c * up, forward])
    pos = basis @ (_point(point) - eye)
    need(pos[2] > 1e-6, "Choose a sample in front of the camera")
    xy = pos[:2] / pos[2]
    focal = size[1] * camera["lens_mm"] / camera["height_mm"]
    px = xy * focal + np.asarray(size) * 0.5
    need((px >= 0).all() and (px < size).all(), "Keep the sampling position in frame")
    plane = np.stack([_point(v) for v in axes])
    need(
        plane.shape == (2, 3) and np.allclose(plane @ plane.T, np.eye(2), rtol=0, atol=1e-6),
        "Use orthogonal unit vectors for the material axes",
    )
    jac = (basis[:2] - xy[:, None] * basis[2]) @ plane.T * (focal / pos[2])
    return px, jac


def density(jac, texels_per_m):
    """An oblique patch can stretch most between the two named map axes."""
    need(all(_number(x) and x > 0 for x in texels_per_m), "Use positive map sampling densities")
    high, low = np.linalg.svd(jac / np.asarray(texels_per_m), compute_uv=False)
    need(low > 1e-8, "An edge-on surface has no usable area")
    return dict(
        pixels_per_m=np.round(np.linalg.norm(jac, axis=0), 4).tolist(),
        max_px_per_texel=round(float(high), 6),
        min_px_per_texel=round(float(low), 6),
        magnified=bool(high > 1),
    )


def measure(ep, report, doc):
    """Study only a retained frame whose map and camera records still match their local files."""
    need(
        isinstance(doc, dict)
        and doc.keys()
        == {
            "schema",
            "material_sha256",
            "bindings",
            "shot",
            "source_frame",
            "source_scale",
            "set",
            "use",
            "camera",
            "u",
            "v",
            "samples",
        }
        and doc["schema"] == "pika-surface-probe-v1",
        "Check the surface sampling record",
    )
    need(
        report["input_sha256"] == doc["material_sha256"]
        and (report["episode"], report["variant"]) == (ep.name, ep.variant),
        "Reconcile the material plan",
    )
    _bindings(ep.parent or ep, doc["bindings"])
    shot = next((s for s in ep.shots if s.id == doc["shot"]), None)
    need(shot is not None, "Choose an active shot")
    local = doc["source_frame"]
    offset = ep.take(shot)[1]
    need(
        type(local) is int and 0 < local - offset <= shot.end - shot.start, "Check retained source frame"
    )
    frame = shot.start + local - offset - 1
    scale = doc["source_scale"]
    need(type(scale) is int and 1 <= scale <= 200, "Choose a source scale in percent")
    sizes = {"source": list(ep.size(scale)), "master": list(ep.size(100))}
    need(all(_text(doc[k]) for k in ("use", "set")), "Choose a named map use")
    group = report["sets"].get(doc["set"])
    need(group and group["patch_mm"], "Use a measured material")
    uses = [u for u in group["uses"] if u["label"] == doc["use"]]
    need(len(uses) == 1, "Choose one matching surface use")
    use = uses[0]
    selected = [group["maps"][role] for role in use["maps"]]
    need(all(shot.id in m["declared_by"] for m in selected), "Shot lacks the selected map inputs")
    # Use unrounded values for the actual comparison.
    supply = [min(m["pixels"][i] for m in selected) * c for i, c in enumerate(use["cycles_per_m"])]
    need(isinstance(doc["samples"], list) and 0 < len(doc["samples"]) <= 256, "Choose 1 to 256 samples")
    samples = []
    for spot in doc["samples"]:
        need(
            isinstance(spot, dict)
            and spot.keys() == {"label", "point"}
            and _text(spot["label"])
            and all(s["label"] != spot["label"] for s in samples),
            "Choose distinct sample labels",
        )
        item = dict(spot)
        for name, size in sizes.items():
            xy, j = project(doc["camera"], size, spot["point"], [doc["u"], doc["v"]])
            item[name] = dict(size=size, at_px=np.round(xy, 3).tolist(), **density(j, supply))
        samples.append(item)
    return dict(
        schema="pika-surface-sampling-v1",
        source_frame=local,
        frame=frame,
        shot=shot.id,
        use=doc["use"],
        set=doc["set"],
        density=supply,
        scale_factor=use["scale_factor"],
        samples=samples,
        plan_sha256=report["input_sha256"],
        probe_sha256=fingerprint(doc),
        edit_sha256=fingerprint(ep.data),
        visibility_checked=False,
        images=0,
        note="Ideal pinhole and local tangent. Inspect visibility, masks, filtering, movement and focus in the actual shot.",
    )
