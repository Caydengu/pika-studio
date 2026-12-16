"""Check decoded caption placement and timing against a matched graphics-only cut."""

import argparse
from contextlib import contextmanager
from dataclasses import dataclass
from fractions import Fraction
import json
from pathlib import Path
import subprocess

import cv2
import numpy as np

from . import titles
from .project import ROOT, NAME, Episode, digest, executable, need, read, write


def _probe(path, ep):
    """Inspect packet PTS without decoding the movie twice. B frames can arrive out of order."""
    fields = (
        "stream=width,height,time_base,start_pts,duration_ts,avg_frame_rate,color_space,color_range"
        ":packet=pts,duration"
    )
    data = json.loads(
        subprocess.check_output(
            [
                executable("ffprobe"),
                "-v",
                "error",
                "-select_streams",
                "v",
                "-show_entries",
                fields,
                "-of",
                "json",
                str(path),
            ]
        )
    )
    need(len(data["streams"]) == 1, f"Expected a single video stream in {path}")
    stream = data["streams"][0]
    size = stream["width"], stream["height"]
    need(
        all(v > 0 and v % 2 == 0 for v in size)
        and any(size == (ep.width * scale // 100, ep.height * scale // 100) for scale in range(1, 201)),
        f"Unexpected dimensions {size} in {path}",
    )
    packets = data.get("packets", [])
    tick = Fraction(stream["time_base"])
    need(tick > 0, f"Invalid time base in {path}")
    step = 1 / (tick * ep.fps)
    need(
        step.denominator == 1
        and len(packets) == ep.total
        and Fraction(stream["avg_frame_rate"]) == ep.fps
        and stream.get("start_pts") == 0
        and stream.get("duration_ts") == ep.total * step
        and all(p.get("duration") == step and "pts" in p for p in packets)
        and sorted(p["pts"] for p in packets) == [n * step for n in range(ep.total)],
        f"Expected {ep.total} consecutive frames starting at 0 at {ep.fps} fps in {path}",
    )
    return stream


@contextmanager
def _decoder(path, w, top, bottom, *, video_luma=False):
    """Stream one byte per pixel. Converting after crop avoids copying full 4K RGB frames."""
    # Compare a graded BT.709 plate with the encoded Y plane directly. A conversion
    # through generic grayscale may change the matrix on saturated material.
    convert = "extractplanes=y" if video_luma else "scale=out_range=full,format=gray"
    lut = np.rint(np.clip((np.arange(256) - 16) * 255 / 219, 0, 255)).astype(np.uint8)
    cmd = [
        executable("ffmpeg"),
        "-nostdin",
        "-v",
        "error",
        "-xerror",
        "-threads",
        "2",
        "-noautorotate",
        "-i",
        str(path),
        "-map",
        "0:v:0",
        "-filter_threads",
        "1",
        "-vf",
        f"crop={w}:{bottom - top}:0:{top},{convert}",
        "-fps_mode",
        "passthrough",
        "-threads",
        "1",
        "-f",
        "rawvideo",
        "pipe:1",
    ]
    with subprocess.Popen(cmd, stdout=subprocess.PIPE) as proc:

        def frame(n):
            count = w * (bottom - top)
            buf = proc.stdout.read(count)
            need(len(buf) == count, f"Short decode at frame {n} in {path}")
            plane = np.frombuffer(buf, np.uint8).reshape(-1, w)
            return cv2.LUT(plane, lut) if video_luma else plane

        try:
            yield frame
            need(not proc.stdout.read(1), f"Unexpected extra frame in {path}")
            need(proc.wait() == 0, f"Decoder failed for {path}")
        finally:
            if proc.poll() is None:
                proc.kill()


@dataclass
class _Template:
    band: slice
    remain: np.ndarray
    add: np.ndarray
    ink: np.ndarray
    edge: np.ndarray


def _template(text, w, h, top, matrix):
    y, remain, colour = titles.plate(text, w, h)
    # In gamma-encoded display space, Y(a * background + colour) = a * Y(background) + Y(colour).
    add = cv2.transform(colour, matrix)
    # Luminous type against black isolates the letterforms from the dark soft shadow.
    peak = float(add.max())
    ink = cv2.compare(add, 0.84 * peak, cv2.CMP_GE)
    glyph = cv2.compare(add, 0.4 * peak, cv2.CMP_GE)
    radius = max(1, round(0.0035 * w))
    ring = cv2.dilate(glyph, np.ones((2 * radius + 1,) * 2, np.uint8))
    edge = cv2.bitwise_and(ring, cv2.compare(add, 0.12 * peak, cv2.CMP_LE))
    need(cv2.countNonZero(ink) and cv2.countNonZero(edge), f"No usable glyph masks for {text!r}")
    return _Template(slice(y - top, y - top + len(add)), remain[:, :, 0], add, ink, edge)


def _quantile(frame, mask, q):
    hist = cv2.calcHist([frame], [0], mask, [256], [0, 256]).ravel().cumsum()
    return int(np.searchsorted(hist, q * hist[-1]))


def _measure(actual, base, template):
    expected = base
    metrics = {}
    issues = []
    diagnostic = False
    if template is not None:
        band = template.band
        expected = base.copy()
        expected[band] = cv2.convertScaleAbs(
            cv2.add(cv2.multiply(base[band], template.remain, dtype=cv2.CV_32F), template.add)
        )
        delta = cv2.absdiff(expected[band], base[band])
        residual = cv2.absdiff(expected[band], actual[band])
        for name, mask in (("ink", template.ink), ("edge", template.edge)):
            signal = cv2.mean(delta, mask)[0]
            error = cv2.mean(residual, mask)[0]
            diagnostic |= signal >= 12 and error <= 0.4 * signal
            metrics[name] = dict(
                baseline_mae=round(signal, 2),
                residual_mae=round(error, 2),
                relative_error=round(error / signal, 4) if signal >= 12 else None,
            )
            if error > max(10, 0.4 * signal):
                issues.append(name)
        metrics["contrast"] = _quantile(actual[band], template.ink, 0.1) - _quantile(
            actual[band], template.edge, 0.9
        )

    # A small clipped word or an extra caption can hide in the mean of a whole line.
    # Look for spatial clusters of large errors, even on frames with no scheduled cue.
    size = max(5, round(0.02 * actual.shape[1]))
    large = cv2.compare(cv2.absdiff(actual, expected), 35, cv2.CMP_GT)
    cluster = cv2.blur(large, (size, size), borderType=cv2.BORDER_CONSTANT)
    peak = cv2.minMaxLoc(cluster)[1] / 255
    if peak > 0.15:
        issues.append("unexpected_pixels" if template is None else "local_mismatch")
    status = "pass"
    if issues:
        status = "fail"
    elif template is not None and not diagnostic:
        status = "review"
        issues.append("weak_signal")
    return dict(status=status, issues=issues, peak_fraction=round(peak, 4), **metrics)


def _release_pair(ep, paths, size):
    from .provenance import check_release

    need(size in (ep.size(100), ep.size(200)), "Expected release dimensions")
    receipts = []
    pair = []
    for path, mode in zip(paths, ("captioned", "graphics-only"), strict=True):
        receipt = path.with_suffix(".cut.json")
        receipts.append(digest(receipt))
        check_release(ep, path, mode, size)
        data = read(receipt)
        need(digest(receipt) == receipts[-1], "Receipt changed during caption audit")
        inputs = data["inputs"]
        pair.append(
            (
                inputs["shots"],
                inputs["audio"],
                inputs["scale"],
                inputs["crf"],
                data["png_sha256"],
                data["source_frames"],
                data["projections_sha256"],
            )
        )
    need(pair[0] == pair[1], "Use matched source frames, projections, mix and encoding settings")
    return receipts


def check(ep, captioned: Path, graphics_only: Path, *, require_receipts=False):
    """Return JSON-compatible evidence. Invalid clocks and incomplete decodes raise ValueError."""
    paths = [Path(p).resolve() for p in (captioned, graphics_only)]
    hashes = [digest(p) for p in paths]
    first, second = [_probe(p, ep) for p in paths]
    fields = ("width", "height", "color_space", "color_range")
    need(all(first.get(k) == second.get(k) for k in fields), "Mismatched dimensions or colour signaling")
    w, h = first["width"], first["height"]
    receipts = _release_pair(ep, paths, (w, h)) if require_receipts else None
    weights = (0.0722, 0.7152, 0.2126) if first.get("color_space") == "bt709" else (0.114, 0.587, 0.299)
    matrix = np.array([weights], np.float32)

    cues = titles.load(ep)
    need(cues, "Expected at least one cue")
    top, bottom = h, 0
    slot = [None] * ep.total
    for i, cue in enumerate(cues):
        y, remain, _ = titles.plate(cue.text, w, h)
        top, bottom = min(top, y), max(bottom, y + len(remain))
        slot[cue.start : cue.end] = [i] * (cue.end - cue.start)
    top -= top % 2
    bottom += bottom % 2
    need(0 <= top < bottom <= h, "Caption band outside picture")

    frames = []
    template = None
    with _decoder(paths[0], w, top, bottom) as actual, _decoder(paths[1], w, top, bottom) as base:
        for n, index in enumerate(slot):
            if index is None:
                template = None
            elif n == cues[index].start:
                template = _template(cues[index].text, w, h, top, matrix)
            frames.append(
                dict(
                    frame=n,
                    cue=index,
                    card=index + 1 if index is not None else None,
                    **_measure(actual(n), base(n), template),
                )
            )
    need(hashes == [digest(p) for p in paths], "Movie changed during caption audit")
    need(titles.load(ep) == cues, "Caption cues changed during audit")
    if require_receipts:
        need(receipts == _release_pair(ep, paths, (w, h)), "Receipts changed during caption audit")
    summaries = []
    for i, cue in enumerate(cues):
        indices = range(cue.start, cue.end)
        worst = min(indices, key=lambda n: frames[n]["contrast"])
        summaries.append(
            dict(
                cue=i,
                card=i + 1,
                text=cue.text,
                start=cue.start,
                end=cue.end,
                before=cue.start - 1 if cue.start else None,
                first=cue.start,
                middle=(cue.start + cue.end) // 2,
                last=cue.end - 1,
                after=cue.end if cue.end < ep.total else None,
                min_contrast=frames[worst]["contrast"],
                min_contrast_frame=worst,
            )
        )
    failures = [r["frame"] for r in frames if r["status"] == "fail"]
    reviews = [r["frame"] for r in frames if r["status"] == "review"]
    return dict(
        status="fail" if failures else "review" if reviews else "pass",
        cut_receipts_sha256=receipts,
        episode=ep.name,
        variant=getattr(ep, "variant", None),
        fps=ep.fps,
        width=w,
        height=h,
        decoded_frames=len(frames),
        band=[top, bottom],
        captioned_sha256=hashes[0],
        graphics_only_sha256=hashes[1],
        failure_frames=failures,
        review_frames=reviews,
        low_contrast_frames=[r["frame"] for r in frames if r.get("contrast", 255) < 60],
        cues=summaries,
        frames=frames,
    )


def _invalidate_previous(args):
    # Invalid edit metadata can prevent constructing Episode. Never follow an output alias.
    base, _, edit = args.episode.partition("@")
    if not NAME.fullmatch(base) or not NAME.fullmatch(edit):
        return
    root = Path(args.build_root or ROOT / "build").resolve() / base / "edits" / edit
    out = args.out.absolute()
    if out.resolve() != out or not out.is_relative_to(root) or not out.is_file():
        return
    try:
        prior = read(out)
    except (ValueError, OSError):
        return
    if isinstance(prior, dict) and prior.get("episode") == args.episode and "captioned_sha256" in prior:
        out.unlink()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("captioned", type=Path)
    parser.add_argument("graphics_only", type=Path)
    parser.add_argument("--episode", required=True)
    parser.add_argument("--build-root", type=Path)
    parser.add_argument("--variant", help="Edit of this episode used by both movies")
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument(
        "--require-receipts", action="store_true", help="Require current matching release cuts"
    )
    args = parser.parse_args()
    need(
        args.out.resolve()
        not in {
            p.resolve()
            for movie in (args.captioned, args.graphics_only)
            for p in (movie, movie.with_suffix(".cut.json"), movie.with_suffix(".checks.json"))
        },
        "Keep report separate from both videos",
    )
    ep = None
    if "@" in args.episode:
        # Check the destination before even a failed retry can write a report.
        try:
            _invalidate_previous(args)
            ep = Episode(args.episode, args.variant, args.build_root)
            ep.output(args.out)
        except (ValueError, OSError) as exc:
            parser.error(str(exc))
    try:
        report = check(
            ep or Episode(args.episode, args.variant),
            args.captioned,
            args.graphics_only,
            require_receipts=args.require_receipts,
        )
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        # A failed retry should never leave a prior pass at the specified report path.
        write(args.out, dict(status="invalid", error=str(exc)))
        parser.error(str(exc))
    write(args.out, report)
    print(json.dumps({k: v for k, v in report.items() if k not in ("cues", "frames")}))
    return int(report["status"] != "pass")


if __name__ == "__main__":
    raise SystemExit(main())
