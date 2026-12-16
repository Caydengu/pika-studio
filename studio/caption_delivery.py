"""Verify a captions-only HD film against the house mix, cut receipt and original plates."""

import argparse
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import sys

import cv2
import numpy as np
from PIL import Image

from . import caption_parity, look, provenance, renderer, titles
from .project import Episode, digest, fingerprint, need, read, write
from .verify import verify


def _receipt(ep, movie):
    record = read(movie.with_suffix(".cut.json"))
    need(record.pop("receipt_sha256") == fingerprint(record), "Cut receipt checksum mismatch")
    need(record["schema"] == provenance.SCHEMA, "Unknown cut receipt")
    data = record["inputs"]
    need(
        data["mode"] == "captions-only" and record["projections_sha256"] is None,
        "Assemble the full film with --no-graphics",
    )
    scale, samples, crf = data["scale"], data["samples_override"], data["crf"]
    need(
        type(scale) is int and 100 <= scale <= 200 and type(crf) is int and 0 <= crf <= 40,
        "Expected a full-size cut",
    )
    need(
        samples is None or type(samples) is int and all(samples >= s.samples for s in ep.shots),
        "Sample override below shot budget",
    )
    current = provenance.cut_inputs(
        ep, ep.shots, "captions-only", scale, samples, False, crf, provenance.audio_input(ep)
    )
    need(fingerprint(current) == fingerprint(data), "Edit, picture settings or house mix changed")
    hashes, rows = record["png_sha256"], record["source_frames"]
    need(len(hashes) == len(rows) == ep.total, "Missing source frames")
    for h, row in zip(hashes, rows, strict=True):
        need(
            provenance._sha(h)
            and isinstance(row, list)
            and len(row) == 3
            and row[0] == h
            and row[2] in ("approved", "rendered"),
            "Unverified source frame",
        )
    need(record["movie_sha256"] == digest(movie), "Movie bytes differ from receipt")
    return record


def check_inputs(ep, movie):
    """Check a complete HD assembly without needing a local render cache."""
    return _receipt(ep, Path(movie))["movie_sha256"]


def _plate(path, expected, size, index, grade, matrix):
    raw = path.read_bytes()
    need(sha256(raw).hexdigest() == expected, f"Source frame changed at {path}")
    with Image.open(BytesIO(raw)) as im:
        frame = cv2.cvtColor(np.asarray(im.convert("RGB")), cv2.COLOR_RGB2BGR)
    if frame.shape[1::-1] != size:
        frame = cv2.resize(frame, size, interpolation=cv2.INTER_AREA)
    return cv2.transform(look.process(frame, index, grade), matrix)


def audit(ep, movie):
    movie = Path(movie).resolve()
    report = ep.output(movie.with_suffix(".picture.json"))
    if report.exists():
        need(read(report).get("schema") == "pika-caption-picture-v1", "Unrelated report at destination")
        report.unlink()
    receipt = _receipt(ep, movie)
    data = receipt["inputs"]
    checks = verify(ep, movie)
    need(checks["sha256"] == receipt["movie_sha256"], "Movie changed during verification")
    info = caption_parity._probe(movie, ep)
    need(info.get("color_space") == "bt709" and info.get("color_range") == "tv", "Expected BT.709 video")
    w, h = ep.size(100)
    matrix = np.float32([[0.0722, 0.7152, 0.2126]])
    paths = renderer.sequence(ep, data["scale"], data["samples_override"], ep.shots)
    need(provenance.check_stages(data, paths) == receipt["source_frames"], "Frame manifest changed")
    cues = titles.load(ep)
    need(cues, "No captions scheduled")
    at = {n: c.text for c in cues for n in range(c.start, c.end)}
    grades = look.for_timeline(ep)

    @lru_cache(maxsize=2)
    def template(text):
        return caption_parity._template(text, w, h, 0, matrix)

    top, contrast, flags = [], [], []
    with caption_parity._decoder(movie, w, 0, h, video_luma=True) as decode:
        for shot in ep.shots:
            source, offset = ep.take(shot)
            print(f"Checking {shot.id} · {shot.start}–{shot.end - 1}", flush=True)
            for n in range(shot.start, shot.end):
                base = _plate(
                    paths[n],
                    receipt["png_sha256"][n],
                    (w, h),
                    source.start + offset + n - shot.start,
                    grades[shot.id],
                    matrix,
                )
                actual = decode(n)
                delta = cv2.mean(cv2.absdiff(actual[: h // 3], base[: h // 3]))[0]
                top.append(delta)
                result = caption_parity._measure(actual, base, template(at[n]) if n in at else None)
                if "contrast" in result:
                    contrast.append(result["contrast"])
                if result["status"] != "pass" or delta >= 3 or result.get("contrast", 255) < 60:
                    flags.append(dict(frame=n, upper_third_mae=round(delta, 4), **result))
    need(_receipt(ep, movie) == receipt, "Inputs or movie changed during comparison")
    result = dict(
        schema="pika-caption-picture-v1",
        episode=ep.name,
        movie_sha256=checks["sha256"],
        cut_sha256=digest(movie.with_suffix(".cut.json")),
        frames=len(top),
        captions=len(cues),
        method="Expanded BT.709 Y plane against graded source and expected caption on every frame",
        max_upper_third_mae=round(max(top), 4),
        max_at=top.index(max(top)),
        min_contrast=min(contrast),
        status="review" if flags else "pass",
        flags=flags,
    )
    write(report, result)
    need(not flags, f"Inspect {len(flags)} frames in {report}")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--episode", required=True)
    parser.add_argument("--build-root", type=Path)
    parser.add_argument("movie", type=Path)
    args = parser.parse_args()
    print(audit(Episode(args.episode, build_root=args.build_root), args.movie))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, TypeError) as exc:
        sys.exit(f"Pika · {exc}")
