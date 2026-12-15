"""Finish a screening excerpt at a clean boundary without re-encoding the picture."""

import argparse
from copy import copy
from fractions import Fraction
from itertools import pairwise
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from . import dialogue, provenance
from .parts import _publish_group
from .project import Episode, digest, executable, ff, fingerprint, need, read, write


def _probe(path, *options):
    result = subprocess.run(
        [executable("ffprobe"), "-v", "error", *options, "-of", "json", str(path)],
        capture_output=True,
        check=True,
    )
    return json.loads(result.stdout)


def boundaries(order):
    """A copied prefix must contain every presentation time up to and only up to its end."""
    need(
        order and sorted(order) == list(range(len(order))),
        "Expected one picture at every presentation time, starting at zero",
    )
    latest = -1
    good = []
    for i, t in enumerate(order):
        latest = max(latest, t)
        if latest == i:
            good.append(i + 1)
    return good


def _safe(path, fps, frames):
    info = _probe(
        path,
        "-select_streams",
        "v:0",
        "-show_packets",
        "-show_streams",
        "-show_entries",
        "stream=codec_name,time_base:packet=pts,flags",
    )
    stream = info["streams"][0]
    need(
        stream["codec_name"] == "h264" and "K" in info["packets"][0]["flags"],
        "Expected H.264 starting on a keyframe",
    )
    unit = Fraction(stream["time_base"]) * fps
    order = [int(p["pts"]) * unit for p in info["packets"]]
    need(
        len(order) == frames and all(t.denominator == 1 for t in order),
        "Wrong cut length or off-grid timestamps",
    )
    return boundaries([int(t) for t in order])


def choose(safe, requested, slack):
    need(type(requested) is int and 0 < requested <= safe[-1], "Frame count outside the source")
    need(
        type(slack) is int and 0 <= slack < requested,
        "Use a nonnegative trimming allowance shorter than the excerpt",
    )
    actual = max((n for n in safe if n <= requested), default=0)
    need(
        actual and requested - actual <= slack,
        f"The last complete group ends at {actual} frames. Review adjacent boundaries or allow a shorter excerpt",
    )
    return actual


def _source(ep, path):
    record = read(path.with_suffix(".cut.json"))
    need(record["schema"] == provenance.SCHEMA, "Use a studio cut")
    receipt = record.pop("receipt_sha256")
    need(
        receipt == fingerprint(record) and record["movie_sha256"] == digest(path),
        "Movie bytes or cut receipt changed",
    )
    data = record["inputs"]
    need(data["episode"] == ep.name and data["variant"] == ep.variant, "Use this edit’s current cut")
    ids = [s["id"] for s in data["shots"]]
    index = {s.id: s for s in ep.shots}
    need(ids and all(n in index for n in ids), "Choose shots on this edit clock")
    shots = [index[n] for n in ids]
    need(all(a.end == b.start for a, b in pairwise(shots)), "Use contiguous shots in playback order")
    need(data["mode"] in provenance.LAYERS, "Unsupported overlay configuration")
    current = provenance.cut_inputs(
        ep,
        shots,
        data["mode"],
        data["scale"],
        data["samples_override"],
        data["native"],
        data["crf"],
        provenance.audio_input(ep),
    )
    need(current == data, "Use the current cut with the house mix")
    return dict(
        first=shots[0].start,
        frames=shots[-1].end - shots[0].start,
        source_sha256=record["movie_sha256"],
        receipt_sha256=receipt,
        mode=data["mode"],
        master_sha256=data["audio"]["sha256"],
    )


def _speech(ep, temp, first, frames, fade):
    """Use the conformed word clock from the dry take, even for a partial cut."""
    need((ep.home / "voice/timings.json").is_file(), "Align the recording before trimming its tail")
    check = copy(ep)
    check.build_root = temp
    words = read(dialogue.lock(check).with_suffix(".words.json"))
    start, stop = first / ep.fps, (first + frames) / ep.fps
    for word in words:
        a, b = word["start"], word["end"]
        if b <= start + 0.0005 or a >= stop - 0.0005:
            continue
        need(
            a >= start - 0.0005 and b <= stop - fade / ep.sr + 0.0005,
            f"Excerpt boundary or fade crosses {word['word']!r}. Check the wording or shorten the fade",
        )


