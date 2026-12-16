"""Read existing pictures across cuts without confusing source and edit clocks."""

from base64 import b64decode
from dataclasses import replace
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from PIL import Image

from studio import checked_picture, cut_sheet, typeproof
from studio.project import Episode, digest, read, write
from studio.titles import Cue, load


def test_continuous_camera_move_and_lake_reveal():
    ep = Episode("habakkuk@breath")
    words = [dict(word="A", start=29.1667, end=29.3117)]
    cuts = cut_sheet.boundaries(ep, load(ep), words)
    assert len(cuts) == 19
    macro = next(row for row in cuts if row["at"] == 487)
    assert not macro["continuation"] and macro["events"] == ["macro"]
    assert [f["source"] for f in macro["frames"]] == [58, 59, 60, 61]
    assert [row["at"] for row in cuts if row["continuation"]] == [660, 1424]
    row = next(row for row in cuts if row["at"] == 700)
    assert not row["continuation"]
    a, b, c, d = row["frames"]
    assert [f["frame"] for f in row["frames"]] == [698, 699, 700, 701]
    assert [(f["shot"], f["source"]) for f in row["frames"]] == [
        ("afterspan", 153),
        ("afterspan", 154),
        ("match", 1),
        ("match", 2),
    ]
    assert (b["kind"], c["kind"]) == ("proposal", "reconstruction")
    assert a["caption"] is b["caption"] is None
    assert c["caption"] == d["caption"] == "A 60-foot\ntest model"
    assert a["words"] == b["words"] == []
    assert c["words"] == d["words"] == ["A"]
    photo = cuts[1]["frames"][2]
    assert photo["kind"] == "archive" and photo["caption"] is None
    assert cuts[3]["frames"][2]["source"] == 78


def test_caption_exclusive_stop_and_positive_word_overlap():
    ep = Episode("habakkuk@breath")
    cues = [Cue(0, 54, "Before"), Cue(54, 55, "After")]
    words = [
        dict(word="last", start=53 / 24, end=54 / 24),
        dict(word="…", start=54.1 / 24, end=54.1 / 24),
        dict(word="fast", start=54.3 / 24, end=54.7 / 24),
        dict(word="word", start=54.7 / 24, end=56 / 24),
    ]
    a, b, c, d = cut_sheet.boundaries(ep, cues, words)[0]["frames"]
    assert [f["caption"] for f in (a, b, c, d)] == ["Before", "Before", "After", None]
    assert [f["words"] for f in (a, b, c, d)] == [[], ["last"], ["fast", "word"], ["word"]]
    assert cut_sheet.boundaries(ep, cues, None)[0]["frames"][0]["words"] is None


def test_one_frame_clips_keep_actual_neighbors_and_missing_edges(tmp_path):
    ep = Episode("habakkuk")
    ep.home = tmp_path
    ep.total = 3
    ep.data = {}
    ep.shots = [replace(s, start=i, end=i + 1) for i, s in enumerate(ep.shots[:3])]
    left, right = cut_sheet.boundaries(ep, [], None)
    assert left["frames"][0] is None and right["frames"][-1] is None
    assert left["frames"][1:] == right["frames"][:3]
    assert [f["shot"] for f in left["frames"][1:]] == [s.id for s in ep.shots]
    ep.shots = ep.shots[:1]
    with pytest.raises(ValueError, match="two"):
        cut_sheet.boundaries(ep, [], None)


def test_conform_clock_preserves_aliases_and_subframe_starts():
    dry = [
        dict(word="A", start=1.14, end=1.17, score=0.81),
        dict(word="sixty-foot", start=5.001, end=5.172, score=0.91),
    ]
    edits = [[1, 2, 0.12123], [5, 6, 1.53216]]
    assert cut_sheet._conform(dry, edits, 3) == [
        dict(word="A", start=0.2612, end=0.2912, score=0.81),
        dict(word="sixty-foot", start=1.5332, end=1.7042, score=0.91),
    ]


