"""Assemble a portable, blinded word-in-context listening test from aligned English takes."""

from __future__ import annotations

import argparse
from base64 import b64encode
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re

import numpy as np
import pyloudnorm as pyln
import soundfile as sf

from .align import spoken
from .project import digest, fingerprint, need, read
from .scriptcheck import _number
from .sound import gain, true_peak


def _term(query):
    """Each focus word names its optional alternatives and one-based occurrence."""
    body, sep, index = query.partition("#")
    need(not sep or re.fullmatch("[1-9][0-9]{0,2}", index), "Use #1, #2, etc. for repeated words")
    title, sep, spellings = body.partition("=")
    keys = [title] + (spellings.split(",") if sep else [])
    need(
        all(re.fullmatch(r"[A-Za-z0-9]+(?:['’‐‑-][A-Za-z0-9]+)*", t) and len(t) <= 42 for t in keys),
        "Supply one English word and optional spelling variants, e.g. Habakkuk=Habakuk",
    )
    return title, {spoken(q) for q in keys}, int(index or 1)


def _folder(folder):
    folder = Path(folder)
    paths = {f: folder / f for f in ["take.flac", "timings.json", "take.json"]}
    need(all(p.is_file() for p in paths.values()), "Give each take its audio, metadata and word times")
    hashes = {f: digest(p) for f, p in paths.items()}
    ticket = folder / "transcript.json"
    if ticket.exists():
        frozen = read(ticket)
        for key, name in [
            ("audio", "take.flac"),
            ("metadata", "take.json"),
            ("timings", "timings.json"),
        ]:
            need(frozen.get(key + "_sha256") == hashes[name], "Input changed after transcript review")
    rows = read(paths["timings.json"])
    meta = read(paths["take.json"])
    path = paths["take.flac"]
    info = sf.info(path)
    need(
        info.format == "FLAC"
        and 0.5 <= info.duration <= 120
        and 16000 <= info.samplerate <= 48000
        and info.channels in (1, 2),
        "Use 0.5 to 120 seconds of 16–48 kHz mono or stereo FLAC",
    )
    need(
        isinstance(meta, dict)
        and isinstance(meta.get("text"), str)
        and info.samplerate == meta.get("sample_rate")
        and _number(meta.get("seconds"))
        and round(info.samplerate * meta["seconds"]) == info.frames,
        "Check the voice metadata",
    )
    tokens = meta["text"].split()
    need(isinstance(rows, list) and rows and len(tokens) == len(rows), "Take text and clock disagree")
    cursor = 0
    for token, row in zip(tokens, rows):
        need(isinstance(row, dict) and isinstance(row.get("word"), str), "Bad word on the source clock")
        w, a, b = row["word"], row.get("start"), row.get("end")
        form = spoken(w)
        need(
            w.split() == [w]
            and form == spoken(token)
            and _number(a)
            and _number(b)
            and cursor <= a <= b <= info.duration
            and (a < b if form else a == b),
            "Take and timed words must match and stay in order",
        )
        cursor = b
    x, sr = sf.read(path, always_2d=True)
    need(
        sr == info.samplerate
        and x.shape == (info.frames, info.channels)
        and hashes == {f: digest(p) for f, p in paths.items()},
        "Take changed while opening",
    )
    voice = x.mean(axis=1)
    need(np.isfinite(voice).all() and np.ptp(voice) > 1e-5, "Use audible narration")
    lufs = pyln.Meter(sr).integrated_loudness(voice)
    need(np.isfinite(lufs), "Voice falls below the loudness gate")
    return voice, sr, rows, hashes, lufs, true_peak(voice)


