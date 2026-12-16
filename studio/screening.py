"""Publish an offline film programme tied to a checked edit and its source notes."""

import argparse
from base64 import b64encode
from hashlib import sha256
from html import escape
import json
import os
import re
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

from . import checked_picture, evidence, retention
from .project import ROOT, Episode, digest, fingerprint, need, read

TEMPLATE = Path(__file__).with_suffix(".html")
FONT = ROOT / "assets/fonts/SourceSans3.ttf"
OFL = FONT.with_name("OFL.txt")


def _link(url):
    need(isinstance(url, str) and all(ord(c) > 32 and c not in '<>"\\' for c in url), "Check source URL")
    parsed = urlsplit(url)
    need(
        parsed.scheme == "https"
        and parsed.hostname
        and parsed.username is None
        and parsed.password is None
        and parsed.port in (None, 443)
        and not parsed.netloc.endswith(":"),
        "Supply a public HTTPS reference",
    )
    return url


def layout(index, copy):
    """Tie the picture commentary and whole narration lines to their own evidence."""
    types = {"title", "place", "period", "logline", "credit", "shots"}
    need(
        isinstance(copy, dict)
        and set(copy) == types
        and all(isinstance(copy[k], str) and copy[k].strip() for k in types - {"shots"}),
        "Check programme headings",
    )
    labels = copy["shots"]
    need(
        isinstance(labels, dict) and set(index["shots"]) <= set(labels),
        "Name each visible shot",
    )
    for key, label in labels.items():
        if isinstance(label, dict):
            need(
                set(label) == {"title", "original", "note"}
                and all(isinstance(t, str) and t.strip() for t in label.values()),
                "Check condensed picture note for " + key,
            )
        else:
            need(isinstance(label, str) and label.strip(), "Name shot " + key)
    # A source library can include research for other cuts and optional
    # photographs. Credit only what this viewer can actually see or hear.
    active = {k for row in index["lines"].values() for k in row["claims"]}
    active.update(k for row in index["shots"].values() for k in row.get("picture", {}).get("claims", []))
    need(active <= index["claims"].keys(), "Unknown visual interpretation or spoken claim")
    used = {k for fact in active for k in index["claims"][fact]["sources"]}
    need(used <= index["references"].keys(), "Missing programme reference")
    ids = [k for k in index["references"] if k in used]
    refs = [
        dict(title=ref["title"], url=_link(ref["url"]), locator=ref["locator"])
        for k, ref in index["references"].items()
        if k in used
    ]
    facts = {
        k: dict(text=v["basis"], refs=[ids.index(q) for q in v["sources"]])
        for k, v in index["claims"].items()
        if k in active
    }
    shots = []
    credits = [copy["credit"]]
    for key, shot in index["shots"].items():
        tag = shot.get("picture")
        need(
            tag and tag["interpretation"] and tag["claims"] and set(tag["claims"]) <= facts.keys(),
            "Supply a visual interpretation for " + key,
        )
        label = labels[key]
        note = tag["interpretation"]
        if isinstance(label, dict):
            need(label["original"] == note, "Review updated picture note for " + key)
            note = label["note"]
            label = label["title"]
        if shot["kind"] == "archive":
            record = shot.get("archive")
            need(record and record.get("credit"), "Add the archival credit for " + key)
            if record["credit"] not in credits:
                credits.append(record["credit"])
        shots.append(
            dict(
                title=label,
                kind=shot["kind"],
                start=shot["start"],
                end=shot["end"],
                note=note,
                facts=tag["claims"],
            )
        )
    lines = []
    for line in index["lines"].values():
        cues = [index["cards"][str(i)] for i in line["cards"]]
        need(
            cues and line["claims"] and set(line["claims"]) <= facts.keys(),
            "Supply the claims supporting each spoken line",
        )
        lines.append(
            dict(start=cues[0]["start"], end=cues[-1]["end"], text=line["text"], facts=line["claims"])
        )
    return dict(
        copy={k: v for k, v in copy.items() if k != "shots"} | {"credit": " ".join(credits)},
        shots=shots,
        lines=lines,
        facts=facts,
        refs=refs,
        fps=index["fps"],
        frames=index["frames"],
        episode=index["episode"],
    )


