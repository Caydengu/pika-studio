"""Find small, short-lived changes in an encoded picture at its native size.

This is a way to choose crops for editorial inspection. Surface motion, reflections,
noise, occlusion and moving type can all produce a large signal.
"""

import argparse
import base64
from html import escape
import json
from pathlib import Path

import cv2
import numpy as np

from . import checked_picture
from .project import need, read, digest


def bounds(x, y, side, width, height):
    """Keep fixed-size context at the edges."""
    left = min(max(0, x - side // 2), width - side)
    top = min(max(0, y - side // 2), height - side)
    return left, top, left + side, top + side


def _change(a, b, c, kernel):
    hi = cv2.dilate(cv2.max(a, c), kernel)
    lo = cv2.erode(cv2.min(a, c), kernel)
    return cv2.max(cv2.subtract(b, hi), cv2.subtract(lo, b))


def _excess(mag):
    return cv2.subtract(mag, 10)


def _native_match(b, neighbour, box, reach):
    x, y, u, v = box
    ref = b[y:v, x:u]
    if float(cv2.meanStdDev(ref)[1][0, 0]) < 4:
        return None
    h, w = b.shape
    xx, yy = max(0, x - reach), max(0, y - reach)
    search = neighbour[yy : min(h, v + reach), xx : min(w, u + reach)]
    # Search near the strongest box. Only return a displacement when the whole
    # context, including the area around the disputed pixels, matches well.
    match = cv2.matchTemplate(search, ref, cv2.TM_CCOEFF_NORMED)
    _, value, _, (dx, dy) = cv2.minMaxLoc(match)
    if not np.isfinite(value) or value < 0.76:
        return None
    return dict(dx=dx + xx - x, dy=dy + yy - y, correlation=round(value, 5))


def _registered(a, b, c, rect, reach, radius, kernel):
    x, y, u, v = rect
    left, top, right, bottom = bounds((x + u) // 2, (y + v) // 2, (u - x) * 3, b.shape[1], b.shape[0])
    offsets = [_native_match(b, n, (left, top, right, bottom), reach) for n in (a, c)]
    if None in offsets:
        return None
    p, q = offsets
    # A single moving feature should continue in roughly the same direction.
    # A repeated texture or a wrong match often jumps the same way twice.
    if np.hypot(p["dx"] + q["dx"], p["dy"] + q["dy"]) > 2 * radius:
        return None

    def tile(n, dx, dy):
        return n[top + dy : bottom + dy, left + dx : right + dx]

    diff = _excess(_change(tile(a, p["dx"], p["dy"]), tile(b, 0, 0), tile(c, q["dx"], q["dy"]), kernel))
    return dict(
        offsets=offsets, mean=round(float(diff[y - top : v - top, x - left : u - left].mean()), 6)
    )


def dimensions(width, height):
    size = min(width, height)
    need(size >= 128, "Use pictures at least 128 pixels on the short side")
    radius = max(1, round(size / 270))
    patch = max(8, round(size / 33.75))
    reach = round(size * 0.095)
    return radius, patch, reach


def examine(a, b, c):
    need(
        isinstance(b, np.ndarray)
        and all(
            isinstance(f, np.ndarray) and f.shape == b.shape and f.dtype == np.uint8 and f.ndim == 2
            for f in (a, b, c)
        ),
        "Use three matching byte luma frames",
    )
    height, width = b.shape
    radius, side, reach = dimensions(width, height)
    kernel = np.ones((2 * radius + 1, 2 * radius + 1), np.uint8)
    diff = _change(a, b, c, kernel)
    peak = cv2.minMaxLoc(diff)
    excess = _excess(diff)
    scores = cv2.boxFilter(
        excess, cv2.CV_32S, (side, side), normalize=False, borderType=cv2.BORDER_CONSTANT
    )
    # Only compare complete windows, including the last position on each edge.
    lo = side // 2
    inside = scores[lo : lo + height - side + 1, lo : lo + width - side + 1]
    _, amount, _, (x, y) = cv2.minMaxLoc(inside)
    box = (x, y, x + side, y + side)
    return dict(
        mean=round(amount / (side * side), 6),
        box=list(box),
        count=int(cv2.countNonZero(excess)),
        peak=int(peak[1]),
        peak_xy=list(peak[3]),
        match=_registered(a, b, c, box, reach, radius, kernel) if amount else None,
    )


def _checked(movie):
    raw = movie.with_suffix(".cut.json")
    report_path = movie.with_suffix(".checks.json")
    identity = [digest(raw), digest(report_path)]
    _, info, _, _ = checked_picture.checked(movie, allow_captions=True)
    data = read(raw)["inputs"]
    report = read(report_path)
    need(identity == [digest(raw), digest(report_path)], "Reports changed during inspection")
    motion = report.get("motion")
    need(isinstance(motion, dict), "Missing motion report")
    entries = motion.get("authored_cuts")
    need(
        isinstance(entries, list) and all(isinstance(e, dict) and "frame" in e for e in entries),
        "Missing motion boundaries",
    )
    cuts = [item["frame"] for item in entries]
    shots = data["shots"]
    need(
        all(type(n) is int and 0 < n < info["frames"] for n in cuts)
        and len(set(cuts)) == len(cuts)
        and {s["start"] for s in shots[1:]} <= set(cuts),
        "Check motion boundaries against the shot list",
    )
    sizes = data["size"]
    need(
        data["mode"] in {"clean", "graphics-only", "captioned", "captions-only"}
        and all(type(s) is int for s in sizes)
        and min(sizes) >= 128,
        "Choose a complete master",
    )
    stamps = info.get("picture_receipts")
    if stamps:
        checked_picture.check_sidecars(movie, stamps)
        # MotionAudit records at most one internal camera change, the macro cue.
        need(
            type(motion.get("fps")) is int
            and motion["fps"] == data["fps"]
            and type(motion.get("frames")) is int
            and motion["frames"] == info["frames"]
            and len(cuts) <= len(shots),
            "Check the motion clock and authored camera changes",
        )
        marks = {entry["frame"]: entry for entry in entries}
    sections = []
    bounds_by_cut = [0, *sorted(cuts), info["frames"]]
    for start, stop in zip(bounds_by_cut, bounds_by_cut[1:]):
        s = next(s for s in shots if s["start"] <= start < s["end"])
        if stamps and start:
            need(
                marks[start].get("shot") == s["id"]
                and marks[start].get("mark") == (s["id"] if start == s["start"] else "macro"),
                "Check motion marks against the shot list",
            )
        sections.append(
            dict(
                shot=s["id"], start=start, end=stop, source_in=s.get("source_in", 0) + start - s["start"]
            )
        )
    return dict(
        **info,
        fps=data["fps"],
        size=sizes,
        sections=sections,
        mode=data["mode"],
        cut_sha256=identity[0],
        checks_sha256=identity[1],
    )


def _jpeg(image):
    ok, buf = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 95])
    need(ok, "Image compression failed")
    return "data:image/jpeg;base64," + base64.b64encode(buf).decode("ascii")


def _strip(a, b, c, row):
    x, y, u, v = row["box"]
    h, w = b.shape[:2]
    context_size = min(min(w, h), max(112, 4 * (u - x)))
    left, top, right, bottom = bounds((x + u) // 2, (y + v) // 2, context_size, w, h)
    # Clip neither the marked area nor its corners, even against the image edge.
    small = cv2.resize(
        b, (round(w * 350 / max(w, h)), round(h * 350 / max(w, h))), interpolation=cv2.INTER_AREA
    )

    def mark(i, j):
        return round(i * small.shape[1] / w), round(j * small.shape[0] / h)

    cv2.rectangle(small, mark(left, top), mark(right - 1, bottom - 1), (15, 26, 26), 4)
    cv2.rectangle(small, mark(left, top), mark(right - 1, bottom - 1), (116, 202, 255), 2)
    return dict(
        context=_jpeg(small),
        crop=[left, top, right, bottom],
        strip=[_jpeg(frame[top:bottom, left:right]) for frame in (a, b, c)],
    )


def one_section(pictures, section, size):
    start, end = section["start"], section["end"]
    prev = []
    rows = []
    best = None
    images = None
    for n in range(start, end):
        pic = next(pictures, None)
        need(
            pic is not None and pic.shape == (size[1], size[0], 3) and pic.dtype == np.uint8,
            f"Missing or mismatched frame {n}",
        )
        prev.append((pic, cv2.cvtColor(pic, cv2.COLOR_BGR2GRAY)))
        if len(prev) < 3:
            continue
        note = examine(*(gray for _, gray in prev))
        original = note["mean"]
        adjusted = note["match"]["mean"] if note["match"] else original
        priority = min(original, adjusted)
        row = dict(
            frame=n - 1, local_blender=section["source_in"] + n - start, priority=priority, **note
        )
        rows.append(row)
        if best is None or priority > best["priority"]:
            best = row
            images = _strip(*(v for v, _ in prev), row)
        prev.pop(0)
    return dict(**section, probes=rows, best=best), images


def _decode(movie, info):
    cap = cv2.VideoCapture(str(movie), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 3])
    try:
        need(
            cap.isOpened() and abs(cap.get(cv2.CAP_PROP_FPS) - info["fps"]) < 0.0001,
            "Movie clock mismatch",
        )
        while True:
            ok, frame = cap.read()
            if not ok:
                return
            yield frame
    finally:
        cap.release()


def scan(movie):
    info = _checked(movie)
    stream = _decode(movie, info)
    sections = []
    tiles = []
    try:
        for section in info["sections"]:
            report, tile = one_section(stream, section, info["size"])
            sections.append(report)
            tiles.append(tile)
        need(next(stream, None) is None, "Longer than expected")
    finally:
        stream.close()
    need(_checked(movie) == info, "Inputs changed during inspection")
    radius, side, reach = dimensions(*info["size"])
    return dict(
        **info,
        schema="pika-glints-v1",
        neighbour_radius=radius,
        window=side,
        search=reach,
        ignored_levels=10,
        results=sections,
    ), tiles


def html(report, tiles):
    name = escape(report["mode"])
    audit = ""
    if stamps := report.get("picture_receipts"):
        audit = f"<code>Picture audit SHA-256 &nbsp; {escape(stamps['picture_sha256'])}</code>"
    width, height = report["size"]
    panels = []
    seen = 0
    rows = 0
    for sec, tile in zip(report["results"], tiles, strict=True):
        rows += len(sec["probes"])
        if tile is None:
            continue
        item = sec["best"]
        seen += 1
        n = item["frame"]
        match = item["match"]
        x0, y0, x1, y1 = tile["crop"]
        x, y, u, v = item["box"]
        loc = (
            f"left:{100 * (x - x0) / (x1 - x0):.5f}%;top:{100 * (y - y0) / (y1 - y0):.5f}%;"
            f"width:{100 * (u - x) / (x1 - x0):.5f}%;height:{100 * (v - y) / (y1 - y0):.5f}%"
        )
        stills = []
        for i, jpeg in enumerate(tile["strip"]):
            label = ["Before", "Centre", "After"][i]
            focus = f'<i style="{loc}"></i>' if i == 1 else ""
            stills.append(
                f'<figure><div><img loading="lazy" src="{jpeg}" alt="{label} detail, frame {n - 1 + i}">{focus}</div>'
                f"<figcaption>{label} · {n - 1 + i}</figcaption></figure>"
            )
        if match:
            a, b = match["offsets"]
            action = f"After translation <b>{match['mean']:.3f}</b>. Matches at ({a['dx']}, {a['dy']}) and ({b['dx']}, {b['dy']}) pixels."
        elif item["mean"] == 0:
            action = "No excess above the allowance."
        else:
            action = "No reliable match across both neighbouring frames."
        panels.append(f"""
        <section>
          <header><h2>{escape(sec["shot"].replace("_", " ").capitalize())}</h2><p>{n / report["fps"]:.3f} s &nbsp; / &nbsp; Source frame {item["local_blender"]}</p></header>
          <div class="row">
            <figure class="whole"><div><img loading="lazy" src="{tile["context"]}" alt="Crop location on the centre frame"></div>
              <figcaption>Picture</figcaption></figure>
            <div class="three">{"".join(stills)}</div>
          </div>
          <p>Fixed position <b>{item["mean"]:.3f}</b>. {action}</p>
          <details><summary>Measurement</summary>
            <p>Source frame numbers start at one. Movie frames start at zero. Window from ({x}, {y}) up to ({u}, {v}), excluding the far edges. The crop is {x1 - x0} × {y1 - y0} native pixels. {item["count"]:,} pixels in the full picture exceed the allowance. This shot section has {len(sec["probes"]):,} three-frame comparisons.</p>
          </details>
        </section>
        """)
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; img-src data:">
<title>Light in motion · Pika Studio</title>
<style>
*{{box-sizing:border-box}} html{{color-scheme:dark}} body{{background:#0c1b20;color:#f8f5eb;margin:0;font:17px/1.45 system-ui,sans-serif;font-variant-numeric:tabular-nums}}
main{{padding:48px 5.5% 72px;max-width:1250px;margin:auto}} h1,h2{{font:normal clamp(38px,6vw,78px)/1.08 Georgia,serif;margin:12px 0 14px}}
h2{{font-size:clamp(32px,4vw,51px)}} p{{color:#cedcdb;margin:10px 0;max-width:80ch}} b,summary,label{{color:#ffd596}}
small{{letter-spacing:.13em;text-transform:uppercase;font-size:.81em}} code{{display:block;font-size:14px;color:#bfced1;overflow-wrap:anywhere;margin:16px 0 24px}}
section{{border-top:1px solid #44575a;margin-top:30px;padding-top:13px}}header{{display:flex;gap:10px;justify-content:space-between;align-items:baseline;flex-wrap:wrap}}
header p{{margin:0 0 14px}} .row{{display:grid;grid-template-columns:1fr 6fr;gap:14px;align-items:end}} .three{{display:grid;grid-template-columns:repeat(3,1fr);gap:8px}}
figure{{margin:0;min-width:0}} figure div{{position:relative}} img{{width:100%;height:auto;display:block;image-rendering:auto}}
figcaption{{font-size:.9em;margin:9px 0 5px;color:#e4ede9}} summary,label,input{{cursor:pointer}}
input{{width:19px;height:19px;accent-color:#ffc27c;margin:0 8px 0 0;vertical-align:-3px}}
#marks:checked ~ section i{{position:absolute;outline:1px solid #ffcf89;box-shadow:0 0 0 2px #08161a;pointer-events:none}}
@media(max-width:680px){{main{{padding:29px 5%}}.row{{grid-template-columns:1fr}}.whole{{width:26%}}.three{{gap:4px}}figcaption{{font-size:12px}}header{{gap:0}}section p{{font-size:15px}}}}
</style></head><body><main>
<small>Pika Studio &nbsp; / &nbsp; {name} &nbsp; / &nbsp; {width} × {height}</small>
<h1>Light in motion</h1>
<p>Read left to right. Each group shows one moment to inspect in a continuous shot. The outlined area on the small picture locates the three crops. Play that spot at normal speed in the original film before changing it.</p>
<p>Higher numbers mean a greater one-frame change in grey levels in a {report["window"]}-pixel square. A second reading follows local movement when the surrounding picture matches. It helps to distinguish flicker from a moving reflection. The pictures always stay at fixed coordinates. Foam, reflections and new lettering can all produce legitimate peaks.</p>
<p>{rows:,} comparisons &nbsp; / &nbsp; {seen} selections &nbsp; / &nbsp; {report["fps"]} fps</p>
<code>Film SHA-256 &nbsp; {escape(report["sha256"])}</code>{audit}
<input id="marks" type="checkbox"><label for="marks">Outline the measured square</label>
{"".join(panels)}
</main></body></html>"""


def export(movie, out):
    target = Path(out)
    need(target.suffix.lower() == ".html", "Choose an HTML file")
    record = target.with_suffix(".json")
    need(all(not p.exists() and not p.is_symlink() for p in (target, record)), "Use fresh file names")
    report, tiles = scan(Path(movie))
    body = html(report, tiles)
    if stamps := report.get("picture_receipts"):
        checked_picture.recheck(movie, stamps)
    target.parent.mkdir(exist_ok=True, parents=True)
    # Both writes use exclusive creation. A previous report is never replaced.
    with record.open("x", encoding="utf8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2, allow_nan=False)
        f.write("\n")
    with target.open("x", encoding="utf8") as f:
        f.write(body)
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("movie", type=Path, help="Checked release or audited captions-only HD master")
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    cv2.setNumThreads(2)
    try:
        result = export(a.movie, a.out)
    except (OSError, ValueError, cv2.error) as exc:
        p.error(str(exc))
    rows = sum(len(s["probes"]) for s in result["results"])
    print(f"Checked {rows} triplets in {result['frames']} frames. Open {a.out}")


if __name__ == "__main__":
    main()
