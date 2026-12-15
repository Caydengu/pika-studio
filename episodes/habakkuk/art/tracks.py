"""Ship the runway study’s five tracks, cue list, composition credits and master."""

import argparse
import csv
from io import BytesIO, StringIO
import json
from pathlib import Path
from types import SimpleNamespace
from hashlib import sha256

import numpy as np
from studio import archive
from studio.project import need
from studio.null_test import _decode, _residual

from . import tide

TRACKS = ("droplets_and_steps", "engines", "wind", "water", "music", "master")
EDIT = tide.HOME / "reel.json"


def cue_list(plan, actions):
    """Show both camera-local frames and zero-based sample positions."""
    position = {}
    elapsed = 0
    for shot in plan["shots"]:
        position[shot["camera"]] = (elapsed, shot["first"])
        elapsed += shot["last"] - shot["first"] + 1
    rows = []
    for camera, (first, local) in position.items():
        rows.append((2000 * first, "Cut", camera, float(local)))
    for a in actions:
        camera = a["camera"]
        rows.append((a["sample"], "Drop" if camera == "rain" else "Heel", camera, a["frame"]))
    out = StringIO()
    w = csv.writer(out)
    w.writerow(["Sample", "Seconds", "Film frame", "Action", "Camera", "Blender frame"])
    for sample, event, camera, local in sorted(rows):
        w.writerow(
            [sample, f"{sample / 48000:.6f}", f"{sample / 2000:.3f}", event, camera, f"{local:.3f}"]
        )
    return out.getvalue().encode()


def package(directory, edit=EDIT):
    def raw(file):
        need(file.is_file() and not file.is_symlink(), f"Use a direct file for {file.name}")
        return file.read_bytes()

    files = {"reel.json": raw(edit), "mix.json": raw(directory / "mix.json")}
    plan, report = map(json.loads, files.values())
    cues, count = tide.cues(plan)
    sync = tide.action_sync(plan)
    need(
        report["plan"] == sha256(files["reel.json"]).hexdigest()
        and report["sync"] == sync
        and report["cues"] == cues
        and (report["frames"], report["samples"], report["sample_rate"])
        == (count // 2000, count, 48000),
        "Remix for the current cameras, actions and edit",
    )
    need(set(report["tracks"]) == set(TRACKS), "Supply five layers and the master")
    ep = SimpleNamespace(sr=48000, mix_samples=count)
    total = np.zeros((count, 2), np.float64)
    for name in TRACKS:
        key = name + ".wav"
        files[key] = raw(directory / key)
        need(sha256(files[key]).hexdigest() == report["tracks"][name]["sha256"], f"Changed track {name}")
        y = _decode(BytesIO(files[key]), ep, key, "PCM_24" if name == "master" else "FLOAT")
        if name == "master":
            delta = _residual(total, y, ep.sr)
            need(delta["peak_24bit_steps"] <= 3, "The five layers do not reconstruct the printed mix")
        else:
            total += y
    files["Cues.csv"] = cue_list(plan, sync["actions"])
    files["Sum.json"] = (json.dumps(delta, indent=2) + "\n").encode()
    notes = raw(tide.HOME.parent / "assets/sound/CREDITS.md").decode()
    heading, sep, tail = notes.partition("The score is newly composed")
    need(heading and sep, "Check the instrument credits")
    bank, transition, table = tail.partition(
        " Wind, water, engines, ice, workshop and wood textures are synthesized in foley.py."
    )
    need(transition and "Original SHA-256" in table, "Check where the bank table begins")
    tail = (
        bank
        + " The runway effects are synthesised in [tide.py](https://github.com/Caydengu/pika-studio/blob/main/episodes/habakkuk/art/tide.py)."
        + table
    )
    files["Instruments.md"] = ("# Instrument bank for the runway study\n\n" + sep + tail).encode()
    files["README.md"] = f"""# A drop on the runway

This is an imagined scene on the proposed full-size carrier. None of its sounds are historic recordings. There is no spoken part.

Play **master.wav** alone. For an alternate mix, mute that file and align all five other stereo WAVs at the start of the picture with their gain at unity. The sample rate is 48 kHz. There are {count:,} samples per channel over {count // 2000} frames at 24 fps.

- **droplets_and_steps** carries the small impacts on the runway.
- **engines** and **wind** extend across changes in camera distance.
- **water** brings the ocean up to the ice edge.
- **music** carries a two-note interval from the rain into the last view.

Follow the four drops and four heel plants in **Cues.csv**. Samples and film frames count from zero. Local Blender frames start at one. Fractional frames put a contact between two pictures. The last footfall before the cut out to sea belongs to the same walk that began under the wing. These are scheduled contacts. Verify the visible action on the finished film.

**reel.json** is the picture plan. **mix.json** records track hashes and timing. **Sum.json** gives the measured difference between the five added tracks and the printed master. **Instruments.md** credits the shared sample bank. The effects were synthesised for the study.

[Production instructions](https://github.com/Caydengu/pika-studio/blob/main/docs/ANGLES.md)
""".encode()
    return files


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory", type=Path)
    p.add_argument("--plan", type=Path, default=EDIT)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    print(archive.publish(args.out, package(args.directory, args.plan)))


if __name__ == "__main__":
    main()
