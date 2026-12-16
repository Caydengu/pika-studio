"""Review cuts and joins in an audited captions-only HD master, using consecutive decoded frames."""

import argparse
from base64 import b64encode
from hashlib import sha256
from html import escape
from io import BytesIO
from pathlib import Path
import re
import subprocess

from PIL import Image

from . import (
    caption_parity,
    checked_picture,
    events,
    evidence,
    holds,
    pacing,
    scriptcheck,
    titles,
    typeproof,
)
from .project import ROOT, Episode, atomic_output, digest, fingerprint, need, read

MARKER = "<!doctype html><!-- studio.cut_sheet -->"
TEMPLATE = Path(__file__).with_suffix(".html")


def _destination(ep, path):
    out = typeproof._local(path)
    need(out.suffix.lower() == ".html", "Choose an HTML report")
    need(
        not out.is_relative_to(ROOT) or out.is_relative_to(ROOT / "build"),
        "Keep the cut sheet outside source folders",
    )
    ep.output(out)
    if out.exists():
        need(out.is_file() and out.stat().st_nlink == 1, "Choose an unlinked report")
        with out.open("rb") as stream:
            need(stream.read(len(MARKER)) == MARKER.encode(), "Choose a new name for the cut sheet")
    return out


def _inputs(ep, movie):
    """Bind the master to its three sidecars, current source, timing and picture notes."""
    for suffix in (".cut.json", ".checks.json", ".picture.json"):
        typeproof._local(movie.with_suffix(suffix))
    receipt = checked_picture.snapshot(typeproof._local(movie), ep=ep)
    proof = evidence.build(ep)
    hashes = {
        "Movie": receipt["movie_sha256"],
        "Cut receipt": receipt["cut_sha256"],
        "Technical checks": receipt["checks_sha256"],
        "Picture report": receipt["picture_sha256"],
        **proof["inputs"],
        "Sheet template": digest(TEMPLATE),
        "Source Sans 3": digest(titles.FACE),
    }
    for name in (
        "edit/holds.json",
        "edit/pacing.json",
        "voice/transcript.json",
        "voice/timings.json",
        "voice/edits.json",
        "audio/voice.words.json",
        "audio/master.json",
    ):
        path = typeproof._local(ep.path(name) if name.startswith("audio/") else ep.home / name)
        if path.exists():
            hashes[name] = digest(path)
    if (camera := pacing.camera_path(ep)).exists():
        hashes["parent/edit/camera_cuts.json" if ep.parent else "edit/camera_cuts.json"] = digest(
            typeproof._local(camera)
        )
    return hashes, proof["shots"]


def _thumbnails(pictures, wanted):
    """Consume all frames so an early EOF or extra picture fails the sequential decoder."""
    result = {}
    for n, bgr in enumerate(pictures):
        if n in wanted:
            buffer = BytesIO()
            Image.fromarray(bgr[:, :, ::-1]).save(
                buffer, "JPEG", quality=92, subsampling=0, optimize=True
            )
            result[n] = b64encode(buffer.getvalue()).decode("ascii")
    need(result.keys() == wanted, "Missing decoded frames")
    return result


def _pictures(ep, movie, wanted):
    stream = caption_parity._probe(movie, ep)
    w, h = ep.size(100)
    need(
        (stream["width"], stream["height"]) == (w, h)
        and stream.get("color_space") == "bt709"
        and stream.get("color_range") == "tv",
        "Expected a full-size BT.709 master with video range",
    )
    scale = min(1, 768 / max(w, h))
    size = max(1, round(w * scale)), max(1, round(h * scale))
    return _thumbnails(typeproof._decode(movie, size, ep.total), wanted)


def _conform(dry, edits, seconds):
    """Verify dialogue.lock's 5 ms tolerance and four-decimal clock using metadata alone."""
    result = []
    cursor = 0
    for word in dry:
        start, end = word["start"], word["end"]
        regions = [(a, dest) for a, b, dest in edits if a - 0.005 <= start and end <= b + 0.005]
        need(len(regions) == 1, f"Split or repeated word {word['word']}")
        a, dest = regions[0]
        x, y = round(start - a + dest, 4), round(end - a + dest, 4)
        need(cursor <= x <= y <= seconds, f"Invalid edited word interval for {word['word']}")
        result.append(dict(word, start=x, end=y))
        cursor = y
    return result


def _words(ep):
    """Show only reviewed timings. Never silently fall back from a changed word list."""
    scriptcheck.check_transcript(ep)
    source = ep.home / "voice"
    if not (source / "transcript.json").is_file():
        return None
    file = ep.path("audio/voice.words.json")
    need(file.is_file(), "Missing conformed word list. Check the current mix")
    expected = _conform(read(source / "timings.json"), read(source / "edits.json"), ep.seconds)
    words = read(file)
    need(fingerprint(expected) == fingerprint(words), "Stale edited word list. Check the current mix")
    return words


