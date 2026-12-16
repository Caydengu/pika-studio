"""Build an offline first-impression test and a private answer key from checked vertical edits."""

import argparse
from base64 import b64encode
from hashlib import sha256
from html import escape
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

from . import checked_picture
from .checked_picture import checked as _checked, _timeline, RATES
from .project import NAME, digest, executable, fingerprint, need, read, write
from .provenance import SCHEMA, _sha
from .screening import FONT, OFL, _safe


TEMPLATE = Path(__file__).with_suffix(".html")
TEST = "pika-first-look-v1"
ANSWER = "pika-first-look-answer-v1"
KEY = "pika-first-look-key-v1"
THROUGH_KEY = "pika-first-look-key-v2"
OPTIONS = ("continue", "unsure", "leave")


def source(movie, before=None, *, through=None):
    """Allow checked proofs without promoting them to approved release status."""
    movie = Path(movie)
    need(movie.suffix.lower() == ".mp4" and movie.is_file(), "Choose a local MP4")
    raw = movie.with_suffix(".cut.json").read_bytes()
    cut = json.loads(raw)
    check_raw = movie.with_suffix(".checks.json").read_bytes()
    report = json.loads(check_raw)
    need(
        cut["schema"] == SCHEMA and cut.pop("receipt_sha256") == fingerprint(cut), "Changed cut receipt"
    )
    edit = cut["inputs"]
    fps, count, rate = edit["fps"], edit["frames"], edit["sample_rate"]
    captions_only = edit["mode"] == "captions-only"
    need(
        edit["mode"] in ("captioned", "captions-only")
        and edit["captions"] is True
        and edit["graphics"] is (not captions_only)
        and edit["audio"]["kind"] == "house",
        "Use the captioned version with its house mix",
    )
    width, height = edit["size"]
    need(
        type(fps) is int
        and fps in RATES
        and type(count) is int
        and count > 0
        and type(rate) is int
        and rate == 48000
        and rate % fps == 0
        and type(width) is int
        and type(height) is int
        and width % 2 == 0
        and width >= 270
        and width * 16 == height * 9,
        "Use a supported vertical film clock",
    )
    need(
        report["fps"] == fps
        and report["decoded_frames"] == count
        and report["duration"] == count / fps
        and report["rate"] == rate
        and report["samples_per_channel"] == count * (rate // fps)
        and report["channels"] == 2
        and (report["width"], report["height"]) == (width, height),
        "Technical report and editor disagree about the media",
    )
    if captions_only:
        stamps = checked_picture.snapshot(movie)
        need(
            stamps["cut_sha256"] == sha256(raw).hexdigest()
            and stamps["checks_sha256"] == sha256(check_raw).hexdigest(),
            "Cut or checks changed during inspection",
        )
        stage = "captions-only"
    elif report["scope"] == "release":
        _checked(movie)
        stage = "master"
    else:
        need(
            report["scope"] == "technical"
            and report["kind"] == "preview"
            and report["release"] is None
            and report["delivery_verified"] is False
            and report["percentage"] == edit["scale"]
            and report["cut_receipt_sha256"] is None,
            "Provide checked previews or checked masters",
        )
        stage = "preview"
    hashes = cut["png_sha256"]
    need(len(hashes) == count and all(_sha(png) for png in hashes), "Incomplete source frame record")
    sig, _ = _timeline(edit, hashes)
    need((before is None) != (through is None), "Choose either a first excluded or a last included shot")
    if through is not None:
        need(
            isinstance(through, str) and NAME.fullmatch(through),
            "Supply the ID of the last included shot",
        )
        # _timeline checked unique names and contiguous spans. Keep the next
        # shot in the private key even when the edits diverge at that point.
        following = [b["id"] for a, b in zip(edit["shots"], edit["shots"][1:]) if a["id"] == through]
        need(len(following) == 1, "Choose a shared shot followed by another shot in every cut")
        before = following[0]
    need(isinstance(before, str) and NAME.fullmatch(before), "Supply the ID of the first excluded shot")
    starts = [s["start"] for s in edit["shots"] if s["id"] == before]
    need(
        len(starts) == 1 and fps <= starts[0] <= 12 * fps,
        "Choose a shot starting 1 to 12 seconds into every cut",
    )
    need(
        movie.stat().st_size == report["bytes"]
        and digest(movie) == report["sha256"] == cut["movie_sha256"],
        "Movie bytes differ from the checked cut",
    )
    return dict(
        file=movie.name,
        episode=edit["episode"],
        source=sig[0],
        revision=sig[1],
        width=width,
        height=height,
        rate=rate,
        stage=stage,
        before=before,
        fps=fps,
        stop=starts[0],
        frames=count,
        movie=cut["movie_sha256"],
        cut=sha256(raw).hexdigest(),
        report=sha256(check_raw).hexdigest(),
        **({"through": through} if through is not None else {}),
        **({"picture": stamps["picture_sha256"]} if captions_only else {}),
    )


def match(items):
    need(2 <= len(items) <= 6, "Test two to six openings")
    marker = "through" if "through" in items[0] else "before"
    need(all(("through" in i) == (marker == "through") for i in items), "Match the end marker type")
    same = ("source", "revision", "stage", "width", "height", "fps", "rate", marker)
    need(
        all(len({item[k] for item in items}) == 1 for k in same),
        "Match story, source revision, stage, dimensions, frame rate and end marker",
    )
    need(len({q["movie"] for q in items}) == len(items), "Provide distinct movies")


def excerpt(movie, item, target):
    """Re-encode short excerpts at one common phone size. Keep the authored clock and levels."""
    stop = item["stop"]
    length = stop * item["rate"] // item["fps"]
    width = min(item["width"], 540)
    filters = (
        f"trim=end_frame={stop},setpts=PTS-STARTPTS,"
        f"scale={width}:-2:flags=lanczos+accurate_rnd,setsar=1,format=yuv420p"
    )
    subprocess.run(
        [
            executable("ffmpeg"),
            "-nostdin",
            "-v",
            "error",
            "-xerror",
            "-n",
            "-threads",
            "3",
            "-i",
            str(movie),
            "-map",
            "0:v:0",
            "-map",
            "0:a:0",
            "-sn",
            "-dn",
            "-filter_threads",
            "2",
            "-vf",
            filters,
            "-af",
            f"atrim=end_sample={length},asetpts=PTS-STARTPTS",
            "-map_metadata",
            "-1",
            "-map_chapters",
            "-1",
            "-c:v",
            "libx264",
            "-crf",
            "16",
            "-preset",
            "fast",
            "-threads:v",
            "3",
            "-pix_fmt",
            "yuv420p",
            "-colorspace",
            "bt709",
            "-color_primaries",
            "bt709",
            "-color_trc",
            "bt709",
            "-fps_mode",
            "passthrough",
            "-c:a",
            "aac",
            "-b:a",
            "224k",
            "-ar",
            "48000",
            "-ac",
            "2",
            "-movflags",
            "+faststart",
            "-movie_timescale",
            "48000",
            str(target),
        ],
        check=True,
    )
    media = json.loads(
        subprocess.check_output(
            [
                executable("ffprobe"),
                "-v",
                "error",
                "-count_frames",
                "-show_streams",
                "-of",
                "json",
                str(target),
            ]
        )
    )["streams"]
    v, a = media
    need(
        v["codec_name"] == "h264"
        and v["width"] == width
        and v["height"] * 9 == width * 16
        and int(v["nb_read_frames"]) == stop
        and v["avg_frame_rate"] == f"{item['fps']}/1"
        and a["codec_name"] == "aac"
        and a["channels"] == 2
        and int(a["sample_rate"]) == 48000
        and all(abs(float(s["duration"]) - stop / item["fps"]) < 0.001 for s in media),
        "Opening duration or format changed during compression",
    )
    return target.read_bytes()


def presentation():
    return fingerprint([digest(f) for f in (TEMPLATE, FONT, OFL)])


def bind(cards, template):
    """Include the private source mapping and the question wording, independent of order."""
    return fingerprint(dict(schema=TEST, template=template, clips=cards))


def _page(clips, study):
    template = TEMPLATE.read_text(encoding="utf-8")
    block = {
        "@@TYPE@@": b64encode(FONT.read_bytes()).decode("ascii"),
        "@@TERMS@@": escape(OFL.read_text(encoding="utf-8")),
        "@@STUDY@@": _safe(dict(schema=TEST, answer=ANSWER, study=study, clips=clips)),
    }
    need(all(template.count(k) == 1 for k in block), "Check first-look template markers")
    return re.sub("|".join(map(re.escape, block)), lambda m: block[m.group()], template)


def export(movies, before, out, *, through=None):
    root = Path(out).absolute()
    need(not root.exists() and not root.is_symlink(), "Choose a new folder for the test and key")
    movies = [Path(m).resolve(strict=True) for m in movies]
    items = [source(p, before, through=through) for p in movies]
    match(items)
    root.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="first-look-", dir=root.parent) as folder:
        tmp = Path(folder)
        key = {}
        clips = {}
        for idx, (movie, item) in enumerate(zip(movies, items, strict=True)):
            raw = excerpt(movie, item, tmp / f"{idx}.mp4")
            code = sha256(raw).hexdigest()
            need(code not in clips, "Two identical opening clips. Check the cut point")
            key[code] = item
            clips[code] = b64encode(raw).decode("ascii")
        public = {k: clips[k] for k in sorted(clips)}
        output = tmp / "test"
        output.mkdir()
        template = presentation()
        study = bind(key, template)
        viewer = output / "first-look.html"
        viewer.write_text(_page(public, study), encoding="utf-8")
        record = dict(
            schema=THROUGH_KEY if through is not None else KEY,
            study=study,
            clips=key,
            page=digest(viewer),
            template=template,
        )
        record["receipt_sha256"] = fingerprint(record)
        check_key(record)
        need(presentation() == template, "The questions or typography changed during export")
        write(output / "key.json", record)
        need(
            items == [source(p, before, through=through) for p in movies],
            "A source changed while making the test",
        )
        need(not root.exists() and not root.is_symlink(), "Destination was taken during export")
        output.rename(root)
    return record


