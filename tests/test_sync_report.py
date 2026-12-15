"""Editorial sync measurements and their input boundaries."""

from dataclasses import asdict
from pathlib import Path
import re
from urllib.parse import unquote

import numpy as np
import pytest
import soundfile as sf

from studio import dialogue, project, provenance, renderer, sync_report as sync
from studio.project import Episode, Shot, digest, ff, read, write
from studio.scriptcheck import record_transcript
from studio.sound import mix_inputs


@pytest.fixture
def ep(tmp_path, monkeypatch):
    monkeypatch.setattr(project, "ROOT", tmp_path)
    monkeypatch.setattr(renderer, "ROOT", tmp_path)
    home = tmp_path / "episodes/test"
    scenes = home / "scenes"
    scenes.mkdir(parents=True)
    (scenes / "board.py").write_text("# fixture")
    monkeypatch.setattr(renderer, "DRIVER", scenes / "board.py")
    shots = [
        Shot("sea", "board", 0, 12, "See <ice> & sea", "proposal", []),
        Shot("lake", "board", 12, 24, "Watch the model", "reconstruction", []),
    ]
    write(
        home / "episode.json",
        dict(
            title="A <film> & B",
            fps=24,
            frames=24,
            size=[108, 192],
            audio_rate=48000,
            events=dict(final=23, opening=0, lake=12, roof=12),
            narration=[dict(id="line", text="The pipes", claims=["model"])],
            shots=[asdict(s) for s in shots],
            mix=dict(foley=[-22, 5]),
            variants=dict(wide={"lake": {"id": "pool"}}),
        ),
    )
    write(
        home / "source/claims.json",
        dict(
            claims=dict(model=dict(basis="Fixture", sources=["ref"])),
            references=dict(ref=dict(url="https://example.org", locator="Opening")),
        ),
    )
    (home / "edit").mkdir()
    (home / "edit/foley.py").write_text("# fixture")
    episode = Episode("test")
    source = home / "voice"
    write(source / "take.json", dict(text="The pipes", language="English", sample_rate=48000, seconds=1))
    write(
        source / "timings.json",
        [dict(word="The", start=0.15, end=0.24), dict(word="pipes", start=0.49, end=0.65)],
    )
    write(source / "edits.json", [[0.1, 0.9, 0.15]])
    sf.write(source / "take.flac", np.sin(np.arange(48000) * 0.1) * 0.1, 48000)
    record_transcript(episode)
    dialogue.lock(episode)
    foley = np.zeros((48000, 2))
    foley[22080:22320, 1] = 0.4
    folder = episode.path("audio")
    sf.write(folder / "foley.wav", foley, 48000, subtype="FLOAT")
    sf.write(folder / "master.wav", foley, 48000, subtype="PCM_24")
    write(
        folder / "master.json",
        dict(inputs=mix_inputs(episode), hashes={p.name: digest(p) for p in folder.glob("*.wav")}),
    )
    return episode


def test_aliases_clock_edges_and_silence(ep, tmp_path):
    words, voice, foley = sync._audio(ep, tmp_path / "scratch")
    rows = sync.measure(ep, words, voice, foley)
    assert [r["frame"] for r in rows] == [0, 12, 23]
    first, mid, last = rows
    assert first["start"] is None and first["peak"] is None
    assert first["voice"][:25] == [None] * 25
    assert mid["events"] == ["lake", "roof"] and mid["cut"] == "lake"
    assert (mid["shot"], mid["local"], mid["sample"]) == ("lake", 1, 24000)
    assert mid["start"] == 40 and mid["peak"] == -40
    assert last["peak"] is None and last["start"] is None and last["local"] == 12
    assert last["voice"][-1] is None
    assert sync._time(24 * 3661 + 4, 24) == "01:01:01:04"
    ep.sr = 44100
    with pytest.raises(ValueError, match="integer number"):
        sync.measure(ep, words, voice, foley)


def test_printable_offline_variant_and_unchanged_inputs(ep):
    def snapshot():
        return {p.name: (digest(p), p.stat().st_mtime_ns) for p in ep.path("audio").iterdir()}

    before = snapshot()
    wide = Episode("test", "wide")
    out = sync.generate(wide)
    assert out == ep.path("sync-wide.html")
    html = out.read_text()
    assert html.count("<article ") == 3 and html.count("<svg ") == 3
    assert "Cut to pool" in html and "<code>lake</code><code>roof</code>" in html
    assert "A &lt;film&gt; &amp; B" in html and "See &lt;ice&gt; &amp; sea" in html
    assert "Below −60 dBFS" in html and "No aligned start" in html
    assert "−40.0 ms" in html and "+40.0 ms" in html
    assert "@media print" in html and ".mp4" not in html and "<script" not in html
    assert digest(ep.path("audio/foley.wav")) in html
    with pytest.raises(ValueError, match="outside the audio"):
        sync.generate(ep, ep.path("audio/review.html"))
    assert before == snapshot()


