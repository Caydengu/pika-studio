"""Make a small viewing copy from a checked portrait film and its two release reports."""

import argparse
from fractions import Fraction
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from .compare_edits import _checked
from .excerpt import _probe, _safe
from .parts import _new, _publish_group
from .project import digest, executable, need, read, write
from .sizes import _audio


def _zones(intervals, frames):
    """Studio ranges exclude the end. The encoder includes it."""
    result = []
    previous = 0
    for first, stop, factor in intervals:
        need(
            type(first) is int and type(stop) is int and previous <= first < stop <= frames,
            "Use ordered, disjoint frame ranges within the film",
        )
        need(
            type(factor) in (int, float) and 1 < factor <= 2,
            "Choose a relative weight above one and at most two",
        )
        result.append(f"{first},{stop - 1},b={factor:g}")
        previous = stop
    return "/".join(result)


def _inspect(path, count, width):
    _safe(path, 24, count)
    streams = _probe(path, "-show_streams")["streams"]
    need(len(streams) == 2, "Expect just one picture and sound track")
    v, a = streams
    need(
        v["width"] == width
        and v["height"] == width * 16 // 9
        and v["pix_fmt"] == "yuv420p"
        and v["sample_aspect_ratio"] == "1:1",
        "Check preview geometry",
    )
    need(
        all(v.get(key) == "bt709" for key in ("color_space", "color_primaries", "color_transfer"))
        and v.get("color_range") == "tv",
        "Check preview colour",
    )
    need(
        a["codec_name"] == "aac" and a["channels"] == 2 and a["sample_rate"] == "48000",
        "Expected stereo AAC",
    )
    for stream in streams:
        need(
            stream["start_pts"] == 0
            and int(stream["duration_ts"]) * Fraction(stream["time_base"]) == Fraction(count, 24),
            "The streams must cover the same time",
        )
    subprocess.run(
        [
            executable("ffmpeg"),
            "-nostdin",
            "-v",
            "error",
            "-xerror",
            "-threads",
            "3",
            "-i",
            str(path),
            "-f",
            "null",
            "-",
        ],
        check=True,
    )
    return _audio(path)


def make(movie, out, boosts=(), width=720, rate=1640):
    movie = Path(movie).absolute()
    out = Path(out).absolute()
    need(out.suffix.lower() == ".mp4", "Choose an MP4 destination")
    report = out.with_suffix(".preview.json")
    _new(out)
    _new(report)
    _, identity, _, _ = _checked(movie)
    data = read(movie.with_suffix(".cut.json"))["inputs"]
    frames = identity["frames"]
    w, h = data["size"]
    need(
        w * 16 == h * 9
        and data["fps"] == 24
        and data["sample_rate"] == 48000
        and data["mode"] == "captioned",
        "Start with a captioned 24 fps portrait master",
    )
    need(
        type(width) is int and 144 <= width < w and width <= 1080 and width % 18 == 0,
        "Use a smaller width from 144 to 1080 divisible by 18",
    )
    need(type(rate) is int and 100 <= rate <= 10000, "Choose 100 to 10000 video kilobits per second")
    zones = _zones(boosts, frames)
    out.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out.parent) as directory:
        temp = Path(directory)
        stage = temp / "picture.mp4"
        options = [
            executable("ffmpeg"),
            "-nostdin",
            "-v",
            "error",
            "-n",
            "-xerror",
            "-threads",
            "4",
            "-i",
            str(movie),
        ]
        if zones:
            options += ["-x264-params", f"zones={zones}"]
        scale = (
            f"scale={width}:-2:flags=lanczos+accurate_rnd+full_chroma_int:in_color_matrix=bt709:"
            "out_color_matrix=bt709:in_range=tv:out_range=tv,setsar=1,format=yuv420p"
        )
        options += "-map 0:v:0 -map_metadata -1 -map_chapters -1 -filter_threads 2 -vf".split() + [scale]
        options += "-fps_mode passthrough -c:v libx264 -profile:v high -level 4.0 -b:v".split() + [
            f"{rate}k"
        ]
        options += "-threads:v 6 -preset veryslow -g 48 -bf 3 -passlogfile".split() + [
            str(temp / "stats")
        ]
        options += "-color_primaries bt709 -color_trc bt709 -colorspace bt709 -color_range tv".split()
        subprocess.run(options + "-an -pass 1 -f null -".split(), check=True)
        subprocess.run(
            options
            + "-map 0:a:0 -c:a copy -pass 2 -movie_timescale 48000 -movflags +faststart".split()
            + [str(stage)],
            check=True,
        )
        audio = _inspect(stage, frames, width)
        need(audio == _audio(movie), "Decoded sound changed")
        need(_checked(movie)[1] == identity, "Source changed while making preview")
        info = dict(
            scope="viewing copy",
            source=identity,
            sha256=digest(stage),
            bytes=stage.stat().st_size,
            dimensions=[width, width * 16 // 9],
            fps=24,
            frames=frames,
            video_kbps=rate,
            encoder_zones_inclusive=zones,
            decoded_stereo_f32le=audio,
        )
        write(temp / "record.json", info)
        with _publish_group() as publish:
            publish(stage, out)
            publish(temp / "record.json", report)
    return info


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("movie", type=Path)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--width", type=int, default=720)
    p.add_argument("--rate", type=int, default=1640, help="Video kilobits per second")
    p.add_argument(
        "--boost",
        action="append",
        nargs=3,
        metavar=("FIRST", "STOP", "WEIGHT"),
        default=[],
        help="Weight frames starting at FIRST up to but excluding STOP",
    )
    a = p.parse_args(argv)
    try:
        boosts = [(int(i), int(j), float(w)) for i, j, w in a.boost]
        info = make(a.movie, a.out, boosts, a.width, a.rate)
        print(f"{a.out} · {info['frames']} frames · {info['bytes']:,} bytes")
    except (
        ValueError,
        OSError,
        KeyError,
        TypeError,
        IndexError,
        AttributeError,
        subprocess.CalledProcessError,
    ) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
