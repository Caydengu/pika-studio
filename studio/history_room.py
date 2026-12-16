"""Assemble offline review pages for one immutable reading of an edit. Never start production."""

from html import escape
import json
import os
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from . import board
from .project import digest, need


def _items(lines):
    return "<ul>" + "".join(f"<li>{escape(str(val))}</li>" for val in lines) + "</ul>"


def _card(target, title, prompt):
    return f'<a class="card" href="{target}"><b>{escape(title)} ↗</b><span>{escape(prompt)}</span></a>'


def _archive_spans(scope):
    if not scope or not any(scope.values()):
        return ""
    rows = []
    for card in scope["cards"]:
        first, last = card["start"], card["end"] - 1
        span = f"F{first}–{last} · {last - first + 1} frames" if first != last else f"F{first} · 1 frame"
        claims = card["outside_picture"]
        suffix = ", ".join(f"{k} / {', '.join(c)}" for k, c in claims.items())
        rows.append(f"{span} · “{card['text']}”" + (" · Check " + suffix if suffix else ""))
    for line in scope["lines"]:
        span = f"{line['start_seconds']:g}–{line['end_seconds']:g} s"
        suffix = ", ".join(line["outside_picture"])
        rows.append(f"{span} · Voice line {line['line']}" + (" · Check " + suffix if suffix else ""))
    return (
        "<h3>Words over this record</h3><p class='note'>Shown only for the time the record is visible. "
        "Check indicates a line claim absent from the picture notes. Voice spans may include pauses.</p>"
        + _items(rows)
    )


def _crossing(cue):
    if not cue:
        return "—"
    relation = cue["overlap"]
    if "text" in cue:
        name = f"“{cue['text']}”"
        remains = f"+{cue['remaining_frames']} frames"
    else:
        name = cue["line"]
        remains = f"+{cue['remaining_ms']:g} ms"
    states = {
        "outgoing_only": "Earlier view only",
        "incoming_only": "New view only",
        "neither": "No shared claim",
        "both": "Both views",
    }
    details = cue.get("by_line")
    detail = (
        " · ".join(escape(key) + " / " + states[status] for key, status in details.items())
        if details
        else states[relation]
    )
    from .history import needs_review

    mark = ' class="risk"' if needs_review(cue) else ""
    return f"<span{mark}>{escape(name)}</span><small>{remains} · {detail}</small>"


def _clock(t):
    return f"{t:g}" if isinstance(t, (int, float)) else "—"


