"""Print a local review of scheduled picture cues, aligned speech and measured Foley."""

import argparse
from copy import copy
from html import escape
from pathlib import Path
import shutil
from subprocess import CalledProcessError
from tempfile import TemporaryDirectory
from urllib.parse import quote

import numpy as np
import soundfile as sf

from . import dialogue, events
from .project import Episode, digest, fingerprint, need, read
from .sound import checked_master, levels_for

# Integer millisecond edges are converted independently so 44.1 kHz does not drift.
EDGES = tuple(range(-125, 176, 5))
FLOOR = -60


def _inputs(ep, movie):
    """Check once before measurement and again before installing a snapshot."""
    need(read(ep.home / "episode.json") == ep.data, "Reload the current episode")
    master = checked_master(ep)
    receipt = master.with_suffix(".json")
    files = read(receipt)["hashes"]
    foley = ep.path("audio/foley.wav")
    has_foley = "foley" in levels_for(ep)
    if has_foley:
        need(
            foley.is_file() and digest(foley) == files.get("foley.wav"),
            "Missing or stale Foley. Run mix",
        )
    need((ep.home / "voice/transcript.json").is_file(), "A reviewed voice transcript is required")
    paths = [
        ep.home / "episode.json",
        ep.home / "voice/take.flac",
        ep.home / "voice/transcript.json",
        master,
        receipt,
        ep.path("audio/voice.flac"),
        ep.path("audio/voice.words.json"),
    ]
    if has_foley:
        paths.append(foley)
    hashes = {p.name: digest(p) for p in paths}
    if movie:
        from .provenance import SCHEMA, audio_input, cut_inputs

        need(movie.suffix.lower() == ".mp4" and movie.stem not in {".", ".."}, "Expected an MP4 cut")
        sidecar = movie.with_suffix(".cut.json")
        record = read(sidecar)
        need(record["schema"] == SCHEMA, "Unknown cut receipt version")
        need(record.pop("receipt_sha256") == fingerprint(record), "Damaged cut receipt")
        hashes["Movie"] = digest(movie)
        hashes["Cut receipt"] = digest(sidecar)
        need(hashes["Movie"] == record["movie_sha256"], "Movie bytes differ from cut receipt")
        data = record["inputs"]
        current = cut_inputs(
            ep,
            ep.shots,
            data["mode"],
            data["scale"],
            data["samples_override"],
            data["native"],
            data["crf"],
            audio_input(ep),
        )
        need(fingerprint(data) == fingerprint(current), "Use a current full cut with the house mix")
    return hashes


def _audio(ep, work):
    # The mix receipt pins the source take, pause edits and stem. It does not hash
    # the conformed mono voice or word list, so independently reproduce those.
    private = copy(ep)
    private.build_root = work
    reference = dialogue.lock(private)
    words = read(ep.path("audio/voice.words.json"))
    need(
        words and fingerprint(words) == fingerprint(read(reference.with_suffix(".words.json"))),
        "Stale voice words. Run mix",
    )
    voice, rate = sf.read(ep.path("audio/voice.flac"), always_2d=True)
    need(
        rate == ep.sr
        and voice.shape == (ep.mix_samples, 1)
        and np.array_equal(voice[:, 0], sf.read(reference)[0]),
        "Stale or malformed conformed voice. Run mix",
    )
    if "foley" not in levels_for(ep):
        return words, voice, None
    foley, rate = sf.read(ep.path("audio/foley.wav"), always_2d=True)
    need(
        rate == ep.sr and foley.shape == (ep.mix_samples, 2) and np.isfinite(foley).all(),
        "Expected finite full-length stereo Foley at the project sample rate",
    )
    return words, voice, foley


def _bars(samples, at, rate):
    """Return RMS dBFS in each available bin. Blank time outside the film stays blank."""
    edges = [min(len(samples), max(0, at + round(t * rate / 1000))) for t in EDGES]
    levels = []
    for first, stop in zip(edges, edges[1:]):
        power = float(np.mean(np.square(samples[first:stop]))) if stop > first else 0.0
        levels.append(10 * np.log10(power) if power else None)
    return levels