@pytest.mark.parametrize(
    "edits",
    [
        [[0, 0.25, 0], [0.25, 1, 0.6]],
        [[0, 1, 0], [0, 1, 1]],
        [[0, 1, 1.8]],
        [[0.5, 1, 0.1], [0, 0.5, 0.6]],
    ],
)
def test_word_clock_rejects_split_repeated_late_or_reordered_words(edits):
    words = [dict(word="Before", start=0.2, end=0.3), dict(word="After", start=0.6, end=0.8)]
    with pytest.raises(ValueError, match="word"):
        cut_sheet._conform(words, edits, 2)


def test_word_source_absent_is_distinct_from_a_stale_export(tmp_path):
    assert cut_sheet._words(SimpleNamespace(home=tmp_path, data={})) is None
    ep = Episode("habakkuk@breath", build_root=tmp_path)
    with pytest.raises(ValueError, match="Missing.*word"):
        cut_sheet._words(ep)
    write(ep.path("audio/voice.words.json"), [dict(word="A", start=0, end=0.3)])
    with pytest.raises(ValueError, match="Stale.*word"):
        cut_sheet._words(ep)


def test_only_requested_frames_get_embedded_in_display_order():
    # BGR input, matching the existing type proof decoder.
    pictures = (np.full((32, 18, 3), [n, 125, 240 - n], dtype=np.uint8) for n in range(0, 201, 50))
    result = cut_sheet._thumbnails(pictures, {3, 0, 4})
    assert list(result) == [0, 3, 4]
    for n, data in result.items():
        with Image.open(BytesIO(b64decode(data, validate=True))) as im:
            assert im.size == (18, 32)
            assert im.getpixel((8, 12)) == pytest.approx([240 - 50 * n, 125, 50 * n], abs=2)
    with pytest.raises(ValueError, match="Missing decoded"):
        cut_sheet._thumbnails([], {0})


def test_rgb_probe_rejects_a_different_size_or_matrix(monkeypatch, tmp_path):
    ep = Episode("habakkuk@breath")
    actual = dict(width=1080, height=1920, color_space="bt709", color_range="tv")
    monkeypatch.setattr(typeproof, "_decode", lambda movie, size, count: ())
    monkeypatch.setattr("studio.caption_parity._probe", lambda movie, ep: actual)
    for change in (dict(width=540), dict(color_space="bt601"), dict(color_range="pc")):
        original = actual.copy()
        actual.update(change)
        with pytest.raises(ValueError, match="BT.709"):
            cut_sheet._pictures(ep, tmp_path / "film.mp4", {1, 2})
        actual.update(original)


def test_outgoing_and_incoming_notes_use_their_own_evidence(local_review):
    ep, movie, _ = local_review
    rows = cut_sheet.boundaries(ep, load(ep), None)
    _, notes = cut_sheet._inputs(ep, movie)
    assert notes["brooklyn"]["archive"]["identifier"] == "80-G-2411"
    assert "archive" not in notes["convoy"]
    assert "never existed" in notes["afterspan"]["picture"]["interpretation"]
    assert "illustrative" in notes["match"]["picture"]["interpretation"]
    assert rows[1]["frames"][2]["words"] is None


def test_report_path_cannot_replace_unrelated_files_or_escape_an_edit(tmp_path):
    ep = Episode("habakkuk@breath", build_root=tmp_path)
    output = ep.path("cuts/index.html")
    assert cut_sheet._destination(ep, output) == output
    output.parent.mkdir(parents=True)
    output.write_text("Existing report")
    with pytest.raises(ValueError, match="new name"):
        cut_sheet._destination(ep, output)
    with pytest.raises(ValueError, match="inside"):
        cut_sheet._destination(ep, tmp_path / "other.html")
    link = ep.path("alternate.html")
    link.symlink_to(output)
    with pytest.raises(ValueError):
        cut_sheet._destination(ep, link)
    assert output.read_text() == "Existing report"


