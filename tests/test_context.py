"""Keep an independent story read from accidentally becoming an audio comparison."""

from copy import deepcopy

import pytest

from studio.context_test import match, payload, build
from studio.project import digest


def setup():
    def shot(name):
        silent = dict(frames=78, height=640, width=360, rgb=name + "a", stereo=None)
        line = dict(frames=86, height=640, width=360, rgb=name + "b", stereo={"sha256": "same"})
        return dict(code=name, silent=silent, line=line)

    return [shot("C8"), shot("N5")], dict(frames=130, width=360, height=640)


def test_same_soundtrack():
    rows, scene = setup()
    match(rows, scene)
    rows[1]["line"]["stereo"]["sha256"] = "changed"
    with pytest.raises(ValueError, match="soundtrack"):
        match(rows, scene)


@pytest.mark.parametrize(
    ("target", "key", "value"),
    [
        ("silent", "rgb", "C8a"),
        ("line", "rgb", "C8b"),
        ("silent", "width", 361),
        ("line", "height", 642),
        ("line", "frames", 85),
        ("silent", "frames", 79),
    ],
)
def test_variants(target, key, value):
    rows, scene = setup()
    rows[1][target][key] = value
    with pytest.raises(ValueError):
        match(rows, scene)


@pytest.mark.parametrize("code", ["C8", "test", "A1a", "../C8", None])
def test_codes(code):
    rows, scene = setup()
    rows[1]["code"] = code
    with pytest.raises(ValueError, match="blind codes"):
        match(rows, scene)


def test_scene_and_reuse(tmp_path):
    rows, scene = setup()
    with pytest.raises(ValueError, match="wider context"):
        match(rows, dict(scene, frames=86))
    more = deepcopy(rows) * 4
    with pytest.raises(ValueError, match="two to six"):
        match(more, scene)
    file = tmp_path / "clip.mp4"
    file.write_bytes(b"test")
    record = {"sha256": digest(file)}
    assert payload(file, record) == "dGVzdA=="
    file.write_bytes(b"other")
    with pytest.raises(ValueError, match="changed"):
        payload(file, record)
    dest = tmp_path / "study.html"
    dest.with_suffix(".json").write_bytes(b"past")
    with pytest.raises(ValueError, match="new .html"):
        build([], file, dest)
    assert dest.with_suffix(".json").read_bytes() == b"past" and not dest.exists()
