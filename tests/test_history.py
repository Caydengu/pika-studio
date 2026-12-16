"""The history desk may read a verified production. It must never start one."""

import json
from copy import deepcopy

import pytest

from studio import history, project, start
from studio.project import Episode, read, write

EXAMPLES = project.ROOT / "examples"
DIRECTION = EXAMPLES / "direction/habakkuk.json"
MATERIALS = EXAMPLES / "materials/habakkuk.json"
ARCHIVE = (
    "brooklyn",
    EXAMPLES / "catalogue/brooklyn.json",
    "17867667",
    EXAMPLES / "catalogue/brooklyn-review.json",
)


@pytest.fixture
def coast(tmp_path, monkeypatch):
    (tmp_path / "episodes").mkdir()
    monkeypatch.setattr(project, "ROOT", tmp_path)
    start.create("coast", read(EXAMPLES / "hatteras/brief.json"))
    return Episode("coast")


def test_a_brief_needs_no_assets_captions_or_working_directories(tmp_path, monkeypatch):
    monkeypatch.setattr(project, "ROOT", tmp_path)
    doc = read(EXAMPLES / "hatteras/brief.json")
    before = deepcopy(doc)
    out = history.brief(doc, read_seconds=41, pause_seconds=6)
    assert out["schema"] == "pika-history-v1"
    assert out["stage"] == "brief" and out["episode"] is None
    assert out["duration"]["seconds"] == 44 and out["duration"]["in_series_range"] is False
    assert out["claims"]["references"] == 3 and out["claims"]["lines"] == 8
    assert out["reading"]["mode"] == "estimate" and out["reading"]["warnings"]
    assert [r["seconds"] for r in out["reading"]["candidates"]] == [60, 75, 90]
    assert out["views"]["under_1s"] == 0
    assert out["boundaries"] is None and out["picture"] is None
    assert out["publication_approved"] is False
    assert doc == before and not list(tmp_path.iterdir())


@pytest.mark.parametrize(
    "frames,target,claims",
    [
        (1439, False, False),
        (1440, True, False),
        (1441, True, True),
        (1800, True, True),
        (2160, True, True),
        (2161, False, True),
    ],
)
def test_one_frame_changes_the_distribution_question(frames, target, claims):
    doc = read(EXAMPLES / "first/brief.json")
    doc["shots"][0]["frames"] = frames
    out = history.brief(doc)
    assert out["duration"]["in_series_range"] is target
    assert out["reading"]["rights"]["over_one_minute"] is claims
    assert out["reading"]["rights"]["claims_checked"] is False


def test_short_views_are_questions_in_both_modes():
    doc = read(EXAMPLES / "first/brief.json")
    doc["shots"][0]["frames"] = 23
    doc["shots"].append(dict(doc["shots"][0], id="second", frames=48))
    out = history.brief(doc)
    assert out["views"]["under_1s"] == 1 and out["views"]["preferred_1_5_to_3s"] == 1
    assert out["views"]["shortest_frames"] == 23 and "second" in str(out["questions"])


def test_unbuilt_sources_stay_offline_and_unmodified(coast, monkeypatch):
    import subprocess

    monkeypatch.setattr(
        subprocess, "Popen", lambda *a, **k: pytest.fail("No external tool for planning")
    )
    out = history.report(coast)
    assert out["stage"] == "story"
    assert out["episode"] == "coast" and out["duration"]["frames"] == 1056
    assert out["views"]["distinct_shots"] == 7 and out["claims"]["lines"] == 8
    assert out["claims"]["references"] == 3
    assert out["direction"]["missing"] == [s.id for s in coast.shots]
    assert out["holds"] is None and out["picture"] is None
    assert out["boundaries"]["cards_crossing"] is None
    assert out["boundaries"]["timed_lines_crossing"] is None
    assert out["archives"] == [] and out["materials"] is None and out["events"] is None
    assert not coast.build_root.exists()
    assert history.report(coast) == out


def test_mandatory_submitted_inputs_and_no_guessing(coast, tmp_path):
    with pytest.raises((FileNotFoundError, ValueError)):
        history.report(coast, direction=DIRECTION)
    with pytest.raises(ValueError):
        history.report(coast, materials=MATERIALS)
    with pytest.raises(ValueError, match="archive"):
        history.report(coast, archives=[ARCHIVE])
    with pytest.raises(ValueError, match="caption"):
        history.report(coast, movie=tmp_path / "missing.mp4")
    (coast.home / "edit").mkdir(exist_ok=True)
    write(coast.home / "edit/captions.json", [])
    with pytest.raises(ValueError):
        history.report(coast)