def _holds(ep, cues, words):
    path = typeproof._local(ep.home / "edit/holds.json")
    if not path.exists():
        return {}
    need(words is not None, "Hold rules require a reviewed word clock")
    rows = holds.assess(ep, read(path), words, cues)
    return {row["frame"]: row for row in rows if "caption_answer" in row}


def boundaries(ep, cues, words):
    """Collect full intervals with positive overlap, including both words at a handoff."""
    cuts = {row["start"] for row in pacing.report(ep)["shots"] if row["start"]}
    need(len(ep.shots) >= 2 or cuts, "Choose an edit with at least two picture intervals")
    moments = events.moments(ep)
    for n, name in pacing.camera_cuts(ep).items():
        marks = moments.setdefault(n, dict(cut=None, events=[]))["events"]
        if name not in marks:
            marks.append(name)

    def cell(n):
        if not 0 <= n < ep.total:
            return None
        shot = next(s for s in ep.shots if s.start <= n < s.end)
        caption = next((c.text for c in cues if c.start <= n < c.end), None)
        speech = None
        if words is not None:
            a, b = n / ep.fps, (n + 1) / ep.fps
            speech = [w["word"] for w in words if max(w["start"], a) < min(w["end"], b)]
        return dict(
            frame=n,
            source=ep.local(shot, n),
            shot=shot.id,
            kind=shot.kind,
            caption=caption,
            words=speech,
        )

    return [
        dict(
            at=n,
            continuation=n not in cuts,
            events=moment["events"],
            frames=[cell(i) for i in range(n - 2, n + 2)],
        )
        for n, moment in sorted(moments.items())
        if moment["cut"] or n in cuts
    ]


def _cell(f, offset, pictures):
    if f is None:
        return f'<div class="missing" data-offset="{offset}">Outside edit</div>'
    n, src, shot = f["frame"], f["source"], escape(f["shot"])
    spoken = f["words"]
    words = "Unavailable" if spoken is None else " ".join(spoken) or "No aligned word"
    caption = f["caption"]
    return f"""<figure data-offset="{offset}" data-frame="{n}">
<div class="numbers"><strong>F{n}</strong><span>Source {src}</span></div>
<button class="still" aria-label="Inspect frame {n}, {shot} source {src}">
<img src="data:image/jpeg;base64,{pictures[n]}" alt="Edit frame {n} · {shot} · {escape(f["kind"])}"></button>
<figcaption><div class="slate">{shot} <span>{escape(f["kind"].capitalize())}</span></div>
<div class="cue{"" if caption else " quiet"}"><small>Caption</small><span>{escape(caption or "No caption")}</span></div>
<div class="speech{"" if spoken else " quiet"}"><small>Voice</small><span>{escape(words)}</span></div>
</figcaption></figure>"""


def _context(name, note):
    heading = f"{escape(name)} · {escape(note['kind'].capitalize())}"
    body = note.get("picture", {}).get("interpretation")
    credit = ""
    if archive := note.get("archive"):
        credit = (
            f"<p>{escape(archive['identifier'])} · {escape(archive['date'])}<br>"
            f"{escape(archive['credit'])}</p><p>{escape(archive['treatment'])}</p>"
        )
    return f"""<section><h3>{heading}</h3>
<p>{escape(body or "No separate picture note for this shot.")}</p>{credit}</section>"""


def _reveal(hold):
    at, rule = hold["frame"], hold["rule"]
    caption, voice = hold["caption_answer"] - at, hold["voice_answer"] - at
    return f"""<div class="reveal">
<strong>{escape(rule["before"])} <span>→</span> {escape(rule["answer"])}</strong>
<span class="timing"><span>Pause to cut {hold["hold_frames"]:.2f} frames</span>
<span>Answer caption {caption:+d}</span><span>Voice {round(voice, 4):+g}</span></span>
</div>"""