def check_key(key):
    need(
        isinstance(key, dict)
        and set(key) == {"schema", "study", "clips", "page", "template", "receipt_sha256"}
        and key["schema"] in (KEY, THROUGH_KEY)
        and _sha(key["template"])
        and key["receipt_sha256"] == fingerprint({k: v for k, v in key.items() if k != "receipt_sha256"})
        and isinstance(key.get("clips"), dict)
        and all(_sha(code) for code in key["clips"])
        and _sha(key.get("page"))
        and key["study"] == bind(key["clips"], key["template"]),
        "Choose the matching private key",
    )
    extended = key["schema"] == THROUGH_KEY
    for row in key["clips"].values():
        need(
            isinstance(row, dict)
            and set(row)
            == {
                "file",
                "episode",
                "source",
                "revision",
                "width",
                "height",
                "rate",
                "stage",
                "before",
                "fps",
                "stop",
                "frames",
                "movie",
                "cut",
                "report",
            }
            | ({"through"} if extended else set())
            | ({"picture"} if row.get("stage") == "captions-only" else set())
            and (
                not extended
                or (
                    isinstance(row["through"], str)
                    and NAME.fullmatch(row["through"])
                    and row["through"] != row["before"]
                )
            )
            and all(_sha(row[f]) for f in ("movie", "cut", "report", "revision"))
            and all(isinstance(row[f], str) and NAME.fullmatch(row[f]) for f in ("source", "before"))
            and isinstance(row["episode"], str)
            and row["episode"].split("@")[0] == row["source"]
            and isinstance(row["file"], str)
            and Path(row["file"]).name == row["file"]
            and Path(row["file"]).suffix.lower() == ".mp4"
            and row["stage"] in ("master", "preview", "captions-only")
            and (
                row["stage"] != "captions-only"
                or (_sha(row["picture"]) and (row["width"], row["height"]) == (1080, 1920))
            )
            and all(type(row[f]) is int for f in ("fps", "stop", "frames", "rate", "width", "height"))
            and row["fps"] in RATES
            and row["rate"] == 48000
            and row["width"] >= 270
            and row["width"] % 2 == 0
            and row["height"] * 9 == row["width"] * 16
            and row["stop"] < row["frames"]
            and row["fps"] <= row["stop"] <= 12 * row["fps"],
            "Check private clip metadata",
        )
    match(list(key["clips"].values()))


