"""Print a local listening room with matched picture, isolated stems and the actual master."""

import argparse
from base64 import b64encode
from hashlib import sha256
from html import escape
from io import BytesIO
import json
import math
import os
from tempfile import TemporaryDirectory
from pathlib import Path
import subprocess

import cv2
import numpy as np
import soundfile as sf

from . import archive, checked_picture, compare_edits
from .null_test import _decode, UNIT
from .project import Episode, digest, executable, need, read
from .provenance import check_release
from .screening import FONT, OFL

TEMPLATE = Path(__file__).with_suffix(".html")
W, H = 270, 480
LABELS = {"dialogue": "Voice", "foley": "Effects", "score": "Orchestra", "wire": "Motif"}
ORDER = ["dialogue", "score", "wire", "foley"]


def _text(s, limit):
    return (
        isinstance(s, str) and s.strip() == s and 0 < len(s) <= limit and all(c.isprintable() for c in s)
    )


def sections(notes, frames):
    need(
        isinstance(notes, dict) and set(notes) == {"title", "guide", "scenes"},
        "Supply title, guide and scenes",
    )
    need(_text(notes["title"], 96) and _text(notes["guide"], 260), "Use a concise listening prompt")
    scenes = notes["scenes"]
    need(isinstance(scenes, list) and 1 <= len(scenes) <= 12, "Choose one to twelve passages")
    seen = {"Whole film"}
    previous = -1
    result = [[0, frames, "Whole film", notes["guide"]]]
    for row in scenes:
        need(isinstance(row, list) and len(row) == 4, "Supply [start, stop, heading, prompt]")
        a, b, title, guide = row
        need(
            type(a) is int and type(b) is int and 0 <= a <= b - 24 and b <= frames and a > previous,
            "Order passages and leave at least one second",
        )
        need(
            _text(title, 36) and title not in seen and _text(guide, 260),
            "Use a distinct heading and short prompt",
        )
        previous = a
        seen.add(title)
        result.append(row)
    return result


def flac(data):
    """Round the floating stems once and verify the actual lossless decode."""
    need(np.isfinite(data).all() and np.max(abs(data)) <= 1, "Out-of-range audio sample")
    integers = np.rint(data / UNIT).clip(-(2**23), 2**23 - 1)
    output = BytesIO()
    sf.write(output, integers * UNIT, 48000, format="FLAC", subtype="PCM_24")
    output.seek(0)
    values, sr = sf.read(output, always_2d=True, dtype="float64")
    need(sr == 48000 and np.array_equal(values, integers * UNIT), "Damaged audio preview")
    return output.getvalue(), values


def wave(data):
    """One full stereo peak per frame. Every track uses the same vertical scale."""
    p = np.max(np.abs(data.reshape(-1, 2000, 2)), axis=(1, 2))
    levels = np.clip(1 + 20 * np.log10(np.maximum(1e-8, p)) / 54, 0, 1)
    return np.rint(255 * levels).astype(int).tolist()


def _block(stream, key, blob):
    stream.write(f'<script id="{key}" type="application/octet-stream">'.encode())
    stream.write(b64encode(blob))
    stream.write(b"</script>\n")
    return sha256(blob).hexdigest()


def audio(stream, ep, sounds):
    names = [p[:-4] for p in sounds if p.endswith(".wav") and p != "master.wav"]
    names.sort(key=lambda k: (ORDER.index(k) if k in ORDER else len(ORDER), k))
    need(
        1 <= len(names) <= 6 and names[0] == "dialogue",
        "Use one to six stereo tracks including dialogue",
    )
    full = np.zeros((ep.mix_samples, 2), np.float64)
    bound = np.zeros_like(full)
    metadata = []
    for index, name in enumerate(names + ["master"]):
        key = name + ".wav"
        source = sounds[key]
        data = _decode(source, ep, key, "PCM_24" if name == "master" else "FLOAT")
        blob, y = flac(data)
        if name == "master":
            need(np.array_equal(data, y), "Use unmodified 24-bit master samples")
            need(np.max(np.abs(full - y)) / UNIT <= len(names) + 2, "Stems do not sum to the master")
            bound = np.maximum(bound, np.abs(y))
        else:
            full += y
            bound += np.abs(y)
        metadata.append(
            dict(
                name=name,
                label=LABELS.get(name, name.title()),
                wave=wave(y),
                wav=digest(source),
                flac=_block(stream, f"a{index}", blob),
            )
        )
    # Bound even a different subset at every sample during a routing change.
    ceiling = float(bound.max())
    trim = min(1, 0.83 / max(1.0e-8, ceiling))
    return metadata, trim


