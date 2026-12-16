"""Compare the timing of a projected line with one shared player clock and soundtrack."""

import argparse
from base64 import b64encode
from dataclasses import asdict
from hashlib import sha256
from html import escape
from io import BytesIO
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

import cv2
import numpy as np
from PIL import Image

from . import graphics, look, provenance, renderer, sizes, titles
from .compare_edits import _checked
from .project import Episode, digest, executable, fingerprint, need, read, write
from .screening import FONT, OFL, _safe

TILE = (576, 1024)
TEMPLATE = Path(__file__).with_suffix(".html")
NAMES = ("Original", "Constant speed", "Later start")


def curves(span, frame, delay):
    """The first sample is one step into the run. Full and end never move."""
    need(type(delay) is int and 0 < delay < span.full - span.start, "Delay must leave time to draw")
    samples = []
    for offset, linear in ((0, False), (0, True), (delay, False)):
        start = span.start + offset
        if not start <= frame < span.end:
            samples.append(None)
            continue
        t = min(1.0, (frame + 1 - start) / (span.full + 1 - start))
        alpha = min(1.0, (frame + 1 - start) / 3, (span.end - frame) / 4)
        samples.append((t if linear else t * t * (3 - 2 * t), alpha))
    return samples


def _load(movie, ep):
    _, movie_id, _, _ = _checked(movie)
    receipt = read(movie.with_suffix(".cut.json"))
    data = receipt["inputs"]
    need(
        data["episode"] == ep.name
        and data["variant"] is None
        and data["mode"] == "captioned"
        and not data["native"]
        and data["size"] == [1080, 1920]
        and data["sample_rate"] == 48000,
        "Use a checked, captioned 1080 × 1920 edit and its house mix",
    )
    now = provenance.cut_inputs(
        ep,
        ep.shots,
        "captioned",
        data["scale"],
        data["samples_override"],
        False,
        data["crf"],
        provenance.audio_input(ep),
    )
    need(
        now == data and movie_id["sha256"] == receipt["movie_sha256"],
        "Use the same cut inputs as the released HD film",
    )
    return receipt


def _render(ep, shot, frame, src, slot, mark, span, delay):
    rows = curves(span, frame, delay)
    need((mark[1:] if mark else None) == rows[0], "The first treatment differs from the film")
    take, offset = ep.take(shot)
    with Image.open(BytesIO(src)) as im:
        raw = cv2.cvtColor(np.asarray(im.convert("RGB")), cv2.COLOR_RGB2BGR)
    base = look.process(
        cv2.resize(raw, (1080, 1920), interpolation=cv2.INTER_AREA),
        take.start + offset + frame - shot.start,
        look.for_timeline(ep)[shot.id],
    )
    tiles = {}
    for r in rows:
        if r in tiles:
            continue
        picture = base.copy()
        if r:
            graphics.stroke(picture, mark[0], *r, caption=slot.get(frame))
        graphics.labels(ep, frame, picture)
        if frame in slot:
            titles.burn(picture, slot[frame])
        tiles[r] = cv2.resize(picture, TILE, interpolation=cv2.INTER_AREA)
    views = [tiles[r] for r in rows]
    changes = [int(np.count_nonzero(np.any(view != views[0], axis=2))) for view in views[1:]]
    need(not any(changes) or span.start <= frame < span.full, "Variant escaped the timing window")
    return np.ascontiguousarray(np.hstack(views)), dict(
        frame=frame, curve=rows, endpoints=mark[0].tolist() if mark else None, changed_pixels=changes
    )


def _command(ep, start, stop, path):
    need(ep.sr % ep.fps == 0, "Use an integer audio clock")
    step = ep.sr // ep.fps
    # All three pictures share a video stream. A selection moves a viewport,
    # so even a rapid switch during play never causes a seek or a sound change.
    return [
        executable("ffmpeg"),
        "-v",
        "error",
        "-nostdin",
        "-n",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "bgr24",
        "-s",
        f"{3 * TILE[0]}x{TILE[1]}",
        "-framerate",
        str(ep.fps),
        "-i",
        "pipe:0",
        "-i",
        str(ep.path("audio", "master.wav")),
        "-map",
        "0:v:0",
        "-map",
        "1:a:0",
        "-af",
        f"atrim=start_sample={start * step}:end_sample={stop * step},asetpts=PTS-STARTPTS",
        "-movie_timescale",
        str(ep.sr),
        "-c:a",
        "aac",
        "-b:a",
        "320k",
        "-threads",
        "5",
        "-filter_threads",
        "2",
        "-vf",
        "scale=out_color_matrix=bt709:out_range=tv:flags=accurate_rnd+full_chroma_int,setsar=1,format=yuv420p,setparams=range=tv:color_primaries=bt709:color_trc=bt709:colorspace=bt709",
        "-c:v",
        "libx264",
        "-preset",
        "medium",
        "-crf",
        "13",
        "-g",
        str(ep.fps),
        "-fps_mode",
        "cfr",
        "-movflags",
        "+faststart",
        str(path),
    ]


