"""Reading estimates and measured pauses must stay on their own clocks."""

import json
import shutil

import pytest

from studio import project, read_budget, start
from studio.project import Episode, read, write


HATTERAS = project.ROOT / "examples/hatteras/brief.json"


@pytest.fixture
def draft(tmp_path, monkeypatch):
    (tmp_path / "episodes").mkdir()
    monkeypatch.setattr(project, "ROOT", tmp_path)
    start.create("coast", read(HATTERAS))
    return Episode("coast")


def test_draft_counts_spoken_dates_and_keeps_picture_clock(draft):
    result = read_budget.report(draft, read_seconds=39, pause_seconds=6)
    assert result["mode"] == "estimate"
    assert (result["display_words"], result["spoken_units"]) == (77, 82)
    assert result["reading_seconds"] == [39, 39]
    assert result["pause_seconds"] == 6
    assert result["warnings"] and "over" in result["warnings"][0].lower()
    assert result["seconds"] == 44 and result["shots"][-1]["end"] == 1056
    assert [c["seconds"] for c in result["candidates"]] == [60, 75, 90]
    assert result["candidates"][0]["available_seconds"] == 54
    assert result["candidates"][0]["capacity_units"] == [139, 166]
    assert not draft.build_root.exists()
    assert not (draft.home / "voice").exists()
    json.dumps(result, allow_nan=False)


def test_scenarios_expand_pronunciations_quantities_and_years(draft):
    draft.data["transcript"]["pronunciations"] = {"Quay": "kee-side"}
    draft.lines[0]["text"] = "In 1999, Quay had 2,000 60-foot ships …"
    del draft.lines[1:]
    result = read_budget.report(draft)
    # in / nineteen ninety nine / kee side / had / two thousand / sixty foot / ships
    assert result["spoken_units"] == 12
    assert result["lines"][0]["spoken_units"] == 12
    assert result["reading_seconds"] == [3, 5]  # Outward rounded estimate.
    assert result["pause_seconds"] == 8.8
    assert result["timing"]["stress_rates"] == [155, 185]
    assert result["timing"]["basis"] == "script"
    assert result["candidates"][0]["available_seconds"] == 48
    assert result["candidates"][-1]["available_seconds"] == 72


def test_draft_lines_keep_named_evidence_and_do_not_allocate_the_whole_read():
    doc = read(HATTERAS)
    result = read_budget.brief(doc, read_seconds=35, pause_seconds=6)
    lines = result["lines"]
    assert len(lines) == 8 and len(result["shots"]) == 7
    assert [r["id"] for r in lines] == [r["id"] for r in doc["narration"]]
    assert lines[1] == {
        "id": "site",
        "mode": "estimate",
        "claims": ["beach"],
        "references": ["shore", "move"],
        "display_words": 13,
        "spoken_units": 14,
        "estimate_seconds": [4, 6],
    }
    assert lines == read_budget.brief(doc)["lines"]
    assert sum(r["spoken_units"] for r in lines) == result["spoken_units"]
    assert sum(r["display_words"] for r in lines) == result["display_words"]


def test_aligned_line_spans_use_projected_nouns_and_include_the_reveal_gap():
    result = read_budget.report(Episode("habakkuk@breath"))
    lines = {r["id"]: r for r in result["lines"]}
    assert lines["fibres"] == {
        "id": "fibres",
        "mode": "aligned",
        "claims": ["proposal", "material"],
        "references": ["perutz", "museum", "langley"],
        "display_words": 11,
        "spoken_units": 12,
        "start_seconds": 17.9167,
        "end_seconds": 21.63,
    }
    assert lines["lake"]["start_seconds"] < 700 / 24 < lines["lake"]["end_seconds"]
    assert lines["end"]["end_seconds"] == 59.0233
    assert sum(r["spoken_units"] for r in lines.values()) == 138


def test_punctuation_only_line_has_neither_a_measured_nor_a_forecast_interval(draft):
    draft.lines[0]["text"] = "…"
    line = read_budget.report(draft)["lines"][0]
    assert line["mode"] == "no_speech"
    assert line["spoken_units"] == line["display_words"] == 0
    assert "estimate_seconds" not in line and "start_seconds" not in line


