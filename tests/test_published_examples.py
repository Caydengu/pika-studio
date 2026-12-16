"""Stop stale worked examples from surviving an edit or a voice change."""

import json
import re
import soundfile as sf

from studio.project import ROOT, Episode, digest, read

DOCS = ROOT / "docs"


def test_local_reading_table_matches_recorded_takes():
    instructions = (DOCS / "LOCAL_VOICE.md").read_text(encoding="utf8")
    lines = [
        row for row in instructions.splitlines() if row.startswith("| [") and "voice/take.json" in row
    ]
    assert len(lines) >= 2
    seen = set()
    for row in lines:
        _, link, count, duration, flac, _ = [t.strip() for t in row.split("|")]
        name = re.search(r"\]\((.+?)\)", link).group(1)
        path = (DOCS / name).resolve()
        assert path.is_relative_to(ROOT / "episodes") and path.name == "take.json"
        voice = path.with_name("take.flac")
        metadata = read(path)
        info = sf.info(voice)
        assert info.samplerate == metadata["sample_rate"] == 24000 and info.channels == 1
        assert f"{info.frames:,}" == count and f"{info.duration:.2f}" == duration
        assert flac == "`" + digest(voice) + "`"
        seen.add(path.relative_to(ROOT).as_posix())
    assert {
        "episodes/habakkuk/edits/short/voice/take.json",
        "episodes/habakkuk/edits/feature/voice/take.json",
        "episodes/habakkuk/voice/take.json",
        "episodes/greenwich/voice/take.json",
    } <= seen


def test_director_table_and_excerpt_clock():
    ep = Episode("habakkuk")
    text = (DOCS / "DIRECTOR.md").read_text(encoding="utf8")
    events = ep.data["events"]
    table = text.split("| Event | Global frame |")[1].split("\n\n")[0].splitlines()[2:]
    assert len(table) >= 8
    for row in table:
        _, key, frame, location, seconds, sample, _ = [t.strip() for t in row.split("|")]
        f = events[key]
        shot = next(s for s in ep.shots if s.start <= f < s.end)
        assert int(frame) == f
        assert location == f"{shot.id} {ep.local(shot, f)}"
        assert seconds == f"{f / ep.fps:.4f}" and sample == f"{f * ep.sr // ep.fps:,}"
    start = ep.select("long")[0].start
    excerpt = text.split("**Second comparison**")[1].split("\n\n")[0]
    for mark in ("roof_top", "roof"):
        assert f"{(events[mark] - start) / ep.fps:.3f} seconds" in excerpt


def test_measurement_example_uses_the_active_anchors():
    ep = Episode("habakkuk")
    raw = (DOCS / "MEASUREMENT.md").read_text(encoding="utf8")
    samples = [json.loads(block) for block in re.findall(r"```json\n(.*?)\n```", raw, re.S)]
    graphic = samples[1]["measurements"][0]
    assert graphic in ep.data["measurements"]
    shot = next(s for s in ep.data["shots"] if s["id"] == graphic["shot"])
    for name in ("a", "b"):
        key = graphic[name]
        assert samples[0]["locators"][key] == shot["locators"][key]
    frames = [ep.data["events"][graphic[k]] for k in ("start", "full", "end")]
    assert shot["start"] <= frames[0] < frames[1] < frames[2] <= shot["end"]


def test_short_pilot_keeps_the_time_jump_underwater():
    ep = Episode("habakkuk@short")
    assert ep.total == 1080 and ep.fps == 24 and ep.mix_samples == 2160000
    cards = read(ep.home / "edit/captions.json")
    assert len(cards) == 27 and len(ep.shots) == 15
    assert [353, 402, "Wood pulp made it\nless brittle."] in cards
    dive = ep.select("wreck")[0].start
    assert next(start for start, _, s in cards if s == "Decades later,") == dive == 978
    assert ep.select("lake_end")[0].end == dive
    assert not any(a < dive and b > 949 for a, b, _ in cards)
    assert [s.id for s in ep.shots] == [s.id for s in ep.parent.shots]


def test_photo_edit_distinguishes_image_sources_and_preserves_pauses(tmp_path):
    from studio import holds, dialogue, titles
    from studio.project import label_schedule

    ep = Episode("habakkuk@feature", build_root=tmp_path)
    assert (ep.total, ep.fps, ep.mix_samples) == (1393, 24, 2786000)
    assert ep.total == sum(s.count for s in ep.shots)
    assert len(ep.shots) == 19
    timing = dialogue.lock(ep).with_suffix(".words.json")
    cues = titles.load(ep)
    assert len(cues) == 33
    report = holds.assess(ep, read(ep.home / "edit/holds.json"), read(timing), cues)
    assert [row["frame"] for row in report] == [514, 668, 948, 1393]
    assert [round(row["hold_frames"], 2) for row in report] == [3.56, 10.48, 32.76, 18.44]
    labels = label_schedule(ep)
    assert (118, 161, "1942 convoy photo") in labels
    assert (161, 207, "3D illustration") in labels
    assert (514, 668, "Proposal in 3D") in labels
    assert (770, 948, "Cooling test · cutaway") in labels
    assert next(c.start for c in cues if "survived" in c.text) == ep.select("summer")[0].start
    assert next(c.end for c in cues if "ice melted" in c.text) == ep.select("wreck")[0].start
    assert any("nearly 2,000" in c.text for c in cues)
    notes = (DOCS / "ALTERNATES.md").read_text(encoding="utf8")
    for ident in ("brooklyn", "afterspan", "reach", "linger"):
        shot = ep.select(ident)[0]
        first, last = shot.start, shot.end - 1
        assert (
            f"| `{ident}` | {first}–{last} | {ep.local(shot, first)}–{ep.local(shot, last)} |" in notes
        )


def test_release_edits_label_every_lifelike_illustration_and_identify_the_archive():
    from studio.project import label_schedule

    for name in ("habakkuk@feature", "habakkuk@short"):
        ep = Episode(name)
        windows = label_schedule(ep)
        for s in ep.shots:
            if s.kind == "illustration" and s.id not in {"gap", "reach"}:
                assert any(
                    a <= s.start and b >= s.end and label == "3D illustration" for a, b, label in windows
                ), s.id
            if s.kind == "archive":
                assert (s.start, s.end, "1942 convoy photo") in windows


def test_upload_copy_goes_with_the_history_in_each_cut():
    guide = (DOCS / "UPLOAD.md").read_text(encoding="utf8")
    handout = (ROOT / "episodes/habakkuk/art/upload.txt").read_text(encoding="utf8")
    text = re.findall(r"```text\n(.*?)\n```", guide, re.S)
    assert len(text) == 3
    main, short = handout.split("ALTERNATE FOR A 45-SECOND SLOT")
    assert text[0] in main and "80-G-2411" in main and "80-G-2411" not in short
    assert text[1] in short and text[2] in short and "p. 511" in text[2]
    assert "All other scenes are 3D" in main and "All scenes are 3D" in short
    for card in (main, short):
        assert "shape of the bend" in card and "artist’s interpretation" in card
        assert "synthetic narrator" in card and "Langley" in card
