"""Trace a silent archival insert to displayed source pictures with their original timestamps."""

import argparse
from base64 import b64encode
from bisect import bisect_left, bisect_right
from csv import writer
from fractions import Fraction
from html import escape
import json
import os
from math import ceil
from pathlib import Path
import re
from shutil import copyfile
import subprocess
from tempfile import TemporaryDirectory

from .project import Episode, digest, executable, fingerprint, need, read, write
from .records import record_for

LOCAL = [
    "-protocol_whitelist",
    "file",
    "-format_whitelist",
    "mov,mp4,m4a,3gp,3g2,mj2,matroska,webm,avi,mpeg,mpegts,mxf,ogg,dv,asf,flv",
]


def _unit(value):
    try:
        num = Fraction(value)
    except (ZeroDivisionError, ValueError, TypeError) as exc:
        raise ValueError("Unusable source clock") from exc
    need(num > 0, "Unusable source clock")
    return num


def clock(info):
    """Read the first video stream in presentation order. No nominal frame-rate fallback."""
    need(len(info.get("streams", [])) == 1 and info.get("frames"), "Choose a file with a video track")
    stream = info["streams"][0]
    need(
        all(not x.get("rotation", 0) for x in stream.get("side_data_list", [])),
        "Use an upright access copy",
    )
    base = _unit(stream.get("time_base"))
    seen = []
    for frame in info["frames"]:
        pts = frame.get("pts")
        need(
            type(pts) is int and (not seen or pts > seen[-1]),
            "Need distinct increasing presentation timestamps",
        )
        need(not frame.get("interlaced_frame", 0), "Use a reviewed progressive transfer")
        need(
            (frame["width"], frame["height"]) == (stream["width"], stream["height"]),
            "Check changing frame dimensions",
        )
        seen.append(pts)
    last = info["frames"][-1]
    duration = last.get("duration") or last.get("pkt_duration")
    end = seen[-1]
    basis = "last start only"
    if type(duration) is int and duration > 0:
        end += duration
        basis = "last display duration"
    elif type(stream.get("start_pts")) is int and type(stream.get("duration_ts")) is int:
        t = stream["start_pts"] + stream["duration_ts"]
        if t > end:
            end = t
            basis = "declared stream end"
    return dict(
        stream={
            k: stream[k]
            for k in (
                "index",
                "width",
                "height",
                "sample_aspect_ratio",
                "field_order",
                "color_range",
                "color_space",
                "color_transfer",
                "color_primaries",
                "pix_fmt",
            )
            if k in stream
        },
        time_base=str(base),
        pts=seen,
        end_pts=end,
        end_basis=basis,
    )


def probe(path):
    fields = (
        "stream=index,width,height,time_base,start_pts,duration_ts,field_order,sample_aspect_ratio,color_space,color_transfer,color_range,color_primaries,pix_fmt:"
        "stream_side_data=rotation:frame=pts,duration,pkt_duration,interlaced_frame,width,height"
    )
    check = subprocess.run(
        [
            executable("ffprobe"),
            "-v",
            "error",
            *LOCAL,
            "-select_streams",
            "v:0",
            "-show_frames",
            "-show_entries",
            fields,
            "-of",
            "json",
            str(path.resolve()),
        ],
        capture_output=True,
    )
    need(check.returncode == 0 and not check.stderr.strip(), "Could not decode the video stream cleanly")
    return clock(json.loads(check.stdout))


