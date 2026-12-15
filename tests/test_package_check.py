"""A valid internal checksum does not imply an up-to-date artist delivery."""

from hashlib import sha256
import json
import pytest

from studio import angles, archive, package_check as ck, package_motion
from studio.project import Episode, read, fingerprint
from studio.renderer import recipe, package_inputs


def blob(data):
    return json.dumps(data).encode()


def test_stale_audio_and_changed_credits_survive_checksum_but_fail_source_check(tmp_path):
    film = Episode("greenwich")
    clips = {k + ".wav": k.encode() for k in ["dialogue", "master", *ck.levels_for(film)]}
    info = dict(inputs=ck.mix_inputs(film), hashes={k: sha256(b).hexdigest() for k, b in clips.items()})
    files = {**clips, **archive._credits(film, True), "master.json": blob(info), "README.md": b"test"}

    def run(name, changes):
        output = archive.publish(tmp_path / (name + ".zip"), files | changes)
        members = archive.inspect_archive(output)
        return ck.current(film, output, members)

    assert run("now", {}) == "sound"
    with pytest.raises(ValueError, match="credits"):
        run("oldcredits", {"Credits/sound.md": b"old"})
    with pytest.raises(ValueError, match="stems"):
        run("mix", {"master.wav": b"new"})
    with pytest.raises(ValueError, match="Unexpected"):
        run("orphan", {"previous.wav": b"old"})
    info["inputs"]["frames"] += 1
    with pytest.raises(ValueError, match="earlier"):
        run("previous", {"master.json": blob(info)})


def test_all_native_receipts_follow_the_source_shots(tmp_path):
    film = Episode("greenwich")
    payload = {"README.md": b"native", **archive._credits(film)}
    for i, s in enumerate(film.shots, 1):
        base = f"{i:02d}-{s.id}"
        scene = base + ".blend"
        payload[scene] = scene.encode()
        payload["Receipts/" + base + ".json"] = blob(
            dict(**package_inputs(recipe(film, s, 200)), sha256=sha256(payload[scene]).hexdigest())
        )

    def run(tag):
        archive_file = archive.publish(tmp_path / (tag + ".zip"), payload)
        return ck.current(film, archive_file, archive.inspect_archive(archive_file))

    assert run("current") == "native"
    payload[scene] = b"changed native"
    with pytest.raises(ValueError, match="Rebuild native"):
        run("earlier")


@pytest.fixture
def movement(tmp_path):
    ep = Episode("habakkuk")

    def run(base, data, payload, which):
        contents = {
            **archive._credits(ep),
            "README.md": b"read",
            **{base + "/" + k: v for k, v in payload.items()},
            base + "/manifest.json": blob(data),
        }
        target = archive.publish(tmp_path / (which + ".zip"), contents)
        return ck.current(ep, target, archive.inspect_archive(target))

    return ep, run


def test_motion_writer_and_structure_are_part_of_the_check(movement):
    ep, run = movement
    shot = ep.select("long")[0]
    h = fingerprint(recipe(ep, shot, 200))
    info = dict(structure=dict(shot=shot.id, input_digest=h, clock={"last": shot.count}))
    payload = {
        "long.blend": b"scene",
        "cache/0000/0": b"fragment",
        "motion.json": b"{}",
        "verified.json": blob(info),
    }
    meta = dict(
        schema=package_motion.SCHEMA,
        recipe_sha256=h,
        writer=package_motion._writer(),
        shot="long",
        files={k: sha256(b).hexdigest() for k, b in payload.items()},
    )
    assert run("long", meta, payload, "now") == "motion"
    with pytest.raises(ValueError, match="writer"):
        run("long", dict(meta, writer={"bake": "stale"}), payload, "writer")
    with pytest.raises(ValueError, match="changed shot"):
        run("long", dict(meta, recipe_sha256="old"), payload, "recipe")
    payload["verified.json"] = blob({"structure": {"shot": "long"}})
    with pytest.raises(ValueError, match="cache"):
        run("long", meta, payload, "cache")
    meta["files"]["verified.json"] = sha256(payload["verified.json"]).hexdigest()
    with pytest.raises(ValueError, match="differs"):
        run("long", meta, payload, "reopen")


def test_lenses_must_match_the_declared_camera_plan(movement):
    ep, run = movement
    plan = read(ep.home / "art/angles.json")
    payload = {"Views.blend": b"cameras", "cache/1": b"recording"}
    meta = dict(
        schema=angles.SCHEMA,
        plan=plan,
        recipe=fingerprint(recipe(ep, ep.select(plan["source"])[0], 200)),
        writers=angles.writers(plan),
        files={k: sha256(b).hexdigest() for k, b in payload.items()},
    )
    assert run("Views", meta, payload, "latest") == "views"
    with pytest.raises(ValueError, match="current sources"):
        run("Views", dict(meta, writers={}), payload, "writer")
    plan["angles"][0]["lens"] += 1
    with pytest.raises(ValueError, match="camera plan"):
        run("Views", meta, payload, "lens")
