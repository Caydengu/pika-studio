"""A reader can distinguish what was drawn from what the archive supports."""

from base64 import b64decode
from copy import deepcopy
import json

import pytest

from studio import evidence, screening
from studio.project import Episode, digest, fingerprint, read, write


def inputs(name="greenwich", variant=None):
    ep = Episode(name, variant=variant)
    notes = read((ep.parent or ep).home / "source/screening.json")
    return ep, evidence.build(ep), notes


@pytest.mark.parametrize(
    "name,variant,shots,refs",
    [
        ("greenwich", None, 4, 7),
        ("habakkuk", None, 15, 11),
        ("habakkuk", "wide", 15, 11),
        ("habakkuk@short", None, 15, 11),
    ],
)
def test_published_programmes(name, variant, shots, refs):
    ep, index, store = inputs(name, variant)
    result = screening.layout(index, store)
    assert len(result["refs"]) == refs
    assert len(result["shots"]) == shots
    assert [s["start"] for s in result["shots"]] == [s.start for s in ep.shots]
    assert result["shots"][-1]["end"] == ep.total
    assert [q["text"] for q in result["lines"]] == [q["text"] for q in ep.lines]
    for s in result["shots"] + result["lines"]:
        assert 0 <= s["start"] < s["end"] <= ep.total
        for fact in s["facts"]:
            tags = result["facts"][fact]
            assert [result["refs"][i]["title"] for i in tags["refs"]] == [
                ep.sources["references"][k]["title"] for k in ep.sources["claims"][fact]["sources"]
            ]
    assert all(r["url"].startswith("https://") for r in result["refs"])


def test_picture_and_narration_can_have_different_evidence():
    ep, index, store = inputs()
    story = screening.layout(index, store)
    assert story["shots"][0]["facts"] == ["exterior"]
    assert story["lines"][0]["facts"] == ["trade"]
    assert story["shots"][0]["note"] == store["shots"]["seconds"]["note"]
    assert story["shots"][1]["note"] == ep.sources["pictures"]["rounds"]["interpretation"]
    index["shots"]["seconds"]["picture"]["interpretation"] = "Changed research"
    with pytest.raises(ValueError, match="Review updated"):
        screening.layout(index, store)


def test_check_notes_before_build():
    ep, index, store = inputs()
    for bad in [
        dict(store, title=" "),
        dict(store, place=None),
        dict(store, epoch="Y"),
        dict(store, shots={}),
    ]:
        with pytest.raises(ValueError):
            screening.layout(index, bad)
    for value in [" ", 42, {}, dict(note="new", title="new")]:
        bad = deepcopy(store)
        bad["shots"]["seconds"] = value
        with pytest.raises(ValueError):
            screening.layout(index, bad)
    for section in ["shots", "lines"]:
        bad = deepcopy(index)
        row = next(iter(bad[section].values()))
        target = row.get("picture", row)
        target["claims"] = ["missing"]
        with pytest.raises(ValueError):
            screening.layout(bad, store)
    index["shots"]["seconds"].pop("picture")
    with pytest.raises(ValueError, match="visual interpretation"):
        screening.layout(index, store)


@pytest.mark.parametrize(
    "url",
    [
        "http://example.org",
        "javascript:alert(3)",
        "file:///tmp",
        "https:///test",
        "https://a:b@example.org",
        "https://@example.org",
        "https://example.org:abc",
        "https://example.org:123",
        "https://example.org:",
        "https://example.org/a\nb",
        'https://example.org/">',
        "https://example.org\\example",
        None,
    ],
)
def test_require_web_reference(url):
    with pytest.raises(ValueError):
        screening._link(url)


def test_escape_title_and_inert_json():
    title = "</title><script>alert(1)</script>@@FILM@@@@SCREENING@@"
    data = {"copy": {"title": title}, "text": "<b>&</b>\u2028caf\u00e9"}
    before, after = screening._page(data, {}, False)
    text = (before + after).decode()
    assert title not in text
    assert "@@FILM@@@@SCREENING@@ / Pika Studio</title>" in text
    body = text.split('<script id="data" type="application/json">')[1].split("</script>", 1)[0]
    assert "<" not in body and "&" not in body
    assert json.loads(body) == dict(data, standalone=False, strip={})
    assert "SIL OPEN FONT LICENSE" in text.upper()


