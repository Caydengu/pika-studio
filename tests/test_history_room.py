"""The repeatable desk ties source planning, pacing and optional saved HD reports together."""

from hashlib import sha256
import json

import pytest

from studio import history, project, start
from studio.project import Episode, ROOT, read

RECIPE = ROOT / "examples/history/habakkuk.json"


def pilot(tmp_path):
    return Episode("habakkuk@breath", build_root=tmp_path)


def test_recipe_replays_pilot_without_build(tmp_path):
    name, variant, options = history.recipe(RECIPE)
    assert name == "habakkuk@breath" and variant is None
    ep = pilot(tmp_path)
    result = history.review(ep, **options)
    assert result["schema"] == "pika-history-v1"
    assert result["archives"][0]["decision"] == "use_in_edit"
    assert len(result["reading"]["comparisons"]) == 2
    assert result["views"]["distinct_shots"] == 18
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize(
    "bad",
    [
        {"episode": "../../archive"},
        {"archives": [{}]},
        {"compare": [["one", "two"]]},
        {"direction": "/etc/passwd"},
        {"direction": "examples/../README.md"},
        {"movie": "https://example.org/a.mp4"},
        {"variant": []},
        {"archives": "find me"},
        {"materials": "README.md"},
        {"schema": True},
        {"compare": [["ok", "subject", 0]]},
        {"archives": [{"shot": "yes", "report": None, "id": "yes", "decision": "yes"}]},
    ],
)
def test_no_arbitrary_commands_paths_or_guesses_in_recipe(tmp_path, bad):
    path = tmp_path / "test.json"
    path.write_text(json.dumps(read(RECIPE) | bad))
    with pytest.raises(ValueError):
        history.recipe(path)


def test_recipe_is_unique_and_can_stay_minimal(tmp_path):
    path = tmp_path / "draft.json"
    path.write_text('{"schema":"pika-history-recipe-v1","episode":"coast","episode":"other"}')
    with pytest.raises(ValueError):
        history.recipe(path)
    path.write_text('{"schema":"pika-history-recipe-v1","episode":"coast"}')
    assert history.recipe(path) == ("coast", None, {})


def verify(folder, names):
    assert set(p.name for p in folder.iterdir()) == set(names) | {"SHA256SUMS"}
    rows = (folder / "SHA256SUMS").read_text().splitlines()
    assert rows == [sha256((folder / p).read_bytes()).hexdigest() + "  " + p for p in sorted(names)]


def test_editor_can_read_a_portable_timed_room_without_footage(tmp_path):
    ep = pilot(tmp_path)
    result = history.review(ep, room="first", **history.recipe(RECIPE)[2])
    folder = ep.build_root / "review-first"
    verify(folder, ["index.html", "Story.html", "review.json"])
    assert result == read(folder / "review.json")
    data = (folder / "index.html").read_text()
    assert "1084" in data and "80-G-2411" in data and "14.14" in data and "18" in data
    assert 'href="Story.html"' in data and 'href="Cut-Review.html' not in data
    assert str(ROOT) not in data
    assert "No publication approval" in data
    assert "End of film" in data and "#f1440" not in data
    with pytest.raises(ValueError, match="new"):
        history.review(ep, room="first")
    assert result == read(folder / "review.json")


def test_untimed_story_only_cli_and_escaped_text(tmp_path, monkeypatch, capsys):
    (tmp_path / "episodes").mkdir()
    monkeypatch.setattr(project, "ROOT", tmp_path)
    source = read(ROOT / "examples/hatteras/brief.json")
    source["title"] = "Harbor </title><script>surprise()</script>"
    start.create("coast", source)
    history.main(["--episode", "coast", "--room", "start"])
    dest = tmp_path / "build/coast/review-start"
    assert json.loads(capsys.readouterr().out) == read(dest / "review.json")
    assert read(dest / "review.json")["stage"] == "story"
    assert "surprise()" in (dest / "index.html").read_text()
    assert "<script>surprise()" not in (dest / "index.html").read_text()
    assert "unavailable" in (dest / "index.html").read_text()


def test_no_incomplete_room_if_input_moves_or_movie_missing(monkeypatch, tmp_path):
    from studio import board

    ep = pilot(tmp_path)
    with pytest.raises((ValueError, OSError)):
        history.review(ep, room="missing", movie=tmp_path / "missing.mp4")
    assert not ep.build_root.exists()
    old = history.report
    state = {"ran": False}
    original = board.run

    def run(*a, **k):
        state["ran"] = True
        return original(*a, **k)

    monkeypatch.setattr(board, "run", run)

    def changed(*a, **k):
        data = old(*a, **k)
        if state["ran"]:
            data["title"] += " changed"
        return data

    monkeypatch.setattr(history, "report", changed)
    with pytest.raises(ValueError, match="changed"):
        history.review(ep, room="moved")
    assert not (ep.build_root / "review-moved").exists()


@pytest.mark.parametrize("room", ["../oops", "a/b", "/tmp/x", "a..x", "", True])
def test_no_directory_escape(tmp_path, room):
    with pytest.raises(ValueError):
        history.review(pilot(tmp_path), room=room)


def test_no_print_or_build_with_conflicting_options(capsys, tmp_path):
    for args in (
        ["--recipe", str(RECIPE), "--direction", "a"],
        ["--recipe", str(RECIPE), "--compare", "e", "l", "w"],
        ["--brief", str(ROOT / "examples/first/brief.json"), "--room", "test"],
    ):
        with pytest.raises(SystemExit, match="2"):
            history.main(args)
        assert capsys.readouterr().out == ""


def test_verified_movie_is_rechecked_after_export_and_every_page_has_a_target(tmp_path, monkeypatch):
    from studio import cut_sheet, glints, retention, typeproof

    ep = pilot(tmp_path)
    calls = []
    movie = tmp_path / "sample.mp4"

    def snapshot(path, episode):
        assert path == movie and episode is ep
        calls.append("snapshot")
        return {"movie_sha256": "0" * 64, "captions": 34, "frames": 1440}

    def recheck(path, stamp):
        assert path == movie
        calls.append("recheck")

    def file(*a, **opts):
        out = a[-1]
        assert movie in a
        calls.append(out.name)
        if out.name.startswith("Type"):
            assert opts["require_receipts"] and opts["width"] in (270, 360)
        out.write_text("fixture")
        if out.name == "Light.html":
            out.with_suffix(".json").write_text("{}")

    monkeypatch.setattr(history.checked_picture, "snapshot", snapshot)
    monkeypatch.setattr(history.checked_picture, "recheck", recheck)
    for module, fn in [
        (cut_sheet, "report"),
        (glints, "export"),
        (retention, "export"),
        (typeproof, "report"),
    ]:
        monkeypatch.setattr(module, fn, file)
    result = history.review(ep, room="proof", movie=movie)
    assert result["stage"] == "checked_picture"
    assert calls[:2] == calls[-2:] == ["snapshot", "recheck"]
    folder = ep.build_root / "review-proof"
    pages = {"Type-270.html", "Type-360.html", "Cut-Review.html", "Light.html", "Retention.html"}
    assert set(calls[2:-2]) == pages
    verify(folder, pages | {"Story.html", "review.json", "Light.json", "index.html"})
    html = (folder / "index.html").read_text()
    assert all(f'href="{name}"' in html for name in pages)
    assert 'href="Cut-Review.html#f1084"' in html and "f487" in html
