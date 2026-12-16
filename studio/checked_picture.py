"""Bind a local review to a release or a separately audited captions-only HD picture."""

from hashlib import sha256
import json
from pathlib import Path

from .project import NAME, digest, fingerprint, need
from .provenance import RELEASES, SCHEMA, _sha

RATES = {24, 25, 30, 48, 50, 60}


def _timeline(data, hashes):
    """Index unambiguous original positions. Repeated PNG contents can occur anywhere."""
    episode, sep, edit = data["episode"].partition("@")
    need(NAME.fullmatch(episode) and (not sep or NAME.fullmatch(edit)), "Invalid episode ID")
    source = data["episode_file_sha256"]
    need(_sha(source), "Missing edit digest")
    if sep:
        need(data["source_episode"] == episode and data["variant"] is None, "Invalid parent edit")
        source = data["source_episode_file_sha256"]
        need(_sha(source), "Missing source episode digest")
    else:
        need(
            "source_episode" not in data and "source_episode_file_sha256" not in data,
            "Unexpected parent metadata",
        )
    index, seen = {}, set()
    for shot in data["shots"]:
        name, start, end = shot["id"], shot["start"], shot["end"]
        recipe = shot["recipe_sha256"]
        need(NAME.fullmatch(name) and name not in seen and _sha(recipe), "Invalid or repeated shot")
        seen.add(name)
        need(
            type(start) is int and type(end) is int and len(index) == start < end <= len(hashes),
            "Invalid cut boundaries",
        )
        if sep:
            first, stop = shot["source_in"], shot["source_out"]
            need(
                type(first) is int
                and type(stop) is int
                and 0 <= first < stop < 2**53
                and stop - first == end - start,
                "Invalid source range",
            )
        else:
            need("source_in" not in shot and "source_out" not in shot, "Unexpected source range")
            first = 0
        for frame in range(start, end):
            index[name, recipe, first + frame - start, hashes[frame]] = frame
    need(len(index) == len(hashes), "Incomplete timeline")
    return (episode, source, data["fps"]), index


def checked(movie, *, allow_captions=False):
    """Check saved receipts without the assembling checkout. Release-only unless opted in."""
    try:
        return _read(Path(movie), allow_captions)
    except (AttributeError, KeyError, TypeError, IndexError) as exc:
        raise ValueError("Malformed cut, technical or picture report") from exc


def _receipt(raw):
    def unique(pairs):
        data = dict(pairs)
        need(len(pairs) == len(data), "Duplicate JSON key in picture, technical or cut report")
        return data

    return json.loads(raw, object_pairs_hook=unique)


def _read(movie, allow_captions):
    need(movie.suffix.lower() == ".mp4" and movie.is_file() and movie.stat().st_size, "Choose an MP4")
    raw = movie.with_suffix(".cut.json").read_bytes()
    checks = movie.with_suffix(".checks.json").read_bytes()
    report = _receipt(checks)
    record = _receipt(raw)
    need(
        record["schema"] == SCHEMA and record.pop("receipt_sha256") == fingerprint(record),
        "Damaged cut receipt",
    )
    data = record["inputs"]
    picture = None
    if allow_captions and data["mode"] == "captions-only":
        picture = _caption_report(movie, raw, checks, record, report)
    else:
        need(
            report["scope"] == "release"
            and report["delivery_verified"] is True
            and report["kind"] == "master"
            and report["release"] == data["mode"] in RELEASES,
            "Run verify --release on both complete movies",
        )
        need(
            report["cut_receipt_sha256"] == sha256(raw).hexdigest(),
            "Release report refers to a different cut receipt",
        )
    need(
        data["audio"]["kind"] == "house" and type(data["scale"]) is int and 100 <= data["scale"] <= 200,
        "Use a complete master with its house mix",
    )
    fps, count = data["fps"], data["frames"]
    need(
        type(fps) is int
        and type(count) is int
        and fps in RATES
        and count > 0
        and type(report["fps"]) is int
        and report["fps"] == fps
        and type(report["decoded_frames"]) is int
        and report["decoded_frames"] == count
        and report["duration"] == count / fps
        and [report["width"], report["height"]] == data["size"],
        "Inconsistent release clock or dimensions",
    )
    hashes, approved = record["png_sha256"], record["source_frames"]
    need(
        isinstance(hashes, list)
        and isinstance(approved, list)
        and len(hashes) == len(approved) == count
        and all(
            _sha(png)
            and isinstance(row, list)
            and len(row) == 3
            and row[0] == png
            and (row[1] is None or _sha(row[1]))
            and row[2] in ("approved", "rendered")
            for png, row in zip(hashes, approved, strict=True)
        ),
        "Missing or invalid source approvals",
    )
    signature, index = _timeline(data, hashes)
    need(
        movie.stat().st_size == report["bytes"]
        and digest(movie) == report["sha256"] == record["movie_sha256"],
        "Movie differs from release or cut receipt",
    )
    base = data["variant"] is None and "source_episode" not in data
    identity = dict(sha256=record["movie_sha256"], frames=count)
    if picture is not None:
        check_sidecars(movie, picture)
        identity["picture_receipts"] = picture
    return signature, identity, index, base


