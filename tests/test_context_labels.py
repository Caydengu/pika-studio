"""The first picture of a different evidentiary status should say so."""

import pytest
from studio.graphics import label_schedule
from studio.project import Episode


@pytest.mark.parametrize("version", [None, "wide"])
def test_changing_look_preserves_context(version):
    ep = Episode("habakkuk", version)
    assert label_schedule(ep) == [
        (0, 121, "Proposed design"),
        (584, 626, "Proposed design"),
        (698, 800, "Reconstruction"),
        (800, 978, "Illustrative cutaway"),
        (978, 1030, "Reconstruction"),
        (1188, 1368, "Reconstruction"),
    ]


@pytest.mark.parametrize(
    "change", ["missing", "wrong", "straddle", "late", "short", "duplicate", "typo", "bad-type"]
)
def test_no_unmarked_transition_or_mistaken_image_source(change):
    ep = Episode("habakkuk")
    cues = ep.data["editorial_labels"]
    if change == "missing":
        cues.pop(2)
    if change == "wrong":
        cues[2]["text"] = "Proposed design"
    if change == "straddle":
        cues[1]["stop"] = ep.data["events"]["roof_top"] + 1
        cues[2]["first"] = cues[1]["stop"]
    if change == "late":
        cues[2]["first"] = "roof"
    if change == "short":
        cues[1]["stop"] = ep.data["events"]["runway"] + ep.fps - 1
    if change == "duplicate":
        ep.data["context_rules"]["reconstruction"] = "Proposed design"
    if change == "typo":
        ep.data["context_rules"]["recon"] = "R"
    if change == "bad-type":
        ep.data["context_rules"]["proposal"] = []
    with pytest.raises(ValueError):
        ep.validate()


def test_optional_for_an_episode_without_context_labels():
    ep = Episode("habakkuk")
    ep.data.pop("context_rules")
    ep.data.pop("editorial_labels")
    ep.validate()
    assert label_schedule(ep) == []


def test_cutaway_stays_identified_at_both_scales():
    ep = Episode("habakkuk")
    marks = ep.data["events"]
    windows = label_schedule(ep)
    for frame in (marks["section"], marks["cooling"], marks["duct"], marks["summer"] - 1):
        assert [t for first, stop, t in windows if first <= frame < stop] == ["Illustrative cutaway"]
    for frame in (marks["section"] - 1, marks["summer"]):
        assert [t for first, stop, t in windows if first <= frame < stop] == ["Reconstruction"]
