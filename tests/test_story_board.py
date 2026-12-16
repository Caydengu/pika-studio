"""Plan from the two sourced files alone, with script and picture kept independent."""

import json

import pytest

from studio import board, direction, project, start
from studio.project import Episode, digest, read, write


EXAMPLES = project.ROOT / "examples"


@pytest.fixture
def coast(tmp_path, monkeypatch):
    (tmp_path / "episodes").mkdir()
    monkeypatch.setattr(project, "ROOT", tmp_path)
    start.create("coast", read(EXAMPLES / "hatteras/brief.json"))
    return Episode("coast")


def _files(ep):
    return {f.relative_to(ep.home): digest(f) for f in ep.home.rglob("*") if f.is_file()}


def _payload(path):
    html = path.read_text(encoding="utf-8")
    return json.loads(html.split('id="plan">', 1)[1].split("</script>", 1)[0])


def test_a_fresh_story_needs_no_captions_scene_code_or_matching_ids(coast):
    before = _files(coast)
    data = board.story_snapshot(coast)
    assert data["schema"] == "pika-story-board-v1"
    assert data["episode"] == "coast" and data["total"] == 1056 and data["fps"] == 24
    assert data["script"] == coast.lines
    assert [r["id"] for r in data["cards"]] == [s.id for s in coast.shots]
    assert len(data["views"]) == 7 and len(data["script"]) == 8
    assert all("lines" not in c and "takes" not in c for c in data["cards"])
    assert "selections" not in data and "audio" not in data
    assert set(data["inputs"]) == {"episode.json", "source/claims.json"}
    roof = data["cards"][4]
    assert (roof["id"], roof["kind"], roof["start"], roof["end"]) == ("roof", "reconstruction", 624, 816)
    assert roof["purpose"] == coast.shots[4].purpose
    assert roof["claims"] == ["road", "house"] and "distance travelled" in roof["interpretation"]
    assert data["claims"]["road"]["sources"] == ["move", "shore"]
    assert data["references"]["shore"] == coast.sources["references"]["shore"]
    assert not coast.build_root.exists() and _files(coast) == before
    with pytest.raises(FileNotFoundError, match="captions.json"):
        board.snapshot(coast)


def test_a_minute_with_continuations_and_an_archive_insert(tmp_path):
    ep = Episode("habakkuk@breath", build_root=tmp_path)
    data = board.story_snapshot(ep)
    assert len(data["views"]) == 18 and len(data["cards"]) == 19 and data["total"] == 1440
    assert data["views"][-1]["clips"] == ["wreck", "linger"]
    assert data["inputs"]["edit/pacing.json"] == digest(ep.home / "edit/pacing.json")
    camera = ep.parent.home / "edit/camera_cuts.json"
    assert data["inputs"]["parent/edit/camera_cuts.json"] == digest(camera)
    assert [c["id"] for c in data["cards"]].count("pulp") == 1
    assert data["views"][6]["parts"] == [dict(id="pulp", start=428, end=487)]
    assert data["views"][7]["parts"] == [dict(id="pulp", start=487, end=546)]
    assert data["views"][7]["camera_cut"] == "macro"
    parts = [part for view in data["views"] for part in view["parts"]]
    assert len(parts) == 20
    assert [f for part in parts for f in range(part["start"], part["end"])] == list(range(1440))
    assert data["inputs"]["parent/episode.json"] == digest(ep.parent.home / "episode.json")
    assert "edit/captions.json" not in data["inputs"]
    insert = data["cards"][2]
    assert (insert["id"], insert["kind"], insert["start"], insert["end"]) == (
        "brooklyn",
        "archive",
        121,
        185,
    )
    assert insert["archive"]["identifier"] == "80-G-2411"
    assert insert["archive"]["media"] == "photograph"
    assert "copy" not in insert["archive"]
    assert {c["kind"] for c in data["cards"]} == project.SHOT_KINDS
    assert all(("archive" in c) == (c["kind"] == "archive") for c in data["cards"])
    assert len(data["script"]) == 13 and not list(tmp_path.iterdir())


