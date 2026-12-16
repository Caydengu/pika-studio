"""Export one offline OTIO picture track, retaining the source trim for each Pika clip."""

import argparse
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from . import evidence
from .board import story_snapshot
from .project import Episode, need

SCHEMA = "pika-otio-v1"


def _time(value, fps):
    return dict(OTIO_SCHEMA="RationalTime.1", value=float(value), rate=float(fps))


def _range(start, length, fps):
    return dict(OTIO_SCHEMA="TimeRange.1", start_time=_time(start, fps), duration=_time(length, fps))


def _item(schema, name, **fields):
    # Match the native OTIO JSON defaults for a plain, enabled editorial item.
    return (
        dict(
            OTIO_SCHEMA=schema,
            name=name,
            source_range=None,
            markers=[],
            effects=[],
            enabled=True,
            color=None,
            metadata={},
        )
        | fields
    )


def _clip(ep, shot, card):
    take, offset = ep.take(shot)
    ref = dict(
        OTIO_SCHEMA="MissingReference.1",
        name=take.id,
        metadata={},
        available_range=None,
        available_image_bounds=None,
    )
    info = {k: card[k] for k in ("kind", "purpose", "interpretation", "claims", "archive") if k in card}
    info.update(
        source_shot=take.id,
        film_range=[shot.start, shot.end],
        blender_frames=[ep.local(shot, shot.start), ep.local(shot, shot.end - 1)],
    )
    return _item(
        "Clip.2",
        shot.id,
        source_range=_range(offset, shot.count, ep.fps),
        media_references={"DEFAULT_MEDIA": ref},
        active_media_reference_key="DEFAULT_MEDIA",
        metadata={"pika": info},
    )


def _marker(name, color, span, **info):
    return dict(
        OTIO_SCHEMA="Marker.2",
        name=name,
        comment="",
        color=color,
        marked_range=span,
        metadata={"pika": info},
    )


def _caption_markers(ep, story):
    timed = evidence.build(ep)
    inputs = dict(timed["inputs"])
    stamp = inputs.pop("edit/captions.json")
    need(inputs.items() <= story["inputs"].items(), "Story changed while reading captions")
    markers = []
    for number, row in timed["cards"].items():
        lines = {key: line for key, line in timed["lines"].items() if number in line["cards"]}
        claims = list(dict.fromkeys(cid for line in lines.values() for cid in line["claims"]))
        markers.append(
            _marker(
                row["text"],
                "BLUE",
                _range(row["start"], row["end"] - row["start"], ep.fps),
                type="caption",
                number=int(number),
                clips=row["shots"],
                lines=list(lines),
                claims=claims,
            )
        )
    return stamp, markers


def document(ep, *, captions=False):
    """Use the native OTIO JSON schema directly. No media paths, handles or automatic relink."""
    story = story_snapshot(ep)
    inputs = {k: v for k, v in story["inputs"].items() if not k.startswith("assets/")}
    clips = [_clip(ep, shot, card) for shot, card in zip(ep.shots, story["cards"], strict=True)]
    active = {cid for card in story["cards"] for cid in card["claims"]}
    markers = [
        _marker(name, "GREEN", _range(frame, 1, ep.fps), type="event")
        for name, frame in ep.data.get("events", {}).items()
    ]
    if captions:
        inputs["edit/captions.json"], cards = _caption_markers(ep, story)
        markers.extend(cards)
        active.update(cid for card in cards for cid in card["metadata"]["pika"]["claims"])
    markers.sort(key=lambda m: m["marked_range"]["start_time"]["value"])
    claims = {k: v for k, v in story["claims"].items() if k in active}
    used = {source for claim in claims.values() for source in claim["sources"]}
    views = []
    for view in story["views"]:
        row = dict(clips=view["clips"], film_range=[view["start"], view["end"]])
        if "camera_cut" in view:
            row["camera_cut"] = view["camera_cut"]
        views.append(row)
    info = dict(
        schema=SCHEMA,
        metadata_only=True,
        episode=ep.name,
        source_episode=(ep.parent or ep).name,
        variant=ep.variant,
        fps=ep.fps,
        frames=ep.total,
        size=[ep.width, ep.height],
        inputs=inputs,
        views=views,
        claims=claims,
        references={k: v for k, v in story["references"].items() if k in used},
    )
    track = _item("Track.1", "Picture", kind="Video", children=clips, markers=markers)
    return dict(
        OTIO_SCHEMA="Timeline.1",
        name=story["title"],
        global_start_time=_time(0, ep.fps),
        tracks=_item("Stack.1", "tracks", children=[track]),
        metadata={"pika": info},
    )


