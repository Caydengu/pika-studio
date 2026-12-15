"""Render a shot into a content-addressed directory with a recoverable frame log."""

from dataclasses import asdict
import os
import struct
import subprocess

from .project import ROOT, digest, executable, fingerprint, read, write, need

DRIVER = ROOT / "studio" / "blender.py"


def png_ok(path, dimensions):
    try:
        with open(path, "rb") as f:
            header = f.read(24)
            if header[:8] != b"\x89PNG\r\n\x1a\n" or struct.unpack(">II", header[16:24]) != dimensions:
                return False
            f.seek(-12, 2)
            return f.read() == b"\0\0\0\0IEND\xaeB`\x82"
    except (OSError, struct.error):
        return False


def recipe(ep, shot, percent, samples=None):
    files = [ep.home / "scenes" / (shot.module + ".py"), DRIVER]
    for path in shot.inputs:
        match = ep.home / path
        need(match.exists(), f"Missing {path} for {shot.id}")
        files.extend(
            (p for p in match.rglob("*") if p.is_file() and "__pycache__" not in p.parts)
            if match.is_dir()
            else [match]
        )
    return dict(
        shot=asdict(shot),
        size=list(ep.size(percent)),
        samples=samples or shot.samples,
        fps=ep.fps,
        hashes={str(p.relative_to(ROOT)): digest(p) for p in sorted(set(files))},
    )


def folder(ep, shot, percent, samples=None):
    value = recipe(ep, shot, percent, samples)
    return ep.path("frames", shot.id, fingerprint(value)[:16])


def render(ep, shot, percent=100, samples=None, frames="all", blend=False, device="auto", force=False):
    inputs = recipe(ep, shot, percent, samples)
    stage = ep.path("frames", shot.id, fingerprint(inputs)[:16])
    stage.mkdir(exist_ok=True, parents=True)
    wanted = list(shot.frames(frames)) if frames != "none" else []
    need(wanted or blend, "Choose frames or request a scene file")
    size = ep.size(percent)
    scene_file = stage / f"{shot.id}.blend"
    indices = [n for n in wanted if force or not png_ok(stage / f"{n:04d}.png", size)]
    package = blend and (force or not scene_file.exists())
    if not indices and not package:
        print(f"{shot.id} · {len(wanted)} verified cache hits", flush=True)
        return stage
    print(
        f"{shot.id} · {len(indices)} frames · {size} · {inputs['samples']} samples · {stage.name}",
        flush=True,
    )
    write(stage / "recipe.json", inputs)
    job = stage / "job.json"
    write(job, dict(recipe=inputs, home=str(ep.home), frames=indices, save=package, device=device))
    log = stage / "blender.log"
    cmd = [
        executable("blender"),
        "-b",
        "--factory-startup",
        "-t",
        os.getenv("PIKA_THREADS", "6"),
        "--python-exit-code",
        "11",
        "--python",
        str(DRIVER),
        "--",
        str(job),
    ]
    with log.open("wb") as sink:
        result = subprocess.run(cmd, stdout=sink, stderr=subprocess.STDOUT)
    if result.returncode:
        print(log.read_text(errors="replace")[-3000:])
        raise RuntimeError(f"Blender exited {result.returncode}, see {log}")
    if package:
        need(scene_file.is_file() and scene_file.stat().st_size > 10000, "Missing packed scene")
    need(all(png_ok(stage / f"{n:04d}.png", size) for n in wanted), f"Damaged frame in {stage}")
    need(
        read(stage / "recipe.json") == recipe(ep, shot, percent, samples),
        f"Inputs changed during {shot.id}, rerender the changed shot",
    )
    return stage


def sequence(ep, percent=100, samples=None, selected=None):
    """Return actual paths only after checking every requested input frame."""
    result = []
    for shot in selected or ep.shots:
        stage = folder(ep, shot, percent, samples)
        for n in range(1, shot.count + 1):
            path = stage / f"{n:04d}.png"
            need(png_ok(path, ep.size(percent)), f"Missing or damaged {shot.id} frame {n} in {stage}")
            result.append(path)
    return result
