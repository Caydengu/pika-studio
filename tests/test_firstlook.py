"""Offline opening tests keep one first impression separate from comparison."""

from base64 import b64decode
from hashlib import sha256
import json
import os
import shutil
import subprocess

import pytest

from studio import firstlook as look
from studio.project import digest, fingerprint, read, write


def proof(p, stop=24, raw=b"private", **settings):
    p.write_bytes(raw)
    frames = 48
    inputs = dict(
        episode="demo@short",
        source_episode="demo",
        episode_file_sha256=fingerprint("a"),
        source_episode_file_sha256=fingerprint("b"),
        shots=[
            dict(id=code, start=a, end=b, source_in=0, source_out=b - a, recipe_sha256=fingerprint(code))
            for code, a, b in [("cold", 0, stop), ("next", stop, frames)]
        ],
        fps=24,
        frames=frames,
        sample_rate=48000,
        size=[270, 480],
        scale=50,
        variant=None,
        mode="captioned",
        audio=dict(kind="house"),
        graphics=True,
        captions=True,
    )
    inputs.update(settings)
    cut = dict(
        schema=look.SCHEMA,
        inputs=inputs,
        png_sha256=[fingerprint(i) for i in range(frames)],
        movie_sha256=digest(p),
    )
    write(p.with_suffix(".cut.json"), cut | dict(receipt_sha256=fingerprint(cut)))
    write(
        p.with_suffix(".checks.json"),
        dict(
            fps=24,
            decoded_frames=frames,
            duration=2,
            rate=48000,
            samples_per_channel=96000,
            channels=2,
            width=270,
            height=480,
            scope="technical",
            kind="preview",
            release=None,
            delivery_verified=False,
            percentage=50,
            cut_receipt_sha256=None,
            bytes=len(raw),
            sha256=digest(p),
        ),
    )
    return p


@pytest.fixture
def films(tmp_path):
    return [
        proof(tmp_path / "red-first.mp4", raw=b"one"),
        proof(tmp_path / "teal-second.mp4", 30, b"two"),
    ]


@pytest.fixture
def clips(films, monkeypatch):
    monkeypatch.setattr(look, "excerpt", lambda movie, item, out: movie.read_bytes())
    return films


@pytest.fixture
def key(clips, tmp_path):
    return look.export(clips, "next", tmp_path / "trial")


def response(key, n=1, **fields):
    item = dict(
        schema=look.ANSWER,
        study=key["study"],
        response=f"{n:032x}",
        clip=sorted(key["clips"])[0],
        sound=True,
        interrupted=False,
        familiar=False,
        decision="continue",
        expectation="Where did it go?",
        rotation=1,
    )
    return item | fields


def test_opaque_viewer_with_separate_key(key, tmp_path, clips):
    view = tmp_path / "trial/first-look.html"
    html = view.read_text()
    data = json.loads(html.split('id="data">')[1].split("</script>")[0])
    assert data["study"] == key["study"]
    assert key == read(view.with_name("key.json")) and digest(view) == key["page"]
    assert sorted(q["stop"] for q in key["clips"].values()) == [24, 30]
    assert "connect-src 'none'" in html and "localStorage" not in html
    for movie in clips:
        assert movie.name not in html
    assert "demo@short" not in html and str(tmp_path) not in html
    assert len(data["clips"]) == 2
    for code, value in data["clips"].items():
        assert sha256(b64decode(value)).hexdigest() == code
    assert key["study"] == look.export(clips[::-1], "next", tmp_path / "other")["study"]
    with pytest.raises(ValueError, match="new folder"):
        look.export(clips, "next", view.parent)


def test_separate_exposure_and_sound_conditions(key):
    sample = [
        response(key),
        response(key, 2, familiar=True),
        response(key, 3, interrupted=True),
        response(key, 4, sound=False, decision="leave", rotation=None),
        response(key, 5, clip=sorted(key["clips"])[1], decision="unsure", rotation=4),
    ]
    rows = look.tally(key, sample)
    assert len(rows["all_answers"]) == 5
    assert [tuple(item["counts"].values()) for item in rows["first_uninterrupted"]] == [
        (1, 0, 0),
        (0, 0, 1),
        (0, 1, 0),
        (0, 0, 0),
    ]
    with pytest.raises(ValueError, match="twice"):
        look.tally(key, sample + [sample[2]])


@pytest.mark.parametrize(
    "change",
    [
        dict(sound=1),
        dict(familiar=None),
        dict(response="123"),
        dict(extra=True),
        dict(interrupted=[]),
        dict(expectation=" \n"),
        dict(expectation="x" * 601),
        dict(expectation="hello\0"),
        dict(rotation=True),
        dict(rotation=1000000),
        dict(rotation=2),
        dict(decision="yes"),
        dict(clip="d" * 64),
        dict(study="a" * 64),
    ],
)
def test_no_relaxed_answer_import(key, change):
    with pytest.raises(ValueError):
        look.tally(key, [response(key, **change)])


