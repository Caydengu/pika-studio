"""Portable Blender scenes keep their identity when moved."""

import pytest

from studio import package_motion as pack
from studio.project import Episode, read, write


def package(tmp_path):
    p = tmp_path / "package"
    blob = p / "cache/0000/716/blobs/00000_00000.blob"
    blob.parent.mkdir(parents=True)
    blob.write_bytes(b"cache")
    (p / "island.blend").write_bytes(b"example")
    row = dict(name="surface", mesh="ocean", first=0, last=21)
    write(
        p / "motion.json",
        dict(animated=[row], recorded=[dict(row, directory="//cache/0000", bake_id=716)]),
    )
    write(
        p / "verified.json", dict(structure=dict(shot="island", input_digest="r", clock=dict(last=20)))
    )
    write(
        p / "manifest.json",
        dict(schema=pack.SCHEMA, shot="island", recipe_sha256="r", files=pack._files(p)),
    )
    return p


def test_validate_package_moves_without_changing_identity(tmp_path):
    p = package(tmp_path)
    first = pack.validate(p)
    moved = tmp_path / "new-location"
    p.rename(moved)
    scene, info = pack.validate(moved)
    assert scene == moved / "island.blend"
    assert info == first[1]


@pytest.mark.parametrize("change", ["tamper", "missing", "extra", "link", "escape", "nested", "receipt"])
def test_validate_refuses_modified_cache(tmp_path, change):
    p = package(tmp_path)
    file = next(p.glob("cache/*/*/blobs/*.blob"))
    if change == "tamper":
        file.write_bytes(b"Cache")
    elif change == "missing":
        file.unlink()
    elif change == "extra":
        (p / "extra").write_bytes(b"")
    elif change == "link":
        (p / "link").symlink_to(file)
    elif change == "nested":
        write(p / "cache/manifest.json", {})
    elif change == "receipt":
        write(p / "verified.json", dict(shot="island"))
    else:
        write(p / "manifest.json", dict(schema=pack.SCHEMA, shot="../scene", files=pack._files(p)))
    with pytest.raises(ValueError):
        pack.validate(p)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("directory", "//cache/../../outside"),
        ("bake_id", "../../outside"),
        ("name", "wrong"),
        ("last", 22),
    ],
)
def test_self_consistent_checksum_still_needs_portable_links(tmp_path, field, value):
    p = package(tmp_path)
    data = read(p / "motion.json")
    data["recorded"][0][field] = value
    write(p / "motion.json", data)
    manifest = read(p / "manifest.json")
    manifest["files"] = pack._files(p)
    write(p / "manifest.json", manifest)
    with pytest.raises(ValueError):
        pack.validate(p)


def test_recording_keeps_existing_work(tmp_path, monkeypatch):
    ep = Episode("habakkuk", build_root=tmp_path)
    p = package(tmp_path)
    monkeypatch.setattr(
        pack, "preflight_swell", lambda ep, shot: "swell" if shot.id == "island" else None
    )
    before = pack._files(p)
    with pytest.raises(ValueError, match="fresh"):
        pack.create(ep, "island", p)
    with pytest.raises(ValueError, match="single"):
        pack.create(ep, "all", p)
    with pytest.raises(ValueError, match="spectral"):
        pack.create(ep, "pipes", p)
    assert before == pack._files(p)
