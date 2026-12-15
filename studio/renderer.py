"""Render a shot into a content-addressed directory with a recoverable frame log."""

from dataclasses import asdict
from pathlib import Path
import math
import os
import struct
import subprocess
import tempfile
from threading import Timer

from .backends import ocean_backend, preflight_swell, swell_cache
from .project import ROOT, digest, executable, fingerprint, read, write, need

DRIVER = ROOT / "studio" / "blender.py"
DELIVERY = ROOT / "studio" / "scene_delivery.py"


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


def projection(path, shot, n):
    """Treat an image and its centre-of-shutter projection as one cache entry."""
    if not shot.locators:
        return {}
    try:
        info = read(path.with_suffix(".projection.json"))
        if (
            info["frame"] == n
            and info["shot"] == shot.id
            and info["points"].keys() == shot.locators.keys()
            and all(len(p) == 3 and all(math.isfinite(x) for x in p) for p in info["points"].values())
            and info["sha256"] == digest(path)
        ):
            return info["points"]
    except (OSError, KeyError, ValueError, TypeError, AttributeError, OverflowError):
        pass
    return None


def frame_ok(stage, shot, n, size):
    file = stage / f"{n:04d}.png"
    return png_ok(file, size) and projection(file, shot, n) is not None


def recipe(ep, shot, percent, samples=None):
    shot, _ = ep.take(shot)
    ep = ep.parent or ep
    if shot.kind == "archive":
        from .records import record_for

        record_for(ep, shot)
    files = [ep.home / "scenes" / (shot.module + ".py"), DRIVER]
    for path in shot.inputs:
        match = ep.home / path
        need(match.exists(), f"Missing {path} for {shot.id}")
        files.extend(
            (p for p in match.rglob("*") if p.is_file() and "__pycache__" not in p.parts)
            if match.is_dir()
            else [match]
        )
    inputs = dict(
        shot=asdict(shot),
        beats={name: ep.data["events"][name] - shot.start + 1 for name in shot.sync},
        size=list(ep.size(percent)),
        samples=samples or shot.samples,
        fps=ep.fps,
        hashes={str(p.relative_to(ROOT)): digest(p) for p in sorted(set(files))},
    )

    if backend := ocean_backend(shot):
        inputs["ocean_backend"] = backend
    return inputs


def package_inputs(inputs):
    # Only packed files depend on the artist workspace and delivery notes.
    return dict(recipe_sha256=fingerprint(inputs), scene_delivery_sha256=digest(DELIVERY))


def package_ok(scene_file, signature):
    try:
        if not scene_file.is_file() or scene_file.stat().st_size <= 10000:
            return False
        if fingerprint(read(scene_file.parent / "recipe.json")) != signature["recipe_sha256"]:
            return False
        info = read(scene_file.with_suffix(".blend.json"))
        return info == dict(**signature, sha256=digest(scene_file))
    except (OSError, ValueError):
        return False


def folder(ep, shot, percent, samples=None):
    value = recipe(ep, shot, percent, samples)
    return (ep.parent or ep).path("frames", shot.id, fingerprint(value)[:16])


def fatal_render_message(line):
    # Cycles may return success and save a valid, black PNG on shader failure.
    # A failed frame_change callback may also allow the render to run to completion.
    low = line.lower()
    return any(
        token in low
        for token in (
            b"cycles: out of svm stack space",
            b"traceback (most recent call last):",
            b"error: cannot read file",
            b"error: image file",
            b"error: missing image",
            b"compilation failed",
            b"failed to load image",
            b"cannot load image",
            b"cycles: error",
            b"out of gpu memory",
            b"cuda error:",
            b"optix error:",
        )
    )


