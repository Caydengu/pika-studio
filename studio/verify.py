"""Decode the actual delivery. Edit decisions still require listening and human judgement."""

from fractions import Fraction
import json
from pathlib import Path
import subprocess

import cv2
import numpy as np
import pyloudnorm as pyln

from .brightness import BrightnessAudit
from .motion_audit import MotionAudit
from .project import digest, executable, ff, need, write
from .sound import true_peak
from .provenance import check_release


def measure_picture(movie, ep, expected_size=None):
    w, h = expected_size or ep.size(100)
    capture = cv2.VideoCapture(str(movie))
    need(capture.isOpened(), "The picture cannot be decoded")
    prev = None
    levels, mad, still = [], [], []
    n = 0
    cv2.setNumThreads(2)
    motion = MotionAudit(ep, landscape=w > h)
    light = BrightnessAudit(ep.fps, cuts=[s.start for s in ep.shots[1:]])
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        need(frame.shape[:2] == (h, w), f"Bad dimensions at {n}")
        light.push(frame)
        small = cv2.resize(frame, motion.grid, interpolation=cv2.INTER_AREA)
        motion.push(small)
        y = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
        levels.append(float(y.mean()))
        if prev is not None:
            difference = float(cv2.absdiff(small, prev).mean())
            mad.append(difference)
            if difference < 0.018:
                still.append(n)
        prev = small
        n += 1
    capture.release()
    need(n == ep.total, f"Decoded {n} frames, expected {ep.total}")
    cuts = [dict(frame=s.start, id=s.id, delta=round(mad[s.start - 1], 3)) for s in ep.shots[1:]]
    need(min(levels) > 1.0 and max(levels) < 254.0, "A black or blank frame needs review")
    return dict(
        decoded_frames=n,
        brightness=light.summary(),
        motion=motion.summary(),
        luma_means=[round(min(levels), 2), round(max(levels), 2)],
        near_static=still,
        cut_differences=cuts,
    )


def verify(ep, movie, out=None, *, proof_scale=None, uhd=False, release=None, check_frames=False):
    movie = Path(movie).resolve()
    receipt = movie.with_suffix(".cut.json")
    standard = movie.with_suffix(".checks.json")
    report_file = Path(out).absolute() if out else standard
    ep.output(standard)
    ep.output(report_file)
    need(
        report_file.resolve() not in (movie, receipt),
        "Keep the report separate from the movie and cut receipt",
    )
    # Invalidate earlier evidence before a failed retry can leave a stale green light.
    standard.unlink(missing_ok=True)
    if report_file != standard and report_file.is_file():
        try:
            old = json.loads(report_file.read_text())
        except ValueError:
            old = None
        if isinstance(old, dict) and old.get("file") == movie.name and "decoded_frames" in old:
            report_file.unlink()
    need(not check_frames or release, "--check-frames requires --release")
    need(not release or proof_scale is None, "A proof cannot be verified as a release")
    need(not (uhd and proof_scale is not None), "Choose a master or a proof")
    percentage = 200 if uhd else (proof_scale or 100)
    if proof_scale is not None:
        need(0 < proof_scale < 100, "Preview scale must be between 0 and 100 percent, exclusive")
    expected = ep.size(percentage)
    if release:
        receipt_hash = digest(receipt) if receipt.is_file() else None
        movie_hash = check_release(ep, movie, release, expected, check_frames)
    else:
        movie_hash = digest(movie)
    probe = json.loads(
        subprocess.check_output(
            [
                executable("ffprobe"),
                "-v",
                "error",
                "-show_format",
                "-show_streams",
                "-of",
                "json",
                str(movie),
            ]
        )
    )
    videos = [s for s in probe["streams"] if s["codec_type"] == "video"]
    sounds = [s for s in probe["streams"] if s["codec_type"] == "audio"]
    need(len(videos) == len(sounds) == 1, "Expected one video and one audio stream")
    v, a = videos[0], sounds[0]
    need((v["width"], v["height"]) == expected, f"Expected {expected[0]} × {expected[1]}")
    need(
        int(v["nb_frames"]) == ep.total
        and Fraction(v["avg_frame_rate"]) == ep.fps
        and Fraction(v["r_frame_rate"]) == ep.fps,
        "Check picture clock",
    )
    need((v["codec_name"], v["pix_fmt"], a["codec_name"]) == ("h264", "yuv420p", "aac"), "Check codecs")
    need(
        all(v.get(tag) == "bt709" for tag in ("color_space", "color_primaries", "color_transfer"))
        and v.get("color_range") == "tv",
        "Check color signaling",
    )
    need(v.get("field_order") == "progressive", "Expected progressive picture")
    need(v.get("sample_aspect_ratio") == "1:1", "Check pixel aspect")
    for stream in [v, a]:
        need(abs(float(stream["start_time"])) < 0.001, "A stream starts off the common clock")
    need((int(a["sample_rate"]), a["channels"]) == (ep.sr, 2), "Stereo sample rate mismatch")
    for stream in [v, a, probe["format"]]:
        need(abs(float(stream["duration"]) - ep.seconds) < 0.002, "Duration mismatch")
    picture = measure_picture(movie, ep, expected)
    samples = ff("-i", movie, "-map", "0:a:0", "-f", "f32le", "-", stdout=subprocess.PIPE).stdout
    x = np.frombuffer(samples, dtype="<f4").reshape(-1, 2)
    need(
        ep.mix_samples <= len(x) < ep.mix_samples + 1024,
        "AAC decoded sample count outside padding tolerance",
    )
    x = x[: ep.mix_samples]
    need(np.isfinite(x).all(), "Non-finite PCM")
    meter = pyln.Meter(ep.sr)
    rms_lufs = meter.integrated_loudness(x)
    dbtp = true_peak(x)
    mono = meter.integrated_loudness(x.mean(axis=1))
    need(
        -18 < rms_lufs < -13 and dbtp < -0.6 and abs(mono - rms_lufs) < 4.0,
        "Check programme level, peaks or mono fold",
    )
    if release:
        # Long decodes can overlap a script edit or a new mix. Check the project again,
        # without a second pass through the render cache.
        need(
            check_release(ep, movie, release, expected) == movie_hash,
            "Movie changed during verification",
        )
        need(digest(receipt) == receipt_hash, "Cut receipt changed during verification. Check again")
    else:
        need(digest(movie) == movie_hash, "Movie changed during verification. Check again")
    report = dict(
        scope="release" if release else "technical",
        delivery_verified=bool(release),
        editorial_review="separate",
        limits="File checks do not evaluate sourcing, performances, illustration accuracy or reuse rights.",
        release=release,
        frames_rechecked=check_frames,
        cut_receipt_sha256=receipt_hash if release else None,
        file=movie.name,
        kind="preview" if proof_scale else "master",
        percentage=percentage,
        bytes=movie.stat().st_size,
        sha256=movie_hash,
        duration=ep.seconds,
        fps=ep.fps,
        width=v["width"],
        height=v["height"],
        codecs="H.264 / AAC",
        pixel_format=v["pix_fmt"],
        primaries=v.get("color_primaries"),
        rate=ep.sr,
        channels=a["channels"],
        samples_per_channel=ep.mix_samples,
        decoded_lufs=round(float(rms_lufs), 2),
        mono_lufs=round(float(mono), 2),
        approx_dbtp=round(float(dbtp), 2),
        **picture,
    )
    write(report_file, report)
    print(json.dumps(report, indent=2))
    return report