def measure(ep, words, voice, foley):
    """Nearest aligned start is context only. It can belong to an unrelated word."""
    need(ep.sr % ep.fps == 0, "Expected an integer number of samples per frame")
    rows = []
    for frame, labels in events.moments(ep).items():
        shot = next(s for s in ep.shots if s.start <= frame < s.end)
        at = frame * (ep.sr // ep.fps)
        seconds = frame / ep.fps
        # The conform writes four decimal seconds. Round only the subtraction
        # noise before testing the half-open window and tie-breaking by word order.
        candidates = []
        for i, word in enumerate(words):
            offset = round((word["start"] - seconds) * 1000, 4)
            if word["end"] > word["start"] and EDGES[0] <= offset < EDGES[-1]:
                candidates.append((abs(offset), i, offset))
        _, index, start = min(candidates, default=(None, None, None))
        levels = _bars(foley, at, ep.sr) if foley is not None else []
        peak = max(
            (i for i, value in enumerate(levels) if value is not None and value >= FLOOR),
            key=levels.__getitem__,
            default=None,
        )
        rows.append(
            dict(
                frame=frame,
                **labels,
                shot=shot.id,
                local=ep.local(shot, frame),
                sample=at,
                purpose=shot.purpose,
                index=index,
                start=start,
                voice=_bars(voice, at, ep.sr),
                foley=levels,
                peak=EDGES[peak] if peak is not None else None,
            )
        )
    return rows


def _time(frame, fps):
    seconds, sub = divmod(frame, fps)
    minute, sec = divmod(seconds, 60)
    return f"{minute // 60:02d}:{minute % 60:02d}:{sec:02d}:{sub:02d}"


def _offset(t):
    return f"{t:+.1f} ms".replace("-", "−") if t else "0 ms"


def _plot(row):
    # Both tracks share one fixed scale. Set amplitude by height, never by colour alone.
    bottom = 148 if row["foley"] else 84
    parts = [f'<svg viewBox="0 0 620 {bottom + 8}" aria-hidden="true">']
    for key, base, colour in (("voice", 58, "#096660"), ("foley", 122, "#b44c24")):
        if not row[key]:
            continue
        parts.append(f'<path d="M10 {base}h600" stroke="#b1bdbb"/>')
        for i, level in enumerate(row[key]):
            if level is None or level <= FLOOR:
                continue
            h = min(50, (level - FLOOR) * 50 / -FLOOR)
            parts.append(
                f'<rect x="{11 + 10 * i}" y="{base - h:.2f}" width="8" height="{h:.2f}" fill="{colour}"/>'
            )
    for x, label, align in (
        (10, "−125 ms", "start"),
        (260, "0 · cue", "middle"),
        (610, "+175 ms", "end"),
    ):
        parts.append(f'<text x="{x}" y="{bottom}" text-anchor="{align}">{label}</text>')
    parts.append(
        f'<path d="M260 2V{bottom - 21}" stroke="#142f37" stroke-width="2" stroke-dasharray="4 3"/>'
    )
    for key, y in (("start", 3), ("peak", 67)):
        if row[key] is not None:
            x = 260 + row[key] * 2
            parts.append(f'<path d="M{x} {y + 10}l-7 -10h14Z" fill="#142f37"/>')
    return "".join(parts) + "</svg>"


def _card(row, words, fps, link):
    n = row["frame"]
    word = row["index"]
    if word is None:
        ongoing = next((w for w in words if w["start"] <= n / fps < w["end"]), None)
        phrase = (
            f"Already in <mark>{escape(ongoing['word'])}</mark>"
            if ongoing
            else "No aligned start in this window"
        )
        onset = "—"
    else:
        phrase = " ".join(
            f"<mark>{escape(w['word'])}</mark>" if i == word else escape(w["word"])
            for i, w in enumerate(words)
            if abs(i - word) <= 2
        )
        onset = _offset(row["start"])
    peak = _offset(row["peak"]) if row["peak"] is not None else "Below −60 dBFS"
    peak_label = f"<b>Foley peak &nbsp;{peak}</b>" if row["foley"] else ""
    labels = "".join(f"<code>{escape(k)}</code>" for k in row["events"])
    cut = "Cut to " if row["cut"] else "In "
    clip = f'<a class="clip" href="{escape(quote(link))}">Play excerpt ↗</a>' if link else ""
    return f"""<article id="f{n}">
    <div class="stamp"><a href="#index">{_time(n, fps)}</a> · Frame {n} {clip}</div>
    <div class="pair"><div><h2>{cut}{escape(row["shot"])}</h2>
    <div class="tags">{labels}</div><p>{escape(row["purpose"])}</p>
    <small>Local frame {row["local"]} · Sample {row["sample"]:,}</small></div>
    <div><div class="values"><strong>Word start &nbsp;{onset}</strong>
    {peak_label}</div>{_plot(row)}<div class="phrase">{phrase}</div></div></div>
    </article>"""


STYLE = """
*{box-sizing:border-box}
html{background:#f3f2eb;color:#152f38;font:16px/1.4 Arial,sans-serif;font-variant-numeric:tabular-nums}
body{margin:auto;max-width:1080px;padding:40px 32px}
header{border-top:5px solid;padding:18px 0 10px}
.brand,.stamp,.values{display:flex;align-items:baseline;flex-wrap:wrap;gap:8px}
.brand,.stamp{font:bold 13px/1.5 monospace}
.brand,.values{justify-content:space-between}
.brand{letter-spacing:1.5px;text-transform:uppercase}
h1,h2{margin:.35em 0;font:normal 44px/1.08 Georgia,serif;overflow-wrap:anywhere}
h2{font-size:28px;margin-top:0}
p{margin:.65em 0}
.dek{font-size:18px;max-width:78ch}
.key,small{color:#49616a}
strong,mark,a{color:#096660}
b,.clip{color:#a2411e}
a{text-decoration-thickness:1px;text-underline-offset:3px}
a:hover,a:focus-visible{color:#7a260c}
.clip{margin-left:auto}
nav{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:4px;margin:22px 0 34px}
nav a{border-top:1px solid #7d918c;padding:7px 3px;font-size:13px;text-decoration:none;overflow-wrap:anywhere}
nav span{display:block;color:#49616a;font:12px/1.5 monospace}
article{background:#fffef9;padding:19px 24px 22px;margin:0 0 16px;border-top:2px solid;break-inside:avoid}
article:target{outline:3px solid #b44c24}
.stamp{margin-bottom:14px;color:#49616a}
.pair{display:grid;grid-template-columns:2fr 3fr;gap:30px;align-items:start}
.pair>div{min-width:0}
code,mark{padding:2px 5px;background:#e0eeea;font-weight:bold}
code{display:inline-block;font-size:14px;overflow-wrap:anywhere}
.tags{display:flex;gap:5px;flex-wrap:wrap}
.values{font-size:14px}
svg{display:block;width:100%;margin:8px 0}
text{font:15px monospace;fill:#49616a}
.phrase{text-align:center;font:18px/1.4 Georgia,serif;overflow-wrap:anywhere}
footer{margin:36px 0;break-inside:avoid}
dl{display:grid;grid-template-columns:max-content auto;gap:4px 18px;font:13px/1.4 monospace}
dd{margin:0;overflow-wrap:anywhere}
@media screen and (max-width:715px){
 body{padding:20px 12px} article{padding:14px} .pair{grid-template-columns:1fr;gap:20px}
 h1{font-size:34px} .stamp,.values{font-size:12px} dl{display:block}dd{margin-bottom:8px}
}
@media screen and (max-width:520px){text{font-size:22px}}
@page{margin:14mm}
@media print{
 html{font-size:10pt;background:white}
 body{padding:0}
 h1{font-size:24pt} h2{font-size:16pt}
 header{padding:8px 0}
 .dek{font-size:11pt}
 .key,.brand,.values,code,.stamp{font-size:9pt}
 .phrase{font-size:11pt}
 nav{grid-template-columns:repeat(4,1fr);margin:10px 0 0;break-after:page}
 nav a{font-size:9pt}
 article{padding:12px 0;margin:0;background:white}
 article:target{outline:none}
 .pair{gap:20px} .stamp{margin-bottom:8px}
 .clip{display:none}
 dl{font-size:8pt}
}
"""


def _document(ep, rows, words, hashes, clips):
    title = escape(ep.data["title"])
    count = sum(len(r["events"]) for r in rows)
    index = []
    cards = []
    for row in rows:
        n = row["frame"]
        label = " · ".join(row["events"]) or row["cut"]
        index.append(f'<a href="#f{n}"><span>{_time(n, ep.fps)}</span>{escape(label)}</a>')
        cards.append(_card(row, words, ep.fps, clips.get(n)))
    inputs = "".join(f"<dt>{escape(k)}</dt><dd>{v}</dd>" for k, v in hashes.items())
    if "foley.wav" in hashes:
        marks = "Triangles mark the nearest aligned word start and the strongest Foley bin."
        legend = "<strong>Top · Edited voice</strong> &nbsp; <b>Bottom · Foley stem</b>"
        note = "A peak may be a tail or ambience."
        units = "Foley offsets mark bin starts."
    else:
        marks = "A triangle marks the nearest aligned word start."
        legend = "<strong>Edited voice</strong>"
        note = units = ""
    mode = "House cut excerpts" if clips else "Audio only"
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title} · Sync review</title><style>{STYLE}</style></head>
<body><header id="index"><div class="brand"><span>Pika Studio · Sync review</span>
<span>{escape(ep.variant or (ep.name if ep.parent else "Base edit"))} · {mode}</span></div>
<h1>{title}</h1>
<div class="dek">{len(rows)} moments · {count} events · {len(ep.shots) - 1} cuts · {ep.fps} fps · {ep.sr:,} Hz</div>
<p>Read each plot from 125 ms before the scheduled cue to 175 ms after it.
The dashed line marks the cue. {marks}
Negative offsets are early.</p>
<p class="key">{legend}
&nbsp; 5 ms RMS, −60 to 0 dBFS. A nearby word may be unrelated. {note}
Check the action and sound together before moving an edit.</p></header>
<nav aria-label="Jump to a moment">{"".join(index)}</nav>
<main>{"".join(cards) or "<p>No internal cuts or named events.</p>"}</main>
<footer><h2>Review inputs</h2>
<p>Global frames and per-channel samples start at zero. Local shot frames start at one.
The clock shows hours, minutes, seconds and frames. Word starts are estimates from the edited alignment.
{units} This snapshot measures the stems before movie encoding.</p>
<p class="key">SHA-256 · Regenerate after editing any input.</p><dl>{inputs}</dl></footer></body></html>"""


def generate(ep, output=None, movie=None):
    """Produce a standalone HTML snapshot, optionally accompanied by fresh review excerpts."""
    suffix = f"-{quote(ep.variant, safe='')}" if ep.variant else ""
    output = ep.output(output or ep.path(f"sync{suffix}.html")).resolve()
    need(output.suffix.lower() == ".html", "Choose an HTML output")
    need(not output.is_relative_to(ep.path("audio").resolve()), "Keep reviews outside the audio folder")
    movie = Path(movie).resolve() if movie else None
    hashes = _inputs(ep, movie)
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent, prefix=".sync-") as scratch:
        work = Path(scratch)
        words, voice, foley = _audio(ep, work)
        rows = measure(ep, words, voice, foley)
        clips = {}
        if movie and rows:
            private = copy(ep)
            private.build_root = work
            folder = events.windows(private, movie, ep.fps)
            dest = output.parent / f"{output.stem} clips {work.name.removeprefix('.sync-')}"
            for item in read(folder / "index.json"):
                path = folder / item["movie"]
                need(path.is_file() and path.stat().st_size, "Missing review excerpt")
                clips[item["frame"]] = (Path(dest.name) / path.name).as_posix()
            need(set(clips) == set(events.moments(ep)), "Incomplete excerpt index")
        tmp = work / "report.html"
        tmp.write_text(_document(ep, rows, words, hashes, clips), encoding="utf-8")
        need(hashes == _inputs(ep, movie), "Inputs changed during review. Regenerate the report")
        if clips:
            folder.rename(dest)
        try:
            tmp.replace(output)
        except OSError:
            if clips:
                shutil.rmtree(dest)
            raise
    return output


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--episode", default="habakkuk")
    parser.add_argument("--variant")
    parser.add_argument("--build-root", type=Path)
    parser.add_argument("--output", type=Path, help="Write a local HTML snapshot")
    parser.add_argument("--movie", type=Path, help="Make fresh excerpts from a current full house cut")
    args = parser.parse_args(argv)
    try:
        print(generate(Episode(args.episode, args.variant, args.build_root), args.output, args.movie))
    except (
        OSError,
        RuntimeError,
        ValueError,
        KeyError,
        TypeError,
        AttributeError,
        CalledProcessError,
    ) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
