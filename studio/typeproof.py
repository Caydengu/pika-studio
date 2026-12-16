"""Review the weakest phone-size lettering in each hold of a captioned studio MP4."""

import argparse
from base64 import b64encode
from dataclasses import dataclass
from html import escape
from pathlib import Path
import subprocess

import cv2
import numpy as np

from . import checked_picture, graphics, titles
from .caption_parity import _probe
from .project import (
    ROOT,
    Episode,
    atomic_output,
    digest,
    executable,
    fingerprint,
    label_schedule,
    need,
    read,
)
from .style import role_hashes

MARKER = "<!doctype html><!-- studio.typeproof -->"


def _local(path):
    path = Path(path).absolute()
    need(
        path.resolve() == path and not path.is_symlink(),
        f"Choose a direct local path without aliases: {path}",
    )
    return path


def _destination(ep, path):
    out = _local(path)
    need(out.suffix.lower() == ".html", "Choose an HTML report")
    need(
        not out.is_relative_to(ROOT) or out.is_relative_to(ROOT / "build"),
        "Keep reports outside source folders",
    )
    ep.output(out)
    if out.exists():
        need(out.is_file() and out.stat().st_nlink == 1, "Use a regular, unlinked report file")
        with out.open("rb") as stream:
            need(stream.read(len(MARKER)) == MARKER.encode(), "Choose a new name for the type proof")
    return out


def _inputs(ep, *, graphics=True):
    need(read(_local(ep.home / "episode.json")) == ep.data, "Reload the current edit")
    return dict(
        edit_sha256=fingerprint(ep.data),
        captions_sha256=digest(_local(ep.home / "edit/captions.json")),
        font_sha256=digest(_local(titles.FACE)),
        style={k: v for k, v in role_hashes(True, graphics).items() if k != "measurement"},
        engine={
            name: digest(ROOT / "studio" / name) for name in ("titles.py", "graphics.py", "style.py")
        },
    )


@dataclass(frozen=True)
class _Receipt:
    status: str
    inputs: dict
    cut: str | None = None
    picture: dict | None = None


def _receipt(ep, movie, sha, size, required):
    """Flag stale plate geometry even on previews where a release check would be inappropriate."""
    path = _local(movie.with_suffix(".cut.json"))
    if not path.exists():
        need(not required and not movie.with_suffix(".picture.json").exists(), "Missing cut receipt")
        return _Receipt(
            "No cut receipt. Confirm that this movie uses the current edit, lettering and positions.",
            _inputs(ep),
        )
    need(path.is_file(), "Expected a regular cut receipt")
    before = digest(path)
    record = read(path)
    need(
        isinstance(record, dict) and record.pop("receipt_sha256", None) == fingerprint(record),
        "Damaged cut receipt",
    )
    data = record.get("inputs")
    need(isinstance(data, dict) and record.get("movie_sha256") == sha, "Movie differs from cut receipt")
    need(
        data.get("episode") == ep.name
        and data.get("variant") == ep.variant
        and data.get("size") == list(size)
        and data.get("mode") in ("captioned", "captions-only"),
        "Use a matching captioned movie",
    )
    inputs = _inputs(ep, graphics=data["mode"] == "captioned")
    picture = None
    if data["mode"] == "captions-only":
        for suffix in (".checks.json", ".picture.json"):
            _local(movie.with_suffix(suffix))
        picture = checked_picture.snapshot(movie, ep if required else None)
        need(picture["movie_sha256"] == sha and picture["cut_sha256"] == before, "Cut changed")
    elif required:
        from .provenance import check_release

        need(size in (ep.size(100), ep.size(200)), "Expected release dimensions")
        need(
            check_release(ep, movie, "captioned", size) == sha and digest(path) == before, "Cut changed"
        )
        return _Receipt("Current captioned release cut receipt checked.", inputs, before)
    changed = []
    for key, value in inputs.items():
        if isinstance(value, dict):
            need(isinstance(data.get(key), dict), f"Missing {key} in the cut receipt")
            for name, expected in value.items():
                if data[key].get(name) != expected:
                    changed.append(name + " style" if key == "style" else name)
        elif data.get(key) != value:
            changed.append(key.removesuffix("_sha256"))
    if picture:
        need(not changed, "Captions-only plate inputs differ from the current edit")
        scope = "Current edit and house mix checked." if required else "Saved receipts checked."
        return _Receipt(
            f"Captions only. Technical and picture reports passed. {scope}", inputs, before, picture
        )
    if changed:
        return _Receipt(
            f"Plate inputs differ ({', '.join(changed)}). Rankings may be misleading. Recut before judging.",
            inputs,
            before,
        )
    return _Receipt(
        "Preview. Plate inputs match the cut receipt. Release checks skipped.", inputs, before
    )


