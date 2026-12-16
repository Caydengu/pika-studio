"""Command line entry point. Example: python -m studio render --shots ice --frames bookends"""

import argparse
from pathlib import Path
import sys
from subprocess import CalledProcessError

from .project import Episode, executable, need


def parser():
    p = argparse.ArgumentParser(prog="python -m studio", description="Render and check a sourced film")
    p.add_argument("--episode", default="habakkuk")
    p.add_argument("--variant", default=None, help="Optional replacement shots from episode.json")
    p.add_argument("--build-root", type=Path)
    sub = p.add_subparsers(dest="cmd", required=True)
    evidence = sub.add_parser("evidence", help="Trace the script and visible cards to cited sources")
    evidence.add_argument(
        "--story",
        action="store_true",
        help="Audit the script and planned pictures before timing captions",
    )
    evidence.add_argument("--source", help="Focus the reading copy on one reference ID")
    evidence.add_argument("--against", type=Path, help="Find changes since a saved evidence JSON")
    sub.add_parser("plan", help="Validate claims, coverage and clock, then print the edit")
    sub.add_parser("doctor", help="Check rendering tools and scene inputs on a source episode")
    transcript = sub.add_parser(
        "transcript", help="Check the reviewed English take, script and dry word clock"
    )
    transcript.add_argument(
        "--record",
        action="store_true",
        help="Pin the take after listening and checking its word timings",
    )
    for cmd, about in [
        ("render", "Render one or more shots in separate Blender processes"),
        ("cut", "Encode a contiguous selection of shots with matching sound and captions"),
        ("sheet", "Create a contact sheet of rendered bookends and middle frames"),
    ]:
        q = sub.add_parser(cmd, help=about)
        q.add_argument("--shots", default="all", help="Comma-separated shot names in timeline order")
        q.add_argument("--scale", type=int, default=100, help="Source render percentage, e.g. 50")
        q.add_argument("--samples", type=int, help="Override scene budgets for tests")
        if cmd == "render":
            q.add_argument(
                "--frames", default="all", help="all, bookends, none, or 1,10,22 (shot-local)"
            )
            q.add_argument(
                "--blend", action="store_true", help="Also save a compressed, packed Blender file"
            )
            q.add_argument(
                "--device",
                choices=["auto", "cpu", "optix", "cuda", "hip", "metal", "oneapi"],
                default="auto",
            )
            q.add_argument("--force", action="store_true", help="Recompute even on matching inputs")
        else:
            q.add_argument("--output", type=Path)
        if cmd == "cut":
            q.add_argument("--clean", action="store_true", help="Skip captions and editorial graphics")
            q.add_argument(
                "--graphics-only", action="store_true", help="Keep editorial graphics and skip captions"
            )
            q.add_argument(
                "--no-graphics",
                action="store_true",
                help="Keep captions and hide all editorial graphics",
            )
            q.add_argument(
                "--native", action="store_true", help="Keep supersampled source dimensions in the output"
            )
            sound = q.add_mutually_exclusive_group()
            sound.add_argument("--silent", action="store_true", help="Omit audio for silent reviews")
            sound.add_argument(
                "--external-mix",
                type=Path,
                help="Explicit full-length stereo master on the episode clock",
            )
            q.add_argument("--crf", type=int, default=16)
    sub.add_parser("mix", help="Mix the locked voice, original music and effects")
    sub.add_parser("captions", help="Check legibility and transcript, export an SRT sidecar")
    sub.add_parser("events", help="Show shot, frame and audio sample for every named cue")
    windows = sub.add_parser("windows", help="Extract review clips centred on each cut and event")
    windows.add_argument("movie", type=Path)
    windows.add_argument("--span", type=int, default=12)
    review = sub.add_parser(
        "verify",
        help="Decode a finished movie and inspect its picture and sound",
        description="Check picture and sound. Add --release MODE to verify the cut against this project.",
    )
    review.add_argument("movie", type=Path)
    review.add_argument("--output", type=Path)
    review.add_argument(
        "--release",
        choices=("captioned", "clean", "graphics-only"),
        help="Require a matching cut receipt, current project and house master in addition to decoding",
    )
    review.add_argument(
        "--check-frames",
        action="store_true",
        help="With --release, also rehash every rendered PNG and check the projected graphics",
    )
    review.add_argument("--uhd", action="store_true", help="Require the double-resolution master")
    review.add_argument(
        "--proof-scale",
        type=int,
        metavar="PERCENT",
        help="Check a full-length preview at this smaller scale. Never marks it as a master.",
    )
    return p


