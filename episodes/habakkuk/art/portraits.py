"""Finish two anonymous deck workers for the long-lens cameras only."""

from hashlib import sha256
from pathlib import Path

import costume_finish
import glove_finish
import head_finish


def record(scene):
    counts = {}
    for name, side in (("Apron worker 03", 1), ("Apron worker 05", -1)):
        parts = {
            ob.name: ob for ob in scene.objects if ob.name.startswith(name + " • ") and ob.type == "MESH"
        }
        head = parts[name + " • Head"]
        free = parts[name + f" • Cuff{side}"]
        tailored = [ob for ob in parts.values() if ob.get("tailored_finish")]
        if (
            not head.data.get("winter_portrait")
            or not free.data.get("apron_glove_v1")
            or len(tailored) != 11
        ):
            raise ValueError("Incomplete winter clothing on " + name)
        counts[name] = {ob.name: len(ob.data.vertices) for ob in [head, *tailored]}
    return counts


def refine(scene):
    """Preserve armature-free rigid-part actions on the source characters."""
    head_finish.refine(scene)
    glove_finish.refine(scene)
    costume_finish.refine(scene)
    files = [
        Path(f) for f in (__file__, head_finish.__file__, glove_finish.__file__, costume_finish.__file__)
    ]
    return {"parts": record(scene), "files": {p.name: sha256(p.read_bytes()).hexdigest() for p in files}}
