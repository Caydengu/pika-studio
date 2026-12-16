"""Trace sources through claims, dialogue, adjacent or split cards and active shots.

This is an editorial index. A card points to every claim in the lines it overlaps.
Only a reader of the source can decide how well it supports the pictures and words.
"""

from itertools import zip_longest
import hashlib
import json
from pathlib import Path
import re
import unicodedata
from urllib.parse import quote

from .cuecheck import tokenize
from .project import need, read, write
from .titles import load, timestamp

SCHEMA = "pika-evidence-v1"
STORY = "pika-story-v1"


def _size_quotes(text):
    # Treat a straight quote attached to a magnitude as a unit mark. A spoken
    # quotation ending in digits should be reviewed if the typography changes.
    text = re.sub(r"(?<=\d)'(?=$|[\W\d])", "′", text)
    text = re.sub(r'(?<=\d)"', "″", text)
    return text


def _owners(items):
    for key, text in items:
        tokens = tokenize(_size_quotes(text))
        need(tokens, f"No words to match in {key}")
        for token in tokens:
            yield token, key


def _number_marks(text):
    """Preserve signs, units and currency at the number they modify across card wraps."""
    text = unicodedata.normalize("NFC", text.casefold()).translate(
        str.maketrans({"−": "-", "–": "-", "％": "%"})
    )
    text = re.sub(r"(?<=\d),(?=\d{3}\b)", "", text)
    text = _size_quotes(text)
    result = []

    def marks(gap):
        return "".join(
            k for k in gap if k in "+-±≈~<>≤≥%‰‱°℃℉×÷/:=≠′″‴" or unicodedata.category(k) == "Sc"
        )

    for part in re.finditer(r"\.?\d+(?:\.\d+)*", text):
        before = re.search(r"[^\w]*$", text[: part.start()])[0]
        after = re.match(r"[^\w]*", text[part.end() :])[0]
        leading = marks(before)
        trailing = marks(after)
        # A hyphen in a number followed by a noun is optional typography.
        if not re.match(r"\d", text[part.end() + len(after) :]):
            trailing = trailing.replace("-", "")
        result.append((leading, part[0], trailing))
    return result


def link_cards(lines, cues):
    """Join on position and word. A repeated word is never searched globally."""
    lines, cues = list(lines), list(cues)
    script = _owners((line["id"], line["text"]) for line in lines)
    subtitles = _owners((i, cue.text) for i, cue in enumerate(cues, 1))
    groups = {line["id"]: [] for line in lines}
    for n, (a, b) in enumerate(zip_longest(script, subtitles), 1):
        need(a and b and a[0] == b[0], f"Card mismatch at word {n}. Script {a}, card {b}")
        cards = groups[a[1]]
        if not cards or b[1] != cards[-1]:
            cards.append(b[1])
    expected = _number_marks(" ".join(row["text"] for row in lines))
    actual = _number_marks(" ".join(c.text for c in cues))
    need(
        expected == actual, f"Check numeric signs, amounts and units. Script {expected}, cards {actual}"
    )
    return groups


