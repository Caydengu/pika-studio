"""Locate review notes in their original Blender shots and check a later cut."""

import argparse
from dataclasses import dataclass
from hashlib import sha256
from html import escape
import json
import math
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from . import checked_picture
from .project import NAME, digest, need, write
from .provenance import _sha
from .retention import pictures

STATES = {
    "changed": "Picture changed",
    "recipe": "Recipe changed · identical PNG",
    "other-source": "Different source revision",
    "removed": "Shot removed",
    "trimmed": "Frame trimmed",
    "same": "Same source picture",
    "original": "Original only",
}
SEVERITIES = ("Blocker", "Fix", "Note")
CATEGORIES = ("Realism", "Pacing", "History", "Captions", "Sound")


@dataclass
class Film:
    path: Path
    info: dict
    frames: list
    by_address: dict

    def check(self):
        need(
            digest(self.path) == self.info["sha256"]
            and digest(self.path.with_suffix(".cut.json")) == self.info["cut_sha256"]
            and digest(self.path.with_suffix(".checks.json")) == self.info["checks_sha256"],
            "Movie or receipt changed while preparing the handoff",
        )
        if stamps := self.info.get("picture_receipts"):
            checked_picture.check_sidecars(self.path, stamps)


def film(path):
    path = Path(path).resolve(strict=True)
    raw = path.with_suffix(".cut.json").read_bytes()
    checks = digest(path.with_suffix(".checks.json"))
    (episode, source, fps), movie, index, _ = checked_picture.checked(path, allow_captions=True)
    record = json.loads(raw)
    cfg = record["inputs"]
    need(cfg["variant"] is None or isinstance(cfg["variant"], str), "Check the variant name")
    w, h = cfg["size"]
    need(all(type(q) is int and q > 0 for q in (w, h)), "Check frame dimensions")
    info = dict(
        movie,
        edition=cfg["episode"],
        mode=cfg["mode"],
        variant=cfg["variant"],
        episode=episode,
        source_sha256=source,
        fps=fps,
        width=w,
        height=h,
        bytes=path.stat().st_size,
        cut_sha256=sha256(raw).hexdigest(),
        checks_sha256=checks,
    )
    frames = []
    by_address = {}
    for (shot, recipe, local, png), n in index.items():
        need(n == len(frames), "Check timeline order")
        row = dict(
            frame=n,
            shot=shot,
            render=local + 1,
            recipe_sha256=recipe,
            png_sha256=png,
            projection_sha256=record["source_frames"][n][1],
        )
        frames.append(row)
        by_address[(shot, local + 1)] = row
    out = Film(path, info, frames, by_address)
    out.check()
    return out


def pair(original, row, other):
    if other is None:
        return "original", None
    if original.info["source_sha256"] != other.info["source_sha256"]:
        return "other-source", None
    target = other.by_address.get((row["shot"], row["render"]))
    if target is None:
        if any(shot == row["shot"] for shot, _ in other.by_address):
            return "trimmed", None
        return "removed", None
    if row["png_sha256"] != target["png_sha256"]:
        return "changed", target
    return ("same" if row["recipe_sha256"] == target["recipe_sha256"] else "recipe"), target


def number(x):
    return type(x) in (int, float) and math.isfinite(x)


def locator(info, row, pin, root):
    """Nearby projections are suggestions. A stored note always retains its own pin."""
    if pin is None:
        return dict(status="no pin")
    if row["projection_sha256"] is None:
        return dict(status="no projected landmarks")
    if root is None:
        return dict(status="local render cache not supplied")
    try:
        root = Path(root).resolve(strict=True)
        folder = root / info["episode"] / "frames" / row["shot"] / row["recipe_sha256"][:16]
        path = folder / f"{row['render']:04d}.png"
        side = path.with_suffix(".projection.json")
        need(path.resolve() == path and side.resolve() == side, "Indirect frame path")
        raw = side.read_bytes()
        need(sha256(raw).hexdigest() == row["projection_sha256"], "Changed projection")
        entry = json.loads(raw)
        need(
            entry["sha256"] == digest(path) == row["png_sha256"]
            and entry["shot"] == row["shot"]
            and type(entry["frame"]) is int
            and entry["frame"] == row["render"],
            "Mismatched landmark frame",
        )
        w, h = info["width"], info["height"]
        radius = w * 0.03
        targets = []
        for name, xyz in entry["points"].items():
            need(
                NAME.fullmatch(name)
                and isinstance(xyz, list)
                and len(xyz) == 3
                and all(map(number, xyz)),
                "Malformed landmark",
            )
            x, y, depth = xyz
            if depth <= 0 or not (0 <= x <= 1 and 0 <= y <= 1):
                continue
            d = math.hypot((x - pin["x"]) * w, (y - pin["y"]) * h)
            if d <= radius:
                targets.append(dict(name=name, distance_px=round(d, 2), x=x, y=y))
        targets.sort(key=lambda k: (k["distance_px"], k["name"]))
        status = (
            "no nearby landmark"
            if not targets
            else "confirm visually"
            if len(targets) == 1
            else "multiple candidates"
        )
        return dict(status=status, radius_px=radius, nearby=targets)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, OverflowError, RuntimeError):
        return dict(status="could not verify local projection")


