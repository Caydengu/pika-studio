"""Estimate one Blender camera from calibrated, visible 3D to 2D landmarks."""

import argparse
from copy import deepcopy
import json
import math
from pathlib import Path
import re
from typing import Literal, TypedDict

import cv2
import numpy as np
from PIL import Image, UnidentifiedImageError

from . import lens_match
from .project import digest, fingerprint, need

FLOAT_MAX = float(np.finfo(np.float32).max)


class BlenderCamera(TypedDict):
    """One ideal pinhole in a metre-scale world. The 4 × 4 matrix is camera to world."""

    type: Literal["PERSP"]
    size_px: list[int]
    pixel_aspect: list[int]
    sensor_fit: Literal["HORIZONTAL"]
    gate_mm: list[float]
    lens_mm: float
    shift: list[float]
    position: list[float]
    world: list[list[float]]


def _fields(obj, names):
    need(isinstance(obj, dict) and obj.keys() == set(names.split()), f"Expected fields {names}")


def _text(value):
    return isinstance(value, str) and value.strip()


def _number(value):
    return type(value) in (int, float) and -FLOAT_MAX <= value <= FLOAT_MAX


def _vector(value, n):
    return isinstance(value, list) and len(value) == n and all(_number(v) for v in value)


def _size(value):
    need(_vector(value, 2) and all(type(v) is int and v > 0 for v in value), "Invalid pixel size")
    return value


def _verify_reference(ref, path):
    if path is None:
        need(ref["kind"] == "synthetic", "Supply --reference for a photograph")
        return False
    need(digest(path) == ref["sha256"], "Reference SHA-256 mismatch")
    if ref["kind"] == "photograph":
        try:
            with Image.open(path) as image:
                need(list(image.size) == ref["size_px"], "Check original image size")
                need(image.getexif().get(274, 1) == 1, "Use a reference with upright EXIF orientation")
                need(getattr(image, "n_frames", 1) == 1, "Use one still photograph")
        except UnidentifiedImageError as exc:
            raise ValueError("Use a readable reference image") from exc
    return True


def _intrinsics(data):
    """Map native calibration into the measured crop, preserving square pixels."""
    _fields(data, "schema reference world_basis calibration crop_xywh_px size_px controls")
    need(data["schema"] == "pika-photo-match-v1", "Check measurement schema")
    need(_text(data["world_basis"]), "Explain the world scale and coordinate system")
    ref = data["reference"]
    _fields(ref, "kind label sha256 size_px")
    need(ref["kind"] in ("synthetic", "photograph"), "Choose the reference kind")
    need(_text(ref["label"]), "Supply a reference label")
    need(_text(ref["sha256"]) and re.fullmatch("[a-f0-9]{64}", ref["sha256"]), "Supply SHA-256")
    sw, sh = _size(ref["size_px"])
    w, h = _size(data["size_px"])
    need(4 <= min(w, h) <= max(w, h) <= 65536, "Choose a Blender-compatible output size")
    crop = data["crop_xywh_px"]
    need(_vector(crop, 4) and all(type(v) is int for v in crop), "Use an integer crop")
    x, y, cw, ch = crop
    need(0 <= x < x + cw <= sw and 0 <= y < y + ch <= sh, "Keep crop inside reference")
    need(w * ch == h * cw, "Use an isotropic resize")
    lens = data["calibration"]
    _fields(lens, "basis model focal_px principal_px distortion sensor_width_mm")
    need(_text(lens["basis"]), "Explain the lens calibration")
    need(_number(lens["focal_px"]) and lens["focal_px"] > 0, "Check focal length")
    need(_vector(lens["principal_px"], 2), "Check principal point")
    width = lens["sensor_width_mm"]
    need(_number(width) and width > 0, "Check sensor width")
    need(lens["model"] in ("pinhole", "opencv5"), "Check lens model")
    coeffs = lens["distortion"]
    need(_vector(coeffs, 0 if lens["model"] == "pinhole" else 5), "Check distortion coefficients")
    scale = w / cw
    f = lens["focal_px"] * scale
    cx, cy = (np.array(lens["principal_px"], dtype=float) - [x, y]) * scale
    k = np.array([[f, 0, cx], [0, f, cy], [0, 0, 1]], dtype=float)
    width *= cw / sw
    need(
        1 <= width <= FLOAT_MAX and 1 <= f * width / w <= FLOAT_MAX, "Check Blender gate width and lens"
    )
    if coeffs:
        # Conservative lower bound on the smallest distortion Jacobian eigenvalue
        # out to the farthest ideal corner. Reject potentially folded lenses.
        r = math.hypot(max(cx, w - cx), max(cy, h - cy)) / f
        k1, k2, p1, p2, k3 = coeffs
        lower = 1 - 6 * r * math.hypot(p1, p2)
        for i, coefficient in enumerate((k1, k2, k3), 1):
            lower += (2 * i + 1) * min(0, coefficient) * r ** (2 * i)
        need(lower > 0, "Uncertain distortion inversion. Use a rectified reference")
    return k, np.array(coeffs, dtype=float) if coeffs else None, width