def build(ep, *, story=False):
    """Audit the sources before recording, or trace the timed edit through its cards."""
    cues = [] if story else load(ep)
    groups = {line["id"]: [] for line in ep.lines} if story else link_cards(ep.lines, cues)
    files = ["episode.json", "source/claims.json"]
    paths = [ep.home / files[0], ep.claims_path]
    if not story:
        files.append("edit/captions.json")
        paths.append(ep.home / files[2])
    blobs = [path.read_bytes() for path in paths]
    # Keep the receipt about the script we read, even in a busy shared edit.
    need(
        ep.data == json.loads(blobs[0])
        and ep.sources == json.loads(blobs[1])
        and (story or [[c.start, c.end, c.text] for c in cues] == json.loads(blobs[2])),
        "Edit changed while indexing. Reload the episode.",
    )
    inputs = {name: hashlib.sha256(blob).hexdigest() for name, blob in zip(files, blobs, strict=True)}
    if ep.parent:
        original = (ep.parent.home / "episode.json").read_bytes()
        need(ep.parent.data == json.loads(original), "Source edit changed. Reload the episode.")
        inputs["parent/episode.json"] = hashlib.sha256(original).hexdigest()
    refs, claims = (ep.sources[k] for k in ("references", "claims"))
    for key, claim in claims.items():
        need(
            isinstance(claim, dict)
            and isinstance(claim.get("basis"), str)
            and claim["basis"].strip()
            and isinstance(claim.get("sources"), list)
            and claim["sources"]
            and all(isinstance(ref, str) and ref in refs for ref in claim["sources"]),
            f"Unresolved source in claim {key}",
        )
    shots = {s.id: dict(start=s.start, end=s.end, kind=s.kind, purpose=s.purpose) for s in ep.shots}
    # A silent illustration has no useful link to captions. Allow an explicit
    # visual claim and an account of the evidence gaps on an individual shot.
    source = ep.parent or ep
    known = {s["id"] for s in source.data["shots"]}
    known.update(s["id"] for s in source.data.get("pickups", []))
    for variant in source.data.get("variants", {}).values():
        known.update(item["id"] for item in variant.values() if "id" in item)
    pictures = ep.sources.get("pictures", {})
    need(isinstance(pictures, dict) and pictures.keys() <= known, "Unknown shot in picture notes")
    for key, note in pictures.items():
        need(
            isinstance(note, dict)
            and set(note) == {"claims", "interpretation"}
            and isinstance(note["interpretation"], str)
            and note["interpretation"].strip()
            and isinstance(note["claims"], list)
            and note["claims"]
            and all(isinstance(cid, str) and cid in claims for cid in note["claims"]),
            f"Missing evidence or interpretation in picture {key}",
        )
        if key in shots:
            shots[key]["picture"] = note
    from .records import audit

    for name, record in audit(ep).items():
        shots[name]["archive"] = record
        inputs[record["file"]] = record["sha256"]
    if story:
        absent = [sid for sid in shots if sid not in pictures]
        need(not absent, "Add picture sources and interpretation for " + ", ".join(absent))
    cards = {
        str(i): dict(
            start=c.start,
            end=c.end,
            text=c.text,
            shots=[s.id for s in ep.shots if s.start < c.end and s.end > c.start],
        )
        for i, c in enumerate(cues, 1)
    }
    lines = {}
    for line in ep.lines:
        key = line["id"]
        numbers = [str(n) for n in groups[key]]
        lines[key] = dict(
            text=line["text"],
            claims=line["claims"],
            cards=numbers,
            shots=list(dict.fromkeys(s for n in numbers for s in cards[n]["shots"])),
        )
    review = {}
    for key, ref in refs.items():
        need(
            re.fullmatch(r"[a-z0-9_-]+", key),
            f"Use lowercase source IDs for reliable links. Found {key}",
        )
        need(
            ref.get("locator") and ref.get("url", "").startswith("https://"),
            f"Missing URL or locator for {key}",
        )
        topics = [c for c, claim in claims.items() if key in claim["sources"]]
        affected = [k for k, line in lines.items() if set(line["claims"]).intersection(topics)]
        relevant = {sid for k in affected for sid in lines[k]["shots"]}
        relevant.update(
            sid for sid, note in pictures.items() if set(note["claims"]).intersection(topics)
        )
        review[key] = dict(
            claims=topics,
            lines=affected,
            cards=list(dict.fromkeys(n for k in affected for n in lines[k]["cards"])),
            shots=[sid for sid in shots if sid in relevant],
        )
    return dict(
        schema=STORY if story else SCHEMA,
        episode=ep.name,
        title=ep.data["title"],
        variant=ep.variant,
        fps=ep.fps,
        frames=ep.total,
        inputs=inputs,
        references=refs,
        claims=claims,
        lines=lines,
        cards=cards,
        shots=shots,
        review=review,
    )


def changes(old, new):
    """Preserve both sides. Deleted or reassigned claims must remain discoverable."""
    need(
        isinstance(old, dict)
        and old.get("schema") in (STORY, SCHEMA)
        and old["schema"] == new.get("schema")
        and old.get("episode") == new["episode"],
        "Expected a prior evidence index for this episode and mode",
    )
    groups = ("claims", "lines", "cards", "shots")
    for key in (*groups, "review", "references"):
        need(isinstance(old.get(key), dict), f"Invalid prior index at {key}")
    result = {}
    for ref in sorted(old["review"].keys() | new["review"].keys()):
        before, after = old["review"].get(ref), new["review"].get(ref)
        reason = []
        if before is None or after is None:
            reason = ["added" if before is None else "removed"]
        else:
            if old["references"].get(ref) != new["references"][ref]:
                reason.append("reference")
            for kind in groups:
                keys = before.get(kind) if isinstance(before, dict) else None
                need(
                    isinstance(keys, list) and all(isinstance(k, str) and k in old[kind] for k in keys),
                    f"Invalid prior {kind} for {ref}",
                )
                if keys != after[kind] or any(old[kind][k] != new[kind].get(k) for k in keys):
                    reason.append(kind)
            if new["fps"] != old.get("fps") and (after["cards"] or after["shots"]):
                reason.append("fps")
        if reason:
            result[ref] = dict(changed=reason, before=before, after=after)
    return result


def _safe(text):
    return re.sub(r"([\\`*_{}\[\]<>|])", r"\\\1", " ".join(text.split()))


