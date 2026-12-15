"""Check the two finished free gloves against the wearer's other parts at each integer frame.

Run in a factory Blender process with a finished moving camera file open.
"""

from itertools import chain
from mathutils.bvhtree import BVHTree
from mathutils import Vector
from pathlib import Path
import sys
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from portraits import record


def probe(scene, name, side):
    arm = scene.objects[f"{name} • Cuff{side}"]
    mesh = arm.data
    starts = ("Deck hand / Glove", "Deck hand / Burnished glove", "Deck hand / Boot leather")
    faces = [
        tuple(face.vertices)
        for face in mesh.polygons
        if mesh.materials[face.material_index].name.startswith(starts)
    ]
    verts = [v.co.copy() for v in mesh.vertices]
    region = set(chain.from_iterable(faces))
    if not region:
        raise ValueError("No glove geometry on " + name)
    hand = BVHTree.FromPolygons(verts, faces)
    center = sum((verts[i] for i in region), Vector()) / len(region)
    radius = max((verts[i] - center).length for i in region)
    parts = []
    for ob in scene.objects:
        if ob == arm or not ob.name.startswith(name + " • ") or ob.type != "MESH":
            continue
        xyz = [v.co.copy() for v in ob.data.vertices]
        faces = [tuple(face.vertices) for face in ob.data.polygons]
        parts.append((ob, xyz, faces, max(v.length for v in xyz)))
    if not parts or side == -1 and not any(ob.name.endswith("Tool bag") for ob, *_ in parts):
        raise ValueError("Verify the model and its props")

    def contacts(frame):
        inv = arm.matrix_world.inverted()
        for ob, xyz, faces, r in parts:
            transform = inv @ ob.matrix_world
            if (transform.translation - center).length > radius + r * max(
                abs(v) for v in transform.to_scale()
            ) + 1e-4:
                continue
            if hand.overlap(BVHTree.FromPolygons([transform @ v for v in xyz], faces)):
                yield (frame, arm.name, ob.name)

    print(f"Testing {name} • {len(region)} glove vertices against {len(parts)} other parts")
    return contacts


def check(scene):
    record(scene)
    checks = [probe(scene, "Apron worker 03", 1), probe(scene, "Apron worker 05", -1)]
    bad = []
    for frame in range(scene.frame_start, scene.frame_end + 1):
        scene.frame_set(frame)
        for test in checks:
            bad.extend(test(frame))
    if bad:
        raise ValueError(f"{len(bad)} contacts. Inspect {bad[:8]}")
    print(f"Clear at integer frames {scene.frame_start} through {scene.frame_end}")


if __name__ == "__main__":
    check(bpy.context.scene)