def _spread(points):
    values = np.linalg.svd(points - points.mean(axis=0), compute_uv=False)
    need(values[-1] > 0.001 * values[0], "Use fit controls with more spread in depth and across frame")


def _controls(rows, size):
    need(isinstance(rows, list), "Supply an array of controls")
    for row in rows:
        _fields(row, "id use visible world_m observed_px tolerance_px")
        need(_text(row["id"]), "Check control id")
        need(row["visible"] is True, "Use only visible controls")
        need(row["use"] in ("fit", "check"), "Declare fit or check for each control")
        need(_vector(row["world_m"], 3), "Check world_m")
        need(_vector(row["observed_px"], 2), "Check observed_px")
        need(_number(row["tolerance_px"]) and row["tolerance_px"] > 0, "Check tolerance")
    fit = np.array([q["use"] == "fit" for q in rows], dtype=bool)
    need(fit.sum() >= 6 and (~fit).sum() >= 2, "Supply at least six fit and two check controls")
    for field in ("id", "world_m", "observed_px"):
        need(len({tuple(q[field]) for q in rows}) == len(rows), f"Use unique entries in {field}")
    world = np.array([q["world_m"] for q in rows], dtype=float)
    pixels = np.array([q["observed_px"] for q in rows], dtype=float)
    need(
        len(np.unique(world.astype(np.float32), axis=0)) == len(world),
        "Use distinct control positions at Blender float32 precision",
    )
    need((pixels >= 0).all() and (pixels < size).all(), "Keep observations on screen")
    _spread(world[fit])
    _spread(pixels[fit])
    return world, pixels, fit


def _camera(rotation, translation, size, k, width) -> BlenderCamera:
    """OpenCV looks down +Z with Y down. Blender looks down -Z with Y up."""
    w, h = size
    pose = np.eye(4)
    pose[:3, :3] = rotation.T @ np.diag([1, -1, -1])
    pose[:3, 3] = -rotation.T @ translation.ravel()
    return dict(
        type="PERSP",
        size_px=size,
        pixel_aspect=[1, 1],
        sensor_fit="HORIZONTAL",
        gate_mm=[width, width * h / w],
        lens_mm=k[0, 0] * width / w,
        shift=[0.5 - k[0, 2] / w, (k[1, 2] - 0.5 * h) / w],
        position=pose[:3, 3].tolist(),
        world=pose.tolist(),
    )


def _coverage(pixels, depths, fit, size, ids):
    """Describe where a check probes beyond fit coverage. These measures never decide acceptance."""
    hull = cv2.convexHull(pixels[fit].astype(np.float32))
    near, far = float(depths[fit].min()), float(depths[fit].max())
    outside = [
        str(name)
        for name, xy in zip(ids[~fit], pixels[~fit])
        if cv2.pointPolygonTest(hull, tuple(xy.tolist()), True) < -0.01
    ]
    depth_ids = ids[(~fit) & ((depths < near) | (depths > far))].tolist()
    prompts = []
    if fit.sum() < 12:
        prompts.append("For a close match, try twelve or more independently identified fit landmarks.")
    if (~fit).sum() < 4:
        prompts.append("Reserve extra checks at the edges and in depth before deciding on the lens.")
    if outside or depth_ids:
        prompts.append(
            "Inspect outlying checks at the actual crop. They probe beyond the fitted region."
        )
    else:
        prompts.append(
            "All checks sit inside the fitted area and depth. Verify that the frame edges and foreground are represented."
        )
    return dict(
        fit_count=int(fit.sum()),
        check_count=int((~fit).sum()),
        fit_hull_fraction=cv2.contourArea(hull) / (size[0] * size[1]),
        fit_depth_range_m=[near, far],
        checks_outside_hull=outside,
        checks_outside_depth=depth_ids,
        review=prompts,
    )


def _stats(errors, ids):
    return dict(
        count=len(errors),
        max_px=float(errors.max()),
        rms_px=float(np.sqrt(np.mean(errors**2))),
        worst_id=str(ids[errors.argmax()]),
    )


def _sensitivity(points, tolerance, k, coeffs):
    """Linearized pose change for one fit click anywhere in its tolerance disk."""
    # Perturb about the camera centre. Normalize translation by the median depth.
    depth = float(np.median(points[:, 2]))
    _, jac = cv2.projectPoints(points / depth, np.zeros(3), np.zeros(3), k, coeffs)
    pose = jac[:, :6]
    need(np.linalg.matrix_rank(pose) == 6, "Insufficient pose constraints")
    inverse = np.linalg.pinv(pose) * np.repeat(tolerance, 2)
    # Each 3 by 2 block maps a single click to a rotation or translation.
    blocks = inverse.reshape(6, -1, 2).transpose(1, 0, 2)
    return dict(
        one_control_position_m=float(depth * np.linalg.norm(blocks[:, 3:], 2, axis=(1, 2)).max()),
        one_control_rotation_deg=math.degrees(np.linalg.norm(blocks[:, :3], 2, axis=(1, 2)).max()),
    )


