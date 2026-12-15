"""Build and reopen portable Blender 4.2 Geometry Nodes caches in separate processes."""

import argparse
import os
from pathlib import Path
import shutil
import sys
import tempfile

from .backends import preflight_swell, swell_cache
from .project import Episode, ROOT, NAME, digest, executable, fingerprint, need, read, write
from .renderer import recipe, run_blender

WRITER = ROOT / "studio" / "bake_artist.py"
SCHEMA = "pika-motion-v2"


def _invoke(stage, mode, job, env):
    report = stage / f"{mode}.json"
    info = stage / f"{mode}.job.json"
    write(info, dict(job, mode=mode, report=str(report)))
    cmd = [
        executable("blender"),
        "-b",
        "--factory-startup",
        "--disable-autoexec",
        "-t",
        str(max(1, min(os.cpu_count() or 2, 6))),
        "--python-exit-code",
        "11",
        "-P",
        str(WRITER),
        "--",
        str(info),
    ]
    run_blender(cmd, env, stage / f"{mode}.log", [])
    return read(report)


def _files(folder):
    return {
        str(file.relative_to(folder).as_posix()): digest(file)
        for file in sorted(folder.rglob("*"))
        if file.is_file() and file != folder / "manifest.json"
    }


def _check_links(folder):
    recording = read(folder / "motion.json")
    animated, recorded = recording.get("animated"), recording.get("recorded")
    need(
        isinstance(animated, list) and isinstance(recorded, list) and len(animated) == len(recorded) > 0,
        "Missing recorded surfaces",
    )
    seen = set()
    for i, (source, row) in enumerate(zip(animated, recorded)):
        need(
            isinstance(source, dict)
            and isinstance(row, dict)
            and all(row.get(k) == v for k, v in source.items()),
            "Changed surface in motion cache",
        )
        need(isinstance(row.get("name"), str) and row["name"] not in seen, "Duplicate motion surface")
        seen.add(row["name"])
        need(
            row.get("directory") == f"//cache/{i:04d}"
            and type(row.get("bake_id")) is int
            and (folder / "cache" / f"{i:04d}" / str(row["bake_id"])).is_dir(),
            "Incomplete or nonportable bake link",
        )
        need(
            row.get("first") == 0
            and row.get("last") == animated[0].get("last")
            and type(row.get("last")) is int
            and row["last"] >= 2,
            "Missing shutter samples",
        )
    return animated[0]["last"] - 1


def _writer():
    return {
        p: digest(WRITER.parent / p)
        for p in ["package_motion.py", "bake_artist.py", "mesh_bake.py", "scene_delivery.py"]
    }


def _reopen(scene, expected, final_frame):
    with tempfile.TemporaryDirectory(prefix="pika-replay-") as scratch:
        info = _invoke(Path(scratch), "verify", dict(destination=str(scene)), dict(os.environ))
    _check_result(info, scene.stem, expected, final_frame)
    return info


def _check_result(info, name, expected, final_frame):
    structure = info.get("structure", {})
    need(
        structure.get("input_digest") == expected
        and expected
        and structure.get("shot") == name
        and structure.get("clock", {}).get("last") == final_frame,
        "Scene differs from the motion package",
    )


def validate(folder):
    """Check the file set before asking Blender to read anything."""
    need(folder.is_dir() and not folder.is_symlink(), "Use a local motion directory")
    need(not any(p.is_symlink() for p in folder.rglob("*")), "Linked files are not portable")
    manifest = read(folder / "manifest.json")
    need(
        manifest.get("schema") == SCHEMA and NAME.fullmatch(manifest.get("shot", "")),
        "Unknown motion package",
    )
    need(_files(folder) == manifest["files"], "Package file added, missing or changed")
    scene = folder / (manifest["shot"] + ".blend")
    need(
        scene.is_file() and (folder / "motion.json").is_file() and (folder / "cache").is_dir(),
        "Missing Blender scene or motion data",
    )
    final_frame = _check_links(folder)
    need((folder / "verified.json").is_file(), "Missing motion receipt")
    _check_result(read(folder / "verified.json"), scene.stem, manifest.get("recipe_sha256"), final_frame)
    return scene, manifest


