"""Protect suspense in the audible delivery and the visible cut independently."""

from dataclasses import replace
from types import SimpleNamespace
import pytest

from studio.holds import assess
from studio.titles import Cue


@pytest.fixture
def scene():
    ep = SimpleNamespace(data={}, fps=24, total=96, shots=[SimpleNamespace(id="lake", start=48)])
    rules = [
        dict(
            before="what floated",
            shot="lake",
            answer="A 60-foot model",
            min_frames=8,
            max_frames=16,
            tolerance_frames=2,
        ),
        dict(before="model", min_frames=12, max_frames=21),
    ]
    words = [
        dict(word=t, start=a / 24, end=b / 24)
        for t, a, b in [
            ("What", 0, 10),
            ("floated?", 10, 36),
            ("A", 48, 51),
            ("sixty-foot", 51, 68),
            ("model.", 68, 80),
        ]
    ]
    cards = [Cue(0, 42, "What floated?"), Cue(48, 91, "A 60-foot\nmodel.")]
    return ep, rules, words, cards


def test_voice_and_captions_have_separate_clocks(scene):
    a, b = assess(*scene)
    assert (a["frame"], a["voice_end"], a["caption_end"], a["hold_frames"]) == (48, 36, 42, 12)
    assert a["voice_answer"] == a["caption_answer"] == 48
    assert b["frame"] == 96 and b["hold_frames"] == 16


@pytest.mark.parametrize(
    "change,error",
    [
        ("short", "picture waits"),
        ("long", "picture waits"),
        ("leak", "gives away"),
        ("bridge", "crosses"),
        ("late", "out of sync"),
        ("extra", "immediately before"),
        ("ambiguous", "one occurrence"),
        ("changed", "clocks disagree"),
        ("ending", "last spoken"),
        ("badshot", "shot in this edit"),
        ("typo", "specify"),
        ("float", "whole frames"),
        ("reversed", "reversed"),
        ("empty", "nonempty"),
        ("duplicate", "one per cut"),
    ],
)
def test_unreviewed_timing_changes(scene, change, error):
    ep, rules, w, c = scene
    if change == "short":
        w[1]["end"] = 41 / 24
    if change == "long":
        w[1]["end"] = 23 / 24
    if change == "leak":
        c[1] = replace(c[1], start=47)
    if change == "bridge":
        c[0] = replace(c[0], end=49)
    if change == "late":
        c[1] = replace(c[1], start=53)
    if change == "extra":
        rules[0]["answer"] = "model"
    if change == "ambiguous":
        w[1]["word"] = "What"
        c[0] = replace(c[0], text="What what")
        rules[0]["before"] = "what"
    if change == "changed":
        c[1] = replace(c[1], text="A 50-foot model.")
    if change == "ending":
        rules[1].update(before="sixty-foot", max_frames=30)
    if change == "badshot":
        rules[0]["shot"] = "photo"
    if change == "typo":
        rules[0]["min_frame"] = 2
    if change == "float":
        rules[0]["min_frames"] = True
    if change == "reversed":
        rules[0]["min_frames"] = 30
    if change == "empty":
        rules.clear()
    if change == "duplicate":
        rules.append(rules[-1])
    with pytest.raises(ValueError, match="(?i)" + error):
        assess(*scene)


def test_photograph_edition_waits_for_the_spoken_question(tmp_path):
    from studio import dialogue, titles
    from studio.project import Episode, read

    ep = Episode("habakkuk@feature", build_root=tmp_path)
    rules = read(ep.home / "edit/holds.json")
    path = dialogue.lock(ep)
    words = read(path.with_suffix(".words.json"))
    captions = titles.load(ep)
    checks = assess(ep, rules, words, captions)
    assert len(checks) == 4
    reveal = checks[0]
    assert reveal["frame"] == reveal["caption_end"] == reveal["caption_answer"] == 514
    assert 3.5 < reveal["hold_frames"] < 3.6
    # Recreate the alternate transition, where the plane crossed the cut
    # 11 frames earlier and "plan" finished 5 frames earlier.
    ep.shots = [replace(s, start=503) if s.id == "long" else s for s in ep.shots]
    words[51]["end"] -= 5 / ep.fps
    with pytest.raises(ValueError, match=r"picture waits -2\.44"):
        assess(ep, rules, words, captions)
