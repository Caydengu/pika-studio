"""Prepare a second camera unit from a verified Blender motion recording."""

import argparse
import math
import os
from pathlib import Path
import shutil
import tempfile

from .package_motion import _files, validate
from .project import NAME, ROOT, digest, executable, fingerprint, need, read, write
from .renderer import png_ok, run_blender

WORKER = Path(__file__).with_name("angle_camera.py")
RECHECK = WORKER.with_name("reframe_camera.py")
SCHEMA = "pika-moving-cameras-v1"


def _number(x, low, high):
    return type(x) in {float, int} and low <= x <= high and math.isfinite(x)


def _vec(obj, length, max_abs):
    return (
        isinstance(obj, list) and len(obj) == length and all(_number(x, -max_abs, max_abs) for x in obj)
    )


def _slug(key):
    return type(key) is str and len(key) <= 40 and NAME.fullmatch(key)


def check_plan(p):
    keys = {"source", "title", "note", "fps", "frames", "angles", "preset"}
    need(type(p) is dict and p.keys() == keys and _slug(p["source"]), "Check camera plan")
    need(
        type(p["fps"]) is int
        and 1 <= p["fps"] <= 120
        and type(p["frames"]) is int
        and 2 <= p["frames"] <= 3600,
        "Check clock",
    )
    need(
        p["preset"] == "none"
        or (p["preset"] == "wet_deck" and (p["source"], p["frames"], p["fps"]) == ("threshold", 54, 24)),
        "Unknown preset for source",
    )
    need(
        all(isinstance(p[key], str) and p[key].strip() for key in ("title", "note")),
        "Add the artist note",
    )
    need(type(p["angles"]) is list and 1 <= len(p["angles"]) <= 24, "List one to 24 cameras")
    names = set()
    for item in p["angles"]:
        fields = {"id", "title", "lens", "shift", "fstop", "eye", "aim", "roll", "ease", "samples"}
        need(type(item) is dict and item.keys() in (fields, fields | {"focus"}), "Check angle fields")
        name = item["id"]
        need(_slug(name) and name not in names, "Give the cameras distinct slugs")
        names.add(name)
        need(isinstance(item["title"], str) and item["title"].strip(), "Give each camera a title")
        need(
            _number(item["lens"], 1, 600)
            and _number(item["fstop"], 0.4, 64)
            and _vec(item["shift"], 2, 1),
            "Check lens settings",
        )
        need(_number(item["ease"], 0, 1) and _vec(item["roll"], 3, 180), "Check camera path and roll")
        need(type(item["samples"]) is int and 1 <= item["samples"] <= 4096, "Invalid sample count")
        for key in {"eye", "aim", "focus"} & item.keys():
            path = item[key]
            need(
                type(path) is list and len(path) == 3 and all(_vec(v, 3, 100000) for v in path),
                "Use three XYZ vectors for each path",
            )
        need(all(a != b for a, b in zip(item["eye"][:2], item["aim"][:2])), "Camera on target")
    return p


