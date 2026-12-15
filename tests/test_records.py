"""Real source bytes and the editorial decision are independently reviewable."""

from copy import deepcopy
import json

from PIL import Image
import pytest

from studio import archive, evidence, package_check, project, records, renderer, start
from studio.project import Episode, digest, write


@pytest.fixture
def desk(tmp_path, monkeypatch):
    monkeypatch.setattr(project, "ROOT", tmp_path)
    monkeypatch.setattr(renderer, "ROOT", tmp_path)
    driver = tmp_path / "studio/blender.py"
    driver.parent.mkdir()
    driver.write_text("# test")
    monkeypatch.setattr(renderer, "DRIVER", driver)
    (tmp_path / "episodes").mkdir()
    brief = tmp_path / "desk"
    file = brief / "assets/report/print.png"
    file.parent.mkdir(parents=True)
    Image.new("RGB", (8, 6), "#dadadc").save(file)
    doc = deepcopy(start.EMPTY)
    doc["title"] = "The missing pier"
    doc["references"]["record"].update(
        title="Harbour archive", url="https://example.org/17", locator="Plate 17"
    )
    doc["claims"]["fact"]["basis"] = "The quay before the storm."
    doc["narration"][0]["text"] = "Here is the pier."
    doc["shots"][0].update(kind="archive", purpose="See the pier", interpretation="Crop from plate 17.")
    doc["archives"] = {
        "first": dict(
            file="assets/report/print.png",
            sha256=digest(file),
            media="photograph",
            reference="record",
            copy="https://example.org/scan.png",
            identifier="Box 17",
            credit="Example Archive, Box 17",
            date="1903",
            subject="The harbour pier",
            basis="Test permission",
            terms="https://example.org/terms",
            use="redistributable",
            treatment="Right edge cropped.",
        )
    }
    return brief, doc


def make(desk):
    root, doc = desk
    path = start.create("pier", doc, source_root=root)
    (path / "scenes/tableau.py").write_text("# scene")
    return Episode("pier")


def test_brief_and_story_show_what_the_photograph_proves(desk):
    folder, doc = desk
    write(folder / "brief.json", doc)
    start.main(["create", "pier", str(folder / "brief.json")])
    ep = Episode("pier")
    data = evidence.build(ep, story=True)
    assert ep.data["context_rules"]["archive"] == "Archive"
    assert records.audit(ep, distribute=True) == doc["archives"]
    record = doc["archives"]["first"]
    assert data["shots"]["first"]["archive"] == record
    assert data["inputs"][record["file"]] == record["sha256"]
    body = evidence.markdown(data)
    for part in ("1903", "Right edge cropped.", "Example Archive", "https://example.org/terms"):
        assert part in body
    (folder / record["file"]).unlink()
    assert records.audit(ep)["first"] == record


@pytest.mark.parametrize(
    "field,value",
    [
        ("sha256", "1" * 64),
        ("file", "../outside"),
        ("file", "assets/../outside"),
        ("file", "assets//a"),
        ("file", "assets/.hidden"),
        ("file", "/tmp/p.png"),
        ("credit", "   "),
        ("use", "allowed"),
        ("reference", "unknown"),
        ("media", "model"),
        ("copy", "https://u:p@example.org/s"),
        ("terms", "http://example.org/t"),
        ("terms", "https://example.org:\t80"),
        ("interval", [0, 1]),
        ("extra", "field"),
        ("basis", None),
    ],
)
def test_bad_brief_does_not_leave_an_episode(desk, field, value):
    root, doc = desk
    doc["archives"]["first"][field] = value
    with pytest.raises(ValueError):
        make(desk)
    assert not (root.parent / "episodes/pier").exists()


def test_no_undeclared_or_aliased_copies(desk):
    root, doc = desk
    row = doc["archives"].pop("first")
    with pytest.raises(ValueError, match="archival source"):
        make(desk)
    doc["archives"]["first"] = row
    file = root / row["file"]
    file.rename(file.with_suffix(".orig"))
    file.symlink_to(file.with_suffix(".orig"))
    with pytest.raises(ValueError, match="ordinary archive file"):
        make(desk)