def test_mapping_and_question_change_reject_earlier_answers(key):
    row = response(key)
    key["clips"][row["clip"]]["file"] = "Changed.mp4"
    with pytest.raises(ValueError, match="private key"):
        look.tally(key, [row])
    key.pop("receipt_sha256")
    key["receipt_sha256"] = fingerprint(key)
    with pytest.raises(ValueError, match="private key"):
        look.tally(key, [row])
    key["study"] = look.bind(key["clips"], fingerprint("new question"))
    key["template"] = fingerprint("new question")
    key.pop("receipt_sha256")
    key["receipt_sha256"] = fingerprint(key)
    with pytest.raises(ValueError, match="another screening"):
        look.tally(key, [row])


def test_do_not_expose_incomplete_tests(films, tmp_path, monkeypatch):
    out = tmp_path / "trial"
    monkeypatch.setattr(look, "excerpt", lambda movie, item, out: b"same clip")
    with pytest.raises(ValueError, match="identical"):
        look.export(films, "next", out)
    assert not out.exists()

    def substitute(movie, item, out):
        answer = movie.read_bytes()
        if movie == films[1]:
            films[0].write_bytes(b"new")
        return answer

    monkeypatch.setattr(look, "excerpt", substitute)
    with pytest.raises(ValueError, match="Movie bytes"):
        look.export(films, "next", out)
    assert not out.exists()


def test_ineligible_sources(films, tmp_path):
    a, b = films
    for marker in ("missing", "cold"):
        with pytest.raises(ValueError, match="1 to 12"):
            look.source(a, marker)
    with pytest.raises(ValueError, match="distinct"):
        look.export([a, a], "next", tmp_path / "trial")
    with pytest.raises(ValueError, match="story"):
        look.export(
            [a, proof(b, raw=b"changed", source_episode_file_sha256=fingerprint("other"))],
            "next",
            tmp_path / "trial",
        )
    with pytest.raises(ValueError, match="captioned"):
        look.source(proof(b, mode="clean"), "next")
    with pytest.raises(ValueError, match="vertical"):
        look.source(proof(b, size=[279, 496]), "next")
    with pytest.raises(ValueError, match="1 to 12"):
        look.source(proof(b, stop=23), "next")


@pytest.mark.parametrize(
    "field,value",
    [
        ("samples_per_channel", 96001),
        ("decoded_frames", 47),
        ("percentage", 100),
        ("scope", "unknown"),
        ("kind", "master"),
        ("sha256", "d" * 64),
    ],
)
def test_technical_checks_match_the_cut(films, field, value):
    a = films[0]
    path = a.with_suffix(".checks.json")
    write(path, read(path) | {field: value})
    with pytest.raises(ValueError):
        look.source(a, "next")


def test_actual_opening_clock(tmp_path):
    if not all(shutil.which(os.getenv(cmd.upper(), cmd)) for cmd in ("ffmpeg", "ffprobe")):
        pytest.skip("needs local FFmpeg with FFprobe")
    source = tmp_path / "clock.mp4"
    subprocess.run(
        [
            look.executable("ffmpeg"),
            "-nostdin",
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            "testsrc2=s=270x480:r=24:d=2",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=330:sample_rate=48000:duration=2",
            "-codec:v",
            "libx264",
            "-threads:v",
            "2",
            "-c:a",
            "aac",
            "-ac",
            "2",
            str(source),
        ],
        check=True,
    )
    for frames in [25, 32]:
        dest = tmp_path / f"{frames}.mp4"
        assert (
            look.excerpt(source, dict(stop=frames, fps=24, rate=48000, width=270), dest)
            == dest.read_bytes()
        )


def test_last_included_shot_can_precede_different_material(tmp_path, clips):
    # Only one cut includes an archival insert after the common opening.
    b = clips[1]
    record = read(b.with_suffix(".cut.json"))
    record["inputs"]["shots"][1]["id"] = "archive"
    del record["receipt_sha256"]
    write(b.with_suffix(".cut.json"), record | {"receipt_sha256": fingerprint(record)})
    with pytest.raises(ValueError, match="1 to 12"):
        look.export(clips, "next", tmp_path / "wrong")
    accepted = look.export(clips, None, tmp_path / "right", through="cold")
    assert accepted["schema"] == look.THROUGH_KEY
    assert {(r["through"], r["before"], r["stop"]) for r in accepted["clips"].values()} == {
        ("cold", "next", 24),
        ("cold", "archive", 30),
    }
    assert len(look.tally(accepted, [response(accepted)])["all_answers"]) == 1
    first, second = list(accepted["clips"].values())
    with pytest.raises(ValueError, match="marker"):
        look.match([first, look.source(b, "archive")])
    with pytest.raises(ValueError, match="marker"):
        look.match([first, second | {"through": "different"}])
    private = (tmp_path / "right/first-look.html").read_text()
    assert '"through":' not in private and '"before":' not in private


@pytest.mark.parametrize(
    "before,through",
    [(None, None), ("next", "cold"), (None, "next"), (None, "bad name"), (None, "lost")],
)
def test_unambiguous_first_look_end_point(films, before, through):
    with pytest.raises(ValueError):
        look.source(films[0], before, through=through)


def test_old_key_cannot_hide_a_changed_boundary(tmp_path, clips):
    key = look.export(clips, None, tmp_path / "test", through="cold")
    key["schema"] = look.KEY
    del key["receipt_sha256"]
    key["receipt_sha256"] = fingerprint(key)
    with pytest.raises(ValueError, match="metadata"):
        look.check_key(key)
