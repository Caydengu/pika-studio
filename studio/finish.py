"""Contact prints and CFR H.264 conform from verified shot-local renders."""

from itertools import pairwise
from pathlib import Path
import subprocess

import cv2
import numpy as np
from PIL import Image, ImageDraw

from .graphics import stroke, track
from .project import executable, need
from .renderer import folder, sequence
from .titles import burn, font, load


def sheet(ep, shots, scale, samples, output=None):
    w, h = 270, round(ep.height * 270 / ep.width)
    film = Image.new("RGB", ((w + 4) * 3 + 12, (h + 38) * len(shots) + 8), "#111315")
    draw = ImageDraw.Draw(film)
    for i, shot in enumerate(shots):
        stage = folder(ep, shot, scale, samples)
        for j, n in enumerate(shot.frames("bookends")):
            x, y = 8 + (w + 4) * j, 8 + i * (h + 38)
            with Image.open(stage / f"{n:04d}.png") as src:
                film.paste(src.resize((w, h), Image.Resampling.LANCZOS), (x, y))
            draw.text(
                (x + 2, y + h + 6),
                f"{shot.id}     {(shot.start + n - 1) / ep.fps:06.2f} s     {n:03d}",
                fill="#cdd6db",
                font=font(16, 550),
            )
    path = output or ep.path("contact.jpg")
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
):
    need(
        all(a.end == b.start for a, b in pairwise(shots)), "Render a contiguous range in timeline order"
    )
    need(not silent or external_mix is None, "Choose either silent or an external mix")
    need(0 <= crf <= 40, "CRF out of range")
    paths = sequence(ep, scale, samples, shots)
    start, end = shots[0].start, shots[-1].end
    size = ep.size(scale if native else min(scale, 100))
    marks = track(ep, shots, paths) if graphics and not clean else {}
    cues = () if clean else load(ep)
    slot = {n: c.text for c in cues for n in range(c.start, c.end)}
    movie = output or ep.path(f"{ep.name}{'-clean' if clean else ''}.mp4")
    movie = Path(movie)
    movie.parent.mkdir(exist_ok=True, parents=True)
    tmp = movie.with_suffix(".part.mp4")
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
        from .sound import checked_master

        mix = checked_master(ep, external_mix)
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
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as output_stream:
        try:
            for n, path in enumerate(paths, start):
                with Image.open(path) as src:
                    frame = cv2.cvtColor(np.asarray(src.convert("RGB")), cv2.COLOR_RGB2BGR)
                if frame.shape[1::-1] != size:
                    frame = cv2.resize(frame, size, interpolation=cv2.INTER_AREA)
                if n in marks:
                    stroke(frame, *marks[n], caption=slot.get(n))
                if n in slot:
                    burn(frame, slot[n])
                output_stream.stdin.write(memoryview(frame))
        finally:
            output_stream.stdin.close()
        need(output_stream.wait() == 0, "Video encoder failed")
    tmp.replace(movie)
    return movie