def test_require_matching_parent_and_source(tmp_path, monkeypatch):
    ep, index, store = inputs("habakkuk@short")
    movie = tmp_path / "test.mp4"
    receipt = movie.with_suffix(".cut.json")
    movie.write_bytes(b"sample")
    source = index["inputs"]
    snap = dict(episode=ep.name, mode="captioned", sha256=digest(movie), size=[1080, 1920])
    monkeypatch.setattr(screening.retention, "snapshot", lambda p: snap)
    job = dict(
        mode="captioned",
        captions=True,
        graphics=True,
        variant=None,
        episode=ep.name,
        edit_sha256=fingerprint(ep.data),
        claims_sha256=source["source/claims.json"],
        episode_file_sha256=source["episode.json"],
        captions_sha256=source["edit/captions.json"],
        source_episode_file_sha256=source["parent/episode.json"],
    )
    write(receipt, dict(inputs=job))
    assert screening.snapshot(movie)["script"] == source
    for key in job:
        if key == "variant":
            continue
        bad = {**job, key: False if type(job[key]) is bool else "stale"}
        write(receipt, dict(inputs=bad))
        with pytest.raises(ValueError):
            screening.snapshot(movie)
    write(receipt, dict(inputs=job))
    snap["mode"] = "graphics-only"
    with pytest.raises(ValueError):
        screening.snapshot(movie)


def provide(tmp_path, monkeypatch):
    movie = tmp_path / "film.mp4"
    movie.write_bytes(bytes(range(256)) * (12 * 1024 + 11) + b"end")
    target = tmp_path / "out" / "notes.html"
    ep, index, store = inputs()
    data = {**screening.layout(index, store), "movie": digest(movie), "size": [1080, 1920]}
    monkeypatch.setattr(screening, "snapshot", lambda *_: data)
    monkeypatch.setattr(
        screening.retention, "pictures", lambda _movie, rows: {r["frame"]: str(r["frame"]) for r in rows}
    )
    return movie, target, data


@pytest.mark.parametrize("embedded", [True, False])
def test_embedding_across_a_base64_boundary(tmp_path, monkeypatch, embedded):
    movie, out, data = provide(tmp_path, monkeypatch)
    result = screening.export(movie, out, embed=embedded)
    assert result["sha256"] == digest(out)
    assert result["movie_sha256"] == digest(movie)
    page = out.read_text()
    video = page.split('<script id="video-data" type="text/plain">')[1].split("</script>", 1)[0]
    assert b64decode(video, validate=True) == (movie.read_bytes() if embedded else b"")
    with pytest.raises(ValueError, match="new HTML"):
        screening.export(movie, out, embed=embedded)


def test_reject_race_and_keep_destination_unpublished(tmp_path, monkeypatch):
    movie, out, data = provide(tmp_path, monkeypatch)
    movie.write_bytes(b"changed")
    with pytest.raises(ValueError, match="during embedding"):
        screening.export(movie, out, embed=True)
    assert not out.exists()
    sequence = iter([data, dict(data, notes="different text")])
    monkeypatch.setattr(screening, "snapshot", lambda *_: next(sequence))
    with pytest.raises(ValueError, match="during publication"):
        screening.export(movie, out)
    assert not list(out.parent.iterdir())


def test_sources_and_credits_follow_the_visible_edit():
    ep, index, store = inputs("habakkuk")
    source = ep.sources["archives"]["brooklyn"]
    block = screening.layout(index, store)
    assert source["credit"] not in block["copy"]["credit"]
    assert source["reference"] not in block["facts"]
    assert not any("80-G-2411" in r["locator"] for r in block["refs"])
    index["shots"]["brooklyn"] = dict(
        start=ep.total, end=ep.total + 24, kind="archive", picture=ep.sources["pictures"]["brooklyn"]
    )
    store["shots"]["brooklyn"] = "A convoy"
    with pytest.raises(ValueError, match="archival credit"):
        screening.layout(index, store)
    index["shots"]["brooklyn"]["archive"] = source
    full = screening.layout(index, store)
    assert len(full["refs"]) == len(block["refs"]) + 2
    assert source["credit"] in full["copy"]["credit"]
    assert "convoy_photo" in full["facts"]