def run_blender(cmd, env, log, affected):
    """Stop on fatal diagnostics and quarantine suspect files, even on a zero exit."""
    fault = None
    grace = None
    trace = []
    with (
        log.open("wb") as sink,
        subprocess.Popen(cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT) as proc,
    ):
        for line in proc.stdout:
            # Per-object sync messages make a single long shot's log hundreds of MB.
            if b"Synchronizing object |" not in line:
                sink.write(line)
            if line.startswith(b"PIKA "):
                print(line.decode(errors="replace").rstrip(), flush=True)
                sink.flush()
            if fault is None and fatal_render_message(line):
                fault = line.strip().decode(errors="replace")
                if "traceback (most recent call last):" in fault.lower():
                    # Allow a split traceback to reach the log. A callback that
                    # returns to a long render must still stop promptly.
                    grace = Timer(0.75, proc.terminate)
                    grace.daemon = True
                    grace.start()
                else:
                    proc.terminate()
            elif grace and len(trace) < 72:
                trace.append(line[:768].rstrip().decode(errors="replace"))
        code = proc.wait()
        if grace:
            grace.cancel()
    if fault:
        if trace:
            fault = "\n".join([fault, *trace])
        rejected = Path(tempfile.mkdtemp(prefix="rejected-", dir=log.parent))
        for file in affected:
            if file.is_file():
                file.replace(rejected / file.name)
        (rejected / "error.txt").write_text(fault + "\n")
        raise RuntimeError(f"Blender diagnostic in {log.name}. {fault}. See {rejected}")
    if code:
        with log.open("rb") as src:
            src.seek(max(0, log.stat().st_size - 3000))
            print(src.read().decode(errors="replace"))
        raise RuntimeError(f"Blender exited {code}, see {log}")


def render(ep, shot, percent=100, samples=None, frames="all", blend=False, device="auto", force=False):
    ep.require_source()
    inputs = recipe(ep, shot, percent, samples)
    stage = ep.path("frames", shot.id, fingerprint(inputs)[:16])
    stage.mkdir(exist_ok=True, parents=True)
    wanted = list(shot.frames(frames)) if frames != "none" else []
    need(wanted or blend, "Choose frames or request a scene file")
    size = ep.size(percent)
    scene_file = stage / f"{shot.id}.blend"
    indices = [n for n in wanted if force or not frame_ok(stage, shot, n, size)]
    signature = package_inputs(inputs) if blend else None
    package = blend and (force or not package_ok(scene_file, signature))
    if not indices and not package:
        print(f"{shot.id} · {len(wanted)} verified cache hits", flush=True)
        return stage
    print(
        f"{shot.id} · {len(indices)} frames · {size} · {inputs['samples']} samples · {stage.name}",
        flush=True,
    )
    preflight_swell(ep, shot)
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
    env = os.environ.copy()
    env["SWELL_CACHE"] = str(swell_cache(ep))
    env.setdefault("OMP_NUM_THREADS", os.getenv("PIKA_THREADS", "6"))
    affected = [stage / f"{n:04d}.png" for n in indices]
    if shot.locators:
        affected.extend(stage / f"{n:04d}.projection.json" for n in indices)
    for n in indices:
        # A cancelled write must never promote a leftover partial from another job.
        (stage / f".{n:04d}.part.png").unlink(missing_ok=True)
    if package:
        receipt = scene_file.with_suffix(".blend.json")
        receipt.unlink(missing_ok=True)
        if scene_file.is_file():
            # Preserve local edits and require fresh output even on a zero exit.
            previous = Path(tempfile.mkdtemp(prefix="superseded-", dir=stage))
            scene_file.replace(previous / scene_file.name)
        affected.append(scene_file)
    run_blender(cmd, env, log, affected)
    if package:
        need(scene_file.is_file() and scene_file.stat().st_size > 10000, "Missing packed scene")
    need(all(frame_ok(stage, shot, n, size) for n in wanted), f"Damaged frame in {stage}")
    need(
        read(stage / "recipe.json") == inputs == recipe(ep, shot, percent, samples),
        f"Inputs changed during {shot.id}, rerender the changed shot",
    )
    if package:
        need(
            signature == package_inputs(inputs),
            f"Scene delivery changed during {shot.id}, rebuild the package",
        )
        write(receipt, dict(**signature, sha256=digest(scene_file)))
    if indices:
        from .frame_manifest import record

        record(stage, shot, inputs, indices)
    return stage


def sequence(ep, percent=100, samples=None, selected=None):
    """Return actual paths only after checking every requested input frame."""
    result = []
    for shot in selected or ep.shots:
        stage = folder(ep, shot, percent, samples)
        take, offset = ep.take(shot)
        for n in range(offset + 1, offset + shot.count + 1):
            path = stage / f"{n:04d}.png"
            need(
                frame_ok(stage, take, n, ep.size(percent)),
                f"Missing or damaged {shot.id} frame {n} in {stage}",
            )
            result.append(path)
    return result