def _caption_report(movie, raw, checks, record, report):
    """A technical master has no release seal. The picture report binds the exact cut bytes."""
    path = movie.with_suffix(".picture.json")
    need(path.is_file(), "Missing captions-only picture report")
    audit = path.read_bytes()
    result = _receipt(audit)
    data = record["inputs"]
    cut_hash = sha256(raw).hexdigest()
    samples = data["samples_override"]
    need(
        data["captions"] is True
        and data["graphics"] is False
        and record["projections_sha256"] is None
        and data["native"] is False
        and data["size"] == [1080, 1920]
        and all(type(n) is int for n in data["size"])
        and type(data["fps"]) is int
        and type(data["frames"]) is int
        and type(data["sample_rate"]) is int
        and type(data["crf"]) is int
        and 0 <= data["crf"] <= 40
        and (samples is None or type(samples) is int and samples > 0)
        and all(
            type(shot["samples"]) is int
            and shot["samples"] > 0
            and (samples is None or shot["samples"] == samples)
            for shot in data["shots"]
        )
        and set(data["style"]) == {"caption"}
        and _sha(data["style"]["caption"])
        and isinstance(data["engine"], dict)
        and {"titles.py", "graphics.py", "style.py"} <= data["engine"].keys()
        and all(map(_sha, data["engine"].values()))
        and _sha(data["edit_sha256"])
        and _sha(data["claims_sha256"])
        and _sha(data["captions_sha256"])
        and _sha(data["font_sha256"])
        and _sha(data["audio"]["sha256"])
        and _sha(data["audio"]["receipt_sha256"]),
        "Use a captions-only HD cut without editorial graphics",
    )
    need(
        report["scope"] == "technical"
        and report["delivery_verified"] is False
        and report["release"] is None
        and report["kind"] == "master"
        and report["cut_receipt_sha256"] is None
        and report["frames_rechecked"] is False
        and report["codecs"] == "H.264 / AAC"
        and report["pixel_format"] == "yuv420p"
        and report["primaries"] == "bt709"
        and all(
            type(report[k]) is int
            for k in (
                "bytes",
                "percentage",
                "width",
                "height",
                "rate",
                "channels",
                "samples_per_channel",
            )
        )
        and type(report["duration"]) in (int, float)
        and report["percentage"] == 100
        and report["rate"] == data["sample_rate"] == 48000
        and report["channels"] == 2
        and report["samples_per_channel"] * data["fps"] == 48000 * data["frames"],
        "Expected technical checks for the same captions-only HD master",
    )
    need(
        result["schema"] == "pika-caption-picture-v1"
        and result.get("method")
        == "Expanded BT.709 Y plane against graded source and expected caption on every frame"
        and result["episode"] == data["episode"]
        and result["movie_sha256"] == record["movie_sha256"]
        and result["cut_sha256"] == cut_hash
        and type(result["frames"]) is int
        and result["frames"] == data["frames"]
        and type(result["captions"]) is int
        and 0 < result["captions"] <= data["frames"]
        and type(result["max_at"]) is int
        and 0 <= result["max_at"] < data["frames"]
        and type(result["max_upper_third_mae"]) in (int, float)
        and 0 <= result["max_upper_third_mae"] < 3
        and type(result["min_contrast"]) in (int, float)
        and 60 <= result["min_contrast"] <= 255
        and result["status"] == "pass"
        and result["flags"] == [],
        "Expected a passing picture report for this movie and cut",
    )
    return dict(
        movie_sha256=record["movie_sha256"],
        cut_sha256=cut_hash,
        checks_sha256=sha256(checks).hexdigest(),
        picture_sha256=sha256(audit).hexdigest(),
        frames=result["frames"],
        captions=result["captions"],
    )


def check_sidecars(movie, receipts):
    """Even a valid replacement during a read belongs to a different inspection."""
    movie = Path(movie)
    for name in ("cut", "checks", "picture"):
        path = movie.with_suffix(f".{name}.json")
        need(digest(path) == receipts[name + "_sha256"], f"{name} receipt changed during review")


def recheck(movie, receipts):
    """Confirm that the inspected movie and all three reports still match before publication."""
    need(digest(movie) == receipts["movie_sha256"], "Movie changed during review")
    check_sidecars(movie, receipts)


def snapshot(movie, ep=None):
    """Return four SHA-256 values and picture counts. An episode also checks current mix and inputs."""
    movie = Path(movie)
    _, identity, _, _ = checked(movie, allow_captions=True)
    need("picture_receipts" in identity, "Use the captions-only master with its picture report")
    receipts = identity["picture_receipts"]
    if ep is not None:
        from . import caption_delivery, titles

        need(
            caption_delivery.check_inputs(ep, movie) == receipts["movie_sha256"]
            and len(titles.load(ep)) == receipts["captions"],
            "Picture report differs from the current cut or caption count",
        )
        raw = movie.with_suffix(".cut.json").read_bytes()
        need(sha256(raw).hexdigest() == receipts["cut_sha256"], "Cut changed during review")
        # A source locator still has a projection receipt when the finished film omits labels.
        rows = _receipt(raw)["source_frames"]
        need(
            all(
                (row[1] is not None) == bool(shot.locators)
                for shot in ep.shots
                for row in rows[shot.start : shot.end]
            ),
            "Source projection receipts disagree with this edit",
        )
        check_sidecars(movie, receipts)
    return receipts
