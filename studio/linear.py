"""Plan or audit a high-dynamic-range lighting study, isolated from the production cache."""

import argparse
from contextlib import redirect_stdout
import json
import math
import os
from pathlib import Path
import re
import struct
import sys
from tempfile import TemporaryDirectory

from PIL import Image

from . import renderer
from .project import Episode, NAME, digest, executable, fingerprint, need, read, write

DRIVER = Path(__file__).with_name("linear_blender.py")
SIGNAL = [0, 1 / 1024, 1 / 32, 1 / 8, 1 / 4, 1 / 2, 1, 2, 4, 8, 16, 32, 64, 128, 256, 512]
FORMATS = {"channels": ["A", "B", "G", "R"], "storage": "half", "compression": "ZIP"}
DEVICES = ("auto", "cpu", "cuda", "optix", "metal", "hip", "oneapi")


def calibration_size():
    return [len(SIGNAL) * 4, 4]


def _source():
    return {p.name: digest(p) for p in (DRIVER, renderer.DRIVER, Path(__file__))}


def _control():
    return dict(
        operation="calibrate",
        frames=[1],
        signal=SIGNAL,
        drivers=_source(),
        device="cpu",
        bracket_ev=-3,
        recipe=dict(
            shot=dict(id="control", kind="study", start=0, end=1, purpose="Numerical I/O"),
            size=calibration_size(),
            fps=24,
            samples=1,
        ),
    )


def plan(ep, shot, *, scale=200, frames="bookends", samples=None, device="auto", bracket=-3):
    """For one source shot. Count the uncompressed RGBA data before any filesystem overhead."""
    ep.require_source()
    choices = ep.select(shot)
    need(len(choices) == 1, "Select one shot")
    take = choices[0]
    need(type(scale) is int and 1 <= scale <= 200, "Use an integer scale up to 200 percent")
    need(samples is None or type(samples) is int and samples > 0, "Use a positive sample count")
    need(isinstance(frames, str) and frames, "Select frames explicitly")
    need(device in DEVICES, "Select a supported Blender device")
    need(
        type(bracket) in (int, float) and math.isfinite(bracket) and -12 <= bracket < 0,
        "Choose an exposure below zero down to minus twelve stops",
    )
    numbers = list(take.frames(frames))
    recipe = renderer.recipe(ep, take, scale, samples)
    w, h = recipe["size"]
    return dict(
        operation="capture",
        episode=ep.name,
        variant=ep.variant,
        shot=take.id,
        frames=numbers,
        scale=scale,
        overridden_samples=samples,
        device=device,
        bracket_ev=bracket,
        recipe=recipe,
        drivers=_source(),
        rgba_half_bytes=w * h * 8 * len(numbers),
    )


def current(ep, spec):
    if spec["operation"] == "capture":
        fresh = plan(
            ep,
            spec["shot"],
            scale=spec["scale"],
            frames=",".join(map(str, spec["frames"])),
            samples=spec["overridden_samples"],
            device=spec["device"],
            bracket=spec["bracket_ev"],
        )
    else:
        fresh = _control()
    need(fingerprint(fresh) == fingerprint(spec), "Linear study inputs changed. Make a new study")


def inspect_header(path, size):
    """Check only the format emitted here. Parsing a header alone cannot verify picture content."""
    with Path(path).open("rb") as stream:
        raw = stream.read(65536)
    need(raw[:8] == struct.pack("<II", 20000630, 2), "Expected an ordinary scanline EXR")
    values = {}
    offset = 8

    def text():
        nonlocal offset
        end = raw.find(b"\x00", offset, offset + 256)
        need(end >= offset, "Invalid EXR attribute")
        result = raw[offset:end]
        offset = end + 1
        return result

    while key := text():
        field = text()
        need(key not in values and field and offset + 4 <= len(raw), "Invalid EXR header")
        count = struct.unpack_from("<I", raw, offset)[0]
        offset += 4
        need(offset + count <= len(raw), "EXR header exceeds study limit")
        values[key] = (field, raw[offset : offset + count])
        offset += count
    box = (b"box2i", struct.pack("<iiii", 0, 0, size[0] - 1, size[1] - 1))
    need(values.get(b"dataWindow") == values.get(b"displayWindow") == box, "Unexpected EXR dimensions")
    need(values.get(b"compression") == (b"compression", b"\x03"), "Expected lossless EXR ZIP")
    field, channels = values.get(b"channels", (None, None))
    need(field == b"chlist" and channels.endswith(b"\x00"), "Invalid EXR channel list")
    remaining = channels[:-1]
    seen = []
    while remaining:
        name, separator, data = remaining.partition(b"\x00")
        need(
            separator and name in (b"A", b"B", b"G", b"R") and len(data) >= 16,
            "Invalid EXR colour channel",
        )
        pixel, x, y = struct.unpack("<i4xii", data[:16])
        need((pixel, x, y) == (1, 1, 1), "Expected full-resolution EXR half samples")
        seen.append(name.decode())
        remaining = data[16:]
    need(sorted(seen) == FORMATS["channels"], "Expected EXR colour and alpha")
    return dict(FORMATS)