def timecode(f, fps):
    return f"{f // fps // 3600:02d}:{f // fps // 60 % 60:02d}:{f // fps % 60:02d}:{f % fps:02d}"


def note(data, info):
    """Use the same frame clock and epsilon as review/index.html."""
    atlas = ("id", "time", "text", "category", "severity", "resolved", "frame", "timecode")
    n = {k: data[k] for k in atlas}
    need(
        isinstance(n["id"], str)
        and 0 < len(n["id"]) <= 100
        and isinstance(n["text"], str)
        and n["text"].strip()
        and len(n["text"]) <= 4000
        and n["category"] in CATEGORIES
        and n["severity"] in SEVERITIES
        and type(n["resolved"]) is bool,
        "Malformed review note",
    )
    fps, total = info["fps"], info["frames"]
    t = n["time"]
    need(number(t) and 0 <= t < total / fps, "Note outside film")
    expected = min(total - 1, math.floor(t * fps + 0.0001))
    need(
        type(n["frame"]) is int and n["frame"] == expected and n["timecode"] == timecode(expected, fps),
        "Note frame and time differ",
    )
    if "pin" in data:
        pin = data["pin"]
        need(
            isinstance(pin, dict)
            and set(pin) == {"x", "y"}
            and all(number(q) and 0 <= q <= 1 for q in pin.values()),
            "Invalid pin",
        )
        n["pin"] = pin
    if "sourceSha256" in data:
        prior = data["sourceSha256"]
        need(
            prior is None or (isinstance(prior, str) and _sha(prior.lower())), "Invalid transfer digest"
        )
        n["copied_from"] = prior.lower() if prior is not None else None
    return n


def handoff(raw, original, other=None, root=None):
    doc = json.loads(raw)
    src = original.info
    if other:
        need(src["sha256"] != other.info["sha256"], "Choose two distinct movies")
        need(
            src["episode"] == other.info["episode"] and src["fps"] == other.info["fps"],
            "Choose editions from the same episode and frame rate",
        )
    need(
        doc["format"] == "pika-review" and doc["version"] == 2 and type(doc["version"]) is int,
        "Use a verified v2 review export",
    )
    target = doc["film"]
    need(
        target["sha256"] == src["sha256"]
        and type(target["bytes"]) is int
        and target["bytes"] == src["bytes"],
        "Review belongs to another movie",
    )
    # Browser duration can include the last fraction of an audio packet.
    need(
        type(doc["fps"]) is int
        and doc["fps"] == src["fps"]
        and number(target["duration"])
        and abs(target["duration"] - src["frames"] / src["fps"]) < 0.5 / src["fps"],
        "Check review FPS and duration",
    )
    need(isinstance(doc["notes"], list) and doc["notes"], "Export at least one note")
    notes = []
    seen = set()
    for data in doc["notes"]:
        n = note(data, src)
        need(n["id"] not in seen, "Duplicate note ID")
        seen.add(n["id"])
        row = original.frames[n["frame"]]
        state, match = pair(original, row, other)
        neighborhood = [
            original.frames[f] for f in range(max(0, n["frame"] - 1), min(n["frame"] + 2, src["frames"]))
        ]
        notes.append(
            dict(
                note=n,
                original=row,
                neighbours=neighborhood,
                state=state,
                against=match,
                landmarks=locator(src, row, n.get("pin"), root),
            )
        )
    notes.sort(
        key=lambda p: (
            p["note"]["resolved"],
            p["state"] == "same",
            SEVERITIES.index(p["note"]["severity"]),
            p["note"]["frame"],
        )
    )
    return dict(
        schema="pika-handoff-v1",
        review_sha256=sha256(raw).hexdigest(),
        original=src,
        against=other.info if other else None,
        notes=notes,
    )


def still(row, img, pin, caption):
    target = ""
    if pin:
        target = (
            f'<span class="pin" style="left:{100 * pin["x"]:.6f}%;top:{100 * pin["y"]:.6f}%"></span>'
        )
    return (
        f"<figure><figcaption>{caption}<br><b>F{row['frame']} · {escape(row['shot'])} {row['render']:04d}</b></figcaption>"
        f'<div class="still"><img alt="Review frame {row["frame"]}" src="data:image/jpeg;base64,{img}">{target}</div></figure>'
    )


