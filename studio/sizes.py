"""Screen two sizes of one verified edit as they would appear on the same phone."""

import argparse
from base64 import b64encode
from contextlib import contextmanager
from hashlib import sha256
from html import escape
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import cv2
import numpy as np

from . import compare_edits
from .project import executable, need, read, write


def _pair(paths):
    mapping = compare_edits.comparison(*paths)
    one, two = [read(p.with_suffix(".cut.json"))["inputs"] for p in paths]
    need(
        one["native"] is False
        and two["native"] is True
        and one["scale"] == 200
        and two["size"] == [n * 2 for n in one["size"]],
        "Supply the reduced film then its double-size original",
    )
    need(
        one | {"native": True, "size": two["size"]} == two,
        "Match the edit, look, mix, type, mode and encoder settings",
    )
    need(sum(r[2] for r in mapping["runs"] if r[0] == r[1]) == one["frames"], "Different source frames")
    return one, mapping["films"]


def _audio(movie):
    data = subprocess.check_output(
        [
            executable("ffmpeg"),
            "-loglevel",
            "error",
            "-nostdin",
            "-xerror",
            "-i",
            str(movie),
            "-map",
            "0:a:0",
            "-c:a",
            "pcm_f32le",
            "-f",
            "f32le",
            "pipe:1",
        ]
    )
    need(len(data) and len(data) % 8 == 0, "Check decoded stereo")
    return dict(samples_per_channel=len(data) // 8, sha256=sha256(data).hexdigest())


@contextmanager
def reduced(movie, width, height):
    cmd = [
        executable("ffmpeg"),
        "-loglevel",
        "error",
        "-nostdin",
        "-xerror",
        "-threads",
        "3",
        "-i",
        str(movie),
        "-map",
        "0:v:0",
        "-filter_threads",
        "2",
        "-vf",
        f"scale={width}:{height}:in_color_matrix=bt709:in_range=tv:out_range=full:flags=area+accurate_rnd,format=rgb24",
        "-fps_mode",
        "passthrough",
        "-threads",
        "1",
        "-f",
        "rawvideo",
        "pipe:1",
    ]
    with subprocess.Popen(cmd, stdout=subprocess.PIPE) as pipe:
        try:
            yield pipe.stdout
            need(not pipe.stdout.read(1), "Unexpected extra frame")
            need(pipe.wait() == 0, "Phone reduction failed")
        finally:
            if pipe.poll() is None:
                pipe.terminate()
            pipe.stdout.close()


def _picture(stream, width, height):
    chunk = stream.read(width * height * 3)
    need(len(chunk) == width * height * 3, "Incomplete picture")
    return np.frombuffer(chunk, np.uint8).reshape(height, width, 3)


def locate(a, b, side):
    """Use a moving window so a word cannot hide astride two tile boundaries."""
    need(a.shape == b.shape and 0 < side <= min(a.shape[:2]), "Window outside picture")
    colour = cv2.absdiff(a, b)
    by_pixel = colour.sum(axis=2, dtype=np.int32)
    h, w = by_pixel.shape
    # The summed-area table and its one-pixel border also cover the very first and last possible window.
    summed = cv2.integral(by_pixel.astype(np.float32), sdepth=cv2.CV_64F)
    values = (
        summed[side:, side:] - summed[:-side, side:] - summed[side:, :-side] + summed[:-side, :-side]
    )
    _, high, _, (x, y) = cv2.minMaxLoc(values)
    return dict(
        mean=round(float(summed[h, w]) / (3 * w * h), 6),
        local=round(high / (3 * side * side), 6),
        box=[x, y, x + side, y + side],
    )


def _image(picture):
    ok, data = cv2.imencode(".png", cv2.cvtColor(picture, cv2.COLOR_RGB2BGR))
    need(ok, "Cannot write phone view")
    return b64encode(data).decode("ascii")


def _section(shot, row, a, b):
    x, y, u, v = row["box"]
    diff = cv2.multiply(cv2.absdiff(a, b), (5, 5, 5, 0))
    cv2.rectangle(diff, (x - 2, y - 2), (u + 1, v + 1), (243, 189, 101), 1)
    items = "".join(
        f'<figure><img alt="{name}" src="data:image/png;base64,{_image(pic)}"><figcaption>{name}</figcaption></figure>'
        for name, pic in (("Reduced", a), ("Original", b), ("Difference × 5", diff))
    )
    return f"<section><h2>{escape(shot)} · frame {row['frame']}</h2><p>Whole picture {row['mean']:.2f} &nbsp; · &nbsp; Inside the square {row['local']:.2f}</p><div>{items}</div></section>"


def _page(title, report, parts):
    sizes = " and ".join(f"{w} × {h}" for w, h in report["sizes"])
    w, h = report["phone"]
    side = report["window"]
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; style-src 'unsafe-inline'">
<title>Delivery sizes · {escape(title)}</title>
<style>
*{{box-sizing:border-box}}body{{background:#10191f;color:#f4f0e8;font:17px/1.45 system-ui;margin:auto;padding:7vh 5vw;max-width:{3 * w + 220}px}}
p{{max-width:67ch;color:#c3cfce}}b,figcaption{{color:#e9c587;font-size:.94rem}}h1,h2{{font-family:Georgia,serif;font-weight:400;line-height:1.05;margin-bottom:.33em}}h1{{font-size:clamp(2.3rem,6vw,4.2rem)}}h2{{font-size:1.7rem}}
section{{border-top:1px solid #415058;margin-top:2em;padding-top:.5em}}section>div{{display:grid;gap:13px;grid-template-columns:repeat(3,minmax(0,1fr))}}
figure{{margin:0}}img{{display:block;width:100%;height:auto}}figcaption{{margin:.45em 0}}
@media(max-width:600px){{section>div{{grid-template-columns:repeat(3,{w}px);overflow-x:auto;scroll-snap-type:x mandatory}}figure{{scroll-snap-align:start}}}}
</style>
<b>PIKA STUDIO &nbsp; / &nbsp; PICTURE REVIEW</b><h1>{escape(title)}</h1>
<p>{sizes} &nbsp; · &nbsp; {report["frames"]:,} frame pairs &nbsp; · &nbsp; Same decoded stereo</p>
<p>Both editions appear at {w} × {h}. Each row shows the moment of greatest local difference in a shot. On a narrow screen, swipe across the pictures.</p>
<p>The last view amplifies the difference five times. Gold marks a {side} × {side} window. The numbers are mean absolute differences in red, green and blue on a scale of 0 to 255. Inspect the type, fine edges and lighting before deciding whether to revise either export.</p>
{"".join(parts)}</html>"""


def export(first, second, out):
    paths = tuple(Path(p).absolute() for p in (first, second))
    out = Path(out)
    need(not out.is_symlink() and not out.exists(), "Choose a new output directory")
    settings, films = _pair(paths)
    fps = settings["fps"]
    count = settings["frames"]
    w, h = settings["size"]
    width = min(270, w)
    height = round(width * h / w)
    side = 18
    need(side <= min(width, height) <= max(width, height) <= 960, "Use conventional film dimensions")
    audio, other = [_audio(p) for p in paths]
    target = count * settings["sample_rate"] // fps
    need(
        audio == other and 0 <= audio["samples_per_channel"] - target < 1024,
        "Check the decoded stereo tracks",
    )
    report = dict(
        schema="pika-sizes-v1",
        movies=films,
        sizes=[[w, h], [2 * w, 2 * h]],
        fps=fps,
        frames=count,
        phone=[width, height],
        window=side,
        stereo_f32le=audio,
        timeline_samples_per_channel=target,
        shots=[],
    )
    sections = []
    with reduced(paths[0], width, height) as left, reduced(paths[1], width, height) as right:
        for shot in settings["shots"]:
            name = shot["id"]
            rows = []
            best = None
            for n in range(shot["start"], shot["end"]):
                a, b = [_picture(stream, width, height) for stream in (left, right)]
                row = dict(frame=n, **locate(a, b, side))
                rows.append(row)
                if best is None or row["local"] > best[0]["local"]:
                    best = (row, a, b)
            sections.append(_section(name, *best))
            report["shots"].append(dict(id=name, peak=best[0], frames=rows))
    need(_pair(paths) == (settings, films), "A film or its inputs changed")
    out.parent.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(dir=out.parent) as tmp:
        stage = Path(tmp) / "comparison"
        write(stage / "frames.json", report)
        (stage / "index.html").write_text(_page(settings["title"], report, sections), encoding="utf-8")
        need(not out.exists() and not out.is_symlink(), "Destination changed")
        stage.rename(out)
    return out / "index.html"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reduced", type=Path)
    parser.add_argument("original", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        print(export(args.reduced, args.original, args.out))
    except (ValueError, OSError, KeyError, TypeError, IndexError, subprocess.CalledProcessError) as e:
        parser.error(str(e))


if __name__ == "__main__":
    main()