def run(a):
    ep = Episode(a.episode, a.variant, a.build_root)
    if a.cmd in {"render", "doctor"} and ep.parent is not None:
        # Keep the source assets protected and give the editor a working next step.
        if a.cmd == "doctor":
            raise ValueError(
                f"Check the source episode with python -m studio --episode {ep.parent.name} doctor"
            )
        raise ValueError(
            f"Render the source episode for this edit with python -m studio.takes --episode {ep.name} --render. "
            "Use --shots, --scale and --samples to limit the work."
        )
    if a.cmd == "evidence":
        from .evidence import export

        for output in export(ep, a.source, a.against, story=a.story):
            print(output)
        return
    if a.cmd in {"plan", "doctor"}:
        print(
            f"{ep.data['title']} · {ep.width}×{ep.height} · {ep.total} frames · {ep.fps} fps · {ep.seconds:g} s"
        )
        for sh in ep.shots:
            print(f"{sh.start:4}–{sh.end:<4}  {sh.id:<13} {sh.kind:<15} {sh.purpose}")
        for sh in ep.pickups:
            print(f"    pickup    {sh.id:<13} {sh.kind:<15} {sh.count} frames · {sh.purpose}")
        if a.cmd == "doctor":
            from .backends import preflight_swell
            from .renderer import recipe

            for name in ["blender", "ffmpeg", "ffprobe"]:
                print(name, executable(name))
            # One ocean source directory and one extension cache per episode.
            backend = None
            for shot in ep.shots + ep.pickups:
                recipe(ep, shot, 100)
                if backend is None:
                    backend = preflight_swell(ep, shot)
            if backend:
                print("Ocean backend", backend)
            print("All scene inputs available.")
        return
    if a.cmd == "transcript":
        from .scriptcheck import check_transcript, record_transcript
        from .project import read

        if a.record:
            record_transcript(ep)
        check_transcript(ep)
        path = ep.home / "voice/transcript.json"
        need(path.is_file(), "No review recorded. Listen to the take, then use transcript --record")
        receipt = read(path)
        print(
            f"{receipt['tokens']} aligned tokens · {receipt['frames']} samples at {receipt['sample_rate']} Hz · {receipt['audio_sha256']}"
        )
        return
    if a.cmd == "mix":
        from .sound import mix

        print(mix(ep))
        return
    if a.cmd == "captions":
        from .titles import export

        print(export(ep))
        return
    if a.cmd == "events":
        from .events import marks

        for name, row in marks(ep).items():
            print(
                f"{name:20} {row['frame']:4}  {row['shot']:14} {row['local']:3}  {row['time']:9.5f} s  {row['sample']:8} samples"
            )
        return
    if a.cmd == "windows":
        from .events import windows

        print(windows(ep, a.movie, a.span))
        return
    if a.cmd == "verify":
        from .verify import verify

        verify(
            ep,
            a.movie,
            a.output,
            proof_scale=a.proof_scale,
            uhd=a.uhd,
            release=a.release,
            check_frames=a.check_frames,
        )
        return
    shots = ep.select(a.shots, include_pickups=a.cmd in {"render", "sheet"})
    need(a.samples is None or a.samples > 0, "Samples must be positive")
    if a.cmd == "render":
        from .renderer import render

        for sh in shots:
            print(render(ep, sh, a.scale, a.samples, a.frames, a.blend, a.device, a.force))
    elif a.cmd == "cut":
        from .finish import cut

        print(
            cut(
                ep,
                shots,
                a.scale,
                a.samples,
                a.output,
                a.clean,
                a.silent,
                a.crf,
                graphics=not a.no_graphics,
                graphics_only=a.graphics_only,
                native=a.native,
                external_mix=a.external_mix,
            )
        )
    elif a.cmd == "sheet":
        from .finish import sheet

        print(sheet(ep, shots, a.scale, a.samples, a.output))


if __name__ == "__main__":
    try:
        run(parser().parse_args())
    except (ValueError, OSError, RuntimeError, CalledProcessError) as e:
        sys.exit(f"Pika · {e}")