def test_static_sheet_exposes_clock_status_slots_and_escaped_text(local_review):
    ep, movie, _ = local_review
    _, notes = cut_sheet._inputs(ep, movie)
    notes["match"]["picture"]["interpretation"] = "A <b>model</b> & @@TITLE@@"
    rows = cut_sheet.boundaries(ep, load(ep), None)
    pictures = {f["frame"]: "aQ==" for row in rows for f in row["frames"]}
    reveal = {
        "frame": 700,
        "rule": {"before": "What floated?", "answer": "A <small> model"},
        "voice_answer": 700.0008,
        "caption_answer": 700,
        "hold_frames": 14.4808,
    }
    hashes = {"Movie": "e" * 64, "Picture report": "f" * 64}
    page = cut_sheet._document(
        ep, Path("Master & cut.mp4"), rows, notes, pictures, hashes, {700: reveal}
    )
    assert page.startswith(cut_sheet.MARKER)
    assert page.count("<article ") == 19
    assert page.count('data-kind="join"') == 2
    assert page.count('class="measure-cut"') == 19
    assert 'id="matcher"' in page and "pika-match-v1" in page
    assert f'data-movie="{"e" * 64}"' in page
    assert page.count('src="data:image/jpeg;base64,') == 76
    assert 'id="f487"' in page and "pulp · camera change" in page
    assert 'id="f700"' in page and "00:29:04" in page
    assert "Source 154" in page
    assert "A 60-foot\ntest model" in page and "Unavailable" in page
    assert "80-G-2411" in page and "February 1942" in page
    assert "14.48" in page and "A &lt;small&gt; model" in page
    assert "Voice +0.0008" in page and "Answer caption +0" in page
    assert "Master &amp; cut.mp4" in page
    assert "A &lt;b&gt;model&lt;/b&gt; &amp; @@TITLE@@" in page
    assert "e" * 64 in page and "f" * 64 in page
    assert 'src="https:' not in page and 'href="https:' not in page
    assert "default-src 'none'" in page and "innerHTML" not in page


def test_explicit_missing_picture_and_word_gap_labels():
    assert "Outside edit" in cut_sheet._cell(None, -2, {})
    frame = dict(frame=0, source=1, shot="desk", kind="archive", caption=None, words=[])
    html = cut_sheet._cell(frame, 0, {0: "aQ=="})
    assert "No caption" in html and "No aligned word" in html
    assert "Unavailable" not in html
    frame.update(words=["their", "<words>"])
    html = cut_sheet._cell(frame, 0, {0: "aQ=="})
    assert "their &lt;words&gt;" in html


@pytest.fixture
def timed_edit(tmp_path):
    ep = Episode("habakkuk@breath", build_root=tmp_path)
    dry = read(ep.home / "voice/timings.json")
    edits = read(ep.home / "voice/edits.json")
    write(ep.path("audio/voice.words.json"), cut_sheet._conform(dry, edits, ep.seconds))
    return ep


def test_reviewed_reveals_include_the_real_spoken_and_caption_lags(timed_edit):
    ep = timed_edit
    words, cues = cut_sheet._words(ep), load(ep)
    holds = cut_sheet._holds(ep, cues, words)
    assert list(holds) == [121, 546, 700, 980]
    assert holds[121]["caption_answer"] == 130
    assert holds[700]["voice_answer"] == pytest.approx(700.0008)
    assert holds[980]["voice_answer"] < 980
    assert ep.total not in holds
    with pytest.raises(ValueError, match="reviewed"):
        cut_sheet._holds(ep, cues, None)


def test_no_reveal_rules_require_no_word_clock(tmp_path):
    assert cut_sheet._holds(SimpleNamespace(home=tmp_path), [], None) == {}


@pytest.fixture
def local_review(timed_edit, monkeypatch):
    """The receipt layer and decoder have separate tests. No media is created here."""
    ep = timed_edit
    movie = ep.build_root / "master.mp4"
    receipts = dict(
        movie_sha256="a" * 64,
        cut_sha256="b" * 64,
        checks_sha256="c" * 64,
        picture_sha256="d" * 64,
        frames=ep.total,
        captions=34,
    )

    def snapshot(path, *, ep):
        assert ep is timed_edit and path == movie
        return receipts.copy()

    monkeypatch.setattr(checked_picture, "snapshot", snapshot)
    return ep, movie, receipts


