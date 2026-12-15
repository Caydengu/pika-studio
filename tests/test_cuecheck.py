from types import SimpleNamespace

import pytest

from studio.cuecheck import check_guards
from studio.project import Episode
from studio.titles import Cue


def edit(guards):
    shots = [
        SimpleNamespace(id=name, start=i * 10, end=i * 10 + 10)
        for i, name in enumerate(("ship", "lake", "desk"))
    ]
    return SimpleNamespace(data={"caption_guards": guards}, shots=shots)


def test_optional():
    check_guards(SimpleNamespace(data={}), [])


@pytest.mark.parametrize("start,end,leak", [(9, 20, "ship at [9,10)"), (10, 21, "desk at [20,21)")])
def test_one_frame_spill(start, end, leak):
    ep = edit({"lake": "lake"})
    check_guards(ep, [Cue(10, 20, "the lake")])
    with pytest.raises(ValueError) as exc:
        check_guards(ep, [Cue(start, end, "the lake")])
    assert leak in str(exc.value)


def test_middle_shot_even_when_both_ends_allowed():
    with pytest.raises(ValueError, match=r"lake at \[10,20\)"):
        check_guards(edit({"ice": ["ship", "desk"]}), [Cue(0, 30, "ice")])


def test_split_phrase_checks_every_cue_but_not_blank_frames():
    ep = edit({"what actually floated": ["ship", "desk"]})
    cues = [Cue(0, 10, "Here's what"), Cue(20, 30, "actually\nfloated.")]
    check_guards(ep, cues)
    with pytest.raises(ValueError, match=r"lake at \[10,11\)"):
        check_guards(ep, [Cue(0, 11, "Here's what"), cues[1]])
    with pytest.raises(ValueError, match=r"lake at \[19,20\)"):
        check_guards(ep, [cues[0], Cue(19, 30, "actually floated.")])


def test_words_preserve_accents_and_numbers():
    cue = Cue(10, 20, "Here’s CAFÉ’s\n2,000-foot model.")
    check_guards(edit({"HERE'S cafe\u0301's 2000 foot": "lake"}), [cue])
    for phrase in ("cafe's", "200", "modelled", "foot models"):
        with pytest.raises(ValueError, match="found 0"):
            check_guards(edit({phrase: "lake"}), [cue])


@pytest.mark.parametrize("guards", [None, [], {"!": "ship"}, {"ice": []}, {"ice": 3}, {"ice": [{}]}])
def test_bad_rules(guards):
    with pytest.raises(ValueError, match="caption_guards"):
        check_guards(edit(guards), [Cue(0, 10, "ice")])


def test_ambiguous_even_if_matches_overlap():
    with pytest.raises(ValueError, match="found 2"):
        check_guards(edit({"ice ice": "ship"}), [Cue(0, 10, "Ice ICE ice")])


@pytest.mark.parametrize("variant", [None, "wide"])
def test_explicit_variant_alternatives(variant):
    ep = Episode("habakkuk", variant)
    cue = Cue(0, 35, "Britain once planned to build")
    ep.data["caption_guards"] = {"Britain": ["threshold", "establish"]}
    check_guards(ep, [cue])
    ep.data["caption_guards"]["Britain"].append("typo")
    with pytest.raises(ValueError, match="unknown shot 'typo'"):
        check_guards(ep, [cue])
    ep.data["caption_guards"]["Britain"] = "threshold" if variant else "establish"
    with pytest.raises(ValueError, match="overlaps"):
        check_guards(ep, [cue])