def page(data):
    """Every string from a project is text. Outbound links go only to generated siblings."""
    d, reading, bounds = data["duration"], data["reading"], data["boundaries"]
    fps, claims, views = d["fps"], data["claims"], data["views"]
    checked = data["picture"] is not None
    aligned = reading["mode"] == "aligned"
    title = escape(data["title"])
    stage = {"timed": "Caption timing", "story": "Story plan", "checked_picture": "Checked master"}[
        data["stage"]
    ]

    def link(frame):
        label = f"F{frame}"
        return f'<a href="Cut-Review.html#f{frame}">{label}</a>' if checked else label

    tools = [
        _card(
            "Story.html",
            "Story & sources",
            "Check the visual claim, its evidence and the intended camera move.",
        )
    ]
    if checked:
        tools += [
            _card(
                "Cut-Review.html",
                "Across the cut",
                "Compare four frames, mark a landmark and save a note.",
            ),
            _card(
                "Type-270.html",
                "Captions · 270 px",
                "Check the most difficult frame of each hold on a small phone.",
            ),
            _card(
                "Type-360.html",
                "Captions · 360 px",
                "Check reading time and legibility on the larger screen.",
            ),
            _card(
                "Light.html",
                "Light & motion",
                "Inspect local three-frame changes inside each diagnostic section.",
            ),
            _card(
                "Retention.html",
                "Audience intervals",
                "Match a later analytics export to the same film. No audience data included.",
            ),
        ]
    numbers = [
        (_clock(d["seconds"]) + " s", f"{fps} fps · {d['frames']} frames"),
        (str(views["distinct_shots"]), f"views · {views['source_clips']} source clips"),
        (str(claims["active_references"]), f"sources · {claims['active_claims']} used claims"),
        (str(claims["captions"]) if claims["captions"] is not None else "—", "spoken captions"),
    ]
    stats = "".join(f"<div><strong>{n}</strong><span>{note}</span></div>" for n, note in numbers)
    changes = bounds["changes"]
    marks = [0] + [row["frame"] for row in changes] + [d["frames"]]
    strip = []
    for i, (start, end) in enumerate(zip(marks, marks[1:])):
        label = f"View {i + 1} · F{start}–{end - 1} · {(end - start) / fps:.2f} seconds"
        css = f"flex:{end - start}"
        if checked and start:
            strip.append(
                f'<a href="Cut-Review.html#f{start}" title="{label}" aria-label="{label}" style="{css}"></a>'
            )
        else:
            strip.append(f'<span style="{css}" title="{label}"></span>')
    risk = []
    for row in changes:
        f = row["frame"]
        left, right = escape(row["left"]), escape(row["right"])
        label = left + " · internal" if row["kind"] == "internal" else f"{left} → {right}"
        interval = f * 100 // d["frames"] + 1
        audience = (
            f'<small><a href="Retention.html#i{interval}">Interval {interval}</a></small>'
            if checked
            else ""
        )
        risk.append(
            f'<tr><th scope="row">{link(f)}<small>{f / fps:.2f} s</small>{audience}</th><td>{label}</td>'
            f"<td>{_crossing(row['caption'])}</td><td>{_crossing(row['speech'])}</td></tr>"
        )
    low, high = reading["reading_seconds"]
    length = _clock(low) + ("–" + _clock(high) if high != low else "")
    reading_kind = "Measured" if aligned else "Planning estimate"
    caption = (
        f"{bounds['cards_crossing']} cards cross a view change"
        if claims["captions"] is not None
        else "Caption times unavailable"
    )
    spoken = (
        f"{bounds['spoken_lines_crossing']} spoken lines span a change"
        if aligned
        else "Speech times unavailable"
    )
    if unresolved := bounds.get("unplaced_lines"):
        spoken = (
            f"{bounds['spoken_lines_crossing']} placed lines span a change · {len(unresolved)} unplaced, check manually · "
            + escape(", ".join(unresolved))
        )
    alternatives = []
    for v in reading["candidates"]:
        a, b = v["room_seconds"]
        room = _clock(a) if a == b else f"{a:g} to {b:g}"
        alternatives.append(
            f"<div><strong>{v['seconds']} s</strong><span>{v['available_seconds']:g} s for reading"
            f"<br>{room} s spare</span></div>"
        )
    questions = _items(data["questions"])
    media = ""
    for r in data["archives"]:
        detail = " · ".join(escape(str(r[k])) for k in ("shot", "identifier", "date", "media") if k in r)
        decision = escape((r.get("decision") or "Review pending").replace("_", " "))
        media += f"<p><b>{detail}</b><br>{decision} · Verify rights, crop and credit separately.</p>"
        media += _archive_spans(r.get("context"))
    if data["materials"]:
        materials = data["materials"]
        notes = list(dict.fromkeys(materials["warnings"]))
        media += f"<details><summary>{materials['files']} material files · {len(notes)} distinct review prompts</summary>{_items(notes)}</details>"
    pauses = ""
    for r in data.get("holds") or []:
        token = r["rule"]
        before = escape(token["before"])
        if r["frame"] == d["frames"]:
            pauses += (
                f"<li>End of film · “{before}” · {r['hold_frames'] / fps:.2f} s after the last word</li>"
            )
            continue
        after = escape(token.get("answer", token.get("shot", "next view")))
        pauses += f"<li>{link(r['frame'])} · “{before}” → “{after}” · {r['hold_frames'] / fps:.2f} s from voice end to view</li>"
    comparisons = []
    for c in reading["comparisons"]:
        offset = (
            f"{c['offset_ms']:+g} ms relative to picture cue"
            if c.get("offset_ms") is not None
            else c["status"].replace("_", " ")
        )
        comparisons.append(f"{c['event']} · “{c['word']}” · {offset}")
    if pauses:
        pauses = f"<h3>Reveal timing</h3><ul>{pauses}</ul>"
    if comparisons:
        pauses += "<h3>When the word starts</h3>" + _items(comparisons)
    if media:
        media = "<section><h2>Source material</h2>" + media + "</section>"
    stamp = escape(data["episode"] + ((" · " + data["variant"]) if data["variant"] else ""))
    stamp += f" · {stage} · No publication approval"
    path = Path(__file__).with_suffix(".html")
    values = dict(
        TITLE=title,
        STAMP=stamp,
        STATS=stats,
        STRIP="".join(strip),
        VIEWS=f"{views['preferred_1_5_to_3s']} views last 1.5–3 s · shortest {views['shortest_seconds']:g} s",
        TOOLS="".join(tools),
        QUESTIONS=questions,
        RISKS="".join(risk) or '<tr><td colspan="4">One view</td></tr>',
        CROSSINGS=caption + " · " + spoken,
        SPEECH=f"{reading_kind} · {length} s of reading and {_clock(reading['pause_seconds'])} s reserved for space.",
        OPTIONS="".join(alternatives),
        PAUSES=pauses,
        MATERIAL=media,
        VERSION=escape(data["picture"]["movie_sha256"] if checked else "No movie supplied"),
    )
    return re.sub(r"@@([A-Z]+)@@", lambda m: values[m[1]], path.read_text(encoding="utf8"))


def export(ep, name, inspect, *, direction=None, movie=None):
    """Only make the named folder visible once every report has been checked."""
    need(
        isinstance(name, str) and re.fullmatch(r"[a-z][a-z0-9_-]{0,63}", name),
        "Choose a short review name",
    )
    root = ep.build_root
    dest = ep.output(root / f"review-{name}")
    need(
        root.resolve() == root and not dest.exists() and not dest.is_symlink(),
        "Choose a new review folder",
    )
    data = inspect()
    root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=root, prefix=".checking-") as tmp:
        folder = Path(tmp)
        story = board.run(ep, folder / "Story.html", story=True, direction=direction)
        need(
            all(data["inputs"].get(k) == v for k, v in story["inputs"].items()),
            "Story changed during review",
        )
        if movie is not None:
            from . import cut_sheet, glints, retention, typeproof

            cut_sheet.report(ep, movie, folder / "Cut-Review.html")
            for width in (270, 360):
                typeproof.report(
                    ep, movie, folder / f"Type-{width}.html", width=width, require_receipts=True
                )
            glints.export(movie, folder / "Light.html")
            retention.export(movie, folder / "Retention.html", review=ep)
        (folder / "review.json").write_text(
            json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf8"
        )
        (folder / "index.html").write_text(page(data), encoding="utf8")
        need(inspect() == data, "Review inputs changed before export")
        files = sorted(folder.iterdir())
        manifest = folder / "SHA256SUMS"
        manifest.write_text("".join(digest(f) + "  " + f.name + "\n" for f in files), encoding="ascii")
        need(root.resolve() == root, "Build root changed before export")
        dest.mkdir()
        for f in [manifest, *sorted(files, key=lambda p: p.name == "index.html")]:
            os.link(f, dest / f.name)
    return data
