"""Render cues translate to one-based source numbers, including extra shots."""

import pytest

from studio import takes, renderer
from studio.project import Episode, read, write
from test_alternates import edit as source_edit  # noqa: F401
from test_provenance import ep as ep


@pytest.fixture
def edit(source_edit):  # noqa: F811
    renderer.DRIVER.parent.mkdir(exist_ok=True)
    renderer.DRIVER.write_text("# Blender test")
    return source_edit


def test_takes_cover_the_delivered_short_exactly():
    short = Episode("habakkuk@short")
    plan = takes.plan(short)
    assert sum(len(t.frames) for t in plan) == 1080
    assert len(plan) == len(short.shots)
    for t, shot in zip(plan, short.shots, strict=True):
        assert t.shot == short.take(shot)[0]
        assert list(t.frames) == [short.local(shot, i) for i in range(shot.start, shot.end)]


def test_only_frames_retained_in_an_edit(edit, monkeypatch):
    logged = []
    monkeypatch.setattr(renderer, "render", lambda ep, shot, **kw: logged.append((ep, shot, kw)))
    plan = takes.execute(edit, bookends=True, scale=200, samples=3, device="cpu")
    assert [(p.shot.id, p.first, p.last) for p in plan] == [("b", 5, 28), ("a", 3, 26)]
    for (parent, src, opts), p in zip(logged, plan, strict=True):
        assert parent is edit.parent and src == p.shot
        assert opts["percent"] == 200 and opts["samples"] == 3 and not opts["blend"]
    assert [row[2]["frames"] for row in logged] == ["5,16,28", "3,14,26"]


def test_named_pickup_on_an_alternate(edit, monkeypatch):
    home = edit.parent.home
    path = home / "episode.json"
    data = read(path)
    data["pickups"] = [
        dict(id="tail", purpose="Pause", module="test", frames=47, kind="illustration", inputs=[])
    ]
    write(path, data)
    path = edit.home / "episode.json"
    data = read(path)
    data["shots"].append({"id": "tail", "in": 30, "out": 47})
    write(path, data)
    trial = Episode("demo@short")
    call = []
    monkeypatch.setattr(
        renderer, "render", lambda source, shot, **kw: call.append((shot.id, kw["frames"]))
    )
    takes.execute(trial, "tail")
    assert call == [("tail", ",".join(map(str, range(31, 48))))]
    with pytest.raises(ValueError, match="Choose from"):
        takes.plan(trial.parent, "tail")
    with pytest.raises(ValueError, match="distinct"):
        takes.plan(trial, "tail,tail")


def test_plan_only_never_writes(edit, monkeypatch, capsys):
    monkeypatch.setattr(renderer, "render", lambda *a, **kw: pytest.fail("opened Blender"))
    takes.main(["--episode", "demo@short", "--bookends"])
    out = capsys.readouterr().out
    assert "5,16,28" in out and "3,14,26" in out and "Plan only" in out
    with pytest.raises(SystemExit):
        takes.main(["--episode", "demo@short", "--blend"])


def test_recheck_sources_before_selecting_another_take(edit, monkeypatch):
    visits = []

    def change(ep, shot, **kw):
        visits.append(shot.id)
        p = ep.home / "episode.json"
        write(p, read(p) | {"title": "Changed"})

    monkeypatch.setattr(renderer, "render", change)
    with pytest.raises(ValueError, match="Edit or claims changed"):
        takes.execute(edit)
    assert visits == ["b"]


def test_tamper_in_second_shot_stops_before_first_render(ep, monkeypatch):
    from PIL import Image

    path = renderer.folder(ep, ep.shots[1], 100) / "0002.png"
    with Image.open(path) as im:
        Image.new("RGB", im.size, "#333333").save(path)
    monkeypatch.setattr(renderer, "render", lambda *a, **kw: pytest.fail("opened Blender"))
    with pytest.raises(ValueError, match="source bytes changed"):
        takes.execute(ep)
