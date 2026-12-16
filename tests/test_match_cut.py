"""A pair of hand-placed screen segments is an editorial measurement, never world geometry."""

from copy import deepcopy
from pathlib import Path
from math import hypot

import pytest

from studio import match_cut
from studio.project import Episode, read


def fixture():
    return dict(
        schema="pika-match-v1",
        frame=700,
        movie_sha256="a" * 64,
        size=[432, 768],
        outgoing=[[100, 100], [100, 300]],
        incoming=[[200, 100], [200, 300]],
        label="Far end toward near end",
    )


def test_screen_distance_and_size_are_pixel_correct_in_portrait():
    data = fixture()
    y = match_cut.measure(data)
    assert y["centre_diagonal_pct"] == pytest.approx(10000 / hypot(432, 768), abs=0.001)
    assert y["turn_clockwise_deg"] == 0 and y["length_ratio"] == 1
    assert y["start_diagonal_pct"] == y["end_diagonal_pct"] == y["centre_diagonal_pct"]
    assert y["frames"] == [699, 700]
    data["incoming"] = [[200, 200], [100, 200]]
    v = match_cut.measure(data)
    assert v["turn_clockwise_deg"] == 90 and v["length_ratio"] == 0.5
    assert v["size"] == [432, 768]
    assert "pass" not in str(v)


def test_signed_angle_wraps_to_short_arc():
    data = fixture()
    data.update(outgoing=[[220, 100], [120, 101]], incoming=[[220, 100], [120, 99]])
    assert match_cut.measure(data)["turn_clockwise_deg"] == pytest.approx(1.1459, abs=0.001)


@pytest.mark.parametrize(
    "key,value",
    [
        ("size", [0, 0]),
        ("size", [432, 768.0]),
        ("size", [400, 700, 4]),
        ("size", [True, 2]),
        ("frame", 0),
        ("frame", True),
        ("movie_sha256", "abc"),
        ("incoming", [[1, 1], [1, 1]]),
        ("incoming", [[0, 0], [433, 765]]),
        ("outgoing", [[100, 300], [11, float("nan")]]),
        ("outgoing", [[12, 40], [False, 25]]),
        ("label", " "),
        ("schema", "different"),
        ("injected", "x"),
    ],
)
def test_invalid_notes_fail_instead_of_silently_clamping(key, value):
    doc = fixture()
    doc[key] = value
    with pytest.raises(ValueError):
        match_cut.measure(doc)


def test_check_links_the_pair_to_a_real_boundary_and_the_exact_movie(monkeypatch, tmp_path):
    ep = Episode("habakkuk@breath", build_root=tmp_path)
    data = fixture()
    monkeypatch.setattr(
        match_cut.checked_picture,
        "snapshot",
        lambda movie, episode: dict(movie_sha256="a" * 64, frames=1440),
    )
    before = deepcopy(data)
    assert match_cut.check(ep, tmp_path / "cleared.mp4", data)["clips"] == ["afterspan", "match"]
    assert data == before
    for frame, kind in [(487, "internal"), (660, "join"), (700, "cut")]:
        assert match_cut.check(ep, Path("x"), dict(data, frame=frame))["kind"] == kind
    for invalid in [
        dict(frame=699),
        dict(frame=1440),
        dict(movie_sha256="b" * 64),
        dict(size=[432, 769]),
    ]:
        with pytest.raises(ValueError):
            match_cut.check(ep, Path("x"), data | invalid)


def test_example_records_two_analogous_axes():
    example = read("examples/match_cut/runway.json")
    result = match_cut.measure(example)
    assert result["frames"] == [699, 700]
    assert 0.93 < result["length_ratio"] < 1
    assert 4 < result["turn_clockwise_deg"] < 6
    assert 3 < result["centre_diagonal_pct"] < 5
