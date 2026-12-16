"""Measure picture change in a local constant-rate reference. Never propose an edit from the score."""

import argparse
from collections import deque
from fractions import Fraction
import json
from pathlib import Path
import subprocess

import numpy as np

from studio.project import digest, executable, need


def _stats(rows):
    if not rows:
        return None
    return dict(
        median=round(float(np.median(rows)), 3),
        p90=round(float(np.percentile(rows, 90)), 3),
        mean=round(float(np.mean(rows)), 3),
    )


def measure(frames, fps, *, cuts=None):
    """Every half-second pair and every adjacent pair, area-normalized grayscale."""
    need(type(fps) is int and 2 <= fps <= 120 and fps % 2 == 0, "Need an even integer frame rate")
    declared = cuts is not None
    cuts = [] if cuts is None else list(cuts)
    need(
        all(type(i) is int and i > 0 for i in cuts) and sorted(set(cuts)) == cuts,
        "Use increasing cut indices",
    )
    edges = set(cuts)
    interval = fps // 2
    buf = deque(maxlen=interval)
    all_pairs, within, adjacent, changes = [], [], [], []
    last = 0
    count = 0
    for n, frame in enumerate(frames):
        need(
            frame.dtype == np.uint8 and frame.shape == (96, 96),
            "Use a 96 square grid of grayscale samples",
        )
        image = frame.astype(np.int16)
        if n in edges:
            last = n
        if n:
            val = float(np.abs(image - buf[-1]).mean())
            row = dict(frame=n, seconds=round(n / fps, 4), change=round(val, 3))
            if n in edges:
                changes.append(row)
            adjacent.append(val)
        if n >= interval:
            delta = float(np.abs(image - buf[0]).mean())
            all_pairs.append(delta)
            if declared and n - interval >= last:
                within.append(delta)
        buf.append(image)
        count += 1
    need(count > interval and (not cuts or cuts[-1] < count), "Insufficient samples or invalid cut")

    def candidates(threshold):
        # Suppress weaker responses within 1/8 second, favouring the earlier in a tie.
        found = []
        banned = set()
        gap = (fps - 1) // 8
        for i in np.argsort(-np.array(adjacent), kind="stable"):
            if adjacent[i] < threshold:
                break
            n = int(i) + 1
            if n not in banned:
                found.append(n)
                banned.update(range(n - gap, n + gap + 1))
        return sorted(found)

    sensitivity = {}
    for limit in (12, 18, 24, 30):
        starts = candidates(limit)
        sensitivity[str(limit)] = dict(
            peaks=len(starts), marked=len(edges.intersection(starts)) if declared else None
        )
    peaks = [
        dict(frame=n, seconds=round(n / fps, 4), change=round(adjacent[n - 1], 3))
        for n in candidates(18)
    ]
    views = []
    if declared:
        for a, b in zip([0] + cuts, cuts + [count], strict=True):
            pairs = all_pairs[a : max(a, b - interval)]
            per_frame = adjacent[a : b - 1]
            stats = _stats(pairs) or {}
            views.append(
                dict(
                    first=a,
                    exclusive=b,
                    frames=b - a,
                    half_second_median=stats.get("median"),
                    p90=stats.get("p90"),
                    largest_step=round(max(per_frame), 3) if per_frame else None,
                    step_frame=int(np.argmax(per_frame)) + a + 1 if per_frame else None,
                )
            )
    return dict(
        fps=fps,
        frames=count,
        pairs=len(all_pairs),
        all=_stats(all_pairs),
        within_pairs=len(within),
        within=_stats(within),
        at_boundary=changes,
        peaks=peaks,
        sensitivity=sensitivity,
        views=views,
    )


def _stream(path):
    command = [
        executable("ffmpeg"),
        "-nostdin",
        "-v",
        "error",
        "-xerror",
        "-threads",
        "3",
        "-protocol_whitelist",
        "file",
        "-noautorotate",
        "-i",
        str(path),
        "-map",
        "0:v:0",
        "-an",
        "-sn",
        "-dn",
        "-vf",
        "scale=96:96:flags=area,format=gray",
        "-fps_mode",
        "passthrough",
        "-pix_fmt",
        "gray",
        "-f",
        "rawvideo",
        "-",
    ]
    with subprocess.Popen(command, stdout=subprocess.PIPE) as proc:
        try:
            while data := proc.stdout.read(96 * 96):
                yield np.frombuffer(data, np.uint8).reshape(96, 96)
            need(proc.wait() == 0, "Incomplete reference decode")
        finally:
            if proc.poll() is None:
                proc.kill()


def study(path, cuts=None):
    path = Path(path).resolve(strict=True)
    before = digest(path)
    data = json.loads(
        subprocess.check_output(
            [
                executable("ffprobe"),
                "-v",
                "error",
                "-protocol_whitelist",
                "file",
                "-select_streams",
                "v:0",
                "-show_entries",
                "packet=pts:stream=time_base,avg_frame_rate,width,height",
                "-of",
                "json",
                str(path),
            ]
        )
    )
    info = data["streams"][0]
    pts = sorted(p["pts"] for p in data["packets"])
    rate = Fraction(info["avg_frame_rate"])
    unit = Fraction(info["time_base"])
    step = 1 / (unit * rate)
    need(
        rate.denominator == 1 and all(b - a == step for a, b in zip(pts, pts[1:])),
        "Audit an integer constant-rate copy with a regular presentation clock",
    )
    result = measure(_stream(path), int(rate), cuts=cuts)
    need(
        result["frames"] == len(pts) and before == digest(path),
        "Reference mismatch or incomplete decode",
    )
    return dict(**result, size=[info["width"], info["height"]], sha256=before)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("file", type=Path)
    p.add_argument(
        "--cuts",
        nargs="*",
        type=int,
        help="First frame of each independently identified new view, from zero",
    )
    args = p.parse_args()
    print(json.dumps(study(args.file, args.cuts), indent=2))
