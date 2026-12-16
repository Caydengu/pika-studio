"""Screen a shot in isolation, with its line, then in the finished film."""

from argparse import ArgumentParser
from base64 import b64encode
from hashlib import sha256
from html import escape
from fractions import Fraction
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

from . import excerpt, sizes
from .parts import _publish_group
from .project import digest, fingerprint, need, write
from .screening import FONT, OFL, _safe

TEMPLATE = Path(__file__).with_suffix(".html")


def measure(path, voice):
    need(path.suffix == ".mp4" and path.is_file() and not path.is_symlink(), "Use local MP4 clips")
    need(path.stat().st_size <= 48 * 1024**2, "Use phone proofs under 48 MiB each")
    before = digest(path)
    streams = excerpt._probe(path, "-show_streams")["streams"]
    need(len(streams) == 1 + int(voice), "Use a silent picture first, then one with sound")
    v = streams[0]
    w, h, n = v["width"], v["height"], int(v["nb_frames"])
    need(
        v["codec_name"] == "h264"
        and v["pix_fmt"] == "yuv420p"
        and w * 16 == h * 9
        and 180 <= w <= 720
        and v["avg_frame_rate"] == v["r_frame_rate"] == "24/1"
        and not v.get("side_data_list")
        and v.get("sample_aspect_ratio", "1:1") == "1:1"
        and v["start_pts"] == 0
        and v["duration_ts"] * Fraction(v["time_base"]) == Fraction(n, 24)
        and 2 <= n <= 1440,
        "Use upright, square-pixel 9 by 16 proofs on the 24 fps clock",
    )
    excerpt._safe(path, 24, n)
    sound = None
    if voice:
        a = streams[1]
        need(
            a["codec_name"] == "aac"
            and a["channels"] == 2
            and a["start_pts"] == 0
            and a["sample_rate"] == "48000"
            and a["time_base"] == "1/48000"
            and a["duration_ts"] == 2000 * n,
            "Match stereo sound to the exact final frame",
        )
        sound = sizes._audio(path)
        need(n * 2000 <= sound["samples_per_channel"] < n * 2000 + 1024, "Check decoded audio length")
    pixels = sha256()
    with sizes.reduced(path, w, h) as stream:
        for _ in range(n):
            pixels.update(sizes._picture(stream, w, h).tobytes())
    need(digest(path) == before, "Clip changed during decoding")
    return dict(sha256=before, frames=n, width=w, height=h, stereo=sound, rgb=pixels.hexdigest())


def match(rows, scene):
    need(2 <= len(rows) <= 6, "Compare two to six versions")
    keys = set()
    for r in rows:
        need(
            isinstance(r["code"], str)
            and re.fullmatch(r"[A-Z][0-9]", r["code"])
            and r["code"] not in keys,
            "Use distinct blind codes like A1",
        )
        keys.add(r["code"])
    for mode in ["silent", "line"]:
        need(len({r[mode]["rgb"] for r in rows}) == len(rows), "Missing visible alternatives")
        need(
            len({r[mode]["frames"] for r in rows}) == 1 and rows[0][mode]["frames"] <= 24 * 12,
            "Match each set of short clips, up to twelve seconds each",
        )
        need(
            all(
                (r[mode]["width"], r[mode]["height"]) == (scene["width"], scene["height"]) for r in rows
            ),
            "Match picture sizes",
        )
    need(
        all(r["line"]["stereo"] == rows[0]["line"]["stereo"] for r in rows),
        "Match the decoded soundtrack",
    )
    need(
        scene["frames"] > max(rows[0][mode]["frames"] for mode in ("silent", "line")),
        "Use a wider context",
    )


def payload(path, entry):
    raw = path.read_bytes()
    need(sha256(raw).hexdigest() == entry["sha256"], "A clip changed before embedding")
    return b64encode(raw).decode("ascii")


def build(pairs, scene, out):
    out = Path(out).absolute()
    side = out.with_suffix(".json")
    need(
        out.suffix == ".html" and not any(p.exists() or p.is_symlink() for p in [out, side]),
        "Choose a new .html destination and leave room for the JSON",
    )
    need(2 <= len(pairs) <= 6, "Compare two to six versions")
    clips = [scene] + [p for _, s, t in pairs for p in (s, t)]
    need(sum(p.stat().st_size for p in clips) < 128 * 1024**2, "Limit the combined media to 128 MiB")
    rows = [dict(code=c, silent=measure(a, False), line=measure(b, True)) for c, a, b in pairs]
    full = measure(scene, True)
    match(rows, full)
    record = dict(
        schema="pika-context-v1", fps=24, choices=rows, context=full, template=digest(TEMPLATE)
    )
    data = dict(study=fingerprint(record), **record)
    packed = [
        [payload(a, r["silent"]), payload(b, r["line"])]
        for (_, a, b), r in zip(pairs, rows, strict=True)
    ]
    template = TEMPLATE.read_text(encoding="utf-8")
    fields = {
        "@@FONT@@": b64encode(FONT.read_bytes()).decode("ascii"),
        "@@OFL@@": escape(OFL.read_text(encoding="utf-8")),
        "@@INFO@@": _safe(data),
        "@@MEDIA@@": _safe([packed, payload(scene, full)]),
    }
    need(
        all(template.count(k) == 1 for k in fields) and digest(TEMPLATE) == record["template"],
        "Check template",
    )
    html = re.sub("|".join(fields), lambda m: fields[m.group()], template)
    out.parent.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(dir=out.parent) as tmp, _publish_group() as publish:
        page = Path(tmp) / "context.html"
        receipt = Path(tmp) / "context.json"
        page.write_text(html, encoding="utf-8")
        write(receipt, data | dict(page_sha256=digest(page)))
        publish(page, out)
        publish(receipt, side)
    return data


def main():
    p = ArgumentParser(description=__doc__)
    p.add_argument(
        "--pair", nargs=3, action="append", metavar=("CODE", "PICTURE", "LINE"), required=True
    )
    p.add_argument("--scene", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    opts = p.parse_args()
    try:
        data = build([(c, Path(a), Path(b)) for c, a, b in opts.pair], opts.scene, opts.out)
        print(data["study"], opts.out)
    except (ValueError, KeyError, TypeError, OSError, subprocess.CalledProcessError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
