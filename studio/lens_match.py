"""Offer a moving Pika camera as FBX with an independent projection check."""

import argparse
import json
import subprocess
import csv
from io import StringIO
import math
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import zipfile

import numpy as np

from . import angles
from .project import digest, executable, fingerprint, need, read, write
from .renderer import run_blender

WORKER = Path(__file__).with_name("lens_blender.py")
FIELDS = ("frame", "target", "u_px", "v_px")


def project(frame, size, width, points):
    """From Blender world metres to continuous pixel coordinates from top left."""
    w, h = size
    transform = np.asarray(frame["world"], dtype=float)
    need(
        transform.shape == (4, 4)
        and np.isfinite(transform).all()
        and np.allclose(transform[3], (0, 0, 0, 1)),
        "Use a finite 4 by 4 pose",
    )
    need(
        np.allclose(transform[:3, 3], frame["position"], atol=0.00001, rtol=0),
        "Camera translation mismatch",
    )
    axes = transform[:3, :3]
    need(
        np.allclose(axes.T @ axes, np.eye(3), atol=0.00001) and np.linalg.det(axes) > 0,
        "Use a right-handed rigid pose",
    )
    local = (np.asarray(points, dtype=float) - transform[:3, 3]) @ axes
    need(
        np.isfinite(local).all() and np.all(local[:, 2] < 0), "Place all targets in front of the camera"
    )
    sx, sy = frame["shift"]
    f = w * frame["lens_mm"] / width
    centre = np.array([w * (0.5 - sx), h * 0.5 + w * sy])
    projected = centre + local[:, :2] * [f, -f] / (-local[:, 2:3])
    need(
        np.isfinite(projected).all() and (projected >= 0).all() and (projected < [w, h]).all(),
        "Keep controls on screen",
    )
    return projected


def table(data):
    need(data["schema"] == "pika-lens-v1", "Select a camera record")
    frames = data["frames"]
    points = data["targets_m"]
    need(frames and len(points) == 8, "Missing lens samples")
    need([r["frame"] for r in frames] == list(range(1, len(frames) + 1)), "Use consecutive frames")
    out = {}
    for r in frames:
        need(len(r["targets_px"]) == len(points), "Incomplete target list")
        for target, xy in enumerate(r["targets_px"], 1):
            u, v = xy
            need(math.isfinite(u) and math.isfinite(v), "Nonfinite sample")
            out[r["frame"], target] = (u, v)
    return out


def csv_text(mapping):
    buf = StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(FIELDS)
    for tag, point in sorted(mapping.items()):
        writer.writerow((*tag, *point))
    return buf.getvalue()


def parse(csv_path):
    with csv_path.open(encoding="utf-8-sig", newline="") as f:
        rows = csv.reader(f)
        need(tuple(next(rows, ())) == FIELDS, "Keep frame,target,u_px,v_px")
        data = {}
        for row in rows:
            n, i, u, v = row
            tag = int(n), int(i)
            need(tag not in data, "Duplicate target")
            pt = float(u), float(v)
            need(all(map(math.isfinite, pt)), "Supply finite pixels")
            data[tag] = pt
    return data


def compare(expected, actual):
    need(expected and set(expected) == set(actual), "Sample every target and frame exactly once")
    distances = {tag: math.dist(p, actual[tag]) for tag, p in expected.items()}
    tag = max(distances, key=distances.get)
    return dict(
        samples=len(distances),
        max_px=distances[tag],
        rms_px=math.sqrt(sum(d * d for d in distances.values()) / len(distances)),
        frame=tag[0],
        target=tag[1],
    )


def distances(data):
    tracks = data["frames"]
    return dict(
        targets_1_to_2_m=math.dist(*data["targets_m"][:2]),
        camera_start_to_end_m=math.dist(tracks[0]["position"], tracks[-1]["position"]),
        first_focus_m=tracks[0]["focus_m"],
        last_focus_m=tracks[-1]["focus_m"],
    )


def sources():
    return {
        p.name: digest(p)
        for p in (
            Path(__file__),
            WORKER,
            angles.WORKER,
            *(
                WORKER.with_name(n + ".py")
                for n in (
                    "angles",
                    "blender",
                    "scene_delivery",
                    "project",
                    "renderer",
                    "surfacing",
                    "package_motion",
                )
            ),
        )
    }


def verify(data, roundtrip, fbx):
    expected = table(data)
    observed = {}
    for record in data["frames"]:
        values = project(record, data["size_px"], data["gate_mm"][0], data["targets_m"])
        observed.update({(record["frame"], i): tuple(pt) for i, pt in enumerate(values, 1)})
    check = compare(expected, observed)
    need(check["max_px"] < 0.05, "Projection does not reproduce Blender")
    need(
        roundtrip["compared_frames"] == len(data["frames"]) and roundtrip["fbx_sha256"] == digest(fbx),
        "Camera reimport differs",
    )
    need(math.dist(data["gate_mm"], roundtrip["filmback"]) < 0.001, "Filmback changed")
    for field, tol in (
        ("target_px", 0.25),
        ("position_m", 0.002),
        ("focus_m", 0.01),
        ("rotation_axis", 0.0001),
        ("lens_mm", 0.001),
        ("shift", 0.0001),
    ):
        need(0 <= roundtrip["worst"][field]["error"] < tol, "Inspect the reimport of " + field)
    return check


