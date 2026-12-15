"""Start from new reporting. Never inherit another episode's performance or approvals."""

from copy import deepcopy
import json
import numpy as np
import pytest
import soundfile as sf

from studio import evidence, pause_plan, project, scriptcheck, sound, start
from studio.project import Episode, digest, read, write

HATTERAS = project.ROOT / "examples/hatteras/brief.json"


@pytest.fixture
def desk(tmp_path, monkeypatch):
    target = tmp_path / "episodes"
    target.mkdir()
    monkeypatch.setattr(project, "ROOT", tmp_path)
    return target


def sample():
    b = deepcopy(start.EMPTY)
    b["title"] = "At sea"
    b["references"]["record"] = dict(
        title="Example", url="https://example.org/record", locator="Entry 1"
    )
    b["claims"]["fact"]["basis"] = "The record places it at sea."
    b["narration"][0]["text"] = "At sea."
    b["shots"][0].update(
        id="seconds", kind="reconstruction", purpose="Sea", interpretation="Wave invented."
    )
    return b


def recording(folder, seconds=1.25, channels=1, rate=24000):
    audio, times, text = [folder / name for name in ["take.flac", "timings.json", "spoken.txt"]]
    t = np.arange(int(seconds * rate)) / rate
    # A generated tone exercises the mixer. The transcript is a structural test fixture.
    signal = 0.25 * np.sin(t * 2 * np.pi * 257)
    sf.write(audio, np.column_stack([signal] * channels), rate)
    write(times, [dict(word="At", start=0.17, end=0.40), dict(word="sea.", start=0.51, end=0.9)])
    text.write_text("At sea.", encoding="utf-8")
    return audio, times, text


def test_blank_never_overwrites_and_cannot_publish_placeholders(desk):
    path = start.blank(desk / "template.json")
    assert read(path) == start.EMPTY
    with pytest.raises(FileExistsError):
        start.blank(path)
    with pytest.raises(ValueError, match="title"):
        start.create("test", read(path))
    assert not (desk / "test").exists()


def test_example_builds_without_any_old_sources(desk):
    dest = start.create("coast", read(HATTERAS))
    assert dest == desk / "coast"
    ep = Episode("coast")
    assert ep.total == 1056 and ep.seconds == 44
    assert [s.count for s in ep.shots] == [120, 168, 144, 192, 192, 144, 96]
    assert list(ep.data["events"].values()) == [s.start for s in ep.shots]
    assert ep.data["mix"] == {} and ep.data["transcript"]["required"]
    assert ep.data["transcript"]["years"] == [1870, 1970, 1999]
    assert project.label_schedule(ep) == [(0, 288, "Reconstruction"), (432, 1056, "Reconstruction")]
    report = evidence.build(ep, story=True)
    assert report["review"]["shore"]["shots"] == ["stripe", "distance", "roof"]
    assert {p.relative_to(dest).as_posix() for p in dest.rglob("*") if p.is_file()} == {
        "episode.json",
        "source/claims.json",
    }
    assert not (dest / "voice").exists()
    assert not (dest / "assets").exists()
    assert not (dest / "source/screening.json").exists()
    with pytest.raises(ValueError, match="Already present"):
        start.create("coast", sample())
    assert set(desk.iterdir()) == {dest}


def test_reusing_one_shot_id_does_not_bring_the_other_film_along(desk):
    dest = start.create("different", sample())
    assert not list(dest.rglob("*.flac"))
    raw = json.dumps(evidence.build(Episode("different"), story=True)).lower()
    assert "seconds" in raw and "greenwich" not in raw and "habakkuk" not in raw
    assert not list(dest.rglob("CREDITS*"))


@pytest.mark.parametrize("slug", ["../other", "new@slug", "TeSt", "x/y", ""])
def test_slug(desk, slug):
    with pytest.raises(ValueError, match="slug"):
        start.create(slug, sample())
    assert not list(desk.iterdir())


@pytest.mark.parametrize(
    "change,reason",
    [
        (lambda b: b.update(voice={}), "brief"),
        (lambda b: b["references"]["record"].update(url="text"), "HTTPS"),
        (lambda b: b["references"]["record"].update(locator=" "), "locator"),
        (lambda b: b["claims"]["fact"].update(sources=["mystery"]), "sources"),
        (lambda b: b["narration"][0].update(text=""), "Write line"),
        (lambda b: b["narration"][0].update(claims=["bad"]), "claims"),
        (lambda b: b["shots"].append(b["shots"][0]), "shots ID"),
        (lambda b: b["shots"][0].update(frames=22), "second"),
        (lambda b: b["shots"][0].update(frames=True), "frame"),
        (lambda b: b["shots"][0].update(module="../copied"), "fields"),
        (lambda b: b["shots"][0].update(kind="real"), "kind"),
        (lambda b: b["shots"][0].update(interpretation=""), "interpretation"),
        (lambda b: b["shots"][0].update(claims=["old"]), "picture"),
        (lambda b: b.update(years=[187]), "years"),
        (lambda b: b.update(pronunciations={"x": "1"}), "phonetic"),
    ],
)
def test_invalid_story_is_not_published(desk, change, reason):
    brief = sample()
    change(brief)
    with pytest.raises(ValueError, match=reason):
        start.create("test", brief)
    assert not list(desk.iterdir())


