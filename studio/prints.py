"""Render a checked full-bit-depth PNG from a packed print set and keep the Blender log."""

import argparse
import json
import os
from pathlib import Path
import tempfile

from .print_export import export
from .project import NAME, digest, executable, need, write
from .renderer import run_blender


def render(scene, view, dest, device="auto", scale=100, samples=None, *, lenses=None):
    scene, dest = Path(scene).resolve(strict=True), Path(dest).absolute()
    need(scene.is_file() and scene.suffix.lower() == ".blend", "Choose a packed .blend")
    need(type(view) is str and NAME.fullmatch(view) and len(view) <= 27, "Choose a print camera")
    need(type(scale) is int and 1 <= scale <= 100, "Choose a percentage")
    need(samples is None or (type(samples) is int and 1 <= samples <= 4096), "Check sample count")
    need(dest.suffix.lower() == ".png", "Choose a PNG file")
    log, receipt = dest.with_suffix(".log"), dest.with_suffix(".json")
    need(
        not any(p.exists() or p.is_symlink() for p in (dest, log, receipt)),
        "Choose an unused print name",
    )
    dest.parent.mkdir(exist_ok=True, parents=True)
    before = digest(scene)
    worker = Path(__file__).with_name("still_cameras.py")
    engine = digest(worker)
    if lenses is not None:
        lenses = Path(lenses).resolve(strict=True)
        need(lenses.is_file(), "Supply a lens list")
        catalog = digest(lenses)
        plan = json.loads(lenses.read_text(encoding="utf-8"))
        need(
            isinstance(plan, dict) and isinstance(plan.get("views"), list), "Supply a print camera list"
        )
        selected = [row for row in plan["views"] if isinstance(row, dict) and row.get("id") == view]
        need(len(selected) == 1, "Choose a single camera from the list")
        requested = selected[0]
    with tempfile.TemporaryDirectory(prefix="plate-", dir=dest.parent) as d:
        raw = Path(d) / "source.png"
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
            str(worker),
            "--",
            str(scene),
            "--render",
            view,
            "--device",
            device,
            "--output",
            str(raw),
            "--scale",
            str(scale),
        ]
        if lenses is not None:
            cmd.extend(["--lenses", str(lenses)])
        if samples is not None:
            cmd.extend(["--samples", str(samples)])
        run_blender(cmd, dict(os.environ), log, [raw])
        with log.open(encoding="utf-8", errors="replace") as f:
            rows = [
                json.loads(line.removeprefix("PIKA PRINT "))
                for line in f
                if line.startswith("PIKA PRINT ")
            ]
        need(len(rows) == 1, "Missing print settings")
        info = rows[0]
        need(
            info.get("camera") == view
            and info.get("scale") == scale
            and (samples is None or info.get("samples") == samples)
            and (device == "auto" or info.get("backend") == device.upper()),
            "Check camera and render settings",
        )
        if lenses is not None:
            need(
                info.get("lenses_sha256") == catalog == digest(lenses)
                and info.get("pose") == requested
                and info["size"] == [n * scale // 100 for n in requested["size"]]
                and info["samples"] == (samples or requested["samples"]),
                "Lens list or selected camera changed during rendering",
            )
        need(digest(scene) == before, "Set changed during rendering")
        need(digest(worker) == engine, "Print script changed during rendering")
        safe = Path(d) / "public" / dest.name
        image = export(raw, safe)
        need(
            image["bits"] == 16 and list(image["size"]) == info["size"],
            "Check print dimensions and depth",
        )
        result = dict(
            schema="pika-print-v1",
            scene_sha256=before,
            worker_sha256=engine,
            view=info,
            print=image,
        )
        os.link(safe, dest)
        write(receipt, result)
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("scene", type=Path)
    p.add_argument("camera")
    p.add_argument("output", type=Path)
    p.add_argument("--lenses", type=Path, help="New camera list for the same shot, applied in memory")
    p.add_argument("--device", default="auto")
    p.add_argument("--scale", type=int, default=100)
    p.add_argument("--samples", type=int)
    a = p.parse_args()
    try:
        print(
            json.dumps(
                render(a.scene, a.camera, a.output, a.device, a.scale, a.samples, lenses=a.lenses),
                indent=2,
            )
        )
    except (OSError, ValueError, RuntimeError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