def _verify(ep, text):
    """Read only our generated JSON with the optional native reader. No media linker or NLE."""
    try:
        import opentimelineio as otio
    except ImportError as exc:
        raise ValueError("Use --verify with the optional OpenTimelineIO Python package") from exc
    core = otio.core
    original = core.deserialize_json_from_string(text)
    timeline = core.deserialize_json_from_string(core.serialize_json_to_string(original))
    need(
        json.loads(text) == json.loads(core.serialize_json_to_string(timeline)),
        "OpenTimelineIO changed the exported data during readback",
    )

    def exact(time, frame):
        return time.rate == ep.fps and time.value == frame

    need(
        exact(timeline.global_start_time, 0)
        and exact(timeline.duration(), ep.total)
        and len(timeline.tracks) == 1,
        "Wrong timeline clock or track count",
    )
    track = timeline.tracks[0]
    need(track.kind == "Video" and len(track) == len(ep.shots), "Wrong picture track or clip count")
    for shot, clip in zip(ep.shots, track, strict=True):
        film = clip.range_in_parent()
        need(
            clip.name == shot.id
            and len(clip.media_references()) == 1
            and clip.media_reference.is_missing_reference
            and clip.media_reference.available_range is None
            and exact(film.start_time, shot.start)
            and exact(film.duration, shot.count),
            f"Wrong clip at {shot.id}",
        )
        for frame in range(shot.start, shot.end):
            here = otio.opentime.RationalTime(frame, ep.fps)
            source = track.transformed_time(here, clip)
            need(exact(source, ep.local(shot, frame) - 1), f"Wrong camera frame at {shot.id} {frame}")


def run(ep, out, *, captions=False, verify=False):
    path = ep.output(Path(out).absolute())
    need(path.resolve() == path and not path.is_symlink(), "Use a direct path without symlinks or '..'")
    need(path.suffix.lower() == ".otio" and not path.exists(), "Use a new .otio file")
    for item in (ep, ep.parent or ep):
        need(
            not path.is_relative_to(item.home) and not path.is_relative_to(item.path("frames")),
            "Keep the export outside source and frame directories",
        )
    data = document(ep, captions=captions)
    text = json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    if verify:
        _verify(ep, text)
    need(data == document(ep, captions=captions), "Edit changed during export")
    path.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=path.parent) as work:
        temp = Path(work) / "Review.otio"
        temp.write_bytes(text.encode("utf-8"))
        os.link(temp, path)
    return data


def main(argv=None):
    cmd = argparse.ArgumentParser(description=__doc__)
    cmd.add_argument("--episode", required=True)
    cmd.add_argument("--variant")
    cmd.add_argument("--captions", action="store_true", help="Include timed text as track markers")
    cmd.add_argument(
        "--verify", action="store_true", help="Read back through the OpenTimelineIO library"
    )
    cmd.add_argument("--out", required=True, type=Path)
    args = cmd.parse_args(argv)
    try:
        ep = Episode(args.episode, variant=args.variant)
        data = run(ep, args.out, captions=args.captions, verify=args.verify)
    except (ValueError, OSError, KeyError, RuntimeError) as exc:
        cmd.error(str(exc))
    markers = data["tracks"]["children"][0]["markers"]
    print(
        f"{len(ep.shots)} clips · {ep.total} frames at {ep.fps} fps · {len(markers)} markers · no media"
    )
    if args.verify:
        print("OpenTimelineIO readback matched the metadata and every camera frame number")
    print(args.out)


if __name__ == "__main__":
    main()