def test_inputs_cover_four_receipts_evidence_and_both_word_clocks(local_review):
    ep, movie, receipts = local_review
    hashes, _ = cut_sheet._inputs(ep, movie)
    expected = {v for k, v in receipts.items() if k.endswith("_sha256")}
    paths = [
        "episode.json",
        "edit/captions.json",
        "edit/holds.json",
        "edit/pacing.json",
        "voice/transcript.json",
        "voice/timings.json",
        "voice/edits.json",
    ]
    expected.update(digest(ep.home / path) for path in paths)
    expected.update(
        digest(path)
        for path in (ep.claims_path, ep.parent.home / "episode.json", ep.path("audio/voice.words.json"))
    )
    assert expected <= set(hashes.values())


def test_sidecar_aliases_are_rejected_even_with_the_right_content(local_review):
    ep, movie, _ = local_review
    link = movie.with_suffix(".checks.json")
    link.symlink_to(ep.home / "episode.json")
    with pytest.raises(ValueError, match="aliases"):
        cut_sheet._inputs(ep, movie)


def test_export_checks_the_existing_sheet_without_writing(local_review, monkeypatch):
    ep, movie, receipts = local_review
    out = ep.path("review/sheet.html")
    wanted = set()

    def previews(ep, movie, frames):
        wanted.update(frames)
        return {n: "aQ==" for n in frames}

    monkeypatch.setattr(cut_sheet, "_pictures", previews)
    with pytest.raises(ValueError, match="Missing sheet"):
        cut_sheet.report(ep, movie, out, check=True)
    assert not out.exists()
    assert len(cut_sheet.report(ep, movie, out)) == 19
    assert len(wanted) == 76 and {698, 699, 700, 701} <= wanted
    html = out.read_text()
    assert html.count('data-reveal="1"') == 4
    assert receipts["movie_sha256"] in html and receipts["picture_sha256"] in html
    stamp = out.stat().st_mtime_ns
    cut_sheet.report(ep, movie, out, check=True)
    assert out.stat().st_mtime_ns == stamp
    out.write_text(html.replace("F700", "F717"))
    with pytest.raises(ValueError, match="Stale sheet"):
        cut_sheet.report(ep, movie, out, check=True)
    assert "F700" not in out.read_text()


@pytest.mark.parametrize("change", ["receipt", "word_clock"])
def test_changed_files_during_a_read_preserve_the_last_review(local_review, monkeypatch, change):
    ep, movie, receipts = local_review
    out = ep.path("cuts.html")
    saved = cut_sheet.MARKER + "\nPrevious sheet"
    out.write_text(saved)

    def changed(ep, movie, wanted):
        if change == "receipt":
            receipts["checks_sha256"] = "e" * 64
        else:
            file = ep.path("audio/voice.words.json")
            file.write_text(file.read_text() + " ")
        return {n: "aQ==" for n in wanted}

    monkeypatch.setattr(cut_sheet, "_pictures", changed)
    with pytest.raises(ValueError, match="changed during"):
        cut_sheet.report(ep, movie, out)
    assert out.read_text() == saved
    assert list(out.parent.glob(".*.tmp")) == []


def test_stale_words_fail_before_decoding_a_single_frame(local_review, monkeypatch):
    ep, movie, _ = local_review
    file = ep.path("audio/voice.words.json")
    words = read(file)
    words[0]["start"] += 0.001
    write(file, words)
    monkeypatch.setattr(cut_sheet, "_pictures", lambda *a: pytest.fail("decoded a stale movie"))
    out = ep.path("stale.html")
    with pytest.raises(ValueError, match="Stale edited word"):
        cut_sheet.report(ep, movie, out)
    assert not out.exists()


def test_cli_reports_a_missing_sheet_under_the_requested_build_root(tmp_path, capsys):
    folder = tmp_path / "habakkuk/edits/breath"
    with pytest.raises(SystemExit) as error:
        cut_sheet.main(
            [
                "--episode",
                "habakkuk@breath",
                "--build-root",
                str(tmp_path),
                "--movie",
                str(folder / "master.mp4"),
                "--out",
                str(folder / "index.html"),
                "--check",
            ]
        )
    assert error.value.code == 2
    assert "Missing sheet" in capsys.readouterr().err
    assert not folder.exists()