def snapshot(movie, notes=None):
    """Require the current claims and the checked captioned clock."""
    movie = Path(movie)
    receipt = movie.with_suffix(".cut.json")
    receipt_hash = digest(receipt)
    cut = retention.snapshot(movie)
    job = read(receipt)["inputs"]
    need(digest(receipt) == receipt_hash, "Receipt changed while loading the notes")
    receipts = cut.get("picture_receipts")
    need(
        job["mode"] == cut["mode"]
        and job["episode"] == cut["episode"]
        and job["captions"] is True
        and (
            (cut["mode"] == "captioned" and job["graphics"] is True and receipts is None)
            or (
                cut["mode"] == "captions-only"
                and job["graphics"] is False
                and receipts
                and receipts["movie_sha256"] == cut["sha256"]
                and receipts["cut_sha256"] == receipt_hash
            )
        ),
        "Use a captioned release or a checked captions-only master",
    )
    ep = Episode(cut["episode"], variant=job["variant"])
    index = evidence.build(ep)
    active = index["inputs"]
    need(
        job["claims_sha256"] == active["source/claims.json"]
        and job["episode_file_sha256"] == active["episode.json"]
        and job["captions_sha256"] == active["edit/captions.json"]
        and fingerprint(ep.data) == job["edit_sha256"]
        and (not ep.parent or job["source_episode_file_sha256"] == active["parent/episode.json"]),
        "Use the historical notes and script for the released cut",
    )
    config = notes or (ep.parent or ep).home / "source/screening.json"
    notes_blob = Path(config).read_bytes()
    program = layout(index, json.loads(notes_blob))
    if receipts:
        checked_picture.check_sidecars(movie, receipts)
        program["picture_receipts"] = receipts
    return dict(
        **program,
        movie=cut["sha256"],
        size=cut["size"],
        name=movie.name,
        script=active,
        notes=sha256(notes_blob).hexdigest(),
        receipt=receipt_hash,
        bytes=movie.stat().st_size,
    )


def _safe(data):
    value = json.dumps(data, separators=(",", ":"), ensure_ascii=True, allow_nan=False)
    return value.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def _page(data, strip, embedded):
    text = TEMPLATE.read_text(encoding="utf-8")
    payload = dict(**data, standalone=embedded, strip=strip)
    items = {
        "@@TITLE@@": escape(data["copy"]["title"]),
        "@@SOURCE_SANS@@": b64encode(FONT.read_bytes()).decode("ascii"),
        "@@OFL@@": escape(OFL.read_text(encoding="utf-8")),
        "@@SCREENING@@": _safe(payload),
    }
    # Split at the fixed marker first. An imported title may contain the template's placeholders.
    marker = "@@FILM@@"
    need(text.count(marker) == 1 and all(text.count(k) == 1 for k in items), "Check programme template")
    pattern = re.compile("|".join(re.escape(k) for k in items))
    return [
        pattern.sub(lambda match: items[match.group()], q).encode("utf-8") for q in text.split(marker)
    ]


def export(movie, out, *, notes=None, embed=False):
    movie = Path(movie).resolve(strict=True)
    out = Path(out).absolute()
    need(
        out.suffix.lower() == ".html" and not out.exists() and not out.is_symlink(),
        "Choose a new HTML file",
    )
    data = snapshot(movie, notes)
    frames = [(s["start"] + s["end"] - 1) // 2 for s in data["shots"]]
    stills = retention.pictures(movie, [dict(frame=n) for n in sorted({0, *frames})])
    head, tail = _page(data, dict(cover=stills[0], scenes=[stills[n] for n in frames]), embed)
    out.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out.parent, prefix="screening-") as temp:
        dest = Path(temp) / "programme.html"
        with dest.open("xb") as f:
            f.write(head)
            if embed:
                check = sha256()
                with movie.open("rb") as media:
                    while chunk := media.read(3 * 1024 * 1024):
                        check.update(chunk)
                        f.write(b64encode(chunk))
                need(check.hexdigest() == data["movie"], "Movie changed during embedding")
            f.write(tail)
        need(snapshot(movie, notes) == data, "Film or sources changed during publication")
        os.link(dest, out)
    return dict(
        sha256=digest(out),
        movie_sha256=data["movie"],
        shots=len(frames),
        references=len(data["refs"]),
        embedded=embed,
        bytes=out.stat().st_size,
    )


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("movie", type=Path)
    p.add_argument("--notes", type=Path, help="Programme headings and shot titles")
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--embed", action="store_true", help="Include the entire MP4 for one-file screenings")
    a = p.parse_args(argv)
    try:
        result = export(a.movie, a.out, notes=a.notes, embed=a.embed)
    except (
        OSError,
        ValueError,
        RuntimeError,
        KeyError,
        TypeError,
        AttributeError,
        subprocess.CalledProcessError,
    ) as exc:
        p.error(str(exc))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