def page(report, a, b):
    source = report["original"]
    other = report["against"]
    rows = report["notes"]
    open_count = sum(not n["note"]["resolved"] for n in rows)

    def credit(label, q):
        variant = f" · variant {escape(q['variant'])}" if q["variant"] else ""
        return (
            f"<div><small>{label}</small><div>{escape(q['edition'])}{variant} · {escape(q['mode'])}</div>"
            f"<code>{q['sha256']}</code></div>"
        )

    body = [
        Path(__file__).with_suffix(".html").read_text(encoding="utf-8"),
        f"<header><small>Pika Studio &nbsp; / &nbsp; Picture review</small><h1>Return to the shot</h1>"
        f"<p>{open_count} open · {len(rows) - open_count} resolved · {source['fps']} fps</p></header>"
        '<div class="sources">',
        credit("Reviewed film", source),
    ]
    if other:
        body.append(credit("Second film", other))
    body.append(
        '</div><p class="guide">F counts from zero in each movie. The number after a shot name is its Blender frame, starting at one. A ring marks the original review pin. Check its position against the decoded picture. Matching a source image leaves sound, grading, captions and graphics to review.</p><main>'
    )
    for job in rows:
        row, n = job["original"], job["note"]
        pin = n.get("pin")
        state = job["state"]
        target = job["against"]
        status = "Resolved" if n["resolved"] else "Open"
        body.append(
            f"<article><div><small>{status} &nbsp; / &nbsp; {n['severity']} &nbsp; / &nbsp; {n['category']}</small>"
            f"<h2>{escape(row['shot'])} <span>{row['render']:04d}</span></h2>"
            f'<div class="time">{n["timecode"]} &nbsp;·&nbsp; F{row["frame"]}</div>'
            f'<p class="wording">{escape(n["text"])}</p><b class="status">{STATES[state]}</b>'
        )
        if state == "changed":
            body.append(
                "<p>Same shot and render number. Inspect the new image before moving any note.</p>"
            )
        if state == "other-source":
            body.append("<p>Confirm the new source manually before comparing shots.</p>")
        if n.get("copied_from"):
            body.append("<p>This note came from another cut. Recheck its time and position.</p>")
        elif "copied_from" in n:
            body.append("<p>Unverified source. Recheck the time and pin.</p>")
        if pin:
            marks = job["landmarks"]
            body.append(
                f"<p>Pin &nbsp; {pin['x'] * 100:.1f}% from left · {pin['y'] * 100:.1f}% from top<br>Landmarks · {marks['status']}</p>"
            )
            if marks.get("nearby"):
                items = " &nbsp;·&nbsp; ".join(
                    f"{escape(m['name'])} ({m['distance_px']:.1f} px)" for m in marks["nearby"]
                )
                body.append("<p>" + items + "<br>Check visibility and confirm the intended point.</p>")
        body.append("<details><summary>Image identities</summary>")
        for label, entry in [("Reviewed", row), ("Second", target)]:
            if entry:
                body.append(
                    f"<p>{label} recipe</p><code>{entry['recipe_sha256']}</code>"
                    f"<p>PNG</p><code>{entry['png_sha256']}</code>"
                )
        body.append('</details></div><div class="strip">')
        for frame in job["neighbours"]:
            diff = frame["frame"] - row["frame"]
            label = ["Before", "Selected", "After"][diff + 1]
            if frame["shot"] != row["shot"]:
                label += " · cut"
            body.append(still(frame, a[frame["frame"]], pin if diff == 0 else None, label))
        if target:
            label = "Compare" if state == "same" else "Recheck"
            body.append(still(target, b[target["frame"]], None, label))
        body.append("</div></article>")
    body.append(
        "</main><footer>Keep the original review JSON for its edit history. This handoff contains the current notes and still images. It makes no changes to either film.</footer></body></html>"
    )
    return "\n".join(body)


def run(review, movie, dest, against=None, build_root=None):
    dest = Path(dest).absolute()
    need(not dest.exists() and not dest.is_symlink(), "Choose a new output folder")
    try:
        origin = film(movie)
        if build_root:
            need(
                not dest.resolve().is_relative_to(
                    Path(build_root).resolve() / origin.info["episode"] / "frames"
                ),
                "Keep handoffs out of the render cache",
            )
        other = film(against) if against else None
        report = handoff(Path(review).read_bytes(), origin, other, build_root)
        rows = report["notes"]
        a = pictures(origin.path, [f for j in rows for f in j["neighbours"]])
        b = {}
        compared = [j["against"] for j in rows if j["against"]]
        if compared:
            b = pictures(other.path, compared)
        html = page(report, a, b)
        origin.check()
        if other:
            other.check()
        need(digest(review) == report["review_sha256"], "Notes changed during export")
    except (KeyError, TypeError, AttributeError, IndexError, OverflowError) as exc:
        raise ValueError("Malformed review or release receipt") from exc
    dest.parent.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(dir=dest.parent) as tmp:
        base = Path(tmp) / "handoff"
        write(base / "handoff.json", report)
        (base / "index.html").write_text(html, encoding="utf8")
        need(not dest.exists() and not dest.is_symlink(), "Destination became occupied")
        base.rename(dest)
    return dest / "index.html"


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("review", type=Path)
    p.add_argument("movie", type=Path)
    p.add_argument("--against", type=Path)
    p.add_argument(
        "--build-root", type=Path, help="Optional local renders for projected landmark checks"
    )
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args(argv)
    try:
        print(run(args.review, args.movie, args.out, args.against, args.build_root))
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