def test_source_record_cannot_drift_between_story_render_and_distribution(desk):
    ep = make(desk)
    shot = ep.shots[0]
    info = records.record_for(ep, shot)
    recipe = renderer.recipe(ep, shot, 200)
    assert info["sha256"] in recipe["hashes"].values()
    ep.sources["archives"]["second"] = info
    with pytest.raises(ValueError, match="Unknown archive shot"):
        records.audit(ep)
    del ep.sources["archives"]["second"]
    ep.sources["pictures"]["first"]["claims"] = []
    with pytest.raises(ValueError, match="picture claim"):
        records.audit(ep)
    ep.sources["pictures"]["first"]["claims"] = ["fact"]
    (ep.home / info["file"]).write_bytes(b"different")
    for check in (
        lambda: renderer.recipe(ep, shot, 200),
        lambda: evidence.build(ep, story=True),
        lambda: records.audit(ep),
    ):
        with pytest.raises(ValueError, match="Archive source changed"):
            check()


@pytest.mark.parametrize(
    "interval", [[0, 0], [1, 0], [-1, 8], [True, 100], [0, 1.0], [1], None, "10–12"]
)
def test_film_needs_a_specific_interval(desk, interval):
    desk[1]["archives"]["first"].update(media="film", interval=interval)
    with pytest.raises(ValueError, match="interval"):
        make(desk)


def test_film_interval_and_editorial_only(desk):
    desk[1]["archives"]["first"].update(media="film", interval=[22, 3721], use="film_only")
    ep = make(desk)
    assert "Source interval 22 to 3721 ms" in evidence.markdown(evidence.build(ep, story=True))
    with pytest.raises(ValueError, match="source distribution"):
        records.audit(ep, distribute=True)
    with pytest.raises(ValueError, match="source distribution"):
        archive.native(ep)


def test_pickup_does_not_change_original_edit_and_can_be_selected(desk):
    ep = make(desk)
    base = ep.data
    source = base["shots"][0]
    base["shots"] = [dict(source, id="model", kind="illustration", inputs=[], sync=[])]
    base["events"] = {}
    base["editorial_labels"] = []
    base["pickups"] = [
        dict(
            id="first",
            module="tableau",
            frames=40,
            kind="archive",
            purpose="The print",
            inputs=source["inputs"],
        )
    ]
    write(ep.home / "episode.json", base)
    write(
        ep.home / "edits/short/episode.json",
        dict(
            title="On the quay",
            shots=[dict(id="first", **{"in": 4, "out": 31})],
            narration=base["narration"],
            transcript=base["transcript"],
            mix={},
            editorial_labels=[dict(first=0, stop=27, text="Archive")],
            context_rules=base["context_rules"],
        ),
    )
    ep = Episode("pier")
    edit = Episode("pier@short")
    assert ep.total == 96 and len(ep.select()) == 1 and len(ep.select("all", include_pickups=True)) == 1
    assert not records.audit(ep)
    assert records.audit(ep, pickups=True) == records.audit(edit) == desk[1]["archives"]
    with pytest.raises(ValueError, match="Choose from"):
        ep.select("first", include_pickups=False)
    sh = edit.shots[0]
    assert edit.total == 27 and edit.local(sh, 0) == 5 and edit.local(sh, 26) == 31
    assert renderer.recipe(ep, ep.select("first")[0], 50) == renderer.recipe(edit, sh, 50)
    with pytest.raises(ValueError):
        records.audit(edit, pickups=True)
    assert [name for name, _, _ in archive.scene_list(ep, True)] == ["01-model", "pickup-first"]
    for key, value in (
        ("frames", True),
        ("frames", 0),
        ("id", "model"),
        ("id", "all"),
        ("sync", ["first"]),
        ("inputs", "x"),
        ("purpose", ""),
    ):
        broken = deepcopy(base)
        broken["pickups"][0][key] = value
        write(ep.home / "episode.json", broken)
        with pytest.raises(ValueError):
            Episode("pier")


def test_native_delivery_requires_the_exact_source_record(desk, tmp_path):
    ep = make(desk)
    shot = ep.shots[0]
    stage = renderer.folder(ep, shot, 200)
    stage.mkdir(parents=True)
    film = stage / "first.blend"
    film.write_bytes(b"test" * 3500)
    recipe = renderer.recipe(ep, shot, 200)
    write(stage / "recipe.json", recipe)
    write(stage / "first.blend.json", dict(**renderer.package_inputs(recipe), sha256=digest(film)))
    payload = archive.native(ep)
    name = "Sources/first.json"
    assert json.loads(payload[name]) == desk[1]["archives"]["first"]

    def check(k, data):
        path = archive.publish(tmp_path / f"{k}.zip", data)
        return package_check.current(ep, path, archive.inspect_archive(path))

    assert check("new", payload) == "native"
    with pytest.raises(ValueError, match="Stale source"):
        check("old", payload | {name: b"{}"})
    del payload[name]
    with pytest.raises(ValueError):
        check("missing", payload)
