"""Make a 540 × 960 viewing copy of a checked captions-only HD film."""

import argparse
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from .caption_delivery import check_inputs
from .parts import _new, _publish_group
from .project import Episode, digest, executable, need
from .verify import verify


def _encode(movie, mix, stage):
    # Both passes use the same picture settings. Feed the AAC encoder the house WAV once.
    common = [executable("ffmpeg"), "-nostdin", "-v", "error", "-stats_period", "5", "-progress"]
    video = (
        "-map 0:v:0 -map_metadata -1 -map_chapters -1 "
        "-vf scale=540:960:flags=lanczos+accurate_rnd:in_color_matrix=bt709:out_color_matrix=bt709,setsar=1 "
        "-c:v libx264 -threads 4 -preset medium -b:v 1100k -pix_fmt yuv420p "
        "-color_primaries bt709 -colorspace bt709 -color_trc bt709 -color_range tv -passlogfile"
    ).split() + [str(stage.parent / "mobile")]
    first = common + [str(stage.parent / "first"), "-i", str(movie)]
    second = common + [str(stage.parent / "second"), "-i", str(movie), "-i", str(mix)]
    subprocess.run(first + video + "-pass 1 -an -f null -".split(), check=True)
    audio = "-pass 2 -map 1:a:0 -c:a aac -b:a 160k -ar 48000 -movflags +faststart -n".split()
    subprocess.run(second + video + audio + [str(stage)], check=True)


def make(ep, movie, out):
    movie, out = Path(movie).absolute(), Path(out).absolute()
    need(out.suffix.lower() == ".mp4", "Choose an MP4 destination")
    need(
        ep.size(100) == (1080, 1920) and ep.fps == 24 and ep.sr == 48000,
        "Start with a 1080 × 1920 film at 24 fps with 48 kHz sound",
    )
    report = out.with_suffix(".checks.json")
    for path in (out, report, out.with_suffix(".cut.json")):
        _new(path)
        ep.output(path)
    source = check_inputs(ep, movie)
    mix = ep.path("audio/master.wav")
    sound = digest(mix)
    out.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out.parent) as tmp:
        stage = Path(tmp) / out.name
        _encode(movie, mix, stage)
        info = verify(ep, stage, proof_scale=50)
        need(
            check_inputs(ep, movie) == source and digest(mix) == sound,
            "Movie or house mix changed during encoding",
        )
        with _publish_group() as publish:
            publish(stage, out)
            publish(stage.with_suffix(".checks.json"), report)
    return info


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--episode", required=True, help="Use the same episode as the captioned film")
    parser.add_argument("movie", type=Path)
    parser.add_argument(
        "--out", type=Path, required=True, help="A new MP4 under the edit's build folder"
    )
    args = parser.parse_args(argv)
    try:
        info = make(Episode(args.episode), args.movie, args.out)
        print(f"{args.out} · {info['decoded_frames']} frames · {info['bytes']:,} bytes")
    except (ValueError, OSError, KeyError, TypeError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
