"""Measure the difference between a relocated motion package and the live render cache."""

import argparse
import math
import os
from pathlib import Path
import tempfile

from . import frame_manifest, package_motion, renderer
from .project import Episode, NAME, digest, executable, fingerprint, need, read, write

WORKER = Path(__file__).with_name("seek_render.py")


def selection(count, frames=None):
    """Seek backward, move forward, and repeat the opening selection."""
    need(type(count) is int and count > 0, "Use a non-empty shot")
    if frames is None:
        mid = (count + 1) // 2
        return [mid, 1, count, max(1, count // 3), mid]
    need(isinstance(frames, list) and 1 <= len(frames) <= 64, "Choose 1 to 64 frame numbers")
    need(all(type(i) is int and 1 <= i <= count for i in frames), f"Choose frames 1 to {count}")
    return list(frames)


def source(ep, folder, scale, samples, frames):
    ep.require_source()
    need(samples is None or (type(samples) is int and samples > 0), "Use a positive sample count")
    scene, manifest = package_motion.validate(folder)
    name = manifest["shot"]
    need(NAME.fullmatch(name) and name != "all", "Select a single motion scene")
    shot = ep.select(name)[0]
    order = selection(shot.count, frames)
    full = renderer.recipe(ep, shot, 200)
    need(fingerprint(full) == manifest["recipe_sha256"], "Package from a different source recipe")
    spec = renderer.recipe(ep, shot, scale, samples)
    stage = renderer.folder(ep, shot, scale, samples)
    spec_hash = fingerprint(spec)
    need(stage.resolve() == stage and read(stage / "recipe.json") == spec, "Different reference recipe")
    index = frame_manifest.load(stage, spec_hash)
    sources = {}
    for frame in dict.fromkeys(order):
        path = stage / f"{frame:04d}.png"
        need(
            not path.is_symlink() and renderer.frame_ok(stage, shot, frame, tuple(spec["size"])),
            f"Bad reference frame {frame}",
        )
        image_hash = digest(path)
        row = index.get(str(frame))
        if str(frame) in index:
            sidecar = digest(path.with_suffix(".projection.json")) if shot.locators else None
            need(
                isinstance(row, list)
                and len(row) == 3
                and row[:2] == [image_hash, sidecar]
                and row[2] in ("rendered", "approved"),
                f"Changed indexed frame {frame}",
            )
        sources[str(frame)] = dict(sha256=image_hash, index=row[2] if row else "unindexed")
    report = dict(
        shot=name,
        size=spec["size"],
        fps=spec["fps"],
        samples=spec["samples"],
        order=order,
        reference_recipe_sha256=spec_hash,
        motion_recipe_sha256=fingerprint(full),
        motion_manifest_sha256=digest(folder / "manifest.json"),
        worker_sha256=digest(WORKER),
        references=sources,
    )
    return scene, stage, report


_METRICS = {
    "rgb_sha256",
    "mean_absolute",
    "p99",
    "maximum",
    "worst_tile_mean",
    "worst_tile_xy",
    "changed_pixels",
    "over_two",
    "over_eight",
}


def _measurement(row, size):
    value = row["rgb_sha256"]
    need(
        isinstance(value, str) and len(value) == 64 and all(x in "0123456789abcdef" for x in value),
        "Invalid image digest",
    )
    for label in ("mean_absolute", "p99", "maximum", "worst_tile_mean"):
        v = row[label]
        need(
            type(v) in (float, int) and math.isfinite(v) and 0 <= v <= 255,
            "Invalid picture difference",
        )
    xy = row["worst_tile_xy"]
    need(
        type(row["maximum"]) is int
        and row["p99"] <= row["maximum"]
        and row["mean_absolute"] <= row["worst_tile_mean"] + 1e-9
        and row["worst_tile_mean"] <= row["maximum"] + 1e-9
        and (
            (row["maximum"] == 0 and xy is None)
            or (
                row["maximum"] > 0
                and row["mean_absolute"] > 0
                and isinstance(xy, list)
                and len(xy) == 2
                and all(type(u) is int and 0 <= u < limit and u % 32 == 0 for u, limit in zip(xy, size))
            )
        ),
        "Inconsistent picture difference or tile location",
    )

    total = size[0] * size[1]
    need(
        all(type(row[k]) is int for k in ("changed_pixels", "over_two", "over_eight"))
        and 0 <= row["over_eight"] <= row["over_two"] <= row["changed_pixels"] <= total
        and all(
            (row[k] > 0) == (row["maximum"] > t)
            for k, t in (("changed_pixels", 0), ("over_two", 2), ("over_eight", 8))
        ),
        "Invalid changed pixel count",
    )
    return value


def summary(job, raw):
    """Report differences independently of whether a person approves the images."""
    need(
        isinstance(raw, dict)
        and set(raw) == {"device", "blender", "frames"}
        and all(isinstance(raw[k], str) and raw[k] for k in ("device", "blender")),
        "Missing renderer identity or invalid seek result",
    )
    required = _METRICS | {"frame", "reference_sha256"}
    frames = raw["frames"]
    need(
        isinstance(frames, list)
        and frames
        and all(
            isinstance(r, dict) and set(r) - {"repeat"} == required and type(r["frame"]) is int
            for r in frames
        )
        and [r["frame"] for r in frames] == job["order"],
        "Incomplete seek comparison",
    )
    rows = [r.copy() for r in frames]
    seen = {}
    for row in rows:
        key = row["frame"]
        need(row["reference_sha256"] == job["references"][str(key)]["sha256"], "Frame changed at read")
        value = _measurement(row, job["size"])
        need(("repeat" in row) == (key in seen), "Missing or unexpected repeat comparison")
        if key in seen:
            delta = row["repeat"]
            need(
                isinstance(delta, dict)
                and set(delta) == _METRICS
                and _measurement(delta, job["size"]) == value,
                "Incomplete repeat measurement",
            )
            agrees = value == seen[key]
            need(agrees == (delta["maximum"] == 0), "Repeat digest and pixels disagree")
            row["agrees_with_first_seek"] = agrees
        seen.setdefault(key, value)
    repeats = [r["agrees_with_first_seek"] for r in rows if "agrees_with_first_seek" in r]
    return dict(
        schema="pika-motion-samples-v2",
        **job,
        blender=raw["blender"],
        device=raw["device"],
        frames=rows,
        exact_rgb=all(r["maximum"] == 0 for r in rows),
        repeated_seeks=len(repeats),
        repeat_rgb=all(repeats) if repeats else None,
        repeat_peak_mean=max(
            (r["repeat"]["mean_absolute"] for r in rows if "repeat" in r), default=None
        ),
        peak_mean_absolute=max(r["mean_absolute"] for r in rows),
        peak_p99=max(r["p99"] for r in rows),
        peak_tile_mean=max(r["worst_tile_mean"] for r in rows),
    )


def compare(ep, folder, frames=None, scale=50, samples=None, device="auto"):
    folder = Path(os.path.abspath(folder))
    scene, stage, job = source(ep, folder, scale, samples, frames)
    with tempfile.TemporaryDirectory(prefix="pika-seek-") as work:
        path = Path(work) / "input.json"
        dest = path.with_name("sample.json")
        write(path, dict(job, scene=str(scene), stage=str(stage), device=device, report=str(dest)))
        cmd = [
            executable("blender"),
            "-b",
            "--factory-startup",
            "--disable-autoexec",
            "-t",
            "5",
            "--python-exit-code",
            "11",
            "-P",
            str(WORKER),
            "--",
            str(path),
        ]
        renderer.run_blender(cmd, dict(os.environ), path.with_suffix(".log"), [])
        report = summary(job, read(dest))
    need(
        (scene, stage, job) == source(ep, folder, scale, samples, frames),
        "Inputs changed during comparison",
    )
    target = ep.path("replay", job["shot"], fingerprint(report)[:20] + ".json")
    need(
        target.resolve() == target and not target.is_relative_to(folder),
        "Keep replay reports outside the motion package",
    )
    write(target, report)
    return target, report


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path, help="Unpacked motion folder containing manifest.json")
    p.add_argument("--episode", default="habakkuk")
    p.add_argument("--variant")
    p.add_argument("--build-root", type=Path)
    p.add_argument("--frames", help="Comma-separated Blender frames in seek order, e.g. 31,1,44,31")
    p.add_argument("--scale", type=int, default=50)
    p.add_argument("--samples", type=int)
    p.add_argument("--device", default="auto")
    p.add_argument(
        "--exact", action="store_true", help="Fail after reporting any nonzero RGB difference"
    )
    args = p.parse_args(argv)
    try:
        ep = Episode(args.episode, args.variant, args.build_root)
        frames = [int(f) for f in args.frames.split(",")] if args.frames is not None else None
        path, data = compare(ep, args.folder, frames, args.scale, args.samples, args.device)
        print(path)
        print(
            f"Max frame mean {data['peak_mean_absolute']:.5f}, p99 {data['peak_p99']:.3f}, max tile mean {data['peak_tile_mean']:.3f}, repeats {data['repeat_rgb']}"
        )
        if data["repeated_seeks"]:
            print(f"Worst difference from first visit, mean {data['repeat_peak_mean']:.7f}")
        if args.exact:
            need(data["exact_rgb"] and data["repeat_rgb"] is not False, "RGB differs. See report.")
    except (ValueError, OSError, KeyError, TypeError, RuntimeError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
