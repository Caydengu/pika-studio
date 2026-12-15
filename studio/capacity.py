"""Estimate serial render time and storage from the selected takes, without starting Blender."""

import argparse
import json
from math import ceil, isfinite
from pathlib import Path
import statistics

from . import frame_manifest, renderer
from .project import Episode, digest, fingerprint, need, read


def _read_times(file, count):
    """Each local frame gets the most recent measurement in the append-only log."""
    last = {}
    bad = 0
    if file.exists():
        need(file.is_file() and not file.is_symlink(), "Use a regular timing log")
        with file.open("rb") as stream:
            for raw in stream:
                # Blender flushes after each newline. Ignore partial appends until the next scan.
                try:
                    row = json.loads(raw)
                    i, t, size = row["frame"], row["seconds"], row["bytes"]
                    if not (
                        raw.endswith(b"\n")
                        and type(i) is int
                        and 1 <= i <= count
                        and type(t) in (int, float)
                        and 0 < t < 1e8
                        and isfinite(t)
                        and type(size) is int
                        and size > 0
                    ):
                        raise ValueError("invalid sample")
                except (TypeError, KeyError, ValueError, OverflowError):
                    bad += 1
                    continue
                last[i] = (t, size)
    return last, bad


def _indices(numbers):
    """Compact inclusive ranges for human reference, using Blender frame numbers."""
    runs = []
    for n in numbers:
        if runs and runs[-1][1] == n - 1:
            runs[-1][1] = n
        else:
            runs.append([n, n])
    return runs


def _scan(ep, cut, scale, samples, check):
    src, skip = ep.take(cut)
    spec = renderer.recipe(ep, cut, scale, samples)
    uid = fingerprint(spec)
    stage = (ep.parent or ep).path("frames", src.id, uid[:16])
    need(stage.resolve() == stage, "Choose a direct render directory")
    if stage.exists():
        brief = stage / "recipe.json"
        need(
            brief.is_file() and not brief.is_symlink() and read(brief) == spec,
            f"Wrong recipe for {src.id}",
        )
    indexed = frame_manifest.load(stage, uid)
    timing, skipped = _read_times(stage / "timing.jsonl", src.count)
    dimensions = tuple(spec["size"])
    missing, unindexed, changed = [], [], []
    times, sizes, timed = [], [], []
    for n in range(skip + 1, skip + cut.count + 1):
        file = stage / f"{n:04d}.png"
        side = file.with_suffix(".projection.json")
        need(not file.is_symlink() and not side.is_symlink(), "Use direct frame files")
        if not renderer.frame_ok(stage, src, n, dimensions):
            missing.append(n)
            continue
        entry = indexed.get(str(n))
        if entry is None:
            unindexed.append(n)
        elif check:
            if not (
                isinstance(entry, list)
                and len(entry) == 3
                and entry[2] in {"approved", "rendered"}
                and entry[:2] == [digest(file), digest(side) if src.locators else None]
            ):
                changed.append(n)
                continue
        size = file.stat().st_size
        sizes.append(size)
        if n in timing and timing[n][1] == size:
            times.append(timing[n][0])
            timed.append(n)
    times.sort()
    q50 = statistics.median(times) if times else None
    q90 = times[ceil(0.90 * len(times)) - 1] if times else None
    mid = statistics.median(sizes) if sizes else None
    probes = sorted({skip + j for j in cut.frames("bookends")})
    return dict(
        shot=src.id,
        recipe_sha256=uid,
        samples=spec["samples"],
        wanted=cut.count,
        first=skip + 1,
        last=skip + cut.count,
        available=len(sizes),
        png_bytes=sum(sizes),
        unindexed=_indices(unindexed),
        mismatched=_indices(changed),
        missing=_indices(missing),
        untimed=len(sizes) - len(times),
        timed=len(times),
        bad_log_rows=skipped,
        probe_frames=[n for n in probes if n not in timed],
        measured_seconds=round(sum(times), 3),
        median_seconds=q50,
        p90_seconds=q90,
        pending_seconds=_remaining(q50, len(missing)),
        slower_seconds=_remaining(q90, len(missing)),
        pending_png_bytes=_remaining(mid, len(missing)),
    )


def _remaining(rate, count):
    if not count:
        return 0
    return None if rate is None else round(rate * count, 3)


def _combine(rows, key):
    values = [r[key] for r in rows]
    return None if None in values else round(sum(values), 3)