def check_answer(answer, key):
    fields = {
        "schema",
        "study",
        "response",
        "clip",
        "sound",
        "familiar",
        "interrupted",
        "decision",
        "expectation",
        "rotation",
    }
    need(
        isinstance(answer, dict) and set(answer) == fields and answer["schema"] == ANSWER,
        "Choose a first-look answer",
    )
    need(
        answer["study"] == key["study"]
        and isinstance(answer["clip"], str)
        and answer["clip"] in key["clips"],
        "Answer belongs to another screening",
    )
    need(
        isinstance(answer["response"], str)
        and re.fullmatch(r"[0-9a-f]{32}", answer["response"])
        and answer["decision"] in OPTIONS
        and all(type(answer[name]) is bool for name in ("sound", "familiar", "interrupted")),
        "Check answer fields",
    )
    note = answer["expectation"]
    need(
        isinstance(note, str)
        and 0 < len(note.strip())
        and len(note) <= 600
        and not any(ord(ch) < 32 and ch not in "\n\t" for ch in note),
        "Check the written response",
    )
    rotation = answer["rotation"]
    if rotation is not None:
        need(
            type(rotation) is int
            and 1 <= rotation <= 999999
            and sorted(key["clips"])[(rotation - 1) % len(key["clips"])] == answer["clip"],
            "Assigned rotation and clip disagree",
        )


