"""Check a one-camera replacement against the prior release, including its soundtrack."""

import argparse
from pathlib import Path
import subprocess

from .compare_edits import _checked
from .project import digest, need, read, write
from .sizes import _audio


def _snapshot(path, shot):
    """Bind each input to the same on-disk snapshot used by the release inspector."""
    cut = path.with_suffix(".cut.json")
    checks = path.with_suffix(".checks.json")
    proof = digest(cut), digest(checks)
    _, movie, _, _ = _checked(path)
    data = read(cut)
    need(read(checks)["frames_rechecked"] is True, "Use a release with all sources rechecked")
    need(proof == (digest(cut), digest(checks)), "Receipt changed during review")
    setting = data["inputs"]
    row = next((s for s in setting["shots"] if s["id"] == shot), None)
    need(row is not None, "The named shot must be in both releases")
    recipe = row.pop("recipe_sha256")
    return setting, movie, recipe, data, proof


def check(before, after, shot):
    paths = tuple(Path(p) for p in (before, after))
    old, new = [_snapshot(p, shot) for p in paths]
    settings, first, a, left, _ = old
    current, second, b, right, _ = new
    need(settings == current, "A second camera, the edit or the finishing settings changed")
    need(a != b and first != second, "Choose two renders of the same shot")
    need(left["projections_sha256"] == right["projections_sha256"], "Projected graphics changed")
    row = next(x for x in settings["shots"] if x["id"] == shot)
    start, end = row["start"], row["end"]
    changed = []
    for n, (x, y) in enumerate(zip(left["source_frames"], right["source_frames"], strict=True)):
        need(x[1] == y[1], f"Projection changed at frame {n}")
        if x[0] != y[0]:
            need(start <= n < end, f"Unexpected replacement at frame {n}")
            changed.append(n)
    need(changed, "Replacement has no new source pictures")
    audio, other = [_audio(p) for p in paths]
    target = settings["frames"] * settings["sample_rate"] // settings["fps"]
    need(
        audio == other and 0 <= audio["samples_per_channel"] - target < 1024,
        "The decoded soundtracks must match",
    )
    for path, snapshot in zip(paths, (old, new), strict=True):
        need(snapshot == _snapshot(path, shot), "Release changed during review")
    return dict(
        schema="pika-retake-v1",
        episode=settings["episode"],
        mode=settings["mode"],
        fps=settings["fps"],
        size=settings["size"],
        frames=settings["frames"],
        movies=[first, second],
        shot=shot,
        recipe_sha256=[a, b],
        start=start,
        end_exclusive=end,
        changed_source_frames=changed,
        unchanged_source_count=settings["frames"] - len(changed),
        stereo_f32le=audio,
        timeline_samples_per_channel=target,
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("--shot", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        result = check(args.before, args.after, args.shot)
        need(
            args.out.suffix == ".json" and not args.out.exists() and not args.out.is_symlink(),
            "Choose a new JSON output",
        )
        write(args.out, result)
        print(
            f"{len(result['changed_source_frames'])} new pictures in {args.shot}. {result['unchanged_source_count']} unchanged. Same decoded stereo."
        )
    except (OSError, ValueError, KeyError, IndexError, TypeError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
