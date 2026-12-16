"""Editorial notes travel with the exact brief and never turn into archive evidence."""

import json

import pytest

from studio.project import Episode, read, write


def _setup(tmp_path):
    from studio import direction

    episode = Episode("habakkuk@breath", build_root=tmp_path)
    data = direction.template(episode)
    guide = tmp_path / "director.json"
    return episode, data, guide


def _filled(tmp_path):
    ep, raw, path = _setup(tmp_path)
    raw["shots"] = {
        k: {f: f"Direction for {f} in {k}" for f in raw["shots"][k]} for k in ("brooklyn", "gap")
    }
    write(path, raw)
    return ep, path


def test_unwritten_templates_can_never_count_as_review(tmp_path):
    ep, raw, path = _setup(tmp_path)
    from studio import direction

    assert list(raw["shots"]) == [s.id for s in ep.shots]
    assert set(raw["shots"]["brooklyn"]) == {"anchor", "cue", "camera", "light", "risk", "check"}
    assert raw["inputs"]["source/claims.json"] and raw["inputs"]["parent/episode.json"]
    write(path, raw)
    with pytest.raises(ValueError, match="threshold"):
        direction.load(ep, path)


def test_archival_cues_stay_separate_from_evidence(tmp_path):
    ep, path = _filled(tmp_path)
    from studio import direction

    data = direction.load(ep, path)
    assert data == read(path)["shots"]
    brief = direction.packet(ep, path, "brooklyn")
    assert brief["shot"] == "brooklyn"
    assert brief["frames"] == [121, 185]
    assert brief["inspect"] == [121, 152, 184]
    assert brief["source_frames"] == [1, 32, 64]
    assert brief["cut_from"] == "island" and brief["cut_to"] == "convoy"
    assert brief["representation"] == "archive"
    assert brief["archive"]["identifier"]
    assert "convoy_photo" in brief["claims"]
    assert "Direction for" not in json.dumps(brief["claims"])
    assert "direction" in brief and brief["direction"] == data["brooklyn"]
    assert "interpretation" in brief and "references" in brief
    assert "captions" not in brief
    assert "captions" in direction.packet(ep, path, "brooklyn", timed=True)
    assert [r["text"] for r in direction.packet(ep, path, "brooklyn", timed=True)["captions"]] == [
        "In 1942,",
        "some Atlantic\nconvoys",
    ]
    other = direction.packet(ep, path, "gap")
    assert "archive" not in other
    assert other["source_frames"] == [78, 143, 208]
    with pytest.raises(ValueError, match="missing"):
        direction.packet(ep, path, "island")
    with pytest.raises(ValueError, match="missing"):
        direction.load(ep, path, complete=True)


@pytest.mark.parametrize(
    "field,value",
    [
        ("episode", "habakkuk@feature"),
        ("variant", "wrong"),
        ("schema", "1"),
        ("inputs", {}),
        ("shots", {}),
        ("shots", {"phantom": {}}),
        ("shots", []),
    ],
)
def test_wrong_cut_or_missing_rows(tmp_path, field, value):
    ep, path = _filled(tmp_path)
    from studio import direction

    raw = read(path)
    raw[field] = value
    write(path, raw)
    with pytest.raises(ValueError):
        direction.load(ep, path)


@pytest.mark.parametrize(
    "key,value",
    [
        ("anchor", " "),
        ("light", None),
        ("light", 26),
        ("sources", "invented"),
        ("check", "a" * 501),
        ("risk", "never\u0000archive"),
    ],
)
def test_invalid_notes(tmp_path, key, value):
    ep, path = _filled(tmp_path)
    from studio import direction

    data = read(path)
    data["shots"]["gap"][key] = value
    write(path, data)
    with pytest.raises(ValueError, match="gap"):
        direction.load(ep, path)


def test_direction_json_duplicate_cannot_silently_replace_instruction(tmp_path):
    ep, path = _filled(tmp_path)
    from studio import direction

    path.write_text(path.read_text().replace('"anchor":', '"anchor":"earlier", "anchor":', 1))
    with pytest.raises(ValueError, match="Duplicate"):
        direction.load(ep, path)


def test_cli_json_reports_missing_shots_in_timeline_order(tmp_path, capsys):
    ep, path = _filled(tmp_path)
    from studio import direction

    direction.main(["--episode", ep.name, "--plan", str(path)])
    summary = json.loads(capsys.readouterr().out)
    assert summary["covered"] == 2 and summary["total"] == 19
    assert summary["missing"][:3] == ["threshold", "island", "convoy"]
    direction.main(["--episode", ep.name, "--plan", str(path), "--shot", "brooklyn", "--timed"])
    assert json.loads(capsys.readouterr().out)["captions"][0]["text"] == "In 1942,"


def test_directions_pin_continuations_and_source_camera_changes_and_both_sides(tmp_path):
    from studio import direction
    from studio.project import digest

    ep, doc, path = _setup(tmp_path)
    doc["shots"] = {"pulp": dict.fromkeys(direction.FIELDS, "Check the change of angle")}
    write(path, doc)
    for key, source in [("edit/pacing.json", ep.home), ("parent/edit/camera_cuts.json", ep.parent.home)]:
        assert doc["inputs"][key] == digest(source / key.removeprefix("parent/"))
        stale = dict(doc, inputs=doc["inputs"] | {key: "a" * 64})
        write(path, stale)
        with pytest.raises(ValueError, match="edit or evidence"):
            direction.load(ep, path)
    write(path, doc)
    for timed in (False, True):
        result = direction.packet(ep, path, "pulp", timed=timed)
        assert result["inspect"] == [428, 486, 487, 545]
        assert result["source_frames"] == [1, 59, 60, 118]
        assert set(result["inputs"]) >= set(doc["inputs"])