def _decoded(path, fps, count, samples, span, first):
    """Compare the lossy outputs at phone size. Decoders may append AAC padding."""
    streams = json.loads(
        subprocess.check_output(
            [executable("ffprobe"), "-v", "error", "-show_streams", "-of", "json", str(path)]
        )
    )["streams"]
    video, audio = streams
    need(
        (video["width"], video["height"], video["r_frame_rate"]) == (TILE[0] * 3, TILE[1], f"{fps}/1")
        and audio["channels"] == 2
        and audio["time_base"] == "1/48000"
        and audio["duration_ts"] == samples,
        "Mismatched film clock",
    )
    sound = sizes._audio(path)
    need(samples <= sound["samples_per_channel"] < samples + 1024, "Check AAC decoding")
    peak = 0.0
    with sizes.reduced(path, 864, 512) as stream:
        for n in range(first, first + count):
            tile = sizes._picture(stream, 864, 512)
            if not span.start <= n < span.full:
                a, b, c = np.split(tile, 3, axis=1)
                peak = max(peak, float(cv2.absdiff(a, b).mean()), float(cv2.absdiff(a, c).mean()))
    need(peak < 2.0, "Review the large difference from compression outside the test window")
    return dict(
        stereo_f32le=sound, samples=samples, decoded_frames=count, max_mean_outside=round(peak, 6)
    )


def render(movie, episode, first, stop, delay, out):
    ep = Episode(episode)
    receipt = _load(movie, ep)
    data = receipt["inputs"]
    need(
        type(first) is int
        and type(stop) is int
        and 0 <= first < stop <= ep.total
        and stop - first <= ep.fps * 20,
        "Choose up to 20 seconds",
    )
    spans = [c for c in graphics.spans(ep) if c.start < stop and c.end > first]
    need(
        len(spans) == 1 and first < spans[0].start and spans[0].end < stop,
        "Include exactly one complete measurement, with handles",
    )
    span = spans[0]
    curves(span, first, delay)
    cues = titles.load(ep)
    need(
        not any(t.start < first < t.end or t.start < stop < t.end for t in cues), "Use complete captions"
    )
    slot = {n: t.text for t in cues for n in range(t.start, t.end)}
    shots = [s for s in ep.shots if s.start < stop and s.end > first]
    paths = renderer.sequence(ep, data["scale"], data["samples_override"], shots)
    part = data | dict(shots=[r for r in data["shots"] if r["start"] < stop and r["end"] > first])
    begin = shots[0].start
    approved = provenance.check_stages(part, paths)
    need(
        approved == receipt["source_frames"][begin : shots[-1].end],
        "Source approvals differ from release",
    )
    track = graphics.track(ep, shots, paths)
    current = {n: s for s in shots for n in range(s.start, s.end)}
    records = []
    cv2.setNumThreads(2)
    with subprocess.Popen(_command(ep, first, stop, out), stdin=subprocess.PIPE) as proc:
        try:
            for n in range(first, stop):
                src = paths[n - begin].read_bytes()
                need(sha256(src).hexdigest() == approved[n - begin][0], f"Changed source at {n}")
                img, row = _render(ep, current[n], n, src, slot, track.get(n), span, delay)
                proc.stdin.write(memoryview(img))
                if span.start <= n < span.end:
                    records.append(row)
        finally:
            proc.stdin.close()
        need(proc.wait() == 0, "Comparison encode failed")
    need(all(any(r["changed_pixels"][i] for r in records) for i in range(2)), "Missing test differences")
    need(
        provenance.check_stages(part, paths) == approved and _load(movie, ep) == receipt,
        "Inputs changed during comparison",
    )
    counts = _decoded(out, ep.fps, stop - first, (stop - first) * (ep.sr // ep.fps), span, first)
    return dict(
        schema="pika-line-test-v1",
        episode=ep.name,
        source=receipt["movie_sha256"],
        approval_sha256=fingerprint(receipt["source_frames"][first:stop]),
        frames=[first, stop],
        fps=ep.fps,
        span=asdict(span),
        delay=delay,
        order=NAMES,
        tile=TILE,
        movie=digest(out),
        metrics=counts,
        measurement=records,
    )


def _page(record, media):
    need(digest(media) == record["movie"], "Media no longer matches the test")
    text = TEMPLATE.read_text(encoding="utf-8")
    fields = {
        "@@FONT@@": b64encode(FONT.read_bytes()).decode("ascii"),
        "@@OFL@@": escape(OFL.read_text(encoding="utf-8")),
        "@@INFO@@": _safe(record),
        "@@VIDEO@@": b64encode(media.read_bytes()).decode("ascii"),
    }
    need(all(text.count(k) == 1 for k in fields), "Check motion study template")
    return re.sub("|".join(fields), lambda match: fields[match.group()], text).encode("utf-8")


def save(out, record, media):
    out = Path(out).absolute()
    sibling = out.with_suffix(".json")
    need(
        out.suffix.lower() == ".html"
        and all(not p.exists() and not p.is_symlink() for p in (out, sibling)),
        "Choose new HTML and JSON destinations",
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    page = _page(record, media)
    with out.open("xb") as stream:
        stream.write(page)
    write(sibling, record)
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("episode")
    parser.add_argument("movie", type=Path)
    parser.add_argument(
        "--frames",
        type=int,
        nargs=2,
        metavar=("FIRST", "STOP"),
        required=True,
        help="Zero-based film frames, stop exclusive",
    )
    parser.add_argument("--delay", type=int, default=6)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    try:
        with TemporaryDirectory() as temp:
            media = Path(temp) / "timing.mp4"
            record = render(args.movie, args.episode, *args.frames, args.delay, media)
            print(save(args.out, record, media))
    except (ValueError, KeyError, OSError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