def _float32_projection(world, centre, rotation, k, coeffs):
    """Isolate loss from storing world points and camera centre as single-precision positions."""
    quantized = world.astype(np.float32).astype(float)
    origin = np.array(centre, dtype=np.float32).astype(float)
    points = (quantized - origin) @ rotation.T
    need((points[:, 2] > 0).all(), "Move the origin closer to preserve depth precision")
    return cv2.projectPoints(points, np.zeros(3), np.zeros(3), k, coeffs)[0].reshape(-1, 2)


def solve(data: dict, *, reference: Path | None = None) -> dict:
    """Fit only the marked controls, then check all projections."""
    data = deepcopy(data)
    k, coeffs, width = _intrinsics(data)
    verified = _verify_reference(data["reference"], reference)
    controls = data["controls"]
    size = data["size_px"]
    world, pixels, fit = _controls(controls, size)
    # A survey origin can be kilometres away. Condition the solve on fit points alone.
    pivot = world[fit].mean(axis=0)
    local = world - pivot
    ok, rvec, tvec = cv2.solvePnP(local[fit], pixels[fit], k, coeffs, flags=cv2.SOLVEPNP_ITERATIVE)
    need(ok, "No pose found")
    rotation = cv2.Rodrigues(rvec)[0]
    camera = _camera(rotation, tvec.ravel() - rotation @ pivot, size, k, width)
    ideal = lens_match.project(camera, size, width, world)
    expected = cv2.projectPoints(local, rvec, tvec, k, None)[0].reshape(-1, 2)
    agreement = np.linalg.norm(ideal - expected, axis=1).max()
    need(agreement < 1e-5, "Blender camera disagrees with pinhole projection")
    projected = cv2.projectPoints(local, rvec, tvec, k, coeffs)[0].reshape(-1, 2)
    need((projected >= 0).all() and (projected < size).all(), "Keep projected controls on screen")
    camera_points = local @ rotation.T + tvec.ravel()
    rounded = _float32_projection(world, camera["position"], rotation, k, coeffs)
    drift = np.linalg.norm(rounded - projected, axis=1)
    rounded_error = np.linalg.norm(rounded - pixels, axis=1)
    delta = projected - pixels
    errors = np.linalg.norm(delta, axis=1)
    tolerance = np.array([row["tolerance_px"] for row in controls])
    within = errors <= tolerance
    ids = np.array([q["id"] for q in controls])
    accepted = within & (drift <= tolerance) & (rounded_error <= tolerance)
    residuals = [
        dict(
            **row,
            depth_m=float(camera_points[i, 2]),
            ideal_px=ideal[i].tolist(),
            projected_px=projected[i].tolist(),
            delta_px=delta[i].tolist(),
            error_px=float(errors[i]),
            float32_drift_px=float(drift[i]),
            float32_error_px=float(rounded_error[i]),
            within_tolerance=bool(within[i]),
        )
        for i, row in enumerate(controls)
    ]
    return dict(
        schema="pika-photo-pose-v1",
        input_sha256=fingerprint(data),
        status="pass" if accepted.all() else "review",
        review_ids=ids[~accepted].tolist(),
        reference=data["reference"],
        reference_verified=verified,
        solver=dict(
            method="SOLVEPNP_ITERATIVE",
            opencv=cv2.__version__,
            numpy=np.__version__,
            tool_sha256=digest(__file__),
            projection_sha256=digest(lens_match.__file__),
        ),
        world_basis=data["world_basis"],
        calibration=data["calibration"],
        crop_xywh_px=data["crop_xywh_px"],
        size_px=size,
        effective_intrinsics=dict(focal_px=float(k[0, 0]), principal_px=k[:2, 2].tolist()),
        max_projection_delta_px=float(agreement),
        max_float32_drift_px=float(drift.max()),
        camera=camera if accepted.all() else None,
        coverage=_coverage(pixels, camera_points[:, 2], fit, size, ids),
        fit=_stats(errors[fit], ids[fit]),
        check=_stats(errors[~fit], ids[~fit]),
        sensitivity=_sensitivity(camera_points[fit], tolerance[fit], k, coeffs),
        residuals=residuals,
    )


def _unique(pairs):
    obj = dict(pairs)
    need(len(obj) == len(pairs), "Duplicate JSON key")
    return obj


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("measurements", type=Path)
    parser.add_argument("--reference", type=Path, help="Original local file, required for photographs")
    parser.add_argument("--out", type=Path, help="New JSON report file. Defaults to stdout")
    args = parser.parse_args()
    try:
        data = json.loads(args.measurements.read_text(encoding="utf-8"), object_pairs_hook=_unique)
        report = solve(data, reference=args.reference)
        output = json.dumps(report, indent=2, allow_nan=False)
        if args.out:
            with args.out.open("x", encoding="utf-8") as stream:
                print(output, file=stream)
        else:
            print(output)
    except (OSError, ValueError, OverflowError, cv2.error, np.linalg.LinAlgError) as exc:
        parser.error(str(exc))
    return 0 if report["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
