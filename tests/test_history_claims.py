"""Rehearse meaningful punctuation, multi-line cards and unresolved time ranges."""

import pytest

from studio import evidence, history, history_room, project, start
from studio.project import Episode, ROOT, read, write
from studio.titles import Cue


@pytest.mark.parametrize(
    "said,display",
    [
        ("At .5 seconds.", "At 5 seconds."),
        ("A 6' rail.", 'A 6" rail.'),
        ("A 6′ rail.", "A 6″ rail."),
        ("A 6′3″ rail.", "A 6′3′ rail."),
        ("It cost $.50.", "It cost $50."),
        ("Just 10% survived.", "Just 10 survived."),
        ("Just 10 survived.", "Just 10% survived."),
        ("It cost £10.", "It cost $10."),
        ("Down to −20.", "Down to +20."),
        ("10% grew by 10.", "10 grew by 10%."),
        ("It measured 10°.", "It measured 10."),
        ("Between 10–20.", "Between 10/20."),
        ("Just 10 per 1,000.", "Just 10% per 1000."),
    ],
)
def test_changed_meaning_in_a_caption_is_a_hard_stop(said, display):
    with pytest.raises(ValueError, match="numeric"):
        evidence.link_cards([dict(id="a", text=said)], [Cue(0, 20, display)])


@pytest.mark.parametrize(
    "said,display",
    [
        ('A 6" rail.', "A 6″ rail."),
        ("A 6'3\" rail.", "A 6′3″ rail."),
        ("It cost £1,000.", "It cost £ 1000."),
        ("The 60-foot model.", "The 60 foot model."),
        ("It was −20°.", "It was -20 °."),
        ("Just 10%.", "Just 10 %."),
        ("It was 10–20%.", "It was 10-20%."),
    ],
)
def test_number_typography_can_change(said, display):
    assert evidence.link_cards([dict(id="a", text=said)], [Cue(0, 20, display)]) == {"a": [1]}


def test_crossing_retains_both_owners_and_their_individual_claim_sets():
    idx = dict(
        fps=24,
        cards={"1": dict(start=0, end=96, text="One fell. One rose.")},
        shots={"before": dict(picture=dict(claims=["a"])), "after": dict(picture=dict(claims=["b"]))},
        lines={"earlier": dict(cards=["1"], claims=["a"]), "later": dict(cards=["1"], claims=["b"])},
    )
    changes = history.boundaries(
        idx,
        [{"start": 0, "clips": ["before"]}, {"start": 48, "clips": ["after"]}],
        [],
        timed=True,
        aligned=False,
    )
    note = changes["changes"][0]["caption"]
    assert note["overlap"] == "both"
    assert note["by_line"] == {"earlier": "outgoing_only", "later": "incoming_only"}
    assert history.needs_review(note)
    text = history_room._crossing(note)
    assert 'class="risk"' in text and "earlier" in text and "later" in text and "Both views" not in text


def test_shared_voice_token_is_disclosed_in_the_room():
    data = read(ROOT / "research/audit/pilot.json")
    data["boundaries"].update(spoken_lines_crossing=0, unplaced_lines=["day", "year"])
    page = history_room.page(data)
    assert "2 unplaced" in page and "day, year" in page and "0 placed lines" in page


@pytest.mark.parametrize(
    "bad", [dict(basis="   "), dict(basis=True), dict(sources="a"), dict(sources={"a": True})]
)
def test_bad_claim_list_cannot_crash_the_saved_story(tmp_path, monkeypatch, bad):
    (tmp_path / "episodes").mkdir()
    monkeypatch.setattr(project, "ROOT", tmp_path)
    start.create("case", read(ROOT / "examples/first/brief.json"))
    ep = Episode("case")
    data = read(ep.claims_path)
    data["references"]["a"] = data["references"]["record"]
    data["claims"]["fact"].update(bad)
    write(ep.claims_path, data)
    with pytest.raises(ValueError):
        evidence.build(Episode("case"), story=True)


def test_shorter_alternate_has_the_same_continuous_moves():
    report = history.report(Episode("habakkuk@feature"))
    assert report["views"]["distinct_shots"] == 18 and report["views"]["shortest_frames"] == 39
    changes = {c["frame"] for c in report["boundaries"]["changes"]}
    assert 455 in changes and 628 not in changes and 1382 not in changes


def test_archival_intervals_include_leads_and_cards_inside_the_photograph():
    doc = history.report(Episode("habakkuk@breath"))
    (item,) = doc["archives"]
    spans = item["context"]
    assert [r["card"] for r in spans["cards"]] == [4, 5]
    last = spans["cards"][-1]
    assert last["start"] == 180 and last["end"] == 185
    assert last["outside_picture"] == {"gap": ["distance"]}
    assert last["text"].split() == ["some", "Atlantic", "convoys"]
    assert spans["lines"] == [
        dict(line="gap", outside_picture=["distance"], start_seconds=5.5417, end_seconds=7.7083)
    ]
    assert any("brooklyn" in q and "archive" in q and "gap" in q for q in doc["questions"])
    html = history_room.page(doc)
    assert "F180–184" in html and "5 frames" in html and "distance" in html


def test_archive_audit_keeps_each_lines_claims_and_clips_intersections():
    idx = dict(
        fps=25,
        shots={"photo": dict(start=25, end=75, picture=dict(claims=["x"]))},
        cards={
            "1": dict(start=5, end=25, text="lead"),
            "2": dict(start=25, end=26, text="here"),
            "3": dict(start=50, end=100, text="there"),
            "4": dict(start=100, end=120, text="later"),
        },
        lines={
            "old": dict(cards=["1"], claims=["other"]),
            "both": dict(cards=["2", "3"], claims=["x", "new"]),
            "yes": dict(cards=["3"], claims=["x"]),
            "after": dict(cards=["4"], claims=["new"]),
        },
    )
    lines = [
        dict(id="old", mode="aligned", start_seconds=0, end_seconds=1),
        dict(id="both", mode="aligned", start_seconds=1, end_seconds=2),
        dict(id="yes", mode="shared_token"),
        dict(id="after", mode="aligned", start_seconds=3, end_seconds=4),
    ]
    out = history.archive_context(idx, "photo", lines)
    assert [r["card"] for r in out["cards"]] == [2, 3]
    assert out["cards"][1]["outside_picture"] == {"both": ["new"]}
    assert out["cards"][1]["lines"] == ["both", "yes"]
    assert out["cards"][1]["end"] == 75
    assert out["lines"] == [dict(line="both", start_seconds=1, end_seconds=2, outside_picture=["new"])]
    idx["shots"]["photo"]["picture"]["claims"].append("new")
    valid = history.archive_context(idx, "photo", lines)
    assert all(not row["outside_picture"] for group in valid.values() for row in group)
