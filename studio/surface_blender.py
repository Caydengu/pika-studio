"""Blender worker for a material-only revision of the Atlantic package."""

from hashlib import sha256
import json
from pathlib import Path
import sys

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "studio"))
from scene_delivery import _GUIDE, _check, _paths
from still_cameras import _inspect, TAG

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "episodes" / "habakkuk" / "art"))
from shore import refine, record

FIELD = "pika_shore_record"


def mesh_digest(scene):
    m = scene.objects["Visible frozen material • illustrative section"].data
    co = np.empty(len(m.vertices) * 3, "f")
    m.vertices.foreach_get("co", co)
    return sha256(co.astype("<f4").tobytes()).hexdigest()


def run(job):
    dest = Path(job["destination"])
    scene = bpy.context.scene
    still = job["type"] == "print"
    if still:
        info = _inspect()
        _check("waterline" in info, "Prepare the low angle first")
    else:
        _check(len(bpy.data.scenes) == 1 and "pika_angles" in scene, "Use verified moving cameras")
        _check(json.loads(scene["pika_angles"])["preset"] == "wet_deck", "Check surface preset")
    wall = scene.objects["Visible frozen material • illustrative section"]
    _check(all(s.objects.get(wall.name) == wall for s in bpy.data.scenes), "Unlinked frozen edge")
    signature = mesh_digest(scene)
    if job["mode"] == "prepare":
        _check(
            not dest.exists() and not dest.is_symlink() and FIELD not in scene,
            "Choose a new file and an untouched camera set",
        )
        data = refine(scene)
        _check(
            mesh_digest(scene) == signature and refine(scene) == data,
            "Unexpected mesh change or repeated pass",
        )
        receipt = dict(ice=signature, record=data, source=job["original"], writers=job["writers"])
        for s in bpy.data.scenes:
            s[FIELD] = json.dumps(receipt, sort_keys=True)
            if still:
                s[TAG] = json.dumps(dict(info, shore=receipt), sort_keys=True)
        guide = bpy.data.texts[_GUIDE]
        prior = guide.as_string()
        guide.clear()
        guide.write(
            prior.rstrip() + "\n\nThe lower ice has a shared exposure field named Draining ledges. "
            "The airborne mist fades near the horizon. Both changes are built into the materials.\n"
        )
        _paths()
        bpy.context.preferences.filepaths.save_version = 0
        ok = bpy.ops.wm.save_as_mainfile(
            filepath=str(dest), compress=True, relative_remap=False, check_existing=False
        )
        _check("FINISHED" in ok, "Could not write shore copy")
    else:
        _check(job["mode"] == "verify", "Unknown pass")
        receipt = json.loads(scene[FIELD])
        _check(
            receipt["ice"] == signature
            and receipt["record"] == record(scene)
            and receipt["source"] == job["original"]
            and receipt["writers"] == job["writers"],
            "Check coordinates, materials and provenance",
        )
        if still:
            _check(info["shore"] == receipt, "Stale print set")
        _check(
            all(sc[FIELD] == scene[FIELD] and record(sc) == receipt["record"] for sc in bpy.data.scenes),
            "Mismatched materials",
        )
    Path(job["report"]).write_text(json.dumps(receipt, sort_keys=True) + "\n", encoding="utf-8")


if __name__ == "__main__":
    i = sys.argv.index("--")
    _check("--disable-autoexec" in sys.argv[:i], "Please turn off automatic scripts")
    job = json.loads(Path(sys.argv[i + 1]).read_text(encoding="utf-8"))
    path = Path(job["source"] if job["mode"] == "prepare" else job["destination"])
    ok = bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=True, use_scripts=False)
    _check("FINISHED" in ok, "Could not open source")
    run(job)
