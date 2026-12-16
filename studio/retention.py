"""Map a checked master to the intervals in a YouTube audience retention report."""

import argparse
from base64 import b64encode
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from .checked_picture import checked, check_sidecars
from .project import Episode, atomic_output, digest, executable, fingerprint, need, read
from .titles import load

TEMPLATE = Path(__file__).with_suffix(".html")
PLACE = "<!-- cut-data -->"
INTERVALS = 100


def intervals(total, shots, cards, events):
    """Match exclusive ends on an integer grid of hundredths of one frame.

    The API reports elapsedVideoTimeRatio 0.01 through 1.00. Each denotes
    the *end* of its interval. A midpoint still can omit a nearby transition.
    """
    need(type(total) is int and total > 0, "Check frame count")
    result = []
    for k in range(INTERVALS):
        lo, hi = k * total, (k + 1) * total

        def overlaps(a, b, lo=lo, hi=hi):
            return a * INTERVALS < hi and b * INTERVALS > lo

        middle = (lo + hi) // (2 * INTERVALS)
        labels = [s["id"] for s in shots if overlaps(s["start"], s["end"])]
        need(labels, "Gap in shot coverage")
        picture = next(s for s in shots if s["start"] <= middle < s["end"])
        result.append(
            dict(
                frame=middle,
                local=middle - picture["start"] + picture.get("source_in", 0) + 1,
                picture=picture["id"],
                shots=labels,
                cards=[q.text for q in cards if overlaps(q.start, q.end)],
                beats=[
                    name
                    for name, f in sorted(events.items(), key=lambda pair: pair[1])
                    if lo <= f * INTERVALS < hi
                ],
            )
        )
    return result


def spoken_views(total, fps, views, words):
    """One item per audience bin. Align exact bin edges to four-decimal word times and authored frames."""
    need(type(fps) is int and fps > 0 and type(total) is int and total > 0, "Check the edit clock")
    clock = (
        None
        if words is None
        else [
            (round(w["start"] * 10000), round(w["end"] * 10000), w["word"])
            for w in words
            if w["end"] > w["start"]
        ]
    )
    rows = []
    for k in range(INTERVALS):
        lo, hi = k * total, (k + 1) * total
        spans = [
            j
            for j, v in enumerate(views, 1)
            if v["start"] * INTERVALS < hi and v["end"] * INTERVALS > lo
        ]
        changes = [v["start"] for v in views[1:] if lo <= v["start"] * INTERVALS < hi]
        heard = (
            None
            if clock is None
            else [
                t
                for a, b, t in clock
                if a < b and a * fps * INTERVALS < hi * 10000 and b * fps * INTERVALS > lo * 10000
            ]
        )
        rows.append(dict(views=spans, changes=changes, words=heard))
    return rows


def _context(ep, movie, film):
    """In a history room, put verified word overlap and real camera changes beside the original clip IDs."""
    from . import checked_picture, cut_sheet, pacing

    need(
        film.get("picture_receipts") == checked_picture.snapshot(movie, ep=ep),
        "Use the same audited picture",
    )
    clock = pacing.report(ep)["shots"]
    words = cut_sheet._words(ep)
    return dict(
        views=clock,
        spans=spoken_views(ep.total, ep.fps, clock, words),
        word_clock=fingerprint(words) if words is not None else None,
        inputs=pacing.inputs(ep),
    )