def render_reference(stage, frames, fps, movie):
    """One silent, display-referred reference for visual alignment."""
    cmd = [
        executable("ffmpeg"),
        "-nostdin",
        "-v",
        "error",
        "-n",
        "-threads",
        "4",
        "-filter_threads",
        "3",
        "-framerate",
        str(fps),
        "-start_number",
        "1",
        "-i",
        str(stage / "%04d.png"),
        "-frames:v",
        str(len(frames)),
        "-vf",
        "scale=out_color_matrix=bt709:out_range=tv:flags=accurate_rnd+full_chroma_int,setsar=1,format=yuv420p,setparams=range=tv:color_primaries=bt709:color_trc=bt709:colorspace=bt709",
        "-an",
        "-c:v",
        "libx264",
        "-threads",
        "6",
        "-preset",
        "medium",
        "-crf",
        "14",
        "-g",
        str(fps),
        "-movflags",
        "+faststart",
        str(movie),
    ]
    subprocess.run(cmd, check=True)
    meta = json.loads(
        subprocess.check_output(
            [executable("ffprobe"), "-v", "error", "-of", "json", "-show_streams", str(movie)]
        )
    )
    need(len(meta["streams"]) == 1, "Expect a silent camera sample")
    s = meta["streams"][0]
    need(
        (s["width"], s["height"]) == (3840, 1920)
        and s["avg_frame_rate"] == f"{fps}/1"
        and int(s["nb_frames"]) == len(frames),
        "Wrong size or timing",
    )
    subprocess.run(
        [
            executable("ffmpeg"),
            "-nostdin",
            "-v",
            "error",
            "-xerror",
            "-threads",
            "4",
            "-i",
            str(movie),
            "-f",
            "null",
            "-",
        ],
        check=True,
    )


def guide(data):
    row = data["frames"][0]
    name = data["camera"]
    w, h = data["size_px"]
    dims = distances(data)
    return f"""# {name.title()} / camera test

Load `{name}.fbx` into an empty test sequence. The file contains a camera alone. The pictures are of an artist's interpretation of a proposal. The full-size ship was never built.

* Use {len(data["frames"])} frames starting at 1 at {data["fps"]} fps. Keep the original frame order, with square pixels in a {w} × {h} gate. If your sequence starts at zero, its frame zero corresponds to sample 1.
* Set a horizontal {data["gate_mm"][0]:g} × {data["gate_mm"][1]:g} mm active filmback, a {row["lens_mm"]:g} mm lens and f/{data["fstop"]:.1f}. Check these values in the receiving program. Confirm focus against each JSON record. Remove artificial camera shake, lens distortion and overscan for calibration.
* The original frame uses Blender shifts {row["shift"][0]:.5f}, {row["shift"][1]:.5f}. The centre ray lands at ({w * (0.5 - row["shift"][0]):.2f}, {h * 0.5 + w * row["shift"][1]:.2f}) pixels. Do not add the shift a second time if your reader already used it.
* Positions in `{name}.json` are in metres in Blender's Z-up, right-handed world. Each row-major world matrix maps camera-local column vectors into this world. The camera looks down local negative Z with positive Y up. The three Euler angles are in radians, in XYZ order. Use the same basis and scale conversion for the scene and its eight virtual targets.
* `targets_m` gives eight fixed points, numbered 1 through 8 in order. They have no visible counterpart on the real set. Project each point from your imported camera once per frame, without jitter. Fill a fresh CSV using the columns in `expected.csv`. Pixel coordinates start at the top left and refer to the continuous picture gate. Use the full width and height.
* Verify scale separately. Targets 1 and 2 are {dims["targets_1_to_2_m"]:.6f} metres apart. The straight-line distance from first to last camera position is {dims["camera_start_to_end_m"]:.6f} metres. Focus goes from {dims["first_focus_m"]:.6f} to {dims["last_focus_m"]:.6f} metres. Scaling the scene, targets and camera positions together can leave every pixel coordinate unchanged.
* Run `python -m studio.lens_match compare {name}.json measured.csv` from a Pika checkout, giving the paths to your extracted record and new measurements. The command checks the largest pixel discrepancy and reports the offending frame and target.
* `roundtrip.json` covers Blender to FBX to Blender at frame centres. The original shutter spans {data["shutter_frames"]:.4f} frame. Check subframes and the opening and closing blur separately after supplying handles in the receiving application. Aperture, motion blur, colour, the scene and focus interpretation in any other engine require their own checks.
"""


