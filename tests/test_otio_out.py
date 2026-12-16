"""An offline picture track has two clocks and no media, even after native OTIO readback."""

from copy import deepcopy
import json
import sys

import pytest

from studio import project, start
from studio.project import Episode, digest, read, write

EXAMPLES = project.ROOT / "examples"


def _meta(item):
    return item["metadata"]["pika"]


def _track(data):
    tracks = data["tracks"]["children"]
    assert len(tracks) == 1 and tracks[0]["kind"] == "Video"
    return tracks[0]


def _range(value, fps):
    start, duration = value["start_time"], value["duration"]
    assert value["OTIO_SCHEMA"] == "TimeRange.1"
    assert start["OTIO_SCHEMA"] == duration["OTIO_SCHEMA"] == "RationalTime.1"
    assert start["rate"] == duration["rate"] == fps
    return start["value"], duration["value"]


@pytest.mark.parametrize(
    "name,total,photo,first,last",
    [("habakkuk@breath", 1440, 121, 1, 64), ("habakkuk@feature", 1393, 118, 4, 46)],
)
def test_every_frame_uses_the_selected_camera_clock(tmp_path, name, total, photo, first, last):
    from studio import otio_out

    ep = Episode(name, build_root=tmp_path)
    data = otio_out.document(ep)
    assert data["OTIO_SCHEMA"] == "Timeline.1" and data["global_start_time"]["value"] == 0
    assert data["global_start_time"]["rate"] == ep.fps
    meta = _meta(data)
    assert meta["episode"] == name and meta["source_episode"] == "habakkuk"
    assert meta["metadata_only"] is True and meta["frames"] == total
    assert meta["inputs"]["parent/episode.json"] == digest(ep.parent.home / "episode.json")
    assert "edit/captions.json" not in meta["inputs"]
    clips = _track(data)["children"]
    assert len(clips) == 19 and _meta(clips[2])["film_range"][0] == photo
    assert _meta(clips[2])["blender_frames"] == [first, last]
    cursor = 0
    for shot, clip in zip(ep.shots, clips, strict=True):
        assert clip["name"] == shot.id and clip["OTIO_SCHEMA"] == "Clip.2"
        assert clip["effects"] == [] and clip["enabled"] is True
        source = _meta(clip)
        assert source["source_shot"] == ep.take(shot)[0].id
        assert source["film_range"] == [cursor, shot.end] and source["kind"] == shot.kind
        offset, frames = _range(clip["source_range"], ep.fps)
        assert offset == ep.take(shot)[1] and frames == shot.count
        for f in range(shot.start, shot.end):
            assert offset + (f - cursor) + 1 == ep.local(shot, f)
        assert source["blender_frames"] == [offset + 1, offset + frames]
        cursor += shot.count
        assert set(clip["media_references"]) == {clip["active_media_reference_key"]}
        ref = clip["media_references"][clip["active_media_reference_key"]]
        assert ref["OTIO_SCHEMA"] == "MissingReference.1" and ref["available_range"] is None
    assert cursor == total and not list(tmp_path.iterdir())


def test_attribution_without_file_paths_or_archive_downloads(tmp_path):
    from studio import otio_out

    ep = Episode("habakkuk@breath", build_root=tmp_path)
    data = otio_out.document(ep)
    text = json.dumps(data)
    assert not any(
        token in text for token in ("target_url", "file://", "data:", "assets/", str(ep.home))
    )
    clips = _track(data)["children"]
    photo = _meta(clips[2])
    assert photo["kind"] == "archive" and photo["claims"] == ["convoy_photo"]
    assert "reconstruction" in photo["interpretation"]
    record = ep.sources["archives"]["brooklyn"]
    assert record["copy"] not in text and record["file"] not in text
    assert photo["archive"] == {k: v for k, v in record.items() if k not in {"copy", "file"}}
    assert sum("archive" in _meta(c) for c in clips) == 1
    meta = _meta(data)
    assert meta["references"]["brooklyn"] == ep.sources["references"]["brooklyn"]
    assert meta["claims"]["convoy_photo"]["sources"] == ["brooklyn", "brooklyn_copy"]
    wide = otio_out.document(Episode("habakkuk", "wide", build_root=tmp_path))
    assert _meta(wide)["variant"] == "wide" and _track(wide)["children"][0]["name"] == "establish"
    assert "brooklyn" not in _meta(wide)["references"]


