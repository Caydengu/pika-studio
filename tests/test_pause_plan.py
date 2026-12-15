"""Anchors are decisions. The planner only cuts silence around them."""

import numpy as np
import pytest
from studio.pause_plan import plan, export, touchups
from studio.project import Episode, read, digest

WORDS = [
    dict(word="At", start=0.12, end=0.3),
    dict(word="sea.", start=0.33, end=0.75),
    dict(word="At", start=1.27, end=1.42),
    dict(word="home.", start=1.46, end=1.81),
]
ANCHORS = [[1, "At", 0.2], [3, "At", 1.13]]


def propose(anchors=ANCHORS, duration=2.4, words=WORDS):
    voice = np.zeros(2000)
    voice[870:915] = 0.07
    return plan(voice, 1000, words, anchors, duration)


def test_handles_and_rides():
    a, b = propose()["edits"]
    assert a[:1] == [0.0]
    assert a[2] == 0.08
    assert 0.75 < a[1] <= b[0] < 1.27
    assert a[2] + a[1] <= b[2]
    assert b[1] == 2
    assert b[2] + 1.27 - b[0] == pytest.approx(1.13, abs=1e-6)
    left, right, db, ramp = propose()["breaths"][0]
    assert 0.75 < left < 0.9 < right < 1.27 and db < -6 and 0 < ramp < 0.05


@pytest.mark.parametrize(
    "anchors,reason",
    [
        ([], "anchor"),
        ([[1, "At", 0.0]], "leading"),
        ([[3, "At", 0.21]], "first"),
        ([[0, "At", 0.21]], "index"),
        ([[1, "sea.", 0.21]], "token"),
        ([*ANCHORS, [1, "At", 2.0]], "order"),
        ([[True, "At", 0.2]], "index"),
        ([[1, "At", 1], [3, "At", 0.51]], "order"),
        ([[1, "At", 0.2], [3, "At", 0.94]], "pause"),
        ([[1, "At", 0.2], [2, "sea.", 1.02]], "handles"),
        ([[1, "At", float("inf")]], "onset"),
    ],
)
def test_infeasible_move(anchors, reason):
    with pytest.raises(ValueError, match=reason):
        propose(anchors)


def test_tail_and_order():
    with pytest.raises(ValueError, match="overrun"):
        propose(duration=1.55)
    with pytest.raises(ValueError, match="word"):
        propose(words=WORDS[::-1])
    with pytest.raises(ValueError, match="mono"):
        plan(np.zeros((2000, 2)), 1000, WORDS, ANCHORS, 2.4)


def test_retained_head_and_single_clip():
    result = propose([[1, "At", 0.12], [3, "At", 1.27]])
    assert result["edits"] == [[0.0, 2.0, 0.0]]
    assert len(result["anchors"]) == 2
    assert result["anchors"][-1]["realized"] == 1.27


def test_pilot_rebuilds_inside_build_only(tmp_path):
    ep = Episode("habakkuk", build_root=tmp_path)
    path = ep.home / "voice"
    before = {p.name: digest(p) for p in path.iterdir() if p.is_file()}
    out = export(ep)
    assert tmp_path in out.parents
    report = read(out / "report.json")
    assert report["source"]["take.flac"] == before["take.flac"]
    assert len(report["anchors"]) == len(read(path / "anchors.json"))
    assert np.allclose(read(out / "edits.json"), read(path / "edits.json"), atol=2e-6, rtol=0)
    assert np.allclose(read(out / "breaths.json"), read(path / "breaths.json"), atol=0.02, rtol=0)
    assert before == {p.name: digest(p) for p in path.iterdir() if p.is_file()}


def test_standalone_punctuation_is_silent_and_keeps_dry_indexes():
    words = [
        dict(word="…", start=0, end=0),
        *WORDS[:2],
        dict(word="—", start=0.75, end=0.75),
        *WORDS[2:],
    ]
    result = propose([[2, "At", 0.2], [5, "At", 1.13]], words=words)
    assert [a["index"] for a in result["anchors"]] == [2, 5]
    assert result["edits"] == propose()["edits"]
    assert result["breaths"] == propose()["breaths"]
    with pytest.raises(ValueError, match="spoken"):
        propose([[2, "At", 0.2], [4, "—", 0.93]], words=words)
    with pytest.raises(ValueError, match="word"):
        propose([[2, "At", 0.2]], words=[*words, dict(word="end", start=1.9, end=1.9)])