def package(unit, camera, out, *, renders=None, samples=None):
    unit = angles._direct(unit)
    out = out.absolute()
    need(
        out.suffix == ".zip"
        and not out.exists()
        and not out.is_symlink()
        and not out.resolve().is_relative_to(unit),
        "Choose a new ZIP outside the package",
    )
    need(renders is not None or samples is None, "Only use --samples with --renders")
    code = sources()
    src = angles.source_data(unit)
    settings = angles.spec(src, camera, 3840, samples)
    job = angles._open(unit, src) | dict(hash=src["files"]["Views.blend"], camera=camera)
    if renders is not None:
        stage = angles.render(unit, renders, camera, 3840, samples, check=True)
        before = [read(stage / f"{k:04d}.json") for k in range(1, src["plan"]["frames"] + 1)]
    out.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="lens-", dir=out.parent) as tmp:
        root = Path(tmp)
        args = root / "job.json"
        log = root / "worker.log"
        write(args, job)
        cmd = [
            executable("blender"),
            "-b",
            "--factory-startup",
            "--disable-autoexec",
            "-t",
            "4",
            "--python-exit-code",
            "1",
            "-P",
            str(WORKER),
            "--",
            str(args),
        ]
        try:
            run_blender(cmd, dict(os.environ), log, [])
        except Exception:
            if log.is_file():
                print(log.read_text(errors="replace")[-1800:])
            raise
        record = root / (camera + ".json")
        fbx = root / (camera + ".fbx")
        data = read(record)
        rt = read(root / "roundtrip.json")
        need(
            data["camera"] == camera
            and data["size_px"] == [3840, 1920]
            and data["scene_sha256"] == job["hash"]
            and len(data["frames"]) == src["plan"]["frames"]
            and data["fps"] == src["plan"]["fps"],
            "Camera package mismatch",
        )
        report = verify(data, rt, fbx)
        need(
            str(unit).encode() not in fbx.read_bytes() and str(root).encode() not in fbx.read_bytes(),
            "Unexpected source path",
        )
        rt["independent_projection"] = report
        rt["unit"] = fingerprint(src)
        rt["sources"] = code
        rt["metres"] = distances(data)
        (root / "expected.csv").write_text(csv_text(table(data)), encoding="utf-8")
        note = guide(data)
        items = [camera + ".fbx", camera + ".json", "roundtrip.json", "expected.csv", "README.md"]
        if renders is not None:
            path = root / "reference.mp4"
            render_reference(stage, data["frames"], data["fps"], path)
            angles.render(unit, renders, camera, 3840, samples, check=True)
            need(
                before == [read(stage / f"{k:04d}.json") for k in range(1, len(before) + 1)],
                "Changed render records",
            )
            rt["preview"] = dict(
                recipe=fingerprint(settings),
                sha256=digest(path),
                sources=[row["sha256"] for row in before],
                samples=settings["samples"],
            )
            note += "\nWatch reference.mp4 at full size. This is a compressed preview of the original Cycles pictures with the saved AgX look, before the additional reel grade. No dialogue, music, text or editorial effects are present. Use the source PNGs for precise colour measurement.\n"
            items.append("reference.mp4")
        write(root / "roundtrip.json", rt)
        (root / "README.md").write_text(note, encoding="utf-8")
        need(angles.source_data(unit) == src and sources() == code, "Camera source or software changed")
        bundle = root / "camera.zip"
        with zipfile.ZipFile(bundle, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=5) as handle:
            for name in items:
                handle.write(root / name, name)
            handle.writestr(
                "SHA256SUMS", "".join(digest(root / name) + "  " + name + "\n" for name in items)
            )
        with zipfile.ZipFile(bundle) as handle:
            need(
                handle.testzip() is None
                and all(handle.read(name) == (root / name).read_bytes() for name in items),
                "Camera archive changed",
            )
        os.link(bundle, out)
    return rt


def main():
    p = argparse.ArgumentParser(description=__doc__)
    actions = p.add_subparsers(dest="action", required=True)
    make = actions.add_parser("export")
    make.add_argument("package", type=Path)
    make.add_argument("camera")
    make.add_argument("--out", type=Path, required=True)
    make.add_argument("--renders", type=Path)
    make.add_argument("--samples", type=int)
    test = actions.add_parser("compare")
    test.add_argument("record", type=Path)
    test.add_argument("measured", type=Path)
    test.add_argument("--tolerance", type=float, default=0.25)
    args = p.parse_args()
    try:
        if args.action == "export":
            record = package(
                args.package, args.camera, args.out, renders=args.renders, samples=args.samples
            )
            print(json.dumps(record["worst"], indent=2))
            print(digest(args.out), args.out.name)
        else:
            need(0 <= args.tolerance < math.inf, "Choose a finite nonnegative pixel tolerance")
            source = read(args.record)
            result = compare(table(source), parse(args.measured))
            result["reference_metres_to_check_separately"] = distances(source)
            print(json.dumps(result, indent=2))
            need(
                result["max_px"] <= args.tolerance,
                "Inspect camera timing, axes, lens shift and filmback",
            )
    except (
        OSError,
        KeyError,
        IndexError,
        ValueError,
        TypeError,
        RuntimeError,
        csv.Error,
        subprocess.CalledProcessError,
    ) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