def _decode(movie, size, count):
    """Read exactly one RGB raster per presentation frame, including gaps between titles."""
    w, h = size
    cmd = [
        executable("ffmpeg"),
        "-nostdin",
        "-v",
        "error",
        "-xerror",
        "-threads",
        "1",
        "-noautorotate",
        "-f",
        "mov",
        "-i",
        str(movie),
        "-map",
        "0:v:0",
        "-filter_threads",
        "1",
        "-vf",
        f"scale={w}:{h}:flags=area:out_range=full,format=bgr24",
        "-fps_mode",
        "passthrough",
        "-threads",
        "1",
        "-f",
        "rawvideo",
        "pipe:1",
    ]
    with subprocess.Popen(cmd, stdout=subprocess.PIPE) as process:
        try:
            for n in range(count):
                buf = process.stdout.read(w * h * 3)
                need(len(buf) == w * h * 3, f"Short decode at frame {n}")
                yield np.frombuffer(buf, np.uint8).reshape(h, w, 3)
            need(not process.stdout.read(1), "Extra decoded frame")
            need(process.wait() == 0, "Movie decode failed")
        finally:
            if process.poll() is None:
                process.kill()


@dataclass
class _Mask:
    band: slice
    core: np.ndarray
    ring: np.ndarray
    kernel: np.ndarray

    def score(self, crop):
        # A bright patch by one word must not penalize unrelated strokes elsewhere in the line.
        y = cv2.transform(crop, np.array([[0.0722, 0.7152, 0.2126]], np.float32))
        nearby = cv2.dilate(np.where(self.ring, y, 0), self.kernel)
        gaps = y[self.core].astype(np.int16) - nearby[self.core]
        return int(np.percentile(gaps, 10, method="lower"))


def _mask(text, context, source, phone):
    w, h = source
    if context:
        x, y, _, tint = graphics.context_label(text, w, h)
    else:
        x = 0
        y, _, tint = titles.plate(text, w, h)
    rows, cols = tint.shape[:2]
    need(0 <= x <= w - cols and 0 <= y <= h - rows, "Plate falls outside the movie")
    # Recreate expected *positions* at source size before shrinking. Never re-typeset at phone size.
    # Suppress the gold rule for scoring, but leave it visible in the actual crop.
    light = np.zeros((h, w), np.float32)
    light[y : y + rows, x : x + cols] = np.where(tint[:, :, 0] >= 0.8 * tint[:, :, 2], tint[:, :, 1], 0)
    light = cv2.resize(light, phone, interpolation=cv2.INTER_AREA)
    pad = round(phone[0] * 0.065)
    yy = np.nonzero(light > 100)[0]
    need(yy.size, f"Missing light type for {text!r}")
    band = slice(max(0, int(yy.min()) - pad), min(phone[1], int(yy.max()) + 1 + pad))
    light = light[band]
    radius = max(2, round(phone[0] * 0.009))
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * radius + 1,) * 2)
    ring = (light < 38) & (cv2.dilate(light, kernel) > 100)
    core = (light >= 0.75 * light.max()) & (cv2.dilate(ring.astype(np.uint8), kernel) > 0)
    need(core.any(), f"Cannot isolate phone-size glyphs in {text!r}")
    return _Mask(band, core, ring, kernel)


