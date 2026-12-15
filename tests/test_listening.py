"""Pronunciation review excerpts keep the middle of each spoken word intact."""

import base64
from hashlib import sha256
from io import BytesIO
import json

import numpy as np
import pytest
import soundfile as sf

from studio import listening as ear
from studio.project import digest, read, write


def rec(tmp_path, name, volume=0.3, tone=217):
    dst = tmp_path / name
    dst.mkdir()
    sr = 24000
    signal = volume * np.sin(np.arange(sr * 4) * 2 * np.pi * tone / sr)
    signal[4000] = 0.9
    sf.write(dst / "take.flac", signal, sr)
    words = ["Habakuk’s", "divers", "saw", "pie-crete.", "Divers."]
    limits = [(0, 0.44), (0.48, 1.07), (1.1, 1.35), (1.5, 2.1), (3.65, 4)]
    write(dst / "take.json", dict(text=" ".join(words), seconds=4, sample_rate=sr, instruct="PRIVATE"))
    write(dst / "timings.json", [dict(word=w, start=a, end=b) for w, (a, b) in zip(words, limits)])
    return dst


def unpack(c):
    data = base64.b64decode(c["wav"].split(",")[-1])
    assert sha256(data).hexdigest() == c["sha256"]
    return sf.read(BytesIO(data))


def test_spellings_repetition_punctuation_and_context(tmp_path):
    root = rec(tmp_path, "voice")
    record = ear.compile_test([("Quiet", root)], ["Habakkuk=Habakuk,Habakuk's", "pykrete", "divers#2"])
    a, b, c = record["takes"][0]["clips"]
    assert [v["word_index"] for v in [a, b, c]] == [1, 4, 5]
    assert a["clip_samples"] == [0, round(1.44 * 24000)]
    assert b["clip_samples"] == [12000, 74400]
    assert c["clip_samples"] == [63600, 96000]
    assert len(b["wave"]) == 120
    x, sr = sf.read(root / "take.flac")
    level = ear.gain(record["takes"][0]["gain_db"])
    for clip in [a, b, c]:
        audio, rate = unpack(clip)
        assert rate == sr
        lo, hi = clip["clip_samples"]
        m, n = clip["focus_samples"]
        assert len(audio) == hi - lo
        np.testing.assert_allclose(audio[m - lo : n - lo], level * x[m:n], atol=6e-5)


def test_level_match_backoff_reproducibility_and_no_prompt_or_path_leak(tmp_path):
    a, b = rec(tmp_path, "supersecret-a"), rec(tmp_path, "hidden-b", 0.038, 317)
    samples = [("Long", a), ("Short", b)]
    target = tmp_path / "screen.html"
    key = ear.export(samples, ["divers", "pykrete"], target, "review")
    assert key == ear.compile_test(samples[::-1], ["divers", "pykrete"], "review")["key"]
    page = target.read_text()
    assert str(tmp_path) not in page and "PRIVATE" not in page and "supersecret" not in page
    data = json.loads(page.split('id="test">')[1].split("</script>")[0])
    assert data["key"] == key
    assert len(set(t["lufs"] for t in data["takes"])) == 1
    assert data["takes"][0]["lufs"] < -18.5
    for take in data["takes"]:
        for clip in take["clips"]:
            audio, _ = unpack(clip)
            assert ear.true_peak(audio) < -1.49
    with pytest.raises(ValueError, match="new HTML"):
        ear.export(samples, ["divers"], target)


@pytest.mark.parametrize(
    "term", ["divers#3", "divers#-1", "divers=,", "divers#0", "<script>", "two words", "unheard", ""]
)
def test_bad_terms_cannot_masquerade_as_words(tmp_path, term):
    with pytest.raises(ValueError):
        ear.compile_test([("One", rec(tmp_path, "voice"))], [term])


def test_wrong_timing_and_duplicate_records(tmp_path):
    p = rec(tmp_path, "voice")
    with pytest.raises(ValueError, match="different take"):
        ear.compile_test([("A", p), ("B", p)], ["divers"])
    with pytest.raises(ValueError, match="short take"):
        ear.compile_test([("</script>", p)], ["divers"])
    with pytest.raises(ValueError, match="once"):
        ear.compile_test([("A", p)], ["divers", "Divers#1"])
    clock = read(p / "timings.json")
    clock[2]["start"] = 0.4
    write(p / "timings.json", clock)
    with pytest.raises(ValueError, match="in order"):
        ear.compile_test([("A", p)], ["divers"])


def test_checked_input_is_read_only_and_must_match(tmp_path):
    p = rec(tmp_path, "voice")
    receipt = {
        key + "_sha256": digest(p / file)
        for key, file in [("audio", "take.flac"), ("metadata", "take.json"), ("timings", "timings.json")]
    }
    write(p / "transcript.json", receipt)
    ticket = digest(p / "transcript.json")
    ear.compile_test([("One", p)], ["divers"])
    words = read(p / "timings.json")
    words[-1]["end"] = 3.9
    write(p / "timings.json", words)
    with pytest.raises(ValueError, match="changed after"):
        ear.compile_test([("One", p)], ["divers"])
    assert ticket == digest(p / "transcript.json")
