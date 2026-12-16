"""Deliver the camera and sample numbers behind a standalone 2:1 film."""

import argparse
from contextlib import redirect_stdout
import csv
from io import StringIO
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory

from . import angles, archive, reel
from .project import digest, fingerprint, need, read
from .verify import verify


def _map(film, files):
    """Translate each edited frame back to the original numbered PNG and clock."""
    out = StringIO(newline="")
    table = csv.writer(out)
    table.writerow(
        [
            "film_frame",
            "first_sample",
            "camera",
            "blender_frame",
            "source",
            "width",
            "samples",
            "png_sha256",
        ]
    )
    targets = {}
    for i, (path, row) in enumerate(files):
        cam = row["camera"]
        rec = film.sources[cam]
        table.writerow(
            [
                i,
                i * (film.sr // film.fps),
                cam,
                row["local"],
                rec["unit"],
                rec["width"],
                rec["samples"],
                row["sha256"],
            ]
        )
        log = read(path.with_suffix(".json"))
        need(
            log["sha256"] == row["sha256"]
            and log["frame"] == row["local"]
            and log["recipe_sha256"] == fingerprint(rec),
            "Frame log changed",
        )
        time = log.get("seconds")
        if time is None:
            continue
        need(type(time) in (int, float) and math.isfinite(time) and time >= 0, "Check frame timing")
        targets.setdefault(cam, []).append(time)
    timings = {}
    for s in film.shots:
        recorded = targets.get(s.id, [])
        timings[s.id] = dict(
            selected=s.end - s.start, timed=len(recorded), render_seconds=round(sum(recorded), 3)
        )
    return out.getvalue().encode(), timings


def package(
    source,
    edit,
    root,
    audio,
    movie,
    target,
    *,
    name="film.mp4",
    samples=None,
    revised=None,
    revised_samples=None,
):
    """Reopen the camera sources, reread all retained plates and repeat the media check."""
    need(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,79}\.mp4", name), "Use a short MP4 file name")
    paths = [movie, movie.with_suffix(".study.json"), movie.with_suffix(".checks.json"), edit, audio]
    need(all(p.is_file() and not p.is_symlink() for p in paths), "Choose regular source files")
    before = [digest(p) for p in paths]
    shotlog, original = [read(p) for p in paths[1:3]]
    need(
        shotlog["schema"] == "pika-study-v1"
        and before[0] == shotlog["movie_sha256"] == original["sha256"]
        and before[2] == shotlog["checks_sha256"],
        "Study files differ",
    )
    pack = angles.source_data(source)
    plan = read(edit)
    update = angles.source_data(revised) if revised is not None else None
    need(
        shotlog["unit"] == fingerprint(pack) and shotlog["edit"] == plan,
        "Use the matching camera unit and edit",
    )
    need(update is None or "revision" in update, "Supply a revised camera package")
    expected = dict(unit=fingerprint(update), **update["revision"]) if update is not None else None
    need(expected == shotlog.get("revision"), "Check revised cameras")
    film = reel.Study(
        pack, plan, original["width"], samples, revised=update, revised_samples=revised_samples
    )
    need(shotlog["recipes"] == film.sources, "Match sampling and camera recipes")
    need(
        shotlog["audio_sha256"] == reel.check_sound(film, edit, audio)
        and shotlog["mix_receipt_sha256"] == reel._mix_hash(audio),
        "Sound differs from camera study",
    )
    files = list(reel.plates(film, root))
    need(shotlog["frames"] == [row for _, row in files], "Study and selected frames differ")
    csvdata, timings = _map(film, files)
    with TemporaryDirectory(prefix="recheck-") as temp:
        copy = Path(temp) / "film.mp4"
        shutil.copyfile(movie, copy)
        with redirect_stdout(StringIO()):
            verify(film, copy)
            result = read(copy.with_suffix(".checks.json"))
        need(
            result == original and not result["near_static"],
            "Repeat decode differs from technical report",
        )
    data = {
        "Frames.csv": csvdata,
        "Timing.json": (json.dumps(timings, indent=2) + "\n").encode(),
        "MOVIES.sha256": f"{before[0]}  {name}\n".encode(),
        "README.md": f"""# Camera study

Download **{name}** separately and keep it beside these files. The original export name inside the reports is `film.mp4`. Run `sha256sum -c MOVIES.sha256` to compare the delivery byte for byte. Run `sha256sum -c SHA256SUMS` to check these notes. On macOS use `shasum -a 256 -c`.

**Frames.csv** lists every picture in play order, the first audio sample in each channel, the camera and its original Blender frame. The first two columns start at zero. Blender numbers start at one. **source** identifies the originating camera manifest. **samples** is the per-pixel sample setting in Cycles. **Timing.json** sums the individual recorded render times for these frames. Parallel work can overlap.

The camera study receipt records the plan, frame hashes, camera recipes and soundtrack. The adjacent technical report covers the decoded {film.width} × {film.width // 2} file at {film.fps} fps. The camera package check reread the selected PNGs, matched their receipts, checked the audio source and repeated the decode before packaging. The study has its own camera clock and omits documentary captions. It uses a technical media check separate from documentary delivery verification. Present speculative images as reconstructions and review their editorial context before use.
""".encode(),
    }
    for filename, i in [("film.study.json", 1), ("film.checks.json", 2), ("reel.json", 3)]:
        data[filename] = paths[i].read_bytes()
    need(
        before == [digest(p) for p in paths]
        and reel._mix_hash(audio) == shotlog["mix_receipt_sha256"]
        and angles.source_data(source) == pack
        and (revised is None or angles.source_data(revised) == update),
        "Input changed during the review",
    )
    latest = list(reel.plates(film, root))
    need(
        files == latest and (csvdata, timings) == _map(film, latest), "Frames changed during the review"
    )
    return archive.publish(target, data)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("source", "edit", "root", "audio", "movie"):
        p.add_argument(name, type=Path)
    p.add_argument("--out", dest="target", type=Path, required=True)
    p.add_argument("--name", default="film.mp4")
    p.add_argument("--samples", type=int)
    p.add_argument("--revised", type=Path)
    p.add_argument("--revised-samples", type=int)
    args = p.parse_args(argv)
    try:
        print(package(**vars(args)))
    except (OSError, ValueError, KeyError, TypeError, IndexError, subprocess.CalledProcessError) as e:
        p.error(str(e))


if __name__ == "__main__":
    main()