def tally(key, answers):
    """Keep cold starts separate from prior exposure and interrupted impressions."""
    check_key(key)
    seen = set()
    rows = []
    for a in answers:
        check_answer(a, key)
        need(a["response"] not in seen, "The same answer was imported twice")
        seen.add(a["response"])
        item = key["clips"][a["clip"]]
        rows.append(dict(**a, file=item["file"], movie=item["movie"]))
    totals = []
    for code, item in sorted(key["clips"].items()):
        for sound in [True, False]:
            subset = [
                r
                for r in rows
                if r["clip"] == code
                and r["sound"] is sound
                and not r["interrupted"]
                and not r["familiar"]
            ]
            totals.append(
                dict(
                    file=item["file"],
                    movie=item["movie"],
                    clip=code,
                    sound=sound,
                    counts={k: sum(r["decision"] == k for r in subset) for k in OPTIONS},
                )
            )
    return dict(
        study=key["study"],
        first_uninterrupted=totals,
        all_answers=rows,
        limits="Self-reported interest in an opening. Repeated viewers can submit again. No audience or watch-time estimate.",
    )


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    actions = p.add_subparsers(dest="action", required=True)
    make = actions.add_parser("build", help="Export the viewer and a separate editorial key")
    make.add_argument("movies", type=Path, nargs="+")
    marker = make.add_mutually_exclusive_group(required=True)
    marker.add_argument("--before", help="Stop before this shot in each edit")
    marker.add_argument(
        "--through", help="Keep this entire shot even if the next shot differs between edits"
    )
    make.add_argument("--out", type=Path, required=True)
    combine = actions.add_parser("read", help="Check answers and print a JSON summary to stdout")
    combine.add_argument("key", type=Path)
    combine.add_argument("answers", nargs="+", type=Path)
    a = p.parse_args(argv)
    try:
        if a.action == "build":
            report = export(a.movies, a.before, a.out, through=a.through)
            print(f"{a.out / 'first-look.html'} · {len(report['clips'])} openings")
            print("Keep key.json separate from the test.")
        else:
            summary = tally(read(a.key), [read(f) for f in a.answers])
            print(json.dumps(summary, indent=2, ensure_ascii=True))
    except (
        ValueError,
        OSError,
        AttributeError,
        TypeError,
        KeyError,
        RuntimeError,
        IndexError,
        subprocess.CalledProcessError,
    ) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