def sample(source, interval, fps, *, count=None, trim=None):
    """Select the picture displayed halfway through each destination frame, with exact rational arithmetic."""
    need(type(fps) is int and fps > 0, "Use the edit's positive integer frame rate")
    need(
        isinstance(interval, (tuple, list))
        and len(interval) == 2
        and all(type(x) is int for x in interval)
        and 0 <= interval[0] < interval[1],
        "Give start and exclusive stop in milliseconds",
    )
    unit = _unit(source["time_base"])
    pts = source["pts"]
    first = pts[0]
    a, b = [Fraction(i, 1000) for i in interval]
    limit = (source["end_pts"] - first) * unit
    need(b <= limit, "Interval extends beyond the last verified picture")
    length = ceil((b - a) * fps - Fraction(1, 2))
    need(length > 0, "Interval is shorter than a sample")
    need(
        count is None or type(count) is int and count == length,
        f"This interval supplies {length} frames at {fps} fps. Check the source shot duration",
    )
    if trim is None:
        trim = (0, length)
    need(
        len(trim) == 2 and all(type(x) is int for x in trim) and 0 <= trim[0] < trim[1] <= length,
        "Check the picture trim",
    )
    # Include pictures straddling a trim even when no destination centre lands on them.
    left = a + Fraction(trim[0], fps)
    right = b if trim[1] == length else min(b, a + Fraction(trim[1], fps))
    lo = bisect_right(pts, first + left / unit) - 1
    hi = bisect_left(pts, first + right / unit)
    selection = []
    prev = lo - 1
    for j in range(*trim):
        at = a + Fraction(2 * j + 1, 2 * fps)
        k = bisect_right(pts, first + at / unit) - 1
        need(0 <= k < len(pts) and at < b, "No source picture at this edit time")
        selection.append(
            dict(
                output=len(selection) + 1,
                parent_frame=j + 1,
                source_frame=k + 1,
                pts=pts[k],
                source_seconds=str((pts[k] - first) * unit),
                sample_seconds=str(at),
                held=prev == k,
                skipped=max(0, k - prev - 1),
            )
        )
        prev = k
    # Millisecond in/out points can straddle a small fraction of a picture.
    # Keep those slivers separate from fully omitted pictures.
    partial = []
    if selection[0]["skipped"] and (pts[lo] - first) * unit < left:
        partial.append(
            dict(
                edge="in", source_frame=lo + 1, overlap_seconds=str((pts[lo + 1] - first) * unit - left)
            )
        )
        selection[0]["skipped"] -= 1
    trailing = hi - 1 - prev
    end_tick = pts[hi] if hi < len(pts) else source["end_pts"]
    if trailing and right < (end_tick - first) * unit:
        partial.append(
            dict(edge="out", source_frame=hi, overlap_seconds=str(right - (pts[hi - 1] - first) * unit))
        )
        trailing -= 1
    return dict(
        time_base=str(unit),
        source_start_pts=first,
        source_frames=len(pts),
        source_duration=str(limit),
        duration_basis=source["end_basis"],
        source_video=source["stream"],
        interval_ms=list(interval),
        fps=fps,
        original_count=length,
        trim=list(trim),
        tail_adjustment_seconds=str(Fraction(length, fps) - (b - a)),
        frames=selection,
        held=sum(r["held"] for r in selection),
        source_window=[lo + 1, hi],
        partial_edges=partial,
        trailing_skips=trailing,
        skipped=trailing + sum(r["skipped"] for r in selection),
    )


def _logs(log, base, want):
    """Compare an independent decode with the probed transfer clock."""
    conf = re.findall(r"\[Parsed_showinfo_[^]]+\]\s+config in time_base: (\d+/\d+)", log)
    need(len(conf) == 1, "Changing or missing filter clock")
    values = re.findall(r"\[Parsed_showinfo_[^]]+\]\s+n:\s*(\d+)\s+pts:\s*(-?\d+)\s", log)
    got = [int(q) * _unit(conf[0]) for _, q in values]
    need(
        [int(i) for i, _ in values] == list(range(len(want))) and got == [p * base for p in want],
        "Decoded frames differ from source timestamps",
    )


def extract(path, source, indices, target, *, plates=False):
    """Write one contiguous source window or a few review photographs. Strip audio and metadata."""
    need(indices and sorted(set(indices)) == indices, "Choose ordered source frames")
    target.mkdir()
    if plates:
        need(
            indices == list(range(indices[0], indices[-1] + 1)), "Select the whole window for extraction"
        )
        expr = f"between(n\\,{indices[0]}\\,{indices[-1]})"
        suffix = "png"
        opts = ["-c:v", "png", "-pix_fmt", "rgb24", "-compression_level", "3"]
        tail = ""
    else:
        expr = "+".join(f"eq(n\\,{k})" for k in indices)
        suffix = "jpg"
        opts = ["-c:v", "mjpeg", "-q:v", "2"]
        tail = ",scale=w='min(768,iw)':h=-2:flags=lanczos"
    vf = "select=" + expr + ",showinfo=checksum=0" + tail
    job = subprocess.run(
        [
            executable("ffmpeg"),
            "-v",
            "info",
            "-nostats",
            "-nostdin",
            "-hide_banner",
            "-n",
            "-xerror",
            "-threads",
            "3",
            *LOCAL,
            "-copyts",
            "-noautorotate",
            "-i",
            str(path.resolve()),
            "-map",
            "0:v:0",
            "-an",
            "-sn",
            "-dn",
            "-map_metadata",
            "-1",
            "-vf",
            vf,
            "-frames:v",
            str(len(indices)),
            "-fps_mode",
            "passthrough",
            *opts,
            "-threads",
            "2",
            "-start_number",
            "1",
            str(target.resolve()).replace("%", "%%") + "/%06d." + suffix,
        ],
        capture_output=True,
    )
    need(job.returncode == 0, "Extraction failed. Check the local decoder and available disk space")
    _logs(
        job.stderr.decode("utf-8", errors="replace"),
        _unit(source["time_base"]),
        [source["pts"][i] for i in indices],
    )
    files = {k: target / f"{i:06d}.{suffix}" for i, k in enumerate(indices, 1)}
    need(all(f.is_file() and f.stat().st_size > 0 for f in files.values()), "Missing selected file")
    return files