@dataclass
class Hold:
    cue: titles.Cue
    context: bool
    number: int
    score: int = 256
    frame: int = -1
    crop: np.ndarray | None = None


def _scan(holds, source, phone, frames):
    starts = {}
    for hold in holds:
        starts.setdefault(hold.cue.start, []).append(hold)
    active = []
    for n, image in enumerate(frames):
        active = [(hold, mask) for hold, mask in active if n < hold.cue.end]
        for hold in starts.get(n, []):
            active.append((hold, _mask(hold.cue.text, hold.context, source, phone)))
        for hold, mask in active:
            crop = image[mask.band]
            score = mask.score(crop)
            if score < hold.score:
                hold.score, hold.frame, hold.crop = score, n, crop.copy()


_STYLE = """
*{box-sizing:border-box}body{margin:0 auto;padding:4vw;max-width:1240px;background:#10191d;
color:#f5f2e8;font:16px/1.5 system-ui,sans-serif}h1,h2{font-weight:550;line-height:1.1;margin:.35em 0}
h1{font-size:clamp(2rem,5vw,3.8rem);letter-spacing:-.045em}h2{margin-top:1.75em}
p{max-width:75ch;color:#c2d0d4;margin:.65em 0}b{color:#face83;font-weight:600}
small,summary{color:#b3c4c7}small{font:12px/1.5 system-ui,sans-serif;font-variant-numeric:tabular-nums}summary{cursor:pointer}
code{overflow-wrap:anywhere}section{display:flex;flex-wrap:wrap;gap:22px;margin-top:1.25em}
article{width:var(--strip);border-top:1px solid #506064;padding-top:9px;break-inside:avoid}
img{display:block;margin:8px 0}details{margin-top:1em}strong{float:right;color:#face83}
"""


def _card(hold, fps):
    ok, encoded = cv2.imencode(".png", hold.crop)
    need(ok, "Phone crop encoding failed")
    image = b64encode(encoded).decode("ascii")
    text = escape(hold.cue.text)
    time = titles.timestamp(hold.frame, fps).replace(",", ".")
    return f"""<article><small>#{hold.number:02d} · {time} · f{hold.frame}</small>
<img width="{hold.crop.shape[1]}" height="{len(hold.crop)}" alt="{text}" src="data:image/png;base64,{image}">
<strong>Δ {hold.score}</strong><small>Hold {hold.cue.start}–{hold.cue.end - 1}</small></article>"""


def _html(ep, movie, source, phone, sha, receipt, holds):
    status, receipt_sha = receipt.status, receipt.cut
    name = escape(ep.name + (f" · {ep.variant}" if ep.variant else ""))
    html = [
        f"""{MARKER}
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; style-src 'unsafe-inline'">
<title>Type proof · {name}</title><style>{_STYLE}</style>
<body style="--strip:{phone[0]}px"><b>PIKA STUDIO &nbsp; / &nbsp; TYPE PROOF</b><h1>{name}</h1>
<p>{escape(movie.name)} · {source[0]} × {source[1]} · {ep.total} frames at {ep.fps} fps</p>
<p><b>{escape(status)}</b></p>
<p>Review at 100% zoom. Each strip shows the weakest frame of one hold at {phone[0]} px wide.
Smaller Δ means less separation. Start on the left and replay those moments at speed.</p>
<details><summary>Method and file identity</summary>
<p>We sample decoded luma (0–255) at current glyph cores and subtract the brightest nearby
ring pixel for each core. Δ is the lower tenth percentile of these gaps. Earliest frame wins ties.
Frame numbers start at zero and both hold endpoints are included.</p>
<p>This ranks still crops for human review. It cannot verify wording, timing, accessibility or
readability in motion. Changing plate geometry can invalidate the masks. Compare scores only at matched movie and phone sizes.</p>
<p>MP4 SHA-256<br><code>{sha}</code></p>"""
    ]
    if receipt_sha:
        html.append(f"<p>Cut receipt SHA-256<br><code>{receipt_sha}</code></p>")
    if receipt.picture:
        for name in ("checks", "picture"):
            stamp = receipt.picture[name + "_sha256"]
            html.append(f"<p>{name.title()} report SHA-256<br><code>{stamp}</code></p>")
    html.append("</details>")
    for context, role, prompt in (
        (
            True,
            "Context labels",
            "Can you identify the image status at a glance? Check the rule and halo against sky and fine texture.",
        ),
        (
            False,
            "Speech captions",
            "Read once without pausing. Check short words, punctuation and line breaks against moving detail.",
        ),
    ):
        group = sorted((h for h in holds if h.context == context), key=lambda h: h.score)
        if group:
            html.append(f"<h2>{role} · {len(group)}</h2><p>{prompt}</p><section>")
            html.extend(_card(h, ep.fps) for h in group)
            html.append("</section>")
    return "\n".join(html) + "</body></html>\n"