def test_claim_check_is_distinct_from_timing_even_one_frame_over_a_minute(draft):
    draft.total = 60 * draft.fps
    result = read_budget.report(draft)
    assert result["rights"]["over_one_minute"] is False
    assert result["rights"]["claims_checked"] is False
    assert result["warnings"] == []
    draft.total += 1
    result = read_budget.report(draft)
    assert result["rights"]["over_one_minute"] is True
    assert "manual" in result["rights"]["action"]
    assert result["warnings"] == []
    assert [r["over_one_minute"] for r in result["candidates"]] == [False, True, True]


def test_no_reading_room_or_rushed_read_always_warns(draft):
    report = read_budget.report(draft, pause_seconds=60)
    assert report["warnings"]
    assert report["candidates"][0]["required_units_per_minute"] is None
    assert report["candidates"][0]["capacity_units"] == [0, 0]
    assert read_budget.report(draft, read_seconds=14)["warnings"]
    draft.lines[0]["text"] = "This is dense. " * 60
    assert read_budget.report(draft)["warnings"]


def test_draft_that_fits_only_at_a_faster_pace_prompts_a_timed_read(draft):
    result = read_budget.report(draft, pause_seconds=14)
    assert result["current"]["room_seconds"] == [-2, 4]
    assert "faster" in result["warnings"][0].lower()
    assert read_budget.report(draft, read_seconds=29, pause_seconds=14)["warnings"] == []


def test_rounding_a_short_draft_does_not_create_an_apparent_overrun():
    result = read_budget.brief(read(project.ROOT / "examples/first/brief.json"))
    assert result["reading_seconds"] == [2, 4]
    assert result["current"]["available_seconds"] == 3.2
    # The slow scenario takes 8 * 60 / 155 = 3.10 s. Round the final difference only.
    assert result["current"]["room_seconds"] == [0, 1]
    assert result["warnings"] == []


def test_hidden_stale_voice_directory_cannot_become_an_estimate(draft):
    (draft.home / "voice").symlink_to("missing-take-folder")
    with pytest.raises(ValueError, match="voice"):
        read_budget.report(draft)


def test_new_brief_can_cross_one_minute_without_a_take(capsys, tmp_path):
    data = read(HATTERAS)
    extra = 75 * 24 - sum(s["frames"] for s in data["shots"])
    data["shots"][-1]["frames"] += extra
    path = tmp_path / "draft.json"
    write(path, data)
    read_budget.main(["--brief", str(path)])
    result = json.loads(capsys.readouterr().out)
    assert result["current"] == result["candidates"][1]
    assert result["rights"]["over_one_minute"] and not result["rights"]["claims_checked"]
    assert sum(s["frames"] for s in result["shots"]) == result["frames"] == 1800
    assert result["current"]["room_seconds"] == [28, 34]
    assert sorted(tmp_path.iterdir()) == [path]


@pytest.mark.parametrize("invalid", [float("inf"), float("nan"), -1, True, "25"])
def test_bad_scenario_values_fail_closed(draft, invalid):
    with pytest.raises(ValueError, match="read"):
        read_budget.report(draft, read_seconds=invalid)
    with pytest.raises(ValueError, match="pause"):
        read_budget.report(draft, pause_seconds=invalid)


def test_zero_pauses_are_allowed_but_a_nonempty_read_needs_time(draft):
    assert read_budget.report(draft, pause_seconds=0)["pause_seconds"] == 0
    with pytest.raises(ValueError, match="read"):
        read_budget.report(draft, read_seconds=0)
    draft.lines[0]["text"] = "…"
    del draft.lines[1:]
    with pytest.raises(ValueError, match="spoken"):
        read_budget.report(draft)