def test_events_and_optional_caption_markers_use_the_film_clock(tmp_path):
    from studio import otio_out

    ep = Episode("habakkuk@breath", build_root=tmp_path)
    plain = otio_out.document(ep)
    data = otio_out.document(ep, captions=True)
    assert _track(plain)["children"] == _track(data)["children"]
    assert len(_track(plain)["markers"]) == 36
    assert _meta(data)["inputs"]["edit/captions.json"] == digest(ep.home / "edit/captions.json")
    assert "parent/edit/camera_cuts.json" in _meta(data)["inputs"]
    assert len(_meta(data)["views"]) == 18
    assert _meta(data)["views"][7] == {
        "clips": ["pulp"],
        "film_range": [487, 546],
        "camera_cut": "macro",
    }
    markers = _track(data)["markers"]
    events = [m for m in markers if _meta(m)["type"] == "event"]
    assert len(events) == 36 and len(markers) == 70
    assert {m["name"]: _range(m["marked_range"], ep.fps) for m in events} == {
        k: (v, 1) for k, v in ep.data["events"].items()
    }
    assert {m["name"] for m in events if m["marked_range"]["start_time"]["value"] == 121} == {
        "convoy",
        "photo",
    }
    captions = [m for m in markers if _meta(m)["type"] == "caption"]
    covered = 0
    rows = read(ep.home / "edit/captions.json")
    for n, ((first, stop, text), marker) in enumerate(zip(rows, captions, strict=True), 1):
        assert _meta(marker)["number"] == n and marker["name"] == text
        assert _range(marker["marked_range"], ep.fps) == (first, stop - first)
        covered += stop - first
    assert ep.total - covered == 150
    assert _meta(captions[4])["clips"] == ["brooklyn", "convoy"]
    assert _meta(captions[4])["lines"] == ["gap"]
    assert _meta(captions[4])["claims"] == ep.lines[1]["claims"]


def test_fresh_brief_can_export_without_any_timed_or_rendered_inputs(tmp_path, monkeypatch):
    from studio import otio_out

    (tmp_path / "episodes").mkdir()
    monkeypatch.setattr(project, "ROOT", tmp_path)
    start.create("coast", read(EXAMPLES / "hatteras/brief.json"))
    ep = Episode("coast")
    data = otio_out.document(ep)
    assert len(_track(data)["children"]) == 7 and _meta(data)["frames"] == 1056
    assert set(_meta(data)["inputs"]) == {"episode.json", "source/claims.json"}
    with pytest.raises(FileNotFoundError, match="captions.json"):
        otio_out.document(ep, captions=True)
    evidence = read(ep.claims_path)
    del evidence["pictures"]["stripe"]
    write(ep.claims_path, evidence)
    with pytest.raises(ValueError, match="stripe"):
        otio_out.document(Episode("coast"))
    assert not ep.build_root.exists()