def snapshot(movie, *, review=None):
    movie = Path(movie)
    path = movie.with_suffix(".cut.json")
    receipt = digest(path)
    _, film, _, _ = checked(movie, allow_captions=True)
    data = read(path)["inputs"]
    need(digest(path) == receipt, "Receipt changed during inspection")
    ep = Episode(data["episode"], variant=data["variant"])
    need(
        digest(ep.home / "episode.json") == data["episode_file_sha256"]
        and fingerprint(ep.data) == data["edit_sha256"]
        and (
            not ep.parent
            or digest(ep.parent.home / "episode.json") == data["source_episode_file_sha256"]
        ),
        "Use the episode files from this release",
    )
    if data["captions"]:
        need(
            digest(ep.home / "edit/captions.json") == data["captions_sha256"],
            "Use the released caption sheet",
        )
        cards = load(ep)
    else:
        cards = []
    if stamps := film.get("picture_receipts"):
        need(stamps["captions"] == len(cards), "Picture report and caption count disagree")
        check_sidecars(movie, stamps)
    shots = data["shots"]
    need(
        ep.fps == data["fps"]
        and ep.total == data["frames"]
        and [(s.id, s.start, s.end) for s in ep.shots]
        == [(s["id"], s["start"], s["end"]) for s in shots],
        "Shot times do not match the release",
    )
    for shot, portion in zip(ep.shots, shots, strict=True):
        need(ep.take(shot)[1] == portion.get("source_in", 0), "Different source range")
    if review is not None:
        need(
            (ep.name, ep.variant, ep.data) == (review.name, review.variant, review.data),
            "Review the same edition",
        )
        film["review_context"] = _context(review, movie, film)
    return dict(
        **film,
        schema="pika-intervals-v1",
        title=ep.data["title"],
        episode=ep.name,
        fps=ep.fps,
        mode=data["mode"],
        size=data["size"],
        shots=[dict(id=s.id, start=s.start, end=s.end) for s in ep.shots],
        cue_frames=sorted(set(ep.data.get("events", {}).values())),
        card_spans=[[q.start, q.end] for q in cards],
        intervals=intervals(ep.total, shots, cards, ep.data.get("events", {})),
    )


def pictures(movie, rows):
    frames = sorted({row["frame"] for row in rows})
    selection = "+".join(f"eq(n\\,{n})" for n in frames)
    with TemporaryDirectory(prefix="pika-audience-") as work:
        folder = Path(work)
        cmd = [
            executable("ffmpeg"),
            "-nostdin",
            "-v",
            "error",
            "-threads",
            "3",
            "-i",
            str(movie),
            "-an",
            "-sn",
            "-map",
            "0:v:0",
            "-filter_threads",
            "2",
            "-vf",
            f"select={selection},scale=360:-2:flags=lanczos,setsar=1",
            "-fps_mode",
            "passthrough",
            "-q:v",
            "3",
            "-threads:v",
            "2",
            str(folder / "%04d.jpg"),
        ]
        subprocess.run(cmd, check=True)
        files = sorted(folder.glob("*.jpg"))
        need(len(files) == len(frames), "Incomplete preview strip")
        return {n: b64encode(f.read_bytes()).decode("ascii") for n, f in zip(frames, files, strict=True)}


def export(movie, out, *, review=None):
    movie = Path(movie).resolve(strict=True)
    out = Path(out)
    need(
        out.suffix.lower() == ".html" and not out.exists() and not out.is_symlink(),
        "Choose a new HTML file",
    )
    options = {} if review is None else {"review": review}
    data = snapshot(movie, **options)
    strip = pictures(movie, data["intervals"])
    need(snapshot(movie, **options) == data, "The movie or edit changed during extraction")
    template = TEMPLATE.read_text(encoding="utf-8")
    need(template.count(PLACE) == 1, "Check the retention template")
    payload = json.dumps(dict(**data, strip=strip), separators=(",", ":"), allow_nan=False)
    body = payload.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    page = template.replace(PLACE, '<script type="application/json" id="cut">' + body + "</script>")
    need(not out.exists() and not out.is_symlink(), "Output already exists")
    with atomic_output(out) as f:
        f.write(page.encode())
    return dict(
        movie_sha256=data["sha256"], preview_sha256=sha256(page.encode()).hexdigest(), stills=len(strip)
    )


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "movie",
        type=Path,
        help="Master with a cut receipt and release checks or technical and picture checks",
    )
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args(argv)
    try:
        result = export(a.movie, a.out)
    except (
        OSError,
        RuntimeError,
        ValueError,
        TypeError,
        KeyError,
        AttributeError,
        subprocess.CalledProcessError,
    ) as exc:
        p.error(str(exc))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