def markdown(data, focus=None):
    """Readable, source-linked script on the same frame clock as a screening."""
    refs, targets, lines, cards = (data[k] for k in ("references", "review", "lines", "cards"))
    fps = data["fps"]

    def span(a, b):
        return " – ".join(timestamp(x, fps).replace(",", ".") for x in (a, b))

    need(not focus or focus in targets, f"Unknown source {focus}")
    keys = [focus] if focus else list(targets)
    story = data["schema"] == STORY
    chosen = targets[focus]["lines"] if focus else list(lines)
    out = [
        f"# {_safe(data['title'])}",
        "",
        f"**Script and sources** · {_safe(data['variant'] or 'main')} · {fps} fps · {data['frames']} frames",
        "",
        (
            "**Story review · Caption timing pending.** Review spoken claims and planned pictures independently. "
            "Shot times are provisional. This index does not match narration to pictures or approve the cut."
        )
        if story
        else "Times cover each line’s visible captions. A shared card appears with both lines. "
        "The end frame is exclusive. Picture descriptions state how each scene was made. "
        "A reference supports a reported claim and may leave details of the image unknown.",
        "",
    ]
    pictures = [
        (sid, shot)
        for sid, shot in data["shots"].items()
        if "picture" in shot
        and (not focus or set(shot["picture"]["claims"]).intersection(targets[focus]["claims"]))
    ]
    if not chosen:
        label = "Picture reference only." if pictures else "Background reading only."
        out += [f"{label} This source has no line in the active script.", ""]
    for k in chosen:
        line = lines[k]
        label = "Line"
        if not story:
            label = span(cards[line["cards"][0]]["start"], cards[line["cards"][-1]]["end"])
        out += [f"## {label} · {_safe(k)}", "", f"> {_safe(line['text'])}", ""]
        for topic in line["claims"]:
            claim = data["claims"][topic]
            cite = ", ".join(f"[{_safe(s)}](#ref-{s})" for s in claim["sources"])
            out += [f"{_safe(claim['basis'])} ({cite})", ""]
            keys += [s for s in claim["sources"] if s not in keys]
        for shot in line["shots"]:
            info = data["shots"][shot]
            out.append(f"- **{_safe(shot)}** · {_safe(info['kind'])} · {_safe(info['purpose'])}")
        if not story:
            out += ["", "Cards " + ", ".join(line["cards"]), ""]
    if pictures:
        out += [
            "## Evidence for the pictures",
            "",
            "These notes record the choices made beyond the source material. Times here cover the full shot.",
            "",
        ]
        for sid, shot in pictures:
            note = shot["picture"]
            out += [
                f"### {span(shot['start'], shot['end'])} · {_safe(sid)}",
                "",
                *([f"**{_safe(shot['kind'])}** · {_safe(shot['purpose'])}", ""] if story else []),
                _safe(note["interpretation"]),
                "",
            ]
            if record := shot.get("archive"):
                terms = quote(record["terms"], safe=":/?=&%#.+-~,_")
                copy = quote(record["copy"], safe=":/?=&%#.+-~,_")
                out += [
                    f"**{_safe(record['identifier'])}** · {_safe(record['date'])} · {_safe(record['media'])}",
                    "",
                    _safe(record["subject"]),
                    "",
                    _safe(record["credit"]),
                    "",
                    _safe(record["treatment"]),
                    "",
                    _safe(record["basis"]),
                    "",
                    f"[Source copy]({copy}) · [Use terms]({terms})",
                    "",
                ]
                if "interval" in record:
                    a, b = record["interval"]
                    out += [f"Source interval {a} to {b} ms, end excluded.", ""]
            for topic in note["claims"]:
                claim = data["claims"][topic]
                cite = ", ".join(f"[{_safe(s)}](#ref-{s})" for s in claim["sources"])
                out += [f"{_safe(claim['basis'])} ({cite})", ""]
                keys += [s for s in claim["sources"] if s not in keys]
    out += ["## Reading list", ""]
    for k in keys:
        ref = refs[k]
        url = quote(ref["url"], safe=":/?=&%#.+-~,_")
        out += [
            f"### ref-{k}",
            "",
            f"[{_safe(ref.get('title', k))}]({url})",
            "",
            _safe(ref["locator"]),
            "",
            "Check " + ", ".join(targets[k]["shots"])
            if targets[k]["shots"]
            else ("Spoken source." if targets[k]["lines"] else "Background only."),
            "",
        ]
    out += ["## Input checksums", "", "SHA-256", ""]
    out += [f"- `{p}` · `{h}`" for p, h in data["inputs"].items()]
    return "\n".join(out) + "\n"


def export(ep, focus=None, against=None, *, story=False):
    data = build(ep, story=story)
    label = ("story" if story else "evidence") + ("-" + ep.variant if ep.variant else "")
    need(re.fullmatch(r"[a-zA-Z0-9_-]+", label), "Unsafe edit name")
    base = ep.path(label)
    output = base.with_suffix(".json")
    page = markdown(data, focus)
    if against is not None:
        need(
            Path(against).resolve()
            not in {output.resolve(), base.with_suffix(".changes.json").resolve()},
            "Save a copy of the prior JSON before comparing",
        )
        delta = changes(read(against), data)
        print(f"{len(delta)} source entries to recheck")
        for key, item in delta.items():
            print(f"{key} · {', '.join(item['changed'])}")
        write(base.with_suffix(".changes.json"), delta)
    if focus:
        need(re.fullmatch(r"[a-zA-Z0-9_-]+", focus), "Unsafe source ID")
        for key, vals in data["review"][focus].items():
            print(key, ", ".join(vals) or "—")
        label += "-" + focus
    write(output, data)
    book = ep.path(label + ".md")
    book.write_text(page, encoding="utf-8")
    return output, book