def report(ep, movie, out, *, width=270, require_receipts=False):
    out = _destination(ep, out)
    movie = _local(movie)
    need(movie.is_file() and movie.suffix.lower() == ".mp4", "Choose a local studio MP4")
    with movie.open("rb") as stream:
        need(stream.read(8)[4:] == b"ftyp", "Expected a studio MP4 header")
    sha = digest(movie)
    info = _probe(movie, ep)
    source = info["width"], info["height"]
    need(
        type(width) is int and 160 <= width <= min(720, source[0]),
        "Choose a phone width of 160–720 px within the movie width",
    )
    phone = width, round(width * source[1] / source[0])
    receipt = _receipt(ep, movie, sha, source, require_receipts)
    cues = titles.load(ep)
    need(cues, "Expected captions")
    holds = [Hold(c, False, i) for i, c in enumerate(cues, 1)]
    if receipt.picture:
        need(receipt.picture["captions"] == len(cues), "Picture report and caption count disagree")
    else:
        holds.extend(Hold(titles.Cue(*row), True, i) for i, row in enumerate(label_schedule(ep), 1))
    _scan(holds, source, phone, _decode(movie, phone, ep.total))
    html = _html(ep, movie, source, phone, sha, receipt, holds)
    need(
        digest(_local(movie)) == sha and receipt.inputs == _inputs(ep, graphics=receipt.picture is None),
        "Movie or plate inputs changed during review",
    )
    path = _local(movie.with_suffix(".cut.json"))
    need((digest(path) if path.is_file() else None) == receipt.cut, "Receipt changed during review")
    if receipt.picture:
        checked_picture.check_sidecars(movie, receipt.picture)
        if require_receipts:
            need(
                checked_picture.snapshot(movie, ep=ep) == receipt.picture,
                "Assembly changed during review",
            )
    with atomic_output(_destination(ep, out)) as stream:
        stream.write(html.encode("utf-8"))
    return holds


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--episode", required=True)
    parser.add_argument("--variant")
    parser.add_argument("--build-root", type=Path)
    parser.add_argument("--movie", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--width", type=int, default=270)
    parser.add_argument(
        "--require-receipts",
        action="store_true",
        help="Check the current captioned release or audited captions-only master",
    )
    args = parser.parse_args()
    cv2.setNumThreads(1)
    try:
        ep = Episode(args.episode, args.variant, _local(args.build_root or ROOT / "build"))
        holds = report(
            ep, args.movie, args.out, width=args.width, require_receipts=args.require_receipts
        )
    except (
        ValueError,
        RuntimeError,
        OSError,
        KeyError,
        TypeError,
        AttributeError,
        subprocess.CalledProcessError,
    ) as exc:
        parser.error(str(exc))
    print(f"{args.out} · {len(holds)} holds for review")


if __name__ == "__main__":
    main()