def test_ninety_seconds_without_inventing_a_match_even_when_ids_repeat(coast):
    raw = read(EXAMPLES / "first/brief.json")
    shot = raw["shots"][0]
    raw["shots"] = [dict(shot, frames=72, id="lead" if i == 0 else f"cut{i}") for i in range(30)]
    start.create("ninety", raw)
    ep = Episode("ninety")
    write(ep.home / "edit/captions.json", ["unusable caption"])
    data = board.story_snapshot(ep)
    assert data["total"] == 90 * ep.fps and len(data["views"]) == 30
    assert data["cards"][0]["id"] == data["script"][0]["id"] == "lead"
    assert "lines" not in data["cards"][0]
    assert data["script"] == raw["narration"]
    assert "edit/captions.json" not in data["inputs"]


def test_variant_excludes_unused_archives_and_incompatible_guides(tmp_path):
    ep = Episode("habakkuk", variant="wide", build_root=tmp_path)
    data = board.story_snapshot(ep)
    assert data["variant"] == "wide" and data["cards"][0]["id"] == "establish"
    assert "brooklyn" in ep.sources["references"]
    assert "brooklyn" not in data["references"]
    assert all("archive" not in card for card in data["cards"])
    path = EXAMPLES / "direction/habakkuk.json"
    with pytest.raises(ValueError, match="changed"):
        board.story_snapshot(ep, direction=path)


def test_pictures_need_their_own_interpretation_and_valid_catalogue_links(coast):
    path = coast.claims_path
    doc = read(path)
    del doc["pictures"]["evening"]
    write(path, doc)
    with pytest.raises(ValueError, match="evening"):
        board.story_snapshot(Episode("coast"))
    doc = coast.sources
    doc["references"]["move"]["url"] = "https://user@example.org"
    write(path, doc)
    with pytest.raises(ValueError, match="HTTPS"):
        board.story_snapshot(Episode("coast"))


def test_film_only_plans_carry_the_record_without_copying_media(coast, tmp_path):
    root = tmp_path / "shelf"
    asset = root / "assets/clip.bin"
    asset.parent.mkdir(parents=True)
    asset.write_bytes(b"film-only-fixture")
    doc = read(EXAMPLES / "first/brief.json")
    doc["shots"][0]["kind"] = "archive"
    record = dict(
        file="assets/clip.bin",
        sha256=digest(asset),
        media="film",
        reference="record",
        copy="https://example.org/original",
        identifier="Test reel",
        credit="Test collection",
        date="1999",
        subject="The house",
        basis="Fixture",
        terms="https://example.org/terms",
        use="film_only",
        treatment="Crop at left",
        interval=[250, 4250],
    )
    doc["archives"] = {"first": record}
    start.create("insert", doc, source_root=root)
    ep = Episode("insert")
    data = board.story_snapshot(ep)
    info = data["cards"][0]["archive"]
    assert info["use"] == "film_only" and info["interval"] == [250, 4250]
    assert info["selected_frames"] == [1, ep.shots[0].count]
    assert info["source_fps"] == ep.fps
    assert "Parent interval" in board.page(data)
    assert info["treatment"] == "Crop at left" and info["terms"] == record["terms"]
    assert record["copy"] not in json.dumps(data)
    with pytest.raises(ValueError, match="source distribution"):
        board.snapshot(ep)
    (ep.home / record["file"]).write_bytes(b"changed")
    with pytest.raises(ValueError, match="Archive source changed"):
        board.story_snapshot(ep)


