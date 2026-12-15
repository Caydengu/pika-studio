from types import SimpleNamespace

import numpy as np
import pytest
import soundfile as sf

from studio.dialogue import lock
from studio.project import Episode, read, write
from studio.scriptcheck import check_transcript, record_transcript


@pytest.fixture
def ep(tmp_path):
    folder = tmp_path / "voice"
    folder.mkdir()
    setup = {"required": True, "pronunciations": {"Habakkuk’s": "Habakuk's"}}
    line = {"text": "Habakkuk’s 2,000 feet, 1942, 60-foot pykrete.", "claims": ["model"]}
    text = "Habakuk's two thousand feet nineteen forty-two sixty-foot pie-crete."
    episode = SimpleNamespace(
        data={"transcript": setup},
        home=tmp_path,
        lines=[line],
        sr=8000,
        mix_samples=8000,
        path=(tmp_path / "build").joinpath,
    )
    sf.write(folder / "take.flac", np.zeros(8000), 8000)
    write(folder / "take.json", dict(language="English", text=text, seconds=1, sample_rate=8000))
    rows = [dict(word=w, start=i / 10, end=i / 10 + 0.05) for i, w in enumerate(text.split())]
    write(folder / "timings.json", rows)
    write(folder / "edits.json", [[0, 1, 0]])
    record_transcript(episode)
    return episode


def test_profile_and_real_take(tmp_path):
    real = Episode("habakkuk", build_root=tmp_path)
    assert real.data["transcript"]["required"] is True
    check_transcript(real)


@pytest.mark.parametrize(
    "old,new",
    [
        ("2,000", "3,000"),
        ("1942", "1943"),
        ("60-foot", "600-foot"),
        ("feet", "yards"),
        ("Habakkuk’s", "Someone’s"),
    ],
)
def test_remix_rechecks_display(ep, old, new):
    output = lock(ep)
    assert output.exists()
    ep.lines[0]["text"] = ep.lines[0]["text"].replace(old, new)
    with pytest.raises(ValueError, match="Display vs take"):
        lock(ep)


def test_claim_id_change(ep):
    ep.lines[0]["claims"] = ["runway"]
    with pytest.raises(ValueError, match="narration_sha256"):
        check_transcript(ep)


@pytest.mark.parametrize(
    "edit", ["drop", "double", "swap", "empty", "backward", "boolean", "overrun", "zero"]
)
def test_bad_timing_even_on_new_receipt(ep, edit):
    path = ep.home / "voice/timings.json"
    rows = read(path)
    if edit == "drop":
        del rows[2]
    if edit == "double":
        rows.insert(0, rows[0])
    if edit == "swap":
        rows[2]["word"], rows[3]["word"] = rows[3]["word"], rows[2]["word"]
    if edit == "empty":
        rows[0]["word"] = " "
    if edit == "backward":
        rows[2]["start"] = 0.11
    if edit == "boolean":
        rows[0]["start"] = False
    if edit == "overrun":
        rows[-1]["end"] = 1.1
    if edit == "zero":
        rows[0]["end"] = 0
    write(path, rows)
    with pytest.raises(ValueError):
        record_transcript(ep)


@pytest.mark.parametrize("name", ["take.json", "timings.json", "take.flac", "transcript.json"])
def test_required_files(ep, name):
    (ep.home / "voice" / name).unlink()
    with pytest.raises(ValueError, match="Missing"):
        check_transcript(ep)


@pytest.mark.parametrize(
    "key,value",
    [
        ("language", "French"),
        ("text", True),
        ("seconds", True),
        ("seconds", 0.9),
        ("sample_rate", 8000.0),
        ("sample_rate", 48000),
        ("text", "Wrong script"),
    ],
)
def test_bad_metadata(ep, key, value):
    path = ep.home / "voice/take.json"
    write(path, {**read(path), key: value})
    with pytest.raises(ValueError):
        record_transcript(ep)


@pytest.mark.parametrize(
    "field,value",
    [
        ("required", 1),
        ("required", "true"),
        ("pronunciations", []),
        ("pronunciations", {"2,000": "three"}),
        ("pronunciations", {"Habakkuk’s": False}),
        ("pronunciations", {"Habakkuk’s": "change claim"}),
        ("pronunciations", {}),
    ],
)
def test_bad_profile(ep, field, value):
    ep.data["transcript"][field] = value
    with pytest.raises(ValueError):
        record_transcript(ep)


@pytest.mark.parametrize("name", ["take.json", "timings.json", "take.flac", "transcript.json"])
def test_stale_after_valid_change(ep, name):
    path = ep.home / "voice" / name
    if name == "take.flac":
        sf.write(path, np.ones(8000) * 0.1, 8000)
    elif name == "take.json":
        write(path, {**read(path), "seed": 123})
    elif name == "transcript.json":
        write(path, {**read(path), "version": True})
    else:
        rows = read(path)
        rows[1]["end"] = 0.16
        write(path, rows)
    with pytest.raises(ValueError, match="Stale"):
        check_transcript(ep)


def test_optional(ep):
    ep.data.clear()
    folder = ep.home / "voice"
    (folder / "transcript.json").unlink()
    with pytest.raises(ValueError, match="Display vs take"):
        check_transcript(ep)  # no global name override
    write(folder / "take.json", {"language": "Spanish"})
    check_transcript(ep)
    (folder / "take.json").unlink()
    check_transcript(ep)
    (folder / "timings.json").unlink()
    check_transcript(ep)


def test_reordered_cuts(ep):
    write(ep.home / "voice/edits.json", [[0.38, 1, 0], [0, 0.38, 0.62]])
    with pytest.raises(ValueError, match="order"):
        lock(ep)


def test_author_can_name_calendar_readings_without_changing_quantities(ep):
    ep.lines[0]["text"] = "In 1936, there were 2,000."
    ep.data["transcript"]["years"] = [1936, 2000]
    text = "In nineteen thirty-six there were two thousand."
    folder = ep.home / "voice"
    write(folder / "take.json", dict(language="English", text=text, seconds=1, sample_rate=8000))
    write(
        folder / "timings.json",
        [dict(word=w, start=i / 10, end=i / 10 + 0.05) for i, w in enumerate(text.split())],
    )
    record_transcript(ep)
    check_transcript(ep)
    ep.lines[0]["text"] = "In 1937, there were 2,000."
    with pytest.raises(ValueError, match="Display vs take"):
        record_transcript(ep)
    ep.data["transcript"]["years"] = [True]
    with pytest.raises(ValueError, match="four-digit"):
        record_transcript(ep)