def _document(ep, movie, rows, notes, pictures, hashes, holds):
    """Keep the complete review readable offline and without scripting."""
    strips, options = [], []
    joins = changes = reveals = 0
    for number, row in enumerate(rows, 1):
        at, cells = row["at"], row["frames"]
        old, new = cells[1]["shot"], cells[2]["shot"]
        names = f"{escape(old)} → {escape(new)}" if old != new else f"{escape(old)} · camera change"
        join = row["continuation"]
        change = cells[1]["kind"] != cells[2]["kind"]
        kind, label = ("join", "Continuous join") if join else ("cut", "Picture cut")
        joins += join
        changes += change
        reveals += at in holds
        seconds, frames = divmod(at, ep.fps)
        timestamp = f"{seconds // 60:02}:{seconds % 60:02}:{frames:02}"
        options.append(f'<option value="f{at}">{number:02} · F{at} · {names}</option>')
        cards = "".join(_cell(cell, i - 2, pictures) for i, cell in enumerate(cells))
        related = dict.fromkeys(c["shot"] for c in cells if c)
        context = "".join(_context(key, notes[key]) for key in related)
        badges = (" · Status change" if change else "") + (" · Reveal" if at in holds else "")
        marks = escape(" · ".join(row["events"]))
        strips.append(f"""<article id="f{at}" data-kind="{kind}" data-change="{int(change)}"
data-reveal="{int(at in holds)}" aria-labelledby="h{at}">
<header class="lead"><div><div class="kicker">{number:02} &nbsp; {label}{badges}</div>
<h2 id="h{at}"><a href="#f{at}">{names}</a></h2></div>
<div class="time"><b>F{at}</b><span>{timestamp}</span></div></header>
{_reveal(holds[at]) if at in holds else ""}
<div class="strip">{cards}</div>
<button hidden class="measure-cut" type="button" aria-haspopup="dialog" aria-label="Compare a landmark across F{at}">Compare a landmark</button>
<details class="notes"><summary>Picture notes and cues</summary>
<div class="origins">{context}</div>
<p>Events at F{at} &nbsp; {marks or "None"}</p></details></article>""")
    fields = {
        "TITLE": escape(ep.data["title"]),
        "EPISODE": escape(ep.name + (f" · {ep.variant}" if ep.variant else "")),
        "MOVIE": escape(movie.name),
        "DIGEST": escape(hashes["Movie"]),
        "LENGTH": f"{ep.seconds:.2f} s",
        "FPS": str(ep.fps),
        "TOTAL": f"{ep.total:,}",
        "SIZE": f"{ep.width} × {ep.height}",
        "ASPECT": f"{ep.width} / {ep.height}",
        "COUNT": str(len(rows)),
        "CUTS": str(len(rows) - joins),
        "JOINS": str(joins),
        "CHANGES": str(changes),
        "REVEALS": str(reveals),
        "OPTIONS": "".join(options),
        "ARTICLES": "\n".join(strips),
        "HASHES": "".join(f"<dt>{escape(k)}</dt><dd>{escape(v)}</dd>" for k, v in hashes.items() if v),
        "FACE": b64encode(titles.FACE.read_bytes()).decode("ascii"),
        "OFL": escape(titles.FACE.with_name("OFL.txt").read_text(encoding="utf-8")),
    }
    template = TEMPLATE.read_text(encoding="utf-8")
    need(template.startswith(MARKER), "Unexpected cut sheet template")
    return re.sub(r"@@([A-Z]+)@@", lambda m: fields[m[1]], template)


def report(ep, movie, out, *, check=False):
    """Regenerate a local sheet from the master. In check mode, compare without writing."""
    movie = typeproof._local(movie)
    out = _destination(ep, out)
    prior = digest(out) if out.is_file() else None
    need(not check or prior, "Missing sheet. Export it before checking")
    hashes, notes = _inputs(ep, movie)
    cues, words = titles.load(ep), _words(ep)
    rows = boundaries(ep, cues, words)
    reveals = _holds(ep, cues, words)
    wanted = {f["frame"] for row in rows for f in row["frames"] if f}
    pictures = _pictures(ep, movie, wanted)
    html = _document(ep, movie, rows, notes, pictures, hashes, reveals).encode("utf-8")

    def confirm():
        need(_inputs(ep, movie) == (hashes, notes), "Inputs changed during review")
        _destination(ep, out)
        need((digest(out) if out.is_file() else None) == prior, "Sheet changed during review")

    if check:
        confirm()
        need(sha256(html).hexdigest() == prior, "Stale sheet. Export and review it again")
    else:
        with atomic_output(out) as stream:
            stream.write(html)
            confirm()
    return rows


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--episode", required=True)
    parser.add_argument("--variant")
    parser.add_argument("--build-root", type=Path)
    parser.add_argument("--movie", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--check", action="store_true", help="Rebuild in memory and compare bytes")
    args = parser.parse_args(argv)
    try:
        ep = Episode(args.episode, args.variant, typeproof._local(args.build_root or ROOT / "build"))
        rows = report(ep, args.movie, args.out, check=args.check)
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        IndexError,
        RuntimeError,
        AttributeError,
        subprocess.CalledProcessError,
    ) as exc:
        parser.error(str(exc))
    joins = sum(row["continuation"] for row in rows)
    state = "Checked" if args.check else "Saved"
    print(f"{state} {args.out} · {len(rows) - joins} picture cuts · {joins} continuous joins")


if __name__ == "__main__":
    main()
