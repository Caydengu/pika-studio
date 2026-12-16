"""Inspect measured surface size, map conventions and lighting in a local artist brief."""

import argparse
import json
import math
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from . import records
from .project import Episode, NAME, digest, fingerprint, need


SPACES = {
    "colour": "sRGB",
    "roughness": "Non-Color",
    "normal_gl": "Non-Color",
    "height": "Non-Color",
    "metallic": "Non-Color",
    "mask": "Non-Color",
    "environment": "Linear Rec.709",
}


def _text(value):
    return (
        isinstance(value, str)
        and 0 < len(value) <= 1000
        and value.isprintable()
        and value.strip() == value
    )


def _number(x):
    return type(x) in (int, float) and math.isfinite(x)


def _dimensions(values):
    return (
        isinstance(values, list)
        and len(values) == 2
        and all(_number(v) and 1e-7 < v <= 1e8 for v in values)
    )


def sky_stats(image):
    """Relative, linear Y over a lat-long panorama. The peak may be cloud or glare."""
    need(
        isinstance(image, np.ndarray)
        and image.dtype == np.float32
        and image.ndim == 3
        and image.shape[0] > 0
        and image.shape[1] == 2 * image.shape[0]
        and image.shape[2] == 3,
        "Use a decoded 2:1 floating point RGBE sky",
    )
    need(np.isfinite(image).all() and np.min(image) >= 0, "Non-finite or negative sky luminance")
    h, w = image.shape[:2]
    y = cv2.transform(image, np.float32([[0.0722, 0.7152, 0.2126]]))
    _, peak, _, (col, row) = cv2.minMaxLoc(y)
    need(peak > 0 and np.isfinite(peak), "Black or out-of-range panorama")
    theta = np.pi * (np.arange(h) + 0.5) / h
    weights = np.sin(theta)
    mean = float(np.average(np.mean(y, axis=1, dtype=np.float64), weights=weights))
    # Approximate the solid-angle integral inside a cap of 1 degree radius.
    # A narrow bright point can contribute surprisingly little across a sky.
    radius = np.deg2rad(1)
    azimuth = np.cos(2 * np.pi * (np.arange(w) - col) / w)
    cap = 0.0
    for j in np.flatnonzero(np.abs(theta - theta[row]) <= radius):
        dot = np.cos(theta[row]) * np.cos(theta[j]) + weights[row] * weights[j] * azimuth
        cap += weights[j] * np.sum(y[j, dot >= np.cos(radius)], dtype=np.float64)
    return dict(
        peak_xy=[col, row],
        peak_luminance=round(peak, 6),
        mean_luminance=round(mean, 6),
        peak_to_mean=round(peak / mean, 3),
        peak_cap_1deg_pct=round(float(100 * cap / (w * weights.sum() * mean)), 6),
        elevation_deg=round(90 - 180 * (row + 0.5) / h, 5),
        pixels_over_90pct_peak=int(np.count_nonzero(y >= 0.9 * peak)),
    )


def column_offset(a, b, width):
    distance = abs(a - b)
    return round(360 * min(distance, width - distance) / width, 5)


def _bindings(source, document):
    need(isinstance(document, dict) and document, "Identify the scene code behind the map readings")
    for key, expected in document.items():
        need(_text(key), "Check binding path")
        rel = Path(key)
        need(
            rel.suffix == ".py"
            and len(rel.parts) >= 2
            and rel.parts[0] == "scenes"
            and rel.as_posix() == key
            and "\\" not in key
            and not any(x.startswith(".") for x in rel.parts),
            "Use a scene binding relative to scenes",
        )
        path = source.home / rel
        need(
            path.is_file() and path.resolve() == path and digest(path) == expected,
            f"Recheck changed shader binding {key}",
        )


def _map(ep, role, row, seen):
    need(
        role in SPACES and isinstance(row, dict) and row.keys() == {"sha256", "file", "space"},
        "Choose a documented map role and file",
    )
    need(row["space"] == SPACES[role], f"Check colour space for {role}")
    rel = records.media_path(row["file"])
    path = (ep.parent or ep).home / rel
    need(path.resolve() == path and path.is_file(), "Provide an ordinary local asset")
    need(rel not in seen, "Identify the same map once and list all its uses")
    seen.add(rel)
    shots = [s.id for s in ep.shots if any(rel.is_relative_to(t) for t in ep.take(s)[0].inputs)]
    need(digest(path) == row["sha256"], f"Map changed at {rel}")
    result = dict(**row, declared_by=shots)
    if role == "environment":
        need(path.suffix.lower() == ".hdr", "Use an RGBE .hdr sky for this diagnostic")
        array = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
        result["radiance"] = sky_stats(array)
        result["pixels"] = list(array.shape[1::-1])
    else:
        with Image.open(path) as im:
            need(
                im.format in {"JPEG", "PNG", "TIFF"} and getattr(im, "n_frames", 1) == 1,
                "Use a single JPG, PNG or TIFF source",
            )
            if role == "normal_gl":
                need(im.mode in ("RGB", "RGBA"), "Use a full colour OpenGL normal map")
            result["pixels"] = list(im.size)
            im.load()
    need(digest(path) == row["sha256"], f"Map changed while inspecting {rel}")
    return result