def _manifest(folder, spec):
    result = {}
    for frame in spec["frames"]:
        for suffix in ("exr", "png", "low.png"):
            path = folder / f"{frame:04d}.{suffix}"
            need(
                path.is_file() and not path.is_symlink() and path.stat().st_size > 0,
                "Missing study file",
            )
            size = spec["recipe"]["size"]
            if suffix == "exr":
                inspect_header(path, size)
            else:
                need(renderer.png_ok(path, tuple(size)), "Damaged display proof")
                with Image.open(path) as picture:
                    need(picture.mode == "RGB", "Expected an RGB display proof")
                    picture.verify()
            result[path.name] = dict(sha256=digest(path), bytes=path.stat().st_size)
    return result


def _check_run(report, spec):
    info = report.get("runtime")
    fields = ("config_sha256", "colour_folder_sha256", "executable_sha256")
    need(
        isinstance(info, dict)
        and all(isinstance(info.get(k), str) and info[k].strip() for k in ("blender", "build"))
        and all(isinstance(info.get(k), str) and re.fullmatch(r"[0-9a-f]{64}", info[k]) for k in fields)
        and info.get("compute") in [d.upper() for d in DEVICES if d != "auto"]
        and (spec["device"] == "auto" or info["compute"] == spec["device"].upper()),
        "Check the lighting runtime, configuration digests and requested device",
    )
    rows = report["frames"]
    need([row["frame"] for row in rows] == spec["frames"], "Missing or extra study frames")
    calibration = spec["operation"] == "calibrate"
    need(report["render_calls"] == (0 if calibration else len(rows)), "Unexpected render count")
    for row in rows:
        colour = row["colour"]
        need(
            colour["bracket"] == spec["bracket_ev"]
            and colour["linear"] == "Linear Rec.709"
            and colour["view"] == "AgX"
            and colour["display"] == "sRGB",
            "Unexpected study colour management",
        )
        need(
            row["stats"]["alpha_range"] == [1.0, 1.0],
            "Require an opaque final composite for display proofs",
        )
        need(
            not row["stats"]["at_half_limit"],
            "Half precision at limit. Inspect the lighting and source values",
        )
    if calibration:
        need(rows[0]["stats"]["reloaded_values"] == spec["signal"], "Linear signal mismatch")


def _check_worker(receipt):
    """Bind statistics from each reload to those same bytes once all frames are in."""
    manifest = receipt["files"]
    for row in receipt["report"]["frames"]:
        prefix = f"{row['frame']:04d}."
        files = {
            key: manifest[key]["sha256"] for key in (prefix + ext for ext in ("exr", "png", "low.png"))
        }
        need(row.get("sha256") == files, "Linear files differ from the worker measurements")


def verify(folder):
    folder = Path(folder)
    receipt = read(folder / "receipt.json")
    need(
        isinstance(receipt, dict)
        and receipt.get("schema") == "pika-linear-v1"
        and receipt.pop("receipt_sha256", None) == fingerprint(receipt),
        "Invalid lighting receipt",
    )
    spec = receipt["plan"]
    ep = Episode(spec["episode"], variant=spec["variant"]) if spec["operation"] == "capture" else None
    current(ep, spec)
    _check_run(receipt["report"], spec)
    need(receipt["files"] == _manifest(folder, spec), "Study files changed after capture")
    if spec["operation"] == "calibrate":
        _display_response(folder)
    _check_worker(receipt)
    return dict(
        status="verified",
        operation=spec["operation"],
        frames=len(spec["frames"]),
        report_sha256=fingerprint(receipt),
        runtime=receipt["report"]["runtime"],
    )