def _pictures(data):
    rows = data["frames"]
    idx = {0, len(rows) - 1}
    idx.update((len(rows) - 1) * i // 7 for i in range(1, 7))
    for name in ("held", "skipped"):
        first = next((n for n, x in enumerate(rows) if x[name]), None)
        if first is not None:
            idx.update([max(0, first - 1), first])
    return [rows[i] for i in sorted(idx)]


def _html(data, contacts, files):
    """Keep the sheet portable, including a warning about sound and reuse."""
    first = data["frames"][0]
    last = data["frames"][-1]
    rec = data.get("record")
    title = escape(rec["identifier"]) if rec else "Source review"
    name = escape(rec["subject"]) if rec else "Unregistered copy for internal review"
    credit = (
        escape(rec["credit"])
        + (
            " · Keep the source copy private."
            if rec["use"] == "film_only"
            else " · Source distribution recorded."
        )
        if rec
        else "No credit or permission record attached."
    )
    pictures = []
    sar = data["source_video"].get("sample_aspect_ratio", "1:1")
    w = data["source_video"]["width"]
    h = data["source_video"]["height"]
    aspect = Fraction(w, h) * (_unit(sar.replace(":", "/")) if sar not in ("N/A", "0:1") else 1)
    # A potential crop is a viewfinder only. It never changes a source pixel.
    horizontal = aspect >= Fraction(9, 16)
    ratio = 100 * (Fraction(9, 16) / aspect if horizontal else aspect / Fraction(9, 16))
    size, axis, labels = (
        ("width", "left", ("Left", "Right")) if horizontal else ("height", "top", ("Top", "Bottom"))
    )
    for row in contacts:
        i = row["source_frame"]
        jpg = b64encode(files[i - 1].read_bytes()).decode("ascii")
        second = float(Fraction(row["source_seconds"]))
        label = " · held" if row["held"] else (f" · skipped {row['skipped']}" if row["skipped"] else "")
        pictures.append(
            f'<figure><div><img alt="Source frame {i}" style="aspect-ratio:{float(aspect):.8g}" src="data:image/jpeg;base64,{jpg}"><span aria-hidden="true"></span></div><figcaption><b>{second:.3f} s{label}</b><br>Source {i} · Edit {row["output"]}</figcaption></figure>'
        )
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; img-src data:">
<title>{title} · Archival pictures</title>
<style>
body{{overflow-wrap:anywhere;font:18px/1.45 system-ui,sans-serif;color:#1a2a33;background:#f5f3ed;max-width:1160px;margin:auto;padding:5vw}}
h1{{font:500 clamp(34px,5vw,62px)/1.08 Georgia,serif;margin:.36em 0}}p{{max-width:68ch}}
section{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(310px,100%),1fr));gap:25px}}
figure{{margin:0}}img{{display:block;width:100%;object-fit:fill;background:#19292e}}
figcaption{{padding-top:9px;font-size:16px}}.rust{{color:#933c1e;font-weight:650}}code{{overflow-wrap:anywhere;font-size:15px}}
figure div{{position:relative;overflow:hidden}}
figure span{{display:none;position:absolute;inset:0;{size}:{float(ratio):.7g}%;outline:2px solid #f3ca7e;box-shadow:0 0 0 100vw #0e1e27bd;pointer-events:none}}
#near:checked~section span,#mid:checked~section span,#far:checked~section span{{display:block}}
#mid:checked~section span{{{axis}:{float((100 - ratio) / 2):.7g}%}}
#far:checked~section span{{{axis}:{float(100 - ratio):.7g}%}}
input[type=radio]{{position:absolute;clip-path:inset(100%)}}
label{{cursor:pointer;display:inline-block;padding:8px 18px;margin:0 5px 10px 0;border:1px solid #a4afae;border-radius:3px;font-weight:600;font-size:17px}}
input:checked+label{{color:#fff;background:#172932;border-color:#172932}}
input:focus-visible+label{{outline:3px solid #993d22;outline-offset:2px}}
@media(max-width:500px){{label{{padding:8px 11px;font-size:16px}}}}
section{{margin-top:10px}}a{{color:#903a24;text-underline-offset:3px}}
header,footer{{padding:18px 0;border-top:1px solid #a8b4b3}}footer{{margin:36px 0}}</style>
<header><strong class="rust">PIKA STUDIO &nbsp; / &nbsp; ARCHIVE</strong><h1>{title}</h1><p>{name}</p>
<p><b>{len(data["frames"])} frames at {data["fps"]} fps</b> · {data["held"]} repeated samples · {data["skipped"]} omitted pictures · {len(data["partial_edges"])} partial edges</p>
<p>Source frames {first["source_frame"]} to {last["source_frame"]}. Times start with the first displayed picture. Frame numbers start at one. This sheet shows selected samples at reduced size.</p>
<b>Check a 9∶16 crop</b> · The shaded parts would fall outside the frame.</header>
<input type="radio" name="crop" id="full" checked><label for="full">Full frame</label>
<input type="radio" name="crop" id="near"><label for="near">{labels[0]}</label>
<input type="radio" name="crop" id="mid"><label for="mid">Centre</label>
<input type="radio" name="crop" id="far"><label for="far">{labels[1]}</label>
<section>{"".join(pictures)}</section><footer><p>{credit}</p>
<p>The insert is silent. Confirm the source, transfer speed, crop, added sound and permission before use.</p>
<p>Transfer SHA-256<br><code>{data["source_sha256"]}</code></p>
<a href="frames.csv">Frame map</a> · <a href="manifest.json">Review record</a></footer></html>"""


def _sequence(src, source, selection, work, tmp):
    metadata = source["stream"]
    need(
        metadata.get("color_transfer") not in {"smpte2084", "arib-std-b67"},
        "Prepare an SDR access copy before RGB export",
    )
    first = selection[0]["source_frame"] - 1
    last = selection[-1]["source_frame"] - 1
    orig = extract(src, source, list(range(first, last + 1)), tmp / "source", plates=True)
    folder = work / "frames"
    folder.mkdir()
    # Copy repeated samples independently so an editor can change one without altering others.
    for row in selection:
        path = folder / f"{row['output']:06d}.png"
        copyfile(orig[row["source_frame"] - 1], path)
        row["png_sha256"] = digest(path)


def _input(path):
    src = Path(os.path.abspath(path))
    need(src.is_file() and src.resolve() == src, "Choose a regular local source file")
    return src


def review(path, interval, fps, out, *, plates=False, count=None, trim=None, record=None):
    src = _input(path)
    target = Path(os.path.abspath(out))
    need(
        target.resolve() == target and not target.exists() and not target.is_symlink(),
        "Choose a fresh review folder",
    )
    key = digest(src)
    if record is not None:
        need(
            record["sha256"] == key
            and record["media"] == "film"
            and record["interval"] == list(interval),
            "Record mismatch",
        )
    info = probe(src)
    data = sample(info, interval, fps, count=count, trim=trim)
    notes = (
        None
        if record is None
        else {k: record[k] for k in ("identifier", "credit", "date", "subject", "use", "treatment")}
    )
    data.update(
        schema="pika-film-insert-v1",
        source_sha256=key,
        record=notes,
        record_sha256=fingerprint(record) if record else None,
        timestamps_sha256=fingerprint(info["pts"]),
        plates=plates,
        audio=False,
    )
    contacts = _pictures(data)
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=target.parent, prefix="film-") as tmpdir:
        tmp = Path(tmpdir)
        work = tmp / "selection"
        work.mkdir()
        thumbs = extract(src, info, sorted({r["source_frame"] - 1 for r in contacts}), tmp / "thumb")
        (work / "index.html").write_text(_html(data, contacts, thumbs), encoding="utf-8")
        if plates:
            _sequence(src, info, data["frames"], work, tmp)
        with (work / "frames.csv").open("w", newline="", encoding="utf-8") as csv:
            rows = writer(csv)
            rows.writerow(data["frames"][0].keys())
            rows.writerows(r.values() for r in data["frames"])
        data.update(csv_sha256=digest(work / "frames.csv"), sheet_sha256=digest(work / "index.html"))
        write(work / "manifest.json", data | {"sha256": fingerprint(data)})
        need(_input(path) == src and digest(src) == key, "Source changed during extraction")
        need(not target.exists() and not target.is_symlink(), "Destination appeared during review")
        work.rename(target)
    return data


def registered(ep, shot_name, out, *, plates=False):
    selection = ep.select(shot_name)
    need(len(selection) == 1, "Choose a single archive shot")
    cut = selection[0]
    rec = record_for(ep, cut)
    need(rec and rec["media"] == "film", "Select an archival film shot")
    take, skip = ep.take(cut)
    src = (ep.parent or ep).home / rec["file"]
    return review(
        src,
        rec["interval"],
        ep.fps,
        out,
        plates=plates,
        count=take.count,
        trim=(skip, skip + cut.count),
        record=rec,
    )


def verify(folder, source):
    folder = Path(os.path.abspath(folder))
    need(folder.resolve() == folder and folder.is_dir(), "Choose a local review directory")

    def file(name):
        item = folder / name
        need(item.resolve() == item and item.is_file(), f"Missing or aliased {name}")
        return item

    data = read(file("manifest.json"))
    need(
        data.pop("sha256") == fingerprint(data) and data["schema"] == "pika-film-insert-v1",
        "Invalid insert record",
    )
    src = _input(source)
    need(data["source_sha256"] == digest(src), "Different transfer")
    need(
        data["csv_sha256"] == digest(file("frames.csv"))
        and data["sheet_sha256"] == digest(file("index.html")),
        "Review files changed",
    )
    info = probe(src)
    expected = sample(
        info, data["interval_ms"], data["fps"], count=data["original_count"], trim=data["trim"]
    )
    need(fingerprint(info["pts"]) == data["timestamps_sha256"], "Presentation clock changed")
    for k in expected.keys() - {"frames"}:
        need(data[k] == expected[k], "Changed timing information")
    rows = data["frames"]
    need(len(rows) == len(expected["frames"]), "Wrong picture count")
    for row, ref in zip(rows, expected["frames"], strict=True):
        content = dict(row)
        if data["plates"]:
            key = content.pop("png_sha256")
            need(
                digest(file(f"frames/{ref['output']:06d}.png")) == key, f"PNG changed at {ref['output']}"
            )
        need(content == ref, "Changed selection")
    if data["plates"]:
        need(len(list((folder / "frames").iterdir())) == len(rows), "Extra sequence files")
    else:
        need(not (folder / "frames").exists(), "Unexpected sequence files")
    return data


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--episode")
    mode.add_argument("--file", type=Path)
    parser.add_argument("--shot")
    parser.add_argument("--interval", nargs=2, type=int, metavar=("FIRST_MS", "STOP_MS"))
    parser.add_argument("--fps", type=int)
    parser.add_argument("--plates", action="store_true", help="Also write silent RGB8 picture samples")
    output = parser.add_mutually_exclusive_group(required=True)
    output.add_argument("--out", type=Path)
    output.add_argument("--verify", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.verify:
            need(
                args.file
                and not args.plates
                and not args.shot
                and args.interval is None
                and args.fps is None,
                "Use --verify with --file only",
            )
            d = verify(args.verify, args.file)
        elif args.episode:
            need(
                args.shot and args.interval is None and args.fps is None,
                "Select one shot and keep its registered clock",
            )
            d = registered(Episode(args.episode), args.shot, args.out, plates=args.plates)
        else:
            need(args.interval and not args.shot, "Give --file an interval in source milliseconds")
            d = review(
                args.file,
                args.interval,
                24 if args.fps is None else args.fps,
                args.out,
                plates=args.plates,
            )
    except (KeyError, TypeError, ValueError, OSError, subprocess.SubprocessError) as exc:
        parser.error(str(exc))
    print(
        f"{len(d['frames'])} frames at {d['fps']} fps · {d['held']} repeated · {d['skipped']} omitted · {len(d['partial_edges'])} partial edges"
    )
    print(f"Source SHA-256 {d['source_sha256']}")


if __name__ == "__main__":
    main()
