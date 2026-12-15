"""Match the embedded receipts in an archive to a source checkout without extracting it."""

from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile

from . import angles, package_motion
from .backends import ocean_backend
from .project import digest, fingerprint, need, read
from .renderer import package_inputs, recipe
from .sound import levels_for, mix_inputs


def _record(z, members, name):
    need(
        name in members and z.getinfo(name).file_size <= 16 * 1024**2, f"Missing or large receipt {name}"
    )
    buf = z.read(name)
    need(sha256(buf).hexdigest() == members[name], f"Receipt changed during check {name}")
    data = json.loads(buf)
    need(type(data) is dict, f"Expected a receipt object in {name}")
    return data


def _subset(members, root):
    return {
        key[len(root) + 1 :]: value
        for key, value in members.items()
        if key.startswith(root + "/") and key != root + "/manifest.json"
    }


def _sound(ep, z, members):
    meta = _record(z, members, "master.json")
    need(
        meta.get("inputs") == mix_inputs(ep),
        "Soundtrack belongs to an earlier or different edit. Remix and repack",
    )
    wanted = {"dialogue.wav", "master.wav", *[name + ".wav" for name in levels_for(ep)]}
    need(
        wanted <= members.keys() and {p: members[p] for p in wanted} == meta.get("hashes"),
        "Wrong set of mastered stems",
    )
    return wanted | {"master.json"}


def _stages(ep, z, members):
    from .archive import scene_list
    from .records import record_for

    targets = set()
    pickups = any(k.startswith(("pickup-", "Receipts/pickup-")) for k in members)
    for name, s, _ in scene_list(ep, pickups):
        if record := record_for(ep, s, distribute=True):
            path = f"Sources/{s.id}.json"
            need(_record(z, members, path) == record, "Stale source record for " + s.id)
            targets.add(path)
        tag = f"Receipts/{name}.json"
        scene = f"{name}.blend"
        saved = _record(z, members, tag)
        required = package_inputs(recipe(ep, s, 200))
        need(
            scene in members and saved == dict(**required, sha256=members[scene]),
            "Rebuild native scene " + s.id,
        )
        targets.update({tag, scene})
    need(targets, "No native shots in this episode")
    return targets


def _movement(ep, z, members, header):
    data = _record(z, members, header)
    name = data.get("shot")
    need(
        type(name) is str
        and header == f"{name}/manifest.json"
        and data.get("schema") == package_motion.SCHEMA,
        "Check motion package identity",
    )
    shot = ep.select(name)[0]
    expected = fingerprint(recipe(ep, shot, 200))
    need(
        shot.id == name and ocean_backend(shot) and data.get("recipe_sha256") == expected,
        "Rerecord the changed shot " + name,
    )
    need(
        data.get("writer") == package_motion._writer(),
        "Rerecord with the current motion writer for " + name,
    )
    files = _subset(members, name)
    need(
        data.get("files") == files
        and {name + ".blend", "verified.json", "motion.json"} <= files.keys()
        and any(p.startswith("cache/") for p in files),
        "Check recording and cache contents",
    )
    package_motion._check_result(
        _record(z, members, name + "/verified.json"), name, expected, shot.count
    )
    return {header, *[name + "/" + key for key in files]}


def _camera(ep, z, members, plan_file):
    header = "Views/manifest.json"
    data = _record(z, members, header)
    need(data.get("schema") == angles.SCHEMA, "Unknown moving camera set")
    plan = angles.check_plan(read(plan_file or ep.home / "art" / "angles.json"))
    shot = ep.select(plan["source"])[0]
    need(
        data.get("plan") == plan
        and plan["source"] == shot.id
        and plan["frames"] == shot.count
        and plan["fps"] == ep.fps,
        "Match the camera plan and clock",
    )
    need(
        data.get("recipe") == fingerprint(recipe(ep, shot, 200))
        and data.get("writers") == angles.writers(plan),
        "Recreate the moving cameras from the current sources",
    )
    files = _subset(members, "Views")
    need(
        data.get("files") == files
        and "Views.blend" in files
        and any(key.startswith("cache/") for key in files),
        "Check camera scene and cache contents",
    )
    from .surfacing import check_revision

    check_revision(data)
    return {header, *["Views/" + key for key in files]}


def current(ep, archive, members, plan_file=None):
    """A self-consistent ZIP can still carry a stale performance or writer."""
    from .archive import _credits

    credits = _credits(ep, audio="master.json" in members)
    if "master.json" in members and ep.parent and ep.data.get("parent_stems"):
        credits.update({"Source/" + key: path for key, path in _credits(ep.parent, True).items()})
    need(all(members.get(k) == digest(p) for k, p in credits.items()), "Update credits before delivery")
    need(
        plan_file is None or "Views/manifest.json" in members,
        "A plan applies only to a moving camera package",
    )
    with ZipFile(Path(archive)) as z:
        if "master.json" in members:
            role = "sound"
            payload = _sound(ep, z, members)
        else:
            ep.require_source()
            if "Views/manifest.json" in members:
                role = "views"
                payload = _camera(ep, z, members, plan_file)
            elif any(k.startswith("Receipts/") for k in members):
                role = "native"
                payload = _stages(ep, z, members)
            else:
                headers = [k for k in members if k.count("/") == 1 and k.endswith("/manifest.json")]
                need(len(headers) == 1, "Expected one motion package")
                role = "motion"
                payload = _movement(ep, z, members, headers[0])
    need(
        payload | set(credits) | {"README.md"} == members.keys(),
        "Unexpected contents for this package type",
    )
    return role