def verify(folder):
    folder = Path(folder).absolute()
    scene, manifest = validate(folder)
    info = _reopen(
        scene, manifest["recipe_sha256"], read(folder / "verified.json")["structure"]["clock"]["last"]
    )
    need(read(folder / "manifest.json") == manifest, "Manifest changed during replay")
    need(_files(folder) == manifest["files"], "Files changed while checking the package")
    return info


def create(ep, name, output=None, inspect=False, reserve=6):
    need(type(reserve) is int and reserve >= 0, "Choose a nonnegative free-space reserve in GiB")
    need(NAME.fullmatch(name) and name != "all", "Pick a single ocean shot")
    sh = ep.select(name)[0]
    need(preflight_swell(ep, sh) == "swell", "Baking requires the Linux spectral ocean")
    dest = Path(output).absolute() if output else ep.path("motion", name)
    if not inspect:
        need(not dest.exists() and not dest.is_symlink(), "Choose a fresh destination for each bake")
    dest.parent.mkdir(exist_ok=True, parents=True)
    stage = Path(tempfile.mkdtemp(prefix=f".{name}-", dir=dest.parent))
    try:
        env = dict(os.environ, SWELL_CACHE=str(swell_cache(ep).resolve()))
        env.setdefault("OMP_NUM_THREADS", "4")
        writer = _writer()
        spec = recipe(ep, sh, 200)
        job = dict(recipe=spec, home=str(ep.home), reserve=reserve * (2**30))
        if inspect:
            result = _invoke(stage, "inspect", job, env)
            shutil.rmtree(stage)
            return result
        bundle = stage / "recording"
        bundle.mkdir()
        job.update(destination=str(bundle / (name + ".blend")))
        report = _invoke(stage, "bake", job, env)
        write(bundle / "motion.json", report)
        need(recipe(ep, sh, 200) == spec, "Episode inputs changed during recording")
        # Move before opening so absolute cache paths cannot silently work.
        moved = stage / "replay"
        bundle.rename(moved)
        files = _files(moved)
        shot_clock = _check_links(moved)
        need(shot_clock == sh.count, "Wrong duration in recorded geometry")
        info = _reopen(moved / (name + ".blend"), fingerprint(spec), shot_clock)
        need(_files(moved) == files, "Package changed during initial replay")
        write(moved / "verified.json", info)
        files["verified.json"] = digest(moved / "verified.json")
        need(
            _writer() == writer and recipe(ep, sh, 200) == spec, "Inputs changed during motion delivery"
        )
        write(
            moved / "manifest.json",
            dict(schema=SCHEMA, shot=name, recipe_sha256=fingerprint(spec), writer=writer, files=files),
        )
        need(not dest.exists() and not dest.is_symlink(), "Destination changed while recording")
        moved.rename(dest)
        shutil.rmtree(stage)
        return dest
    except BaseException:
        print(f"Unpublished attempt retained in {stage}", file=sys.stderr)
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_mutually_exclusive_group(required=True)
    actions.add_argument("--shot", help="An ocean shot to bake, such as island")
    actions.add_argument("--verify", type=Path, help="Relocated package to test")
    parser.add_argument(
        "--inspect", action="store_true", help="Identify changing meshes and estimate cache data"
    )
    parser.add_argument("--output", type=Path, help="New directory for the isolated package")
    parser.add_argument("--episode", default="habakkuk")
    parser.add_argument("--variant")
    parser.add_argument("--build-root", type=Path)
    parser.add_argument(
        "--reserve", type=int, default=6, help="Additional free GiB to require before baking"
    )
    args = parser.parse_args()
    if args.verify:
        need(not args.inspect and args.output is None, "Verification never edits the supplied folder")
        info = verify(args.verify)
        print(
            f"{info['integer_field_checks']} exact field checks. Maximum sampled half-frame error {info['max_probe_abs_error']:.6g}"
        )
        return
    out = create(
        Episode(args.episode, args.variant, args.build_root),
        args.shot,
        args.output,
        args.inspect,
        args.reserve,
    )
    if args.inspect:
        print(
            f"{len(out['animated'])} moving meshes. Approximate dynamic payload {out['approx_dynamic_bytes'] / 2**30:.2f} GiB, plus scene and topology."
        )
    else:
        print(out)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, RuntimeError) as exc:
        sys.exit(f"Pika · {exc}")