def _light(use, sky, warnings):
    need(use.keys() == {"label", "peak_x", "key_altitude_deg", "intent"}, "Check the sky use fields")
    x, alt = use["peak_x"], use["key_altitude_deg"]
    width = sky["pixels"][0]
    need(x is None or type(x) is int and 0 <= x < width, "Check horizontal sky reference")
    need(alt is None or _number(alt) and -90 <= alt <= 90, "Check key elevation")
    peak = sky["radiance"]
    delta = column_offset(x, peak["peak_xy"][0], width) if x is not None else None
    vertical = round(alt - peak["elevation_deg"], 4) if alt is not None else None
    if (delta or 0) > 1 or abs(vertical or 0) > 1:
        warnings.append(
            f"{use['label']} · Compare the key, reflected sky and cast shadows. A sky peak may be cloud."
        )
    return dict(**use, map_column_offset_deg=delta, key_minus_peak_deg=vertical)


def _surface(use, maps, mm, warnings):
    roles = use.get("maps")
    need(
        isinstance(roles, list)
        and roles
        and all(_text(k) and k in maps for k in roles)
        and len(roles) == len(set(roles)),
        "Name the exact maps used together",
    )
    fields = {"label", "intent", "mapping", "cycles_per_m", "maps"}
    freq = use.get("cycles_per_m")
    if "normal_gl" in roles:
        fields.add("normal_space")
        space = use.get("normal_space")
        need(space in ("TANGENT", "OBJECT", "WORLD"), "Identify the normal basis")
        if space != "TANGENT":
            warnings.append(
                f"{use['label']} · Check normal orientation on a rotating or bevelled surface."
            )
    need(
        use.keys() == fields and _text(use["mapping"]) and _dimensions(freq),
        "Describe physical map repetition",
    )
    period = [1 / x for x in freq]
    factors = [a * 1000 / b for a, b in zip(period, mm, strict=True)]
    if any(not 0.8 <= f <= 1.25 for f in factors):
        warnings.append(f"{use['label']} · Compare the authored repeat to the real sample scale.")
    density = [min(maps[k]["pixels"][i] for k in roles) * f for i, f in enumerate(freq)]
    return dict(
        **use,
        repeat_m=[round(v, 5) for v in period],
        scale_factor=[round(v, 5) for v in factors],
        texels_per_m=[round(v, 3) for v in density],
    )


def inspect(ep, doc):
    source = ep.parent or ep
    need(
        isinstance(doc, dict)
        and doc.keys() == {"schema", "source", "bindings", "sets"}
        and doc["schema"] == "pika-materials-v1"
        and doc["source"] == source.name,
        "Choose a materials document for the source episode",
    )
    _bindings(source, doc["bindings"])
    need(isinstance(doc["sets"], dict) and doc["sets"], "Supply at least one map set")
    result = {}
    warnings = []
    seen = set()
    for key, group in doc["sets"].items():
        need(
            _text(key)
            and NAME.fullmatch(key)
            and isinstance(group, dict)
            and group.keys() == {"source", "terms", "credit", "patch_mm", "maps", "uses"},
            "Use a named material with source, terms and a physical scale",
        )
        need(
            all(records._public_link(group[k]) for k in ("source", "terms")) and _text(group["credit"]),
            "Supply the source, credit and terms for this copy",
        )
        need(isinstance(group["maps"], dict) and group["maps"], "Identify the material maps")
        maps = {k: _map(ep, k, r, seen) for k, r in group["maps"].items()}
        sky = "environment" in maps
        mm = group["patch_mm"]
        need(
            (mm is None and len(maps) == 1) if sky else _dimensions(mm),
            "Supply a measured patch in millimetres for textures only",
        )
        need(isinstance(group["uses"], list) and group["uses"], "Explain each use of the set")
        uses = []
        applied = set()
        for use in group["uses"]:
            need(
                isinstance(use, dict) and _text(use.get("label")) and _text(use.get("intent")),
                "Supply a short use name and rationale",
            )
            if sky:
                uses.append(_light(use, maps["environment"], warnings))
                applied.add("environment")
            else:
                uses.append(_surface(use, maps, mm, warnings))
                applied.update(use["maps"])
        need(applied == maps.keys(), "Describe each map in at least one use")
        result[key] = dict(group, maps=maps, uses=uses)
    _bindings(source, doc["bindings"])
    return dict(
        schema="pika-material-check-v1",
        episode=ep.name,
        source=source.name,
        variant=ep.variant,
        input_sha256=fingerprint(doc),
        files=len(seen),
        sets=result,
        warnings=warnings,
    )


def report(ep, path):
    from .catalogue import _load

    data = _load(path)
    result = inspect(ep, data)
    need(fingerprint(_load(path)) == result["input_sha256"], "Material notes changed during review")
    return result


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--episode", required=True)
    p.add_argument("--plan", type=Path, required=True)
    p.add_argument(
        "--probe", type=Path, help="Study projected texel density at specified surface points"
    )
    a = p.parse_args(argv)
    try:
        ep = Episode(a.episode)
        result = report(ep, a.plan)
        if a.probe is not None:
            from .catalogue import _load
            from .surface_sampling import measure

            result["sampling"] = measure(ep, result, _load(a.probe))
            need(
                result["sampling"]["probe_sha256"] == fingerprint(_load(a.probe)),
                "Surface probe changed",
            )
        print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))
    except (ValueError, KeyError, TypeError, OSError, Image.DecompressionBombError, cv2.error) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