def test_no_optional_install_needed_for_an_export(tmp_path, monkeypatch, capsys):
    from studio import otio_out

    monkeypatch.setitem(sys.modules, "opentimelineio", None)
    monkeypatch.setattr(otio_out, "Episode", lambda name, variant: Episode(name, variant, tmp_path))
    ep = Episode("habakkuk@breath", build_root=tmp_path)
    target = ep.path("Review.otio")
    args = ["--episode", ep.name, "--captions", "--out", str(target)]
    with pytest.raises(SystemExit) as err:
        otio_out.main([*args, "--verify"])
    assert err.value.code == 2 and "OpenTimelineIO" in capsys.readouterr().err
    assert not target.exists()
    otio_out.main(args)
    assert read(target) == otio_out.document(ep, captions=True)
    assert "1440 frames" in capsys.readouterr().out
    assert list(target.parent.iterdir()) == [target]
    checksum = digest(target)
    with pytest.raises(ValueError, match="new"):
        otio_out.run(ep, target)
    assert digest(target) == checksum
    with pytest.raises(ValueError, match="inside this edit"):
        otio_out.run(ep, tmp_path / "Other.otio")
    with pytest.raises(ValueError, match="new"):
        otio_out.run(ep, ep.path("Wrong.otioz"))
    with pytest.raises(ValueError, match="direct path"):
        otio_out.run(ep, ep.path("unused/../ViaAlias.otio"))
    link = ep.path("Linked.otio")
    link.symlink_to(target)
    with pytest.raises(ValueError, match="direct path"):
        otio_out.run(ep, link)
    assert digest(target) == checksum
    with pytest.raises(ValueError, match="source and frame"):
        otio_out.run(ep, ep.path("frames/Review.otio"))
    with pytest.raises(ValueError, match="source and frame"):
        otio_out.run(ep.parent, ep.parent.home / "Review.otio")


def test_changes_during_verification_cannot_publish_a_stale_timeline(tmp_path, monkeypatch):
    from studio import otio_out

    (tmp_path / "episodes").mkdir()
    monkeypatch.setattr(project, "ROOT", tmp_path)
    start.create("coast", read(EXAMPLES / "hatteras/brief.json"))
    ep = Episode("coast")

    def change_marker(ep, text):
        write(ep.home / "edit/pacing.json", {"continuations": [["roller", "stripe"]]})

    monkeypatch.setattr(otio_out, "_verify", change_marker)
    target = ep.path("Review.otio")
    with pytest.raises(ValueError, match="changed"):
        otio_out.run(ep, target, verify=True)
    assert not target.exists()


@pytest.mark.parametrize("name", ["habakkuk@breath", "habakkuk@feature"])
def test_explicit_readback_with_the_local_runtime(tmp_path, name):
    from studio import otio_out

    ep = Episode(name, build_root=tmp_path)
    target = ep.path("Review.otio")
    try:
        import opentimelineio as otio
    except ModuleNotFoundError as err:
        assert err.name == "opentimelineio"
        with pytest.raises(ValueError, match="OpenTimelineIO"):
            otio_out.run(ep, target, captions=True, verify=True)
        assert not target.exists()
        return

    data = otio_out.run(ep, target, captions=True, verify=True)
    options = dict(
        adapter_name="otio_json", media_linker_name=otio.media_linker.MediaLinkingPolicy.DoNotLinkMedia
    )
    original = otio.adapters.read_from_file(str(target), **options)
    moved = tmp_path / "Relocated.otio"
    otio.adapters.write_to_file(original, str(moved), adapter_name="otio_json")
    timeline = otio.adapters.read_from_file(str(moved), **options)
    assert read(moved) == data
    assert json.loads(otio.core.serialize_json_to_string(timeline)) == data
    track = timeline.tracks[0]
    assert (timeline.duration().value, timeline.duration().rate) == (ep.total, ep.fps)
    assert all(clip.media_reference.is_missing_reference for clip in track)
    for shot, clip in zip(ep.shots, track, strict=True):
        for frame in range(shot.start, shot.end):
            camera = otio.opentime.RationalTime(ep.local(shot, frame) - 1, ep.fps)
            position = clip.transformed_time(camera, track)
            assert (position.value, position.rate) == (frame, ep.fps)

    # Supply an apparent handle without any real media to back it up.
    altered = read(target)
    first = _track(altered)["children"][0]
    ref = first["media_references"][first["active_media_reference_key"]]
    ref["available_range"] = deepcopy(first["source_range"])
    ref["available_range"]["duration"]["value"] += 1
    with pytest.raises(ValueError, match="threshold"):
        otio_out._verify(ep, json.dumps(altered))
    # Same total duration and clip names, wrong camera trim by one frame.
    _track(data)["children"][4]["source_range"]["start_time"]["value"] += 1
    with pytest.raises(ValueError, match="gap"):
        otio_out._verify(ep, json.dumps(data))
