"""Audit picture, sound and source times from one edit list."""

from pathlib import Path

from .project import NAME, need, ff, write


def marks(ep):
    result = {}
    for key, n in ep.data.get("events", {}).items():
        need(
            NAME.fullmatch(key) and type(n) is int and 0 <= n < ep.total,
            f"Out-of-range event or invalid name {key}",
        )
        shot = next(s for s in ep.shots if s.start <= n < s.end)
        result[key] = dict(
            frame=n,
            shot=shot.id,
            local=n - shot.start + 1,
            time=round(n / ep.fps, 6),
            sample=n * (ep.sr // ep.fps),
        )
    return result


def moments(ep):
    """One excerpt per time, retaining the cut and every simultaneous event."""
    by_frame = {}
    for shot in ep.shots[1:]:
        by_frame[shot.start] = dict(cut=shot.id, events=[])
    for key, item in marks(ep).items():
        at = by_frame.setdefault(item["frame"], dict(cut=None, events=[]))
        at["events"].append(key)
    return {n: by_frame[n] for n in sorted(by_frame)}


def windows(ep, movie, span):
    """Re-encode diagnostic excerpts on the original frame and sample clock."""
    need(0 < span <= ep.fps * 5, "Choose at most five seconds on either side")
    root = ep.path("windows", Path(movie).stem)
    root.mkdir(parents=True, exist_ok=True)
    index = []
    for n, record in moments(ep).items():
        name = record["cut"] or record["events"][0]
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
        index.append(dict(frame=n, id=name, first=first, stop=limit, movie=path.name, **record))
    write(root / "index.json", index)
    return root