def test_optional_shot_notes_never_become_evidence(coast, tmp_path):
    path = tmp_path / "notes.json"
    raw = direction.template(coast)
    note = {field: f"Direction for {field}" for field in direction.FIELDS}
    raw["shots"] = {"distance": note}
    write(path, raw)
    bare = board.story_snapshot(coast)
    guided = board.story_snapshot(coast, direction=path)
    assert guided["inputs"]["direction.json"] == digest(path)
    assert "direction.json" not in bare["inputs"]
    assert [c.get("direction") for c in guided["cards"]] == [None, None, note] + [None] * 4
    for field in ("claims", "references", "script"):
        assert guided[field] == bare[field]
    raw["inputs"] = {}
    write(path, raw)
    with pytest.raises(ValueError, match="changed"):
        board.story_snapshot(coast, direction=path)


def test_no_stale_or_malformed_pacing_rules(coast):
    write(coast.home / "edit/pacing.json", {"continuations": [["roller", "evening"]]})
    with pytest.raises(ValueError, match="consecutive"):
        board.story_snapshot(coast)


def test_one_view_can_span_parts_of_two_continuous_clips(coast):
    events = dict(coast.data["events"], zoom=42, pivot=208)
    write(coast.home / "episode.json", dict(coast.data, events=events))
    write(coast.home / "edit/pacing.json", {"continuations": [["roller", "stripe"]]})
    camera = coast.home / "edit/camera_cuts.json"
    cuts = [
        dict(clip="roller", local_frame=43, event="zoom"),
        dict(clip="stripe", local_frame=89, event="pivot"),
    ]
    write(camera, dict(cuts=cuts))
    data = board.story_snapshot(Episode("coast"))
    assert data["inputs"]["edit/camera_cuts.json"] == digest(camera)
    view = data["views"][1]
    assert view["camera_cut"] == "zoom" and data["views"][2]["camera_cut"] == "pivot"
    assert view["parts"] == [
        dict(id="roller", start=42, end=120),
        dict(id="stripe", start=120, end=208),
    ]


def test_export_contains_no_picture_or_sound_and_protects_the_originals(coast, tmp_path):
    fragment = "</script><img src=x onerror=alert(1)>@@FACE@@"
    path = coast.home / "episode.json"
    doc = read(path)
    doc["title"] = fragment
    doc["shots"][0]["purpose"] = fragment
    write(path, doc)
    ep = Episode(coast.name)
    before = _files(ep)
    output = tmp_path / "review/Plan.html"
    data = board.run(ep, output, story=True)
    html = output.read_text(encoding="utf-8")
    assert data == _payload(output) and data["title"] == data["cards"][0]["purpose"] == fragment
    assert not any(marker in html for marker in ["<img", "<video", "<audio", fragment, "data:image/"])
    assert "Untimed script" in html and "Content-Security-Policy" in html
    assert "noopener noreferrer" in html
    assert _files(ep) == before and list(output.parent.iterdir()) == [output]
    stamp = digest(output)
    with pytest.raises(ValueError, match="new HTML"):
        board.run(ep, output, story=True)
    assert digest(output) == stamp
    for p in [ep.home / "out.html", ep.path("frames/out.html")]:
        with pytest.raises(ValueError, match="outside source"):
            board.run(ep, p, story=True)
    with pytest.raises(ValueError, match="story"):
        board.run(ep, tmp_path / "audio.html", story=True, audio=True)


def test_cli_validates_explicit_directions_without_pairing_script(coast, tmp_path, capsys):
    guide = tmp_path / "guide.json"
    raw = direction.template(coast)
    note = {field: f"One <cue> for {field}" for field in direction.FIELDS}
    raw["shots"] = {"evening": note}
    write(guide, raw)
    output = tmp_path / "Plan.html"
    args = ["--episode", coast.name, "--out", str(output)]
    board.main(args + ["--story", "--direction", str(guide)])
    data = _payload(output)
    assert data["cards"][-1]["direction"] == note
    assert "direction" not in data["cards"][0] and "lines" not in data["cards"][-1]
    assert "One <cue>" not in output.read_text(encoding="utf-8")
    assert "7 views" in capsys.readouterr().out
    output.unlink()
    board.main(args + ["--story"])
    assert all("direction" not in c for c in _payload(output)["cards"])