def _selection(spec, count):
    if spec == "bookends":
        return sorted({1, (count + 1) // 2, count})
    if spec == "all":
        return list(range(1, count + 1))
    numbers = [int(n) for n in spec.split(",")]
    need(
        len(set(numbers)) == len(numbers) and all(1 <= n <= count for n in numbers),
        "Check the local frames",
    )
    return sorted(numbers)


def _links(motion):
    return [{k: row[k] for k in ("name", "directory", "bake_id")} for row in motion["recorded"]]


def _invoke(work, mode, job, pngs=()):
    work.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(prefix="pika-angle-") as d:
        file = Path(d) / "job.json"
        write(file, dict(job, mode=mode))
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
            str(RECHECK if mode == "render" and "reframe_worker" in job else WORKER),
            "--",
            str(file),
        ]
        run_blender(cmd, dict(os.environ), work / (mode + ".log"), list(pngs))


def _direct(place):
    place = Path(place).absolute()
    need(place.resolve() == place, "Choose a direct folder")
    return place


def _open(folder, data):
    return dict(scene=str(folder / "Views.blend"), plan=data["plan"], links=data["links"])


def source_data(folder):
    folder = _direct(folder)
    need(
        folder.is_dir() and not any(p.is_symlink() for p in folder.rglob("*")),
        "Use a complete camera package without linked files",
    )
    d = read(folder / "manifest.json")
    need(
        d["schema"] == SCHEMA and d["files"].get("Views.blend") and d["files"] == _files(folder),
        "Changed or missing camera package files",
    )
    check_plan(d["plan"])
    need(
        isinstance(d["links"], list)
        and d["links"]
        and all(
            link["directory"] == f"//cache/{i:04d}"
            and type(link["bake_id"]) is int
            and (folder / "cache" / f"{i:04d}" / str(link["bake_id"])).is_dir()
            for i, link in enumerate(d["links"])
        ),
        "Missing recording",
    )
    if "revision" in d:
        from .surfacing import check_revision

        check_revision(d)
    return d


def writers(plan):
    paths = [WORKER, ROOT / "studio" / "scene_delivery.py"]
    if plan["preset"] == "wet_deck":
        base = ROOT / "episodes" / "habakkuk"
        paths += [base / "scenes" / "scenic.py"]
        paths += [
            base / "art" / (name + ".py")
            for name in (
                "wet_deck",
                "rain_light",
                "portraits",
                "head_finish",
                "glove_finish",
                "costume_finish",
                "drop_finish",
                "ice_finish",
                "near_sea",
                "short_waves",
            )
        ]
    return {p.name: digest(p) for p in paths}


def prepare(source, plan_file, destination):
    source, destination = map(_direct, (source, destination))
    need(
        not destination.exists() and not destination.is_relative_to(source),
        "Choose an unused standalone folder",
    )
    plan = check_plan(read(plan_file))
    scene, manifest = validate(source)
    clock = read(source / "verified.json")["structure"]["clock"]
    need(
        plan["source"] == scene.stem and plan["fps"] == clock["fps"] and plan["frames"] == clock["last"],
        "Plan must use the recorded shot and clock",
    )
    info = dict(
        schema=SCHEMA,
        plan=plan,
        source_sha256=digest(source / "manifest.json"),
        recipe=manifest["recipe_sha256"],
        links=_links(read(source / "motion.json")),
        writers=writers(plan),
    )
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="angle-", dir=destination.parent) as d:
        home = Path(d)
        unit = home / "unit"
        shutil.copytree(source / "cache", unit / "cache")
        _invoke(
            home,
            "setup",
            dict(
                plan=plan,
                source=str(scene),
                recipe=info["recipe"],
                destination=str(unit / "Views.blend"),
            ),
        )
        _invoke(home, "check", _open(unit, info))
        info["files"] = _files(unit)
        wanted = {k: v for k, v in manifest["files"].items() if k.startswith("cache/")}
        need(
            {k: v for k, v in info["files"].items() if k != "Views.blend"} == wanted
            and "Views.blend" in info["files"],
            "Unexpected changes in simulation",
        )
        need(validate(source)[1] == manifest, "Original recording changed")
        write(unit / "manifest.json", info)
        need(not destination.exists(), "Choose an unused destination")
        unit.rename(destination)
    return info


def verify(folder):
    data = source_data(folder)
    if "revision" in data:
        from .surfacing import inspect_blend

        inspect_blend(_direct(folder), data)
    with tempfile.TemporaryDirectory(prefix="angle-") as d:
        _invoke(Path(d), "check", _open(_direct(folder), data))
    need(source_data(folder) == data, "Camera package changed on reopening")
    return data


def spec(data, angle, width, samples=None, *, reframe=None):
    need(type(width) is int and 128 <= width <= 8192 and width % 4 == 0, "Use a width divisible by four")
    row = next((q for q in data["plan"]["angles"] if q["id"] == angle), None)
    need(row is not None, "Unknown camera")
    extra = {}
    if reframe is not None:
        need(type(reframe) is dict and reframe.get("id") == angle, "Match the replacement camera name")
        check_plan(dict(data["plan"], angles=[reframe]))
        need(reframe != row, "Use the original camera without a replacement")
        row = reframe
        extra["reframe_worker"] = digest(RECHECK)
    if samples is None:
        samples = row["samples"]
    need(type(samples) is int and 1 <= samples <= 4096, "Invalid sample count")
    return dict(
        schema="pika-angle-render-v1",
        unit=fingerprint(data),
        angle=row,
        width=width,
        samples=samples,
        worker=digest(WORKER),
        backend_helper=digest(WORKER.with_name("blender.py")),
        **extra,
    )