def estimate(ep, shots="all", *, scale=100, samples=None, check=False):
    need(
        type(scale) is int and (samples is None or (type(samples) is int and samples > 0)),
        "Check scale and samples",
    )
    size = ep.size(scale)
    selected = ep.select(shots)
    need(selected and len({s.id for s in selected}) == len(selected), "List each shot exactly once")
    rows = [_scan(ep, c, scale, samples, check) for c in selected]
    measures = (
        "wanted",
        "available",
        "timed",
        "png_bytes",
        "measured_seconds",
        "pending_seconds",
        "slower_seconds",
        "pending_png_bytes",
    )
    totals = {k: _combine(rows, k) for k in measures}
    totals["missing"] = sum(b - a + 1 for row in rows for a, b in row["missing"])
    totals["mismatched"] = sum(b - a + 1 for row in rows for a, b in row["mismatched"])
    totals["unindexed"] = sum(b - a + 1 for row in rows for a, b in row["unindexed"])
    totals["unknown_time"] = [r["shot"] for r in rows if r["pending_seconds"] is None]
    totals["estimated_subset_seconds"] = round(sum(r["pending_seconds"] or 0 for r in rows), 3)
    return dict(
        schema="pika-render-survey-v1",
        episode=ep.name,
        variant=ep.variant,
        source=(ep.parent or ep).name,
        scale=scale,
        size=list(size),
        samples=samples,
        checked_indexed_files=check,
        shots=rows,
        totals=totals,
        scope="Current recipe only. Time covers selected frame render calls and PNG writes. It excludes scene setup, queues, retries, old versions, postproduction and unresolved file mismatches.",
    )


def _fmt(n, denom=1):
    return "—" if n is None else f"{n / denom:.2f}"


def _duration(seconds):
    if seconds >= 3600:
        return f"{seconds / 3600:.2f} h"
    if seconds >= 60:
        return f"{seconds / 60:.2f} min"
    return f"{seconds:.3g} s"


def summary(result):
    t = result["totals"]
    w, h = result["size"]
    lines = [
        f"{result['episode']}   {w} × {h}   {t['available']}/{t['wanted']} frames on disk",
        "Shot             Frames     Timed   Median s    P90 s   Left min   PNG MiB   Untimed probes",
    ]
    for r in result["shots"]:
        probes = ",".join(map(str, r["probe_frames"])) or "·"
        lines.append(
            f"{r['shot']:14} {r['available']:4}/{r['wanted']:<4} {r['timed']:6} {_fmt(r['median_seconds']):>10}"
            f" {_fmt(r['p90_seconds']):>8} {_fmt(r['pending_seconds'], 60):>10} {_fmt(r['png_bytes'], 2**20):>9}   {probes}"
        )
    lines += [
        f"{t['timed']} measurements cover {_duration(t['measured_seconds'])} of frame work.",
        f"{t['missing']} files to render. {t['unindexed']} present without an index entry.",
    ]
    if t["unknown_time"]:
        lines.append("No timings for unfinished shots " + ", ".join(t["unknown_time"]) + ".")
        if t["estimated_subset_seconds"]:
            lines.append(
                f"Other pending shots account for {_duration(t['estimated_subset_seconds'])} at their medians."
            )
    elif t["missing"]:
        lines.append(
            f"Pending frame work in series takes about {_duration(t['pending_seconds'])} at shot medians or {_duration(t['slower_seconds'])} at shot P90s."
        )
    if t["pending_png_bytes"]:
        lines.append(f"Allow about {_fmt(t['pending_png_bytes'], 2**30)} GiB for additional PNGs alone.")
    untimed = sum(r["untimed"] for r in result["shots"])
    rejected = sum(r["bad_log_rows"] for r in result["shots"])
    if untimed or rejected:
        lines.append(
            f"{untimed} available frames lack a matching time. Skipped {rejected} incomplete or invalid log rows."
        )
    if result["checked_indexed_files"]:
        lines.append(f"{t['mismatched']} indexed files differ and need separate inspection.")
    else:
        lines.append("Indexed frame hashes were not checked.")
    lines.append(result["scope"])
    return "\n".join(lines)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--episode", default="habakkuk")
    cli.add_argument("--variant")
    cli.add_argument("--build-root", type=Path)
    cli.add_argument("--shots", default="all")
    cli.add_argument("--scale", type=int, default=100)
    cli.add_argument("--samples", type=int)
    cli.add_argument("--check", action="store_true", help="Also rehash all indexed files")
    cli.add_argument("--json", action="store_true")
    a = cli.parse_args()
    try:
        survey = estimate(
            Episode(a.episode, a.variant, a.build_root),
            a.shots,
            scale=a.scale,
            samples=a.samples,
            check=a.check,
        )
    except (OSError, ValueError) as e:
        cli.error(str(e))
    print(json.dumps(survey, indent=2, allow_nan=False) if a.json else summary(survey))


if __name__ == "__main__":
    main()