def _snippet(voice, sr, rows, term):
    title, keys, n = term
    hits = [(i, r) for i, r in enumerate(rows, 1) if spoken(r["word"]) in keys]
    need(len(hits) >= n, f"Could not find {title} occurrence {n}. Check the spelling on the dry clock")
    i, row = hits[n - 1]
    start, stop = round(row["start"] * sr), round(row["end"] * sr)
    need(0 < stop - start <= 4 * sr, "Choose a word with a nonzero duration up to four seconds")
    left = max(0, start - sr)
    right = min(len(voice), stop + sr)
    buf = voice[left:right].copy()
    # Keep the selected word intact, including the very first and last words.
    for edge, free in [(buf, start - left), (buf[::-1], right - stop)]:
        k = min(free, round(sr * 0.005))
        edge[:k] *= np.sin(np.linspace(0, np.pi / 2, k)) ** 2
    file = BytesIO()
    sf.write(file, buf, sr, format="WAV", subtype="PCM_16")
    pcm = file.getvalue()
    bins = [round(float(np.abs(a).max()) * 1000) for a in np.array_split(buf, 120)]
    return dict(
        word_index=i,
        clip_samples=[left, right],
        focus_samples=[start, stop],
        rate=sr,
        sha256=sha256(pcm).hexdigest(),
        wave=bins,
        wav="data:audio/wav;base64," + b64encode(pcm).decode("ascii"),
    )


def compile_test(sources, terms, seed="1"):
    need(1 <= len(sources) <= 4 and 1 <= len(terms) <= 12, "Compare 1–4 readings and 1–12 words")
    need(isinstance(seed, str) and re.fullmatch(r"[A-Za-z0-9_-]{1,50}", seed), "Choose a short draw key")
    queries = [_term(t) for t in terms]
    labels = [(title.lower(), n) for title, _, n in queries]
    need(len(labels) == len(set(labels)), "Give each word occurrence once")
    loaded = []
    target = -18.0
    for name, folder in sources:
        need(
            re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._ -]{0,38}", name) and name.strip() == name,
            "Choose a short take name",
        )
        voice, sr, rows, hashes, lufs, peak = _folder(folder)
        need(
            all(
                name.lower() != tag.lower() and hashes["take.flac"] != files["take.flac"]
                for tag, files, *_ in loaded
            ),
            "Choose different take names and recordings",
        )
        target = min(target, lufs - 1.5 - peak)
        loaded.append((name, hashes, voice, sr, rows, lufs))
    # Back off every take when a single peak limits the group. No limiting or compression.
    trials = []
    for name, hashes, voice, sr, rows, lufs in loaded:
        db = target - lufs
        voice *= gain(db)
        trial = dict(name=name, files=hashes, gain_db=round(db, 3), lufs=round(target, 3))
        trial["clips"] = [_snippet(voice, sr, rows, q) for q in queries]
        trials.append(trial)
    trials.sort(key=lambda t: fingerprint([seed, t["files"]["take.flac"]]))
    info = dict(terms=[dict(title=label, occurrence=n) for label, _, n in queries], takes=trials)
    return dict(schema="pika-listen-1", key=fingerprint(info), **info)


def export(sources, terms, out, seed="1"):
    out = Path(out)
    need(
        out.suffix.lower() == ".html" and not out.exists() and not out.is_symlink(),
        "Choose a new HTML file for the listening test",
    )
    review = compile_test(sources, terms, seed)
    template = Path(__file__).with_name("listening.html").read_text(encoding="utf-8")
    payload = json.dumps(review, ensure_ascii=True, separators=(",", ":")).replace("<", "\\u003c")
    need(template.count("<!--RECORDINGS-->") == 1, "Check the listening page template")
    page = template.replace("<!--RECORDINGS-->", payload)
    out.parent.mkdir(exist_ok=True, parents=True)
    with out.open("x", encoding="utf-8") as f:
        f.write(page)
    return review["key"]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--take", action="append", nargs=2, metavar=("NAME", "FOLDER"), required=True)
    p.add_argument("--word", action="append", required=True, help="Term or Term=alternate,other#2")
    p.add_argument("--draw", default="1", help="Repeatable shuffle key")
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    print(a.out, export(a.take, a.word, a.out, a.draw))


if __name__ == "__main__":
    main()