def stage_path(target, settings):
    return _direct(Path(target) / settings["angle"]["id"] / fingerprint(settings)[:16])


def frame_good(path, n, width, recipe_sha256):
    frame = path / f"{n:04d}.png"
    rec = frame.with_suffix(".json")
    need(not frame.is_symlink() and not rec.is_symlink(), "Choose direct frames and logs")
    if not (png_ok(frame, (width, width // 2)) and rec.is_file()):
        return False
    try:
        info = read(rec)
        return (
            info["recipe_sha256"] == recipe_sha256
            and info["frame"] == n
            and info["sha256"] == digest(frame)
        )
    except (KeyError, ValueError, TypeError):
        return False


def render(
    source, target, angle, width, samples=None, frames="all", device="auto", check=False, *, reframe=None
):
    source = _direct(source)
    data = source_data(source)
    settings = spec(data, angle, width, samples, reframe=reframe)
    stage = stage_path(target, settings)
    need(not stage.is_relative_to(source), "Place frames outside the motion package")
    numbers = _selection(frames, data["plan"]["frames"])
    recipe = stage / "recipe.json"
    if stage.exists():
        need(
            recipe.is_file() and not recipe.is_symlink() and read(recipe) == settings,
            "Check the existing render recipe",
        )
    elif not check:
        write(recipe, settings)
    recipe_sha256 = fingerprint(settings)
    left = [n for n in numbers if not frame_good(stage, n, width, recipe_sha256)]
    if left:
        need(not check, f"Missing or changed frames in {stage}: {left}")
        # Refuse to replace any mismatched files. Interrupted, unpublished
        # frames have a temporary name and no receipt.
        for n in left:
            for p in (f"{n:04d}.png", f"{n:04d}.json", f".{n:04d}.png", f".{n:04d}.json"):
                q = stage / p
                need(
                    not q.is_symlink() and (p.startswith(".") or not q.exists()),
                    f"Inspect existing frame or receipt {q}",
                )
        need(not (stage / "render.log").is_symlink(), "Use a regular log")
        job = dict(
            _open(source, data),
            **settings,
            recipe_sha256=recipe_sha256,
            device=device,
            target=str(stage),
            frames=left,
        )
        _invoke(stage, "render", job, [stage / f"{n:04d}.png" for n in left])
        need(all(frame_good(stage, n, width, recipe_sha256) for n in left), "Incomplete frame batch")
        need(source_data(source) == data, "Camera package changed while rendering")
    return stage


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    subs = ap.add_subparsers(dest="mode", required=True)
    prep = subs.add_parser("prepare")
    prep.add_argument("motion", type=Path)
    prep.add_argument("plan", type=Path)
    prep.add_argument("package", type=Path)
    verify_cmd = subs.add_parser("verify")
    verify_cmd.add_argument("package", type=Path)
    take = subs.add_parser("render")
    take.add_argument("package", type=Path)
    take.add_argument("angle")
    take.add_argument("--target", type=Path, default=Path("build/angles"))
    take.add_argument("--width", type=int, default=640)
    take.add_argument("--samples", type=int)
    take.add_argument("--frames", default="bookends")
    take.add_argument(
        "--device", choices=["auto", "optix", "cpu", "cuda", "metal", "hip", "oneapi"], default="auto"
    )
    take.add_argument("--check", action="store_true")
    take.add_argument(
        "--reframe", type=Path, help="Select a replacement path from a camera study edit JSON"
    )
    a = ap.parse_args()
    try:
        if a.mode == "prepare":
            info = prepare(a.motion, a.plan, a.package)
        elif a.mode == "verify":
            info = verify(a.package)
        else:
            change = None
            if a.reframe is not None:
                plan = read(a.reframe)
                need(
                    isinstance(plan, dict)
                    and isinstance(plan.get("reframes"), dict)
                    and isinstance(plan["reframes"].get(a.angle), dict),
                    "Missing replacement in reframes",
                )
                change = plan["reframes"][a.angle]
            print(
                render(
                    a.package,
                    a.target,
                    a.angle,
                    a.width,
                    a.samples,
                    a.frames,
                    a.device,
                    a.check,
                    reframe=change,
                )
            )
            return
        print(a.package, fingerprint(info))
    except (OSError, ValueError, RuntimeError, KeyError) as exc:
        ap.error(str(exc))


if __name__ == "__main__":
    main()