@pytest.mark.parametrize(
    "case", ["missing", "foley", "rate", "master", "words", "voice", "source", "receipt"]
)
def test_stale_inputs_fail_without_publishing(ep, case):
    audio = ep.path("audio")
    if case == "missing":
        (audio / "foley.wav").unlink()
    if case == "foley":
        (audio / "foley.wav").write_bytes(b"stale")
    if case == "rate":
        sf.write(audio / "foley.wav", np.zeros((44100, 2)), 44100)
        receipt = read(audio / "master.json")
        receipt["hashes"]["foley.wav"] = digest(audio / "foley.wav")
        write(audio / "master.json", receipt)
    if case == "master":
        with (audio / "master.wav").open("ab") as sink:
            sink.write(b"stale")
    if case == "words":
        words = read(audio / "voice.words.json")
        words[1]["start"] += 0.02
        write(audio / "voice.words.json", words)
    if case == "voice":
        sf.write(audio / "voice.flac", np.zeros(48000), 48000)
    if case == "source":
        write(ep.home / "voice/edits.json", [[0.1, 0.9, 0.16]])
    if case == "receipt":
        (audio / "master.json").unlink()
    with pytest.raises(ValueError):
        sync.generate(ep)
    assert not ep.path("sync.html").exists()


def test_real_moment_counts():
    base = sync.events.moments(Episode("habakkuk"))
    assert len(base) == 30
    assert sum(len(v["events"]) + int(v["cut"] is not None) for v in base.values()) == 45
    assert base[99] == dict(cut=None, events=["ice_word", "crest"])
    assert base[121] == dict(cut="convoy", events=["convoy"])
    assert base[737] == dict(cut="lake", events=["roof"])


def test_fresh_excerpts_and_bad_cut(ep, tmp_path):
    try:
        project.executable("ffmpeg")
    except FileNotFoundError:
        pytest.skip("Requires FFmpeg")
    temp = tmp_path / "in.mp4"
    movie = tmp_path / "Cut #1.mp4"
    ff(
        "-f",
        "lavfi",
        "-i",
        "color=c=gray:s=108x192:r=24:d=1",
        "-i",
        ep.path("audio/master.wav"),
        "-c:v",
        "libx264",
        "-c:a",
        "aac",
        temp,
    )
    inputs = provenance.cut_inputs(
        ep, ep.shots, "clean", 100, None, False, 16, provenance.audio_input(ep)
    )
    provenance.publish(movie, temp, inputs, ["0" * 64] * ep.total, {})
    stale = ep.path("windows", movie.stem, "index.json")
    write(stale, [dict(movie="../unrelated.mp4")])
    out = tmp_path / "A & B #1.html"
    sync.generate(ep, out, movie)
    links = re.findall(r'class="clip" href="([^"]+)"', out.read_text())
    assert len(links) == 3
    for link in links:
        path = Path(unquote(link))
        assert not path.is_absolute() and ".." not in path.parts
        assert "%23" in link and "%26" in link and (out.parent / path).stat().st_size > 0
    assert read(stale) == [dict(movie="../unrelated.mp4")]
    with pytest.raises(ValueError, match="current full cut"):
        sync.generate(Episode("test", "wide"), tmp_path / "other.html", movie)
    with movie.open("ab") as sink:
        sink.write(b"changed")
    with pytest.raises(ValueError, match="Movie bytes"):
        sync.generate(ep, tmp_path / "other.html", movie)
    assert not (tmp_path / "other.html").exists()


def test_word_window_and_shift(ep):
    silent = np.zeros((ep.mix_samples, 2))

    def middle(words):
        return sync.measure(ep, words, silent, silent)[1]

    words = [dict(word="a", start=0.375, end=0.45), dict(word="b", start=0.675, end=0.7)]
    assert middle(words)["start"] == -125
    assert middle(words[1:])["index"] is None
    a = [dict(word="pipes", start=0.25, end=0.3), dict(word="pipes", start=0.51, end=0.55)]
    assert middle(a)["index"] == 1
    old = middle(a)["start"]
    a[1].update(start=0.51 + 2 / 24, end=0.55 + 2 / 24)
    assert middle(a)["start"] - old == pytest.approx(83.3333)
    assert middle(a[:1])["index"] is None
    ongoing = [dict(word="<sea>", start=0.24, end=0.7)]
    card = sync._card(middle(ongoing), ongoing, 24, None)
    assert "Already in <mark>&lt;sea&gt;</mark>" in card


def test_reject_changes_during_analysis(ep, monkeypatch):
    original = sync.measure

    def mutate(*args):
        rows = original(*args)
        write(ep.path("audio/voice.words.json"), [])
        return rows

    monkeypatch.setattr(sync, "measure", mutate)
    with pytest.raises(ValueError, match="Inputs changed"):
        sync.generate(ep)
    assert not ep.path("sync.html").exists()


def test_voice_alone_without_named_events_or_edits_ignores_orphaned_foley(ep):
    data = read(ep.home / "episode.json")
    data.pop("variants")
    data.pop("events")
    data["mix"] = {}
    write(ep.home / "episode.json", data)
    with pytest.raises(ValueError, match="Unknown edit"):
        Episode("test", "wide")
    new = Episode("test")
    receipt = read(ep.path("audio/master.json"))
    receipt["inputs"] = mix_inputs(new)
    receipt["hashes"].pop("foley.wav")
    write(ep.path("audio/master.json"), receipt)
    ep.path("audio/foley.wav").write_bytes(b"orphan")
    page = sync.generate(new).read_text()
    assert "Foley" not in page and "foley.wav" not in page
    assert "Cut to lake" in page and "Edited voice" in page and "+40.0 ms" in page
    assert 'viewBox="0 0 620 92"' in page
    assert page.count("<svg ") == 1
    data["events"] = {"end": 24}
    write(ep.home / "episode.json", data)
    with pytest.raises(ValueError, match="Out-of-range"):
        Episode("test")