def test_approved_minute_uses_source_edits_without_a_build(tmp_path):
    ep = Episode("habakkuk@breath", build_root=tmp_path)
    result = read_budget.report(ep)
    assert result["mode"] == "aligned"
    assert result["display_words"] == 131 and result["spoken_units"] == 138
    assert result["reading_seconds"] == [45.86, 45.86]
    assert result["pause_seconds"] == 14.14
    assert json.dumps(result["current"]["room_seconds"]) == "[0.0, 0.0]"
    assert "provisional" in result["timing"]["rate_note"].lower()
    timing = result["timing"]
    assert timing["performance_tokens"] == 133
    assert timing["lead_seconds"] == 0.25 and timing["tail_seconds"] == 0.98
    assert timing["interior_pause_count"] == 16 and timing["interior_pause_seconds"] == 12.92
    assert timing["source_seconds"] == 60
    assert timing["audio_sha256"] == read(ep.home / "voice/transcript.json")["audio_sha256"]
    # Saved v2 holds receipt, calculated from dialogue.lock's complete word export.
    assert timing["words_sha256"] == "2cc0628bb9ca27ac946575e6baf3eabc54dde50afea5c6962bd9fb6b38e76f46"
    assert result["warnings"] == []
    assert len(result["shots"]) == 18 and result["shots"][8]["clips"] == ["long", "afterspan"]
    before, after = result["shots"][6:8]
    assert before["end"] == after["start"] == 487
    assert [before["word_starts"], after["word_starts"]] == [8, 5]  # "They" starts in the first.
    assert sum(shot["word_starts"] for shot in result["shots"]) == 133
    assert not ep.build_root.exists()
    json.dumps(result, allow_nan=False)


def test_same_take_retains_different_pauses_after_a_recut(tmp_path):
    old = Episode("habakkuk@feature", build_root=tmp_path)
    new = Episode("habakkuk@breath", build_root=tmp_path)
    words = new.path("audio/voice.words.json")
    write(words, [{"word": "stale"}])
    before, after = (read_budget.report(ep) for ep in (old, new))
    assert after["timing"]["audio_sha256"] == before["timing"]["audio_sha256"]
    assert after["timing"]["edits_sha256"] != before["timing"]["edits_sha256"]
    assert after["pause_seconds"] > before["pause_seconds"]
    assert read(words) == [{"word": "stale"}]


def test_crossing_word_is_context_for_a_cut_or_excerpt_only():
    out = read_budget.report(Episode("habakkuk@breath"))
    by_frame = {r["start"]: r.get("continued_word") for r in out["shots"]}
    assert {n: by_frame[n] for n in (54, 121, 185, 239, 487)} == {
        54: "aircraft",
        121: None,
        185: "some",
        239: "reach",
        487: "They",
    }
    assert by_frame[739] is None  # The displayed precision of the clock puts “on” at the cut.
    assert out["warnings"] == []


def test_exact_cut_onsets_use_the_precision_of_the_projected_word_clock():
    shots = {s["start"]: s for s in read_budget.report(Episode("habakkuk@feature"))["shots"]}
    # The “A” at 668/24 seconds is stored as 27.8333. It belongs to the new view.
    assert 628 not in shots and 1382 not in shots
    assert shots[514]["word_starts"] == 13 and shots[707]["word_starts"] == 12
    assert shots[668]["word_starts"] == 4 and shots[1267]["word_starts"] == 11
    assert "continued_word" not in shots[668] and "continued_word" not in shots[707]


@pytest.fixture
def take(tmp_path):
    ep = Episode("greenwich", build_root=tmp_path)
    shutil.copytree(ep.home / "voice", tmp_path / "voice")
    ep.home = tmp_path
    yield ep
    shutil.rmtree(tmp_path / "voice")


@pytest.mark.parametrize("field", ["read_seconds", "pause_seconds"])
def test_estimate_cannot_replace_a_reviewed_take(take, field):
    with pytest.raises(ValueError, match="estimate"):
        read_budget.report(take, **{field: 2})


def test_imported_take_still_needs_review_then_warns_on_overrun(take):
    edits = take.home / "voice/edits.json"
    write(edits, [[0, 15.12, 1.5]])
    report = read_budget.report(take)
    assert report["warnings"] and "over" in report["warnings"][0].lower()
    assert report["timing"]["overrun_seconds"] == 0.62
    (take.home / "voice/transcript.json").unlink()
    with pytest.raises(ValueError, match="transcript"):
        read_budget.report(take)


def test_stale_review_or_bisected_word_is_not_an_estimate(take):
    write(take.home / "voice/edits.json", [[0, 0.15, 0]])
    with pytest.raises(ValueError, match="word"):
        read_budget.report(take)
    take.lines[0]["text"] = "Edited after review."
    with pytest.raises(ValueError, match="mismatch"):
        read_budget.report(take)