def test_pilot_records_real_views_and_crossings_without_any_build_files(tmp_path):
    ep = Episode("habakkuk@breath", build_root=tmp_path)
    out = history.report(
        ep,
        direction=DIRECTION,
        materials=MATERIALS,
        archives=[ARCHIVE],
        compare=[("return_chart", "bill", "expensive")],
    )
    assert out["stage"] == "timed" and out["publication_approved"] is False
    assert out["views"]["distinct_shots"] == 18
    assert out["claims"]["active_references"] == 12
    assert out["claims"]["captions"] == 34
    assert out["direction"]["covered"] == 19 and not out["direction"]["missing"]
    assert len(out["holds"]) == 5 and out["holds"][0]["frame"] == 121
    changes = out["boundaries"]
    assert changes["picture_cuts"] == 17 and changes["cards_crossing"] == 8
    assert changes["timed_lines_crossing"] == 10
    assert changes["spoken_lines_crossing"] > 0
    rows = {r["frame"]: r for r in changes["changes"]}
    assert 660 not in rows and 1424 not in rows
    assert rows[487]["left"] == rows[487]["right"] == "pulp"
    assert rows[487]["kind"] == "internal"
    bill = rows[1084]
    assert bill["right"] == "reach"
    assert bill["caption"]["number"] == 26 and bill["caption"]["remaining_frames"] == 17
    assert bill["speech"]["line"] == "bill"
    assert bill["speech"]["remaining_ms"] == pytest.approx(571.6, abs=0.25)
    assert bill["caption"]["overlap"] == "outgoing_only"
    assert rows[54]["caption"]["overlap"] == "both"
    assert rows[121]["caption"] is None
    assert out["reading"]["comparisons"][0]["offset_ms"] == pytest.approx(-113.4, abs=0.1)
    assert out["events"]["chart"]["reason"] == "trimmed"
    assert out["events"]["cooling"]["projected_frame"] == 852
    assert out["archives"][0]["decision"] == "use_in_edit"
    assert out["archives"][0]["publish"] is False
    assert out["materials"]["files"] == 12 and out["materials"]["warnings"]
    assert out["picture"] is None
    assert not list(tmp_path.iterdir())


def test_timing_discussion_is_measured_against_caption_and_spoken_clocks():
    cards = {"1": dict(start=0, end=12, text="One"), "2": dict(start=12, end=24, text="two")}
    shots = {"one": dict(picture={"claims": ["a"]}), "two": dict(picture={"claims": ["b"]})}
    lines = {"first": dict(cards=["1"], claims=["a"]), "second": dict(cards=["2"], claims=["b"])}
    views = [dict(start=0, end=12, clips=["one"]), dict(start=12, end=24, clips=["two"])]
    script = [
        dict(id="first", mode="aligned", start_seconds=0, end_seconds=0.5, claims=["a"]),
        dict(id="second", mode="aligned", start_seconds=0.5, end_seconds=1, claims=["b"]),
    ]
    index = dict(lines=lines, shots=shots, cards=cards, fps=24)
    test = history.boundaries(index, views, script, timed=True, aligned=True)
    assert test["cards_crossing"] == test["timed_lines_crossing"] == test["spoken_lines_crossing"] == 0
    assert test["changes"][0]["speech"] is None
    script[0]["end_seconds"] = 0.54
    script[1]["start_seconds"] = 0.54
    speech = history.boundaries(index, views, script, timed=True, aligned=True)
    assert speech["spoken_lines_crossing"] == 1
    assert speech["changes"][0]["speech"]["remaining_ms"] == 40
    assert speech["changes"][0]["speech"]["overlap"] == "outgoing_only"


def test_unmatched_decision_and_unchecked_archive_are_distinct(tmp_path):
    ep = Episode("habakkuk@breath", build_root=tmp_path)
    out = history.report(ep)
    assert out["archives"][0]["decision"] is None
    record = read(ARCHIVE[3])
    record["source"]["date"] = "1942-02-19"
    bad = tmp_path / "wrong.json"
    write(bad, record)
    with pytest.raises(ValueError, match="review|changed"):
        history.report(ep, archives=[(*ARCHIVE[:3], bad)])


def test_file_changes_during_pass_are_rejected(coast, monkeypatch):
    original = history.read_budget.report

    def change(*a, **kw):
        data = original(*a, **kw)
        target = coast.home / "edit/pacing.json"
        target.parent.mkdir(exist_ok=True)
        write(target, {"continuations": []})
        return data

    monkeypatch.setattr(history.read_budget, "report", change)
    with pytest.raises(ValueError, match="changed"):
        history.report(coast)


def test_cli_emits_plain_json_and_rejects_invalid_option_combinations(capsys, tmp_path):
    path = str(EXAMPLES / "first/brief.json")
    history.main(["--brief", path])
    result = json.loads(capsys.readouterr().out)
    assert result["stage"] == "brief"
    for extra in [
        ["--direction", str(DIRECTION)],
        ["--variant", "early"],
        ["--movie", "draft.mp4"],
        ["--materials", "none"],
        ["--archive", "a", "b", "c", "d"],
    ]:
        with pytest.raises(SystemExit):
            history.main(["--brief", path, *extra])
        assert not capsys.readouterr().out
    dup = tmp_path / "duplicate.json"
    dup.write_text('{"title":"First","title":"Second"}')
    with pytest.raises(SystemExit):
        history.main(["--brief", str(dup)])
    assert "Duplicate" in capsys.readouterr().err