def test_real_guided_cut_and_the_default_picture_board_stay_distinct(tmp_path, monkeypatch, capsys):
    ep = Episode("habakkuk@breath", build_root=tmp_path)
    monkeypatch.setattr(board, "Episode", lambda name, variant: Episode(name, variant, tmp_path))
    guide = EXAMPLES / "direction/habakkuk.json"
    story = ep.path("Story.html")
    args = ["--episode", ep.name, "--out"]
    board.main([*args, str(story), "--story", "--direction", str(guide)])
    plan = _payload(story)
    assert "18 views · 13 untimed lines" in capsys.readouterr().out
    assert len(plan["cards"]) == 19 and len(plan["references"]) == 12
    assert {c["id"]: c["direction"] for c in plan["cards"]} == read(guide)["shots"]
    assert "audio" not in plan
    with pytest.raises(ValueError, match="inside this edit"):
        board.run(ep, tmp_path / "Elsewhere.html", story=True)

    timed = ep.path("Pictures.html")
    board.main([*args, str(timed)])
    pictures = _payload(timed)
    assert "50% · shot samples · 0/57 sampled pictures matched" in capsys.readouterr().out
    assert pictures["schema"] == "pika-board-v1" and pictures["selections"] == [[50, None]]
    assert "edit/captions.json" in pictures["inputs"] and pictures["audio"] is None
    assert all("lines" in c and "direction" not in c for c in pictures["cards"])
    assert not ep.parent.path("frames").exists()


@pytest.mark.parametrize(
    "options",
    [
        ["--story", "--audio"],
        ["--story", "--scale", "50"],
        ["--story", "--samples", "4"],
        ["--story", "--compare-scale", "100"],
        ["--story", "--compare-samples", "4"],
        ["--direction", "file.json"],
    ],
)
def test_story_and_timed_options_do_not_mix(coast, tmp_path, capsys, options):
    out = tmp_path / "unused.html"
    with pytest.raises(SystemExit) as err:
        board.main(["--episode", coast.name, "--out", str(out), *options])
    assert err.value.code == 2 and "--story" in capsys.readouterr().err.split("error:")[-1]
    assert not out.exists()


def test_invalid_direction_cannot_leave_an_export(coast, tmp_path):
    path = tmp_path / "blank.json"
    write(path, direction.template(coast))
    output = tmp_path / "unreviewed.html"
    with pytest.raises(ValueError, match="roller"):
        board.run(coast, output, story=True, direction=path)
    assert not output.exists()


def test_a_pacing_change_during_export_is_rejected(coast, tmp_path, monkeypatch):
    from studio import pacing

    path = coast.home / "edit/pacing.json"
    write(path, {"continuations": []})
    report = pacing.report

    def modify(ep):
        value = report(ep)
        write(path, {"continuations": [["roller", "stripe"]]})
        return value

    monkeypatch.setattr(pacing, "report", modify)
    out = tmp_path / "stale.html"
    with pytest.raises(ValueError, match="changed"):
        board.run(coast, out, story=True)
    assert not out.exists()


def test_a_direction_change_during_export_is_rejected(coast, tmp_path, monkeypatch):
    path = tmp_path / "notes.json"
    raw = direction.template(coast)
    raw["shots"] = {"roller": dict.fromkeys(direction.FIELDS, "Original")}
    write(path, raw)
    load = direction.load

    def modify(ep, path):
        notes = load(ep, path)
        raw["shots"]["roller"]["light"] = "Revised"
        write(path, raw)
        return notes

    monkeypatch.setattr(direction, "load", modify)
    with pytest.raises(ValueError, match="changed"):
        board.story_snapshot(coast, direction=path)