def test_one_word_pair_can_replace_or_add_a_gain_move():
    instructions = [[2, "sea.", "At", 0.85, 1.2, -4, 0.04], [1, "At", "sea.", 0.3, 0.33, -2, 0.008]]
    result = touchups(np.zeros(2000), 1000, WORDS, propose()["breaths"], instructions)
    assert result == [instructions[1][3:], instructions[0][3:]]


@pytest.mark.parametrize(
    "bad",
    [
        None,
        [[1]],
        [[0, "At", "sea.", 0.3, 0.33, -2, 0.005]],
        [[2, "changed", "At", 0.93, 0.98, -2, 0.005]],
        [[2, "sea.", "At", 0.7, 0.9, -4, 0.01]],
        [[2, "sea.", "At", 0.93, 0.98, 3, 0.005]],
        [[2, "sea.", "At", 0.93, 0.98, -4, 0.08]],
        [[2, "sea.", "At", 0.93, 0.98, -4, 0.005]] * 2,
    ],
)
def test_catch_stale_or_unsafe_breath_notes(bad):
    with pytest.raises(ValueError):
        touchups(np.zeros(2000), 1000, WORDS, [], bad)


JOIN = [3, "sea.", "At", 0.81, 1.234]
TIGHT = [[1, "At", 0.2], [3, "At", 0.944]]


def test_a_close_join_needs_a_listened_handle_and_preserves_both_words():
    samples = np.zeros(2000)
    samples[705:755] = 0.2
    samples[1260:1380] = 0.25
    with pytest.raises(ValueError, match="pause"):
        plan(samples, 1000, WORDS, TIGHT, 2.4)
    result = plan(samples, 1000, WORDS, TIGHT, 2.4, joins=[JOIN])
    a, b = result["edits"]
    assert a == [0.0, 0.81, 0.08]
    assert b == [1.234, 2.0, 0.908]
    assert result["anchors"][-1]["realized"] == 0.944
    assert plan(samples, 1000, WORDS, ANCHORS, 2.4, joins=[]) == plan(samples, 1000, WORDS, ANCHORS, 2.4)


@pytest.mark.parametrize("idx", [799, 822, 967, 1200, 1245])
def test_even_a_short_transient_inside_or_near_a_join_rejects_it(idx):
    samples = np.zeros(2000)
    samples[idx] = 0.0021
    with pytest.raises(ValueError, match="crosses sound"):
        plan(samples, 1000, WORDS, TIGHT, 2.4, joins=[JOIN])


@pytest.mark.parametrize(
    "opts,pattern",
    [
        ([JOIN, JOIN], "anchor"),
        ([JOIN[:4]], "right index"),
        ([["3", *JOIN[1:]]], "anchor"),
        ([[1, *JOIN[1:]]], "anchor"),
        ([[4, *JOIN[1:]]], "anchor"),
        ([[3, "Sea.", "At", 0.81, 1.234]], "dry tokens"),
        ([[3, "sea.", "AT", 0.81, 1.234]], "dry tokens"),
        ([[3, "sea.", "At", 0.752, 1.234]], "handles"),
        ([[3, "sea.", "At", 0.81, 1.265]], "handles"),
        ([[3, "sea.", "At", float("inf"), 1.234]], "handles"),
        ([[3, "sea.", "At", 0.86, 1.234]], "overlap"),
        ({"value": JOIN}, "list"),
    ],
)
def test_tight_decisions_are_pair_specific(opts, pattern):
    with pytest.raises(ValueError, match=pattern):
        plan(np.zeros(2000), 1000, WORDS, TIGHT, 2.4, joins=opts)


@pytest.mark.parametrize("target", [0.90, 1.13])
def test_join_below_or_above_range(target):
    with pytest.raises(ValueError, match="short pause"):
        plan(np.zeros(2000), 1000, WORDS, [[1, "At", 0.2], [3, "At", target]], 2.4, joins=[JOIN])