def _decoded(path, length):
    result = ff(
        "-xerror",
        "-i",
        path,
        "-map",
        "0:v:0",
        "-fps_mode",
        "passthrough",
        "-frames:v",
        length,
        "-f",
        "hash",
        "-hash",
        "sha256",
        "pipe:1",
        capture_output=True,
    )
    return result.stdout.decode().strip().split("=")[-1]


def _verify(movie, source, n, ep):
    info = _probe(
        movie, "-show_streams", "-show_entries", "stream=codec_type,time_base,duration_ts,start_pts"
    )
    need([s["codec_type"] for s in info["streams"]] == ["video", "audio"], "Expected picture and audio")
    for s in info["streams"]:
        need(
            int(s["start_pts"]) == 0
            and int(s["duration_ts"]) * Fraction(s["time_base"]) == Fraction(n, ep.fps),
            "Picture or audio duration changed",
        )
    _safe(movie, ep.fps, n)
    video = _decoded(movie, n)
    need(video == _decoded(source, n), "The exported pictures differ from the source")
    ff("-xerror", "-i", movie, "-map", "0:a:0", "-f", "null", "-")
    return video


def export(ep, source, output, frames, *, slack=0, fade_ms=120):
    source = Path(source).absolute()
    target = ep.output(Path(output).absolute())
    record = target.with_suffix(".excerpt.json")
    need(target.suffix == ".mp4" and target.name[0] not in ".-", "Choose a new MP4 name")
    need(
        not any(p.exists() or p.is_symlink() for p in (target, record)),
        "Choose new movie and excerpt receipt paths",
    )
    parent = _source(ep, source)
    count = choose(_safe(source, ep.fps, parent["frames"]), frames, slack)
    need(type(fade_ms) is int and fade_ms >= 0, "Set a nonnegative fade length in milliseconds")
    per = ep.sr // ep.fps
    sample = parent["first"] * per
    length = count * per
    fade = round(ep.sr * fade_ms / 1000)
    need(fade < length, "Choose a shorter fade")
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=target.parent, prefix=".excerpt-") as tmp:
        root = Path(tmp)
        video = root / "picture.mp4"
        out = root / "review.mp4"
        report = root / "details.json"
        _speech(ep, root / "speech", parent["first"], count, fade)
        ff(
            "-xerror",
            "-i",
            source,
            "-map",
            "0:v:0",
            "-an",
            "-frames:v",
            count,
            "-c",
            "copy",
            "-movie_timescale",
            ep.sr,
            video,
        )
        af = f"atrim=start_sample={sample}:end_sample={sample + length},asetpts=PTS-STARTPTS"
        if fade:
            af += f",afade=t=out:ss={length - fade}:ns={fade}"
        ff(
            "-xerror",
            "-i",
            video,
            "-i",
            ep.path("audio/master.wav"),
            "-map",
            "0:v:0",
            "-map",
            "1:a:0",
            "-af",
            af,
            "-c:v",
            "copy",
            "-c:a",
            "aac",
            "-b:a",
            "384k",
            "-movie_timescale",
            ep.sr,
            "-movflags",
            "+faststart",
            out,
        )
        picture_hash = _verify(out, source, count, ep)
        need(parent == _source(ep, source), "Source changed during export")
        details = dict(
            schema="pika-excerpt-v1",
            episode=ep.name,
            parent=parent,
            requested_frames=frames,
            frames=count,
            fps=ep.fps,
            audio_range_samples=[sample, sample + length],
            fade_samples=fade,
            decoded_picture_sha256=picture_hash,
            movie_sha256=digest(out),
        )
        write(report, details)
        with _publish_group() as install:
            install(report, record)
            install(out, target)
        return details


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--episode", required=True)
    parser.add_argument("--variant")
    parser.add_argument("--build-root", type=Path)
    parser.add_argument("--frames", type=int, required=True)
    parser.add_argument(
        "--slack",
        type=int,
        default=0,
        help="Maximum frames the excerpt may be shortened to reach a complete group",
    )
    parser.add_argument("--fade-ms", type=int, default=120, help="End fade on the mix only")
    args = parser.parse_args()
    info = export(
        Episode(args.episode, args.variant, args.build_root),
        args.source,
        args.output,
        args.frames,
        slack=args.slack,
        fade_ms=args.fade_ms,
    )
    print(json.dumps(info, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, IndexError, TypeError, subprocess.CalledProcessError) as exc:
        raise SystemExit(f"Pika · {exc}") from exc