def test_broken_link_at_destination_is_preserved(desk):
    link = desk / "old"
    link.symlink_to(desk / "missing", target_is_directory=True)
    with pytest.raises(ValueError, match="Already present"):
        start.create("old", sample())
    assert link.is_symlink() and not link.exists()


@pytest.mark.parametrize("rate", [24000, 44100, 48000])
def test_fresh_uncut_audio_then_explicit_review_and_mono_mix(desk, rate):
    start.create("test", sample())
    ep = Episode("test")
    audio, times, text = recording(desk.parent, rate=rate)
    for extra in ("anchors", "breaths", "touchups", "transcript"):
        write(desk.parent / (extra + ".json"), {"old": True})
    dest = start.take(ep, audio, times, text)
    assert {x.name for x in dest.iterdir()} == {
        "take.flac",
        "timings.json",
        "take.json",
        "edits.json",
        "breaths.json",
    }
    assert read(dest / "edits.json") == [[0, 1.25, 0]] and read(dest / "breaths.json") == []
    assert read(dest / "take.json")["sample_rate"] == rate
    assert digest(dest / "take.flac") == digest(audio)
    assert not (dest / "take.flac").samefile(audio)
    with pytest.raises(ValueError, match="reviewed"):
        sound.mix(ep)
    scriptcheck.record_transcript(ep)
    scriptcheck.check_transcript(ep)
    sound.mix(ep)
    assert sf.info(ep.path("audio/master.wav")).frames == 192000
    assert set(read(ep.path("audio/mix.json"))) == {"dialogue", "master"}
    before = {file.name: digest(file) for file in dest.iterdir()}
    with pytest.raises(ValueError, match="Already present"):
        start.take(ep, audio, times, text)
    assert before == {file.name: digest(file) for file in dest.iterdir()}


@pytest.mark.parametrize(
    "wrong,reason",
    [
        ("long", "exceeds"),
        ("stereo", "mono"),
        ("words", "mismatch"),
        ("copy", "mismatch"),
        ("timings", "timing"),
    ],
)
def test_failed_incoming_does_not_leave_a_take(desk, wrong, reason):
    start.create("film", sample())
    ep = Episode("film")
    audio, times, text = recording(
        desk.parent, seconds=5 if wrong == "long" else 1.25, channels=2 if wrong == "stereo" else 1
    )
    if wrong == "words":
        text.write_text("On shore.")
    if wrong == "copy":
        words = read(times)
        words[-1]["word"] = "home"
        write(times, words)
    if wrong == "timings":
        write(times, [])
    with pytest.raises(ValueError, match=reason):
        start.take(ep, audio, times, text)
    assert not (ep.home / "voice").exists() and not list(ep.home.glob("draft_*"))


def test_clock_review_names_the_planned_picture_and_status(desk):
    start.create("coast", read(HATTERAS))
    ep = Episode("coast")
    book = evidence.build(ep, story=True)
    for focus in ("shore", None):
        text = evidence.markdown(book, focus)
        chunk = text.split(" · distance\n", 1)[1].split("### ")[0]
        assert "**illustration**" in chunk and "same scale" in chunk
    reading = start.reading(ep)
    assert all(
        year in reading for year in ["eighteen seventy", "nineteen seventy", "nineteen ninety nine"]
    )
    assert not any(str(y) in reading for y in ep.data["transcript"]["years"])
    out = start.draft(ep, desk.parent / "coast.txt")
    assert out.read_text() == HATTERAS.with_name("spoken.txt").read_text()
    with pytest.raises(FileExistsError):
        start.draft(ep, out)
    tokens = reading.split()
    audio, times, _ = recording(desk.parent, seconds=12)
    write(times, [dict(word=w, start=i / 10, end=i / 10 + 0.06) for i, w in enumerate(tokens)])
    start.take(ep, audio, times, out)
    assert not (ep.home / "voice/transcript.json").exists()


def test_spoken_draft_keeps_punctuation(desk):
    b = sample()
    b["pronunciations"] = {"Mira": "Meera"}
    b["narration"][0]["text"] = "“Mira,” she said. Mira!"
    start.create("day", b)
    assert start.reading(Episode("day")) == "“Meera,” she said. Meera!\n"


def test_long_take_can_go_from_rejection_to_rehearsal(desk):
    start.create("test", sample())
    ep = Episode("test")
    audio, times, text = recording(desk.parent, seconds=5)
    clip, rate = sf.read(audio)
    clip[rate // 2 : 2 * rate] = 0
    sf.write(audio, clip, rate)
    write(times, [dict(word="At", start=0.17, end=0.4), dict(word="sea.", start=2.25, end=2.6)])
    with pytest.raises(ValueError, match="for-planning"):
        start.take(ep, audio, times, text)
    dest = start.take(ep, audio, times, text, for_planning=True)
    assert read(dest / "edits.json") == [[0, 5, 0]]
    scriptcheck.record_transcript(ep)
    with pytest.raises(ValueError, match="overrun"):
        sound.mix(ep)
    write(dest / "anchors.json", [[1, "At", 0.17], [2, "sea.", 1.0]])
    path = pause_plan.export(ep)
    assert read(path / "report.json")["end"] == 3.75
    for name in ["edits.json", "breaths.json"]:
        write(dest / name, read(path / name))
    sound.mix(ep)
    assert sf.info(ep.path("audio/master.wav")).duration == 4