def test_retained_tail_is_room_for_the_image_even_without_a_build(take):
    take.total += 5 * take.fps
    result = read_budget.report(take)
    assert result["timing"]["tail_seconds"] == 5.79
    assert result["reading_seconds"] == [12.8, 12.8]
    assert result["pause_seconds"] == 8.2
    assert result["timing"]["voice_region_end_seconds"] == 15.31
    assert result["timing"]["after_voice_region_seconds"] == 5.69


@pytest.mark.parametrize(
    "edits",
    [
        [],
        [[0, 16, 0]],
        [[0, 15.12, -1]],
        [[0, 8, 0], [8, 15.12, 7.75]],
        [[0, 15.12, 0], [0, 15.12, 15.12]],
        [[0, 15.12, True]],
        [[0, 15.12]],
    ],
)
def test_malformed_or_overlapping_pause_regions_fail(take, edits):
    write(take.home / "voice/edits.json", edits)
    with pytest.raises(ValueError):
        read_budget.report(take)


def test_empty_voice_folder_is_a_draft_but_a_partial_take_is_not(draft):
    voice = draft.home / "voice"
    voice.mkdir()
    assert read_budget.report(draft)["mode"] == "estimate"
    write(voice / "take.json", {})
    with pytest.raises(ValueError, match="transcript"):
        read_budget.report(draft)


def test_ambiguous_numbers_are_flagged_before_a_read(draft):
    draft.lines[0]["text"] = "The light returns after 7.5 seconds."
    assert any("spell out" in message.lower() for message in read_budget.report(draft)["warnings"])


def test_early_brief_cli_reads_planned_views_without_creating_an_episode(capsys, tmp_path, monkeypatch):
    monkeypatch.setattr(project, "ROOT", tmp_path)
    read_budget.main(["--brief", str(HATTERAS), "--read-seconds", "35", "--pause-seconds", "6"])
    result = json.loads(capsys.readouterr().out)
    assert result["mode"] == "estimate" and result["episode"] is None
    assert result["title"] == "The house got there first"
    assert result["current"]["room_seconds"] == [3, 3]
    assert result["spoken_units"] == 82
    assert [(s["clips"], s["start"], s["end"]) for s in result["shots"]][-1] == (["evening"], 960, 1056)
    assert "word_starts" not in result["shots"][0]
    assert not list(tmp_path.iterdir())


def test_in_memory_brief_matches_cli_and_keeps_inputs_unchanged(capsys):
    doc = read(HATTERAS)
    pristine = json.dumps(doc)
    compare = [("roller", "opening", "moving")]
    expected = read_budget.brief(doc, read_seconds=35, pause_seconds=6, compare=compare)
    read_budget.main(
        [
            "--brief",
            str(HATTERAS),
            "--read-seconds",
            "35",
            "--pause-seconds",
            "6",
            "--compare",
            *compare[0],
        ]
    )
    assert json.loads(capsys.readouterr().out) == expected
    assert expected["comparisons"][0]["status"] == "needs_alignment"
    assert json.dumps(doc) == pristine
    with pytest.raises(ValueError, match="brief"):
        read_budget.brief({})


def test_episode_cli_matches_python_and_rejects_invalid_uses(capsys):
    read_budget.main(["--episode", "greenwich"])
    result = json.loads(capsys.readouterr().out)
    assert result == read_budget.report(Episode("greenwich"))
    assert result["timing"]["interior_pause_count"] == 4
    assert result["reading_seconds"] == [12.8, 12.8]
    assert result["candidates"][0]["room_seconds"] == [44, 44]
    with pytest.raises(SystemExit, match="2"):
        read_budget.main(["--episode", "greenwich", "--pause-seconds", "10"])
    with pytest.raises(SystemExit, match="2"):
        read_budget.main(["--brief", str(HATTERAS), "--variant", "other"])


