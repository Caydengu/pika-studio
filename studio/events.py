"""Audit picture, sound and source times from one edit list."""

from pathlib import Path

from .project import need, ff, write


def marks(ep):
    result = {}
    for key, n in ep.data["events"].items():
        need(isinstance(n, int) and 0 <= n < ep.total, f"Out-of-range event {key}")
        shot = next(s for s in ep.shots if s.start <= n < s.end)
        result[key] = dict(
            frame=n,
            shot=shot.id,
            local=n - shot.start + 1,
            time=round(n / ep.fps, 6),
            sample=n * (ep.sr // ep.fps),
        )
    return result


def windows(ep, movie, span):
    """Re-encode diagnostic excerpts after decoding the actual master from frame zero."""
    need(0 < span <= ep.fps * 5, "Choose at most five seconds on either side")
    root = ep.path("windows", Path(movie).stem)
    root.mkdir(parents=True, exist_ok=True)
    cuts = {s.start: s.id for s in ep.shots[1:]}
    cuts.update({item["frame"]: key for key, item in marks(ep).items()})
    index = []
    for n, name in sorted(cuts.items()):
        first, limit = max(0, n - span), min(ep.total, n + span)
        path = root / f"{n:04d}-{name}.mp4"
        # Seek just before the requested frame, then trim on the source timebase.
        seek = max(0, first - 2 * ep.fps)
        a, b = first - seek, limit - seek
        per = ep.sr // ep.fps
        ff(
            "-ss",
            f"{seek / ep.fps:.10f}",
            "-i",
            movie,
            "-vf",
            f"trim=start_frame={a}:end_frame={b},setpts=PTS-STARTPTS",
            "-af",
            f"atrim=start_sample={a * per}:end_sample={b * per},asetpts=PTS-STARTPTS",
            "-threads",
            "4",
            "-c:v",
            "libx264",
            "-crf",
            "14",
            "-preset",
            "fast",
            "-c:a",
            "aac",
            "-b:a",
            "256k",
            "-movflags",
            "+faststart",
            path,
        )
        index.append(dict(frame=n, id=name, first=first, stop=limit, movie=path.name))
    write(root / "index.json", index)
    return root