def picture(stream, movie, frames):
    """Read every picture exactly once, then pack one second per JPEG."""
    args = [
        executable("ffmpeg"),
        "-nostdin",
        "-v",
        "error",
        "-xerror",
        "-threads",
        "6",
        "-i",
        str(movie),
        "-map",
        "0:v:0",
        "-an",
        "-vf",
        f"scale={W}:{H}:flags=lanczos:in_color_matrix=bt709",
        "-fps_mode",
        "passthrough",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "bgr24",
        "-",
    ]
    result = []
    with subprocess.Popen(args, stdout=subprocess.PIPE) as process:
        try:
            for index in range(math.ceil(frames / 24)):
                grid = np.zeros((H * 4, W * 6, 3), dtype=np.uint8)
                for i in range(min(24, frames - index * 24)):
                    blob = process.stdout.read(W * H * 3)
                    need(len(blob) == W * H * 3, "Incomplete picture pass")
                    y, x = divmod(i, 6)
                    grid[y * H : (y + 1) * H, x * W : (x + 1) * W] = np.frombuffer(
                        blob, np.uint8
                    ).reshape(H, W, 3)
                ok, encoded = cv2.imencode(".jpg", grid, [cv2.IMWRITE_JPEG_QUALITY, 88])
                need(ok, "Could not encode picture guide")
                result.append(_block(stream, f"p{index}", encoded.tobytes()))
            need(
                not process.stdout.read(1) and process.wait() == 0,
                "Movie length changed or decoder failed",
            )
        finally:
            if process.poll() is None:
                process.kill()
    return result


def inputs(ep, movie):
    need(
        ep.sr == 48000 and ep.fps == 24 and 24 <= ep.total <= 2160 and ep.size(100) == (1080, 1920),
        "Use a 24 fps HD portrait cut between one and 90 seconds with 48 kHz sound",
    )
    _, identity, _, _ = compare_edits._checked(movie, allow_captions=True)
    receipts = identity.get("picture_receipts")
    if receipts is not None:
        need(
            receipts == checked_picture.snapshot(movie, ep=ep)
            and receipts["movie_sha256"] == identity["sha256"],
            "Checked picture or local mix changed during review",
        )
    else:
        check_release(ep, movie, "captioned", ep.size(100))
    sounds = archive.stems(ep)
    notes = read(ep.home / "edit/listen.json")
    rows = sections(notes, ep.total)
    plan = dict(
        schema="pika-listen-v1",
        title=notes["title"],
        scenes=rows,
        frames=ep.total,
        episode=ep.name,
        movie=identity["sha256"],
        mix=digest(sounds["master.json"]),
        fps=ep.fps,
        rate=ep.sr,
        assets={str(k): digest(v) for k, v in sorted(sounds.items()) if k.endswith(".wav")},
    )
    if receipts is not None:
        plan["picture_receipts"] = receipts
    return plan, sounds


def page(stream, plan, ep, sounds, movie):
    template = TEMPLATE.read_text(encoding="utf8")
    head, tail = template.split("<!-- media -->")
    stream.write(
        head.replace("%%FONT%%", b64encode(FONT.read_bytes()).decode("ascii"))
        .replace("%%LICENSE%%", escape(OFL.read_text(encoding="utf8")))
        .replace("%%TITLE%%", escape(plan["title"]))
        .encode("utf8")
    )
    tracks, trim = audio(stream, ep, sounds)
    document = dict(plan, pictures=picture(stream, movie, ep.total), tracks=tracks, trim=trim)
    payload = json.dumps(document, ensure_ascii=True, separators=(",", ":")).replace("<", "\\u003c")
    stream.write(tail.replace("%%DATA%%", payload).encode("utf8"))


def export(ep, movie, target):
    movie, target = Path(movie), Path(target)
    need(
        target.suffix.lower() == ".html" and not target.exists() and not target.is_symlink(),
        "Choose a new .html file",
    )
    plan, sounds = inputs(ep, movie)
    target.parent.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(dir=target.parent) as temp:
        path = Path(temp) / "desk.html"
        with path.open("xb") as f:
            page(f, plan, ep, sounds, movie)
        need(inputs(ep, movie)[0] == plan, "A listening source changed. Reopen the release.")
        os.link(path, target)
    return target


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("movie", type=Path)
    p.add_argument("--episode", required=True)
    p.add_argument("--build-root", type=Path)
    p.add_argument("--out", required=True, type=Path)
    args = p.parse_args()
    print(export(Episode(args.episode, build_root=args.build_root), args.movie, args.out))


if __name__ == "__main__":
    main()
