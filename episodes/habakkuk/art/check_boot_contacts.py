"""Verify the carry sound against the animated boot meshes in Views.blend.

The motion is recorded as poses at integer frames. Detect landings from
clearance and slowing forward travel. The exact fractional play time is
provided by the stride phase in the score.
"""

from hashlib import sha256
import json
import math
from pathlib import Path
import sys


def landings(samples):
    """Find the one-frame change from a swing to the start of a planted boot."""
    contacts = []
    for previous, here, following in zip(samples, samples[1:], samples[2:]):
        if previous["frame"] + 1 != here["frame"] or following["frame"] != here["frame"] + 1:
            raise ValueError("Use consecutive poses")
        if previous["gap"] <= 1 or here["gap"] > 0.6 or following["gap"] > 0.6:
            continue
        if not (here["along"] - previous["along"] > 50 and abs(following["along"] - here["along"]) < 18):
            continue
        contacts.append(here)
    return contacts


def check(samples, mix, edit):
    """Compare independently observed contact intervals and the mixer cue sheet."""
    if (
        len(samples) != 2
        or any(len(s) != 54 for s in samples)
        or any(
            not math.isfinite(p["gap"]) or not math.isfinite(p["along"]) or p["gap"] < -0.1
            for track in samples
            for p in track
        )
    ):
        raise ValueError("Inspect both soles at all 54 positions")
    observed = sorted((v for track in samples for v in landings(track)), key=lambda item: item["frame"])
    logged = [v for v in mix["sync"]["actions"] if v["camera"] in {"wing", "ground"}]
    if len(observed) != 4 or len(logged) != 4 or edit["fps"] != 24 or mix["sample_rate"] != 48000:
        raise ValueError("Expected four steps at 24 fps in a 48 kHz session")
    offset = 0
    clock = {}
    for shot in edit["shots"]:
        for frame in range(shot["first"], shot["last"] + 1):
            if shot["camera"] in {"wing", "ground"}:
                if frame in clock:
                    raise ValueError("Repeated a frame of the carry")
                clock[frame] = (shot["camera"], offset)
            offset += 1
    if list(clock) != list(range(1, 55)):
        raise ValueError("Keep the two angles continuous")
    for n, (actual, sound) in enumerate(zip(observed, logged, strict=True)):
        f = actual["frame"]
        view, slot = clock[f]
        play = sound["frame"]
        if (
            not f <= play < f + 1
            or sound["camera"] != view
            or sound["sample"] != round((slot + play - f) * 2000)
        ):
            raise ValueError(f"Compare {sound} with landing at {f}–{f + 1} in {view}")
        if actual["side"] != (-1 if n % 2 == 0 else 1):
            raise ValueError(f"Unexpected lead boot at frame {f}")
        x, y, z = actual[view]
        visible = 0 < x < 1 and 0 < y < 1 and z > 0
        if visible != (n > 0):
            raise ValueError(f"Review distance and pan of step {n + 1} after changing the camera")
        print(
            f"{view} at {play:.3f}, sample {sound['sample']}, sole at frame {f} "
            f"{actual['gap']:.3f} mm, projected x {x:.3f}, y {y:.3f}"
        )


def measure(scene):
    from bpy_extras.object_utils import world_to_camera_view

    tracks = [[], []]
    if (
        scene.render.fps != 24
        or scene.render.fps_base != 1
        or (scene.frame_start, scene.frame_end) != (1, 54)
    ):
        raise ValueError("Use the 54-frame approach recording")
    for f in range(1, 55):
        scene.frame_set(f)
        for side, track in zip((-1, 1), tracks, strict=True):
            boot = scene.objects[f"Apron worker 05 • Boot{side}"]
            sole = (boot.matrix_world @ v.co for v in boot.data.vertices if v.co.z < 0.001)
            point = min(sole, key=lambda p: p.z)
            # carrier.TOP is the deck datum in the released recording.
            row = dict(frame=f, side=side, gap=(point.z - 15.8) * 1000, along=boot.location.y * 1000)
            for k in ("wing", "ground"):
                row[k] = tuple(world_to_camera_view(scene, scene.objects["View | " + k], point))
            track.append(row)
    return tracks


if __name__ == "__main__":
    import bpy

    mix_path, edit_path = map(Path, sys.argv[sys.argv.index("--") + 1 :])
    mix = json.loads(mix_path.read_bytes())
    raw = edit_path.read_bytes()
    if mix["plan"] != sha256(raw).hexdigest():
        raise ValueError("Use the same edit as the sound mix")
    scene = bpy.context.scene
    edit = json.loads(raw)
    if "reframes" in edit:
        sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "studio"))
        import angle_camera

        for view in ("wing", "ground"):
            if view in edit["reframes"]:
                row = edit["reframes"][view]
                if row["id"] != view:
                    raise ValueError("Match the replacement camera to its name")
                angle_camera.rig(scene, scene.objects["View | " + view], row)
                for n in range(1, scene.frame_end + 1):
                    scene.frame_set(n)
                    angle_camera.check_camera(scene, row, n)
    check(measure(scene), mix, edit)