def test_compare_uses_an_explicit_line_and_word_instead_of_nearest_energy(capsys):
    read_budget.main(
        [
            "--episode",
            "habakkuk@breath",
            "--compare",
            "pipe",
            "end",
            "pipes",
            "--compare",
            "steel",
            "bill",
            "steel",
            "--compare",
            "name",
            "airfield",
            "Habakkuk",
            "--compare",
            "ice_break",
            "crack",
            "cracks",
            "--compare",
            "roof_top",
            "lake",
            "60-foot",
            "--compare",
            "photo",
            "gap",
            "1942",
        ]
    )
    result = json.loads(capsys.readouterr().out)
    pipe, steel, name, crack, model, year = result["comparisons"]
    assert result["warnings"] == []  # A deliberately early or late effect is an editorial choice.
    assert pipe["event_frame"] == 1367 and pipe["event_sample"] == 2734000
    assert pipe["word_seconds"] == 57.9183
    assert pipe["offset_ms"] == 960
    assert steel["status"] == "missing_word" and "offset_ms" not in steel
    assert name["offset_ms"] == 68.3 and crack["offset_ms"] == 6.7
    assert model["offset_ms"] == 145
    assert year["word_seconds"] == 5.6867


def test_compare_handles_repeated_words_and_missing_anchors():
    ep = Episode("habakkuk@breath")
    queries = [
        ("pipe", "end", "the"),
        ("pipe", "end", "the#2"),
        ("pipe", "end", "the#3"),
        ("pipe", "missing", "pipes"),
        ("missing", "end", "pipes"),
        ("pipe", "gap", "two"),  # A fragment of 1942 must not stand in for a word.
        ("pykrete", "fibres", "pykrete"),
    ]
    rows = read_budget.report(ep, compare=queries)["comparisons"]
    assert [r["status"] for r in rows] == [
        "ambiguous",
        "matched",
        "missing_word",
        "missing_line",
        "missing_event",
        "missing_word",
        "matched",
    ]
    assert rows[1]["offset_ms"] == 1450 and rows[-1]["offset_ms"] == -1041.7
    assert all("offset_ms" not in r for r in rows if r["status"] != "matched")
    with pytest.raises(ValueError, match="occurrence"):
        read_budget.report(ep, compare=[("pipe", "end", "pipes#0")])


def test_draft_has_no_measured_word_offsets(draft):
    draft_result = read_budget.report(draft, compare=[("roller", "opening", "moving")])
    assert draft_result["comparisons"][0]["status"] == "needs_alignment"


def test_moving_only_an_event_by_two_frames_changes_the_signed_offset():
    ep = Episode("greenwich")
    query = [("dial_stop", "rival", "1936"), ("watch", "rounds", "She")]
    before = read_budget.report(ep, compare=query)
    ep.data["events"]["dial_stop"] -= 2
    after = read_budget.report(ep, compare=query)
    assert before["timing"] == after["timing"]
    assert before["comparisons"][1] == after["comparisons"][1]
    assert after["comparisons"][0]["offset_ms"] - before["comparisons"][0]["offset_ms"] == pytest.approx(
        2000 / 24, abs=0.1
    )


def test_a_single_timed_compound_cannot_supply_a_second_onset():
    ep = Episode("greenwich")
    clock = read(ep.home / "voice/timings.json")
    line = next(line for line in ep.lines if line["id"] == "rival")
    line["text"] = line["text"].replace("1936", "nineteen thirty six")
    _, (row,) = read_budget._line_reports(ep, clock, [("dial_stop", "rival", "six")])
    assert row["status"] == "shared_token" and "word_seconds" not in row


def test_split_inside_one_timed_compound_yields_no_invented_line_interval():
    ep = Episode("greenwich")
    clock = read(ep.home / "voice/timings.json")
    original = ep.lines[3]
    ep.lines[3:4] = [
        dict(original, text="In nineteen thirty"),
        dict(original, id="city", text="six, London got a speaking clock."),
    ]
    lines, _ = read_budget._line_reports(ep, clock, [])
    for row in lines[3:5]:
        assert row["mode"] == "shared_token"
        assert "start_seconds" not in row and "end_seconds" not in row
    assert lines[-1]["mode"] == "aligned"


def test_numeric_cues_preserve_signs_currency_and_units():
    rows = read_budget.report(
        Episode("habakkuk@breath"),
        compare=[("photo", "gap", term) for term in ["$1942", "+1942", "1942°", "1942′", "1,942"]]
        + [
            ("roof_top", "lake", "-60-foot"),
            ("roof_top", "lake", "60-foot."),
        ],
    )["comparisons"]
    assert [r["status"] for r in rows] == ["missing_word"] * 4 + ["matched", "missing_word", "matched"]
    assert all("offset_ms" not in r for r in rows if r["status"] != "matched")
