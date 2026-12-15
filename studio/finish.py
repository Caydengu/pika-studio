"""Contact prints and CFR H.264 conform from verified shot-local renders."""

from hashlib import sha256
from io import BytesIO
from itertools import pairwise
from pathlib import Path
import subprocess
import sys
from uuid import uuid4

import cv2
import numpy as np
from PIL import Image, ImageDraw

from . import look
from .graphics import labels, stroke, track
from .provenance import audio_input, check_stages, cut_inputs, default_movie, publish
from .project import executable, need
from .renderer import folder, sequence
from .titles import burn, font, load


def sheet(ep, shots, scale, samples, output=None):
    path = ep.output(output or ep.path("contact.jpg"))
    w, h = 270, round(ep.height * 270 / ep.width)
    film = Image.new("RGB", ((w + 4) * 3 + 12, (h + 38) * len(shots) + 8), "#111315")
    draw = ImageDraw.Draw(film)
    for i, shot in enumerate(shots):
        stage = folder(ep, shot, scale, samples)
        for j, local in enumerate(shot.frames("bookends")):
            frame = shot.start + local - 1
            n = ep.local(shot, frame)
            x, y = 8 + (w + 4) * j, 8 + i * (h + 38)
            with Image.open(stage / f"{n:04d}.png") as src:
                film.paste(src.resize((w, h), Image.Resampling.LANCZOS), (x, y))
            draw.text(
                (x + 2, y + h + 6),
                f"{shot.id}     {frame / ep.fps:06.2f} s     {n:03d}",
                fill="#cdd6db",
                font=font(16, 550),
            )
    path.parent.mkdir(exist_ok=True, parents=True)
    film.save(path, quality=94)
    return path


def cut(
    ep,
    shots,
    scale,
    samples,
    output=None,
    clean=False,
    silent=False,
    crf=16,
    *,
    graphics=True,
    native=False,
    external_mix=None,
    graphics_only=False,
):
    if output:
        output = ep.output(output)
    need(shots, "Select at least one shot")
    need(
        all(a.end == b.start for a, b in pairwise(shots)), "Render a contiguous range in timeline order"
    )
    need(not silent or external_mix is None, "Choose either silent or an external mix")
    need(0 <= crf <= 40, "CRF out of range")
    need(not graphics_only or graphics and not clean, "Choose one overlay mode")
    if clean:
        mode = "clean"
    elif graphics_only:
        mode = "graphics-only"
    else:
        mode = "captioned" if graphics else "captions-only"

    def inputs_now():
        audio = audio_input(ep, silent, external_mix)
        return cut_inputs(ep, shots, mode, scale, samples, native, crf, audio)

    settings = look.for_timeline(ep)
    choices = {}
    for shot in shots:
        take, offset = ep.take(shot)
        for n in range(shot.start, shot.end):
            # Preserve grain on the original frame, including when shots move.
            choices[n] = (take.start + offset + n - shot.start, settings[shot.id])
    inputs = inputs_now()
    paths = sequence(ep, scale, samples, shots)
    start, end = shots[0].start, shots[-1].end
    size = tuple(inputs["size"])
    approved = check_stages(inputs, paths)
    if None in approved:
        print(
            "Proof only. Missing approved frames. Run studio.frame_manifest on the reviewed source and recut for release.",
            file=sys.stderr,
        )
    marks = track(ep, shots, paths) if inputs["graphics"] else {}
    cues = load(ep) if inputs["captions"] else ()
    slot = {n: c.text for c in cues for n in range(c.start, c.end)}
    movie = (
        Path(output)
        if output
        else default_movie(ep, shots, mode, scale, samples, native, crf, inputs["audio"])
    )
    movie.parent.mkdir(exist_ok=True, parents=True)
    tmp = movie.with_suffix(f".{uuid4().hex}.part.mp4")
    w, h = size
    cmd = [
        executable("ffmpeg"),
        "-v",
        "error",
        "-nostdin",
        "-y",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "bgr24",
        "-s",
        f"{w}x{h}",
        "-framerate",
        str(ep.fps),
        "-i",
        "pipe:0",
    ]
    if not silent:
        mix = external_mix if external_mix is not None else ep.path("audio", "master.wav")
        cmd += [
            "-ss",
            f"{start / ep.fps:.9f}",
            "-t",
            f"{(end - start) / ep.fps:.9f}",
            "-i",
            str(mix),
            "-map",
            "0:v:0",
            "-map",
            "1:a:0",
            "-c:a",
            "aac",
            "-b:a",
            "384k",
            "-ar",
            str(ep.sr),
        ]
    # MP4 otherwise uses 1,000 ticks per second for its edit list. Rounding
    # an end time down can hide the last partial AAC frame. Preserve the
    # old whole-millisecond files and use the shared sample grid otherwise.
    if (end - start) * 1000 % ep.fps:
        cmd += ["-movie_timescale", str(ep.sr)]
    cmd += [
        "-threads",
        "6",
        "-filter_threads",
        "2",
        "-vf",
        # FFmpeg 8's scaler can drop primaries and transfer set on the output.
        # Stamp the display parameters after the actual RGB → YUV conversion.
        "scale=out_color_matrix=bt709:out_range=tv:flags=accurate_rnd+full_chroma_int,"
        "setsar=1,format=yuv420p,setparams=range=tv:color_primaries=bt709:color_trc=bt709:colorspace=bt709",
        "-color_primaries",
        "bt709",
        "-color_trc",
        "bt709",
        "-colorspace",
        "bt709",
        "-color_range",
        "tv",
        "-c:v",
        "libx264",
        "-preset",
        "slow" if scale >= 100 else "fast",
        "-crf",
        str(crf),
        "-g",
        str(ep.fps * 2),
        "-fps_mode",
        "cfr",
        "-movflags",
        "+faststart",
        "-metadata",
        f"title={ep.data['title']}",
        "-metadata",
        "comment=Original 3D documentary reconstruction. Some images are illustrative.",
        str(tmp),
    ]
    cv2.setNumThreads(2)
    png_hashes = []
    try:
        with subprocess.Popen(cmd, stdin=subprocess.PIPE) as output_stream:
            try:
                for n, path in enumerate(paths, start):
                    raw = path.read_bytes()
                    png_hashes.append(sha256(raw).hexdigest())
                    row = approved[n - start]
                    need(row is None or row[0] == png_hashes[-1], f"Source PNG changed at {path}")
                    with Image.open(BytesIO(raw)) as src:
                        need(src.size == ep.size(scale), f"Changed image dimensions at {n}")
                        frame = cv2.cvtColor(np.asarray(src.convert("RGB")), cv2.COLOR_RGB2BGR)
                    if frame.shape[1::-1] != size:
                        frame = cv2.resize(frame, size, interpolation=cv2.INTER_AREA)
                    frame = look.process(frame, *choices[n])
                    if n in marks:
                        stroke(frame, *marks[n], caption=slot.get(n))
                    if inputs["graphics"]:
                        labels(ep, n, frame)
                    if n in slot:
                        burn(frame, slot[n])
                    output_stream.stdin.write(memoryview(frame))
            finally:
                output_stream.stdin.close()
            need(output_stream.wait() == 0, "Video encoder failed")
        need(inputs == inputs_now(), "Cut inputs changed during assembly. Assemble again")
        need(check_stages(inputs, paths) == approved, "Stage changed during assembly")
        publish(movie, tmp, inputs, png_hashes, marks, approved)
    finally:
        tmp.unlink(missing_ok=True)
    return movie