def _run(folder, spec, ep=None):
    current(ep, spec)
    need(not os.getenv("OCIO"), "Use Blender’s bundled colour configuration for this study")
    binary = Path(executable("blender")).resolve()
    binary_hash = digest(binary)
    env = os.environ.copy()
    if ep is not None:
        renderer.preflight_swell(ep, ep.select(spec["shot"])[0])
        env["SWELL_CACHE"] = str(renderer.swell_cache(ep))
    folder = Path(folder).absolute()
    need(folder.resolve() == folder and not folder.exists(), "Use a new ordinary study directory")
    folder.mkdir(parents=True, exist_ok=False)
    job = folder / "job.json"
    write(job, dict(plan=spec, home=str(ep.home) if ep else None))
    cmd = [
        str(binary),
        "-b",
        "--factory-startup",
        "--disable-autoexec",
        "-t",
        os.getenv("PIKA_THREADS", "4"),
        "--python-exit-code",
        "11",
        "-P",
        str(DRIVER),
        "--",
        str(job),
    ]
    try:
        with redirect_stdout(sys.stderr):
            renderer.run_blender(cmd, env, folder / "study.log", [])
    finally:
        job.unlink(missing_ok=True)
    report = read(folder / "probe.json")
    (folder / "probe.json").unlink()
    need(digest(binary) == binary_hash, "Blender binary changed")
    current(ep, spec)
    need(isinstance(report.get("runtime"), dict), "Missing lighting runtime")
    report["runtime"]["executable_sha256"] = binary_hash
    _check_run(report, spec)
    receipt = dict(schema="pika-linear-v1", plan=spec, report=report, files=_manifest(folder, spec))
    if spec["operation"] == "calibrate":
        _display_response(folder)
    _check_worker(receipt)
    write(folder / "receipt.json", receipt | {"receipt_sha256": fingerprint(receipt)})
    return report


def _display_response(folder):
    def codes(name):
        with Image.open(folder / name) as image:
            codes = [image.getpixel((i, 2))[0] for i in range(2, image.width, 4)]
            need(
                all(
                    image.getpixel((x, y)) == (codes[x // 4],) * 3
                    for y in range(image.height)
                    for x in range(image.width)
                ),
                "Uneven display response",
            )
            return codes

    shown, lower = codes("0001.png"), codes("0001.low.png")
    changed = sum(x != y for x, y in zip(shown, lower, strict=True))
    stops = _control()["bracket_ev"]
    targets = [(i, SIGNAL.index(v * 2**stops)) for i, v in enumerate(SIGNAL) if v * 2**stops in SIGNAL]
    need(
        changed >= 5
        and all(x >= y for x, y in zip(shown, lower, strict=True))
        and len(set(shown)) >= 6
        and all(abs(lower[i] - shown[j]) <= 1 for i, j in targets),
        "Check the display response",
    )
    return shown, lower, changed


def _measure(folder):
    spec = _control()
    report = _run(folder, spec)
    shown, lower, changed = _display_response(folder)
    return dict(
        status="calibrated",
        opaque_result=report["frames"][0]["stats"]["alpha_range"] == [1.0, 1.0],
        runtime=report["runtime"],
        render_calls=report["render_calls"],
        input_values=spec["signal"],
        reloaded_values=report["frames"][0]["stats"]["reloaded_values"],
        display=shown,
        bracket=lower,
        bracket_ev=spec["bracket_ev"],
        changed_display_values=changed,
        header=inspect_header(folder / "0001.exr", calibration_size()),
    )


def calibrate(*, retain=None):
    if retain is not None:
        return _measure(Path(retain))
    with TemporaryDirectory(prefix="pika-io-") as work:
        return _measure(Path(work) / "control")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    action = p.add_mutually_exclusive_group()
    action.add_argument(
        "--capture", metavar="STUDY", help="Explicitly render a new isolated lighting study"
    )
    action.add_argument("--verify", type=Path)
    action.add_argument("--calibrate", action="store_true", help="Numerical I/O only, no render")
    p.add_argument("--episode")
    p.add_argument("--shot")
    p.add_argument("--scale", type=int)
    p.add_argument("--frames")
    p.add_argument("--samples", type=int)
    p.add_argument("--device", choices=DEVICES)
    p.add_argument("--bracket", type=float)
    args = p.parse_args(argv)
    try:
        keys = ("frames", "scale", "samples", "device", "bracket")
        opts = {k: getattr(args, k) for k in keys if getattr(args, k) is not None}
        if args.calibrate or args.verify:
            need(
                not opts and not args.shot and not args.episode,
                "Use calibration or verification on its own",
            )
            result = calibrate() if args.calibrate else verify(args.verify)
        else:
            need(args.episode and args.shot, "Choose an episode and a source shot")
            ep = Episode(args.episode)
            spec = plan(ep, args.shot, **opts)
            result = dict(
                status="planned",
                selected=len(spec["frames"]),
                plan_sha256=fingerprint(spec),
                size=spec["recipe"]["size"],
                samples=spec["recipe"]["samples"],
                shot=spec["shot"],
                frames=spec["frames"],
                rgba_half_bytes=spec["rgba_half_bytes"],
                bracket_ev=spec["bracket_ev"],
            )
            if args.capture is not None:
                need(NAME.fullmatch(args.capture), "Choose a new study slug")
                folder = ep.path("linear", spec["shot"], args.capture)
                _run(folder, spec, ep)
                result = verify(folder) | {"folder": str(folder)}
        print(json.dumps(result, indent=2))
    except (OSError, ValueError, RuntimeError, KeyError, TypeError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
