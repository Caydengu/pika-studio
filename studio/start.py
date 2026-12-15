"""Create an episode from a sourced brief and import its first dry performance."""

import argparse
from contextlib import contextmanager
from copy import copy
import json
import re
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

import soundfile as sf

from .align import spoken
from . import evidence, project, records, scriptcheck
from .project import NAME, SHOT_KINDS, Episode, need, read, write
from .screening import _link

# Custom graphics and timing belong to the new director. No old set, subtitles,
# text, metadata, recordings or transcript approvals are inherited.
LABELS = {"reconstruction": "Reconstruction", "proposal": "Proposed design", "archive": "Archive"}
EMPTY = {
    "title": "",
    "years": [],
    "pronunciations": {},
    "references": {"record": {"title": "", "url": "", "locator": ""}},
    "claims": {"fact": {"basis": "", "sources": ["record"]}},
    "narration": [{"id": "lead", "text": "", "claims": ["fact"]}],
    "shots": [
        {
            "id": "first",
            "frames": 96,
            "kind": "illustration",
            "purpose": "",
            "claims": ["fact"],
            "interpretation": "",
        }
    ],
}


def blank(path):
    dest = Path(path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with dest.open("x", encoding="utf-8") as out:
        out.write(json.dumps(EMPTY, indent=2) + "\n")
    return dest


def _has(s):
    return isinstance(s, str) and bool(s.strip())


def _keys(item, keys, where):
    need(
        isinstance(item, dict) and set(item) == set(keys),
        f"Check fields for {where}. Expected {', '.join(sorted(keys))}",
    )


def _ids(items, targets, where):
    need(
        isinstance(items, list) and items and all(_has(k) and k in targets for k in items),
        f"Check {where}",
    )


def _items(entries, where):
    need(isinstance(entries, list) and entries, "Supply " + where)
    ids = set()
    for item in entries:
        _keys(item, EMPTY[where][0], where)
        key = item["id"]
        need(_has(key) and NAME.fullmatch(key) and key not in ids, f"Check {where} ID {key}")
        ids.add(key)
        yield key, item


def outline(doc):
    """Use durations in the pitch. Materialize one contiguous 24 fps clock."""
    need(
        isinstance(doc, dict)
        and EMPTY.keys() - {"years", "pronunciations"} <= doc.keys() <= EMPTY.keys() | {"archives"},
        "Check brief fields against a blank copy",
    )
    need(_has(doc["title"]), "Supply a title")
    refs, claims = doc["references"], doc["claims"]
    for entries in (refs, claims):
        need(
            isinstance(entries, dict) and entries and all(_has(k) for k in entries),
            "Supply claims and references",
        )
    for key, ref in refs.items():
        _keys(ref, EMPTY["references"]["record"], "reference " + key)
        need(_has(ref["title"]) and _has(ref["locator"]), "Give a title and a locator for " + key)
        _link(ref["url"])
    for key, claim in claims.items():
        _keys(claim, EMPTY["claims"]["fact"], "claim " + key)
        need(_has(claim["basis"]), "Explain the basis for " + key)
        _ids(claim["sources"], refs, "sources for " + key)
    for key, line in _items(doc["narration"], "narration"):
        need(_has(line["text"]), "Write line " + key)
        _ids(line["claims"], claims, "claims for " + key)
    profile = dict(
        required=True, years=doc.get("years", []), pronunciations=doc.get("pronunciations", {})
    )
    scriptcheck._years(profile["years"])
    scriptcheck._aliases(profile["pronunciations"])
    archives = doc.get("archives", {})
    need(isinstance(archives, dict), "List archive records by shot ID")
    shots, pictures, events, rules, labels = [], {}, {}, {}, []
    t = 0
    for key, entry in _items(doc["shots"], "shots"):
        count, kind = entry["frames"], entry["kind"]
        need(type(count) is int and count > 0, "Use a positive frame count for " + key)
        need(_has(kind) and kind in SHOT_KINDS, "Check picture kind for " + key)
        need(
            _has(entry["purpose"]) and _has(entry["interpretation"]),
            "Describe the picture and its interpretation for " + key,
        )
        _ids(entry["claims"], claims, "picture claims for " + key)
        pictures[key] = dict(claims=entry["claims"], interpretation=entry["interpretation"])
        inputs = []
        if kind == "archive":
            row = archives.get(key)
            need(isinstance(row, dict), f"Add the archival source record for {key}")
            inputs.append(records.media_path(row.get("file")).as_posix())
        events[key] = t
        if kind in LABELS:
            rules[kind] = LABELS[kind]
            if shots and shots[-1]["kind"] == kind:
                labels[-1]["stop"] += count
            else:
                labels.append(dict(first=t, stop=t + count, text=LABELS[kind]))
        shots.append(
            dict(
                id=key,
                start=t,
                end=t + count,
                module="tableau",
                inputs=inputs,
                purpose=entry["purpose"],
                kind=kind,
                samples=64,
                sync=[key],
            )
        )
        t += count
    episode = dict(
        title=doc["title"],
        size=[1080, 1920],
        fps=24,
        frames=t,
        audio_rate=48000,
        shots=shots,
        events=events,
        narration=doc["narration"],
        transcript=profile,
        context_rules=rules,
        editorial_labels=labels,
        caption_guards={},
        mix={},
    )
    need(
        archives.keys() == {s["id"] for s in shots if s["kind"] == "archive"},
        "Match archive records to archive shots",
    )
    sources = dict(references=refs, claims=claims, pictures=pictures)
    if archives:
        sources["archives"] = archives
    return episode, sources


@contextmanager
def _stage(dest):
    """Validate in isolation, then reserve an empty destination before moving files."""
    need(
        not dest.exists() and not dest.is_symlink(),
        "Choose an unused folder. Already present at " + str(dest),
    )
    need(dest.parent.resolve() == dest.parent and dest.parent.is_dir(), "Use a local episode folder")
    with TemporaryDirectory(dir=dest.parent, prefix="draft_") as temp:
        stage = Path(temp)
        yield stage
        dest.mkdir()
        moved = []
        try:
            for name in sorted(stage.iterdir()):
                target = dest / name.name
                need(not target.is_symlink() and not target.exists(), "Destination changed")
                name.rename(target)
                moved.append((name, target))
        except BaseException:
            for name, target in reversed(moved):
                target.rename(name)
            dest.rmdir()
            raise


def _copies(record, stage, root):
    seen = set()
    for row in record.get("archives", {}).values():
        rel = records.media_path(row["file"])
        if rel in seen:
            continue
        seen.add(rel)
        need(root is not None, "Give the directory containing the archive assets")
        source = Path(root).resolve() / rel
        need(
            source.resolve() == source and source.is_file() and source.stat().st_size > 0,
            f"Provide an ordinary archive file at {rel}",
        )
        target = stage / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        with source.open("rb") as src, target.open("xb") as out:
            shutil.copyfileobj(src, out)


def create(slug, brief, *, source_root=None):
    need(NAME.fullmatch(slug), "Use a lowercase episode slug")
    dest = project.ROOT / "episodes" / slug
    episode, record = outline(brief)
    with _stage(dest) as stage:
        write(stage / "episode.json", episode)
        write(stage / "source/claims.json", record)
        _copies(record, stage, source_root)
        evidence.build(Episode(stage.name), story=True)
        for sub in ("edit", "scenes"):
            (stage / sub).mkdir()
    return dest


def reading(ep):
    """Keep display text apart from a proposed spoken year or pronunciation."""
    options = ep.data.get("transcript", {})
    years = scriptcheck._years(options.get("years", []))
    direction = options.get("pronunciations", {})
    scriptcheck._aliases(direction)
    spellings = {spoken(k): v for k, v in direction.items()}

    def say(match):
        token = match.group()
        body = token.strip(".,!?:;()[]“”‘’")
        if body in years:
            return token.replace(body, years[body].lower(), 1)
        if body and spoken(token) in spellings:
            return token.replace(body, spellings[spoken(token)], 1)
        return token

    return "\n".join(re.sub(r"\S+", say, line["text"]) for line in ep.lines) + "\n"


def draft(ep, path):
    text = reading(ep)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as out:
        out.write(text)
    return path


def take(ep, recording, timings, spoken, *, for_planning=False):
    """Copy only the supplied performance. Leave all approval and pause work to the editor."""
    need(ep.variant is None, "Use the main episode or a named edit")
    dest = ep.home / "voice"
    with _stage(dest) as stage:
        folder = stage / "voice"
        folder.mkdir()
        audio = folder / "take.flac"
        with Path(recording).open("rb") as source, audio.open("xb") as sink:
            shutil.copyfileobj(source, sink)
        info = sf.info(audio)
        need(info.format == "FLAC" and info.channels == 1 and info.frames > 0, "Supply a dry mono FLAC")
        need(
            for_planning or info.frames * ep.sr <= ep.mix_samples * info.samplerate,
            "Take exceeds the timeline. Review the clock or import with --for-planning to edit pauses",
        )
        need(info.duration >= 0.016, "Take is too short for the fades")
        text = Path(spoken).read_text(encoding="utf-8-sig").strip()
        write(
            folder / "take.json",
            dict(language="en", text=text, sample_rate=info.samplerate, seconds=info.duration),
        )
        write(folder / "timings.json", read(timings))
        pending = copy(ep)
        pending.home = stage
        # Use a private temporary voice/ so the transcript inspector sees exactly
        # what will be published. No receipt is created by an import.
        scriptcheck._inputs(pending, reviewing=True)
        for item in folder.iterdir():
            item.rename(stage / item.name)
        folder.rmdir()
        write(stage / "breaths.json", [])
        write(stage / "edits.json", [[0.0, info.duration, 0.0]])
    return dest


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    blank_cmd = sub.add_parser("blank", help="Write an empty story brief")
    blank_cmd.add_argument("path", type=Path)
    create_cmd = sub.add_parser("create", help="Create a new episode with its own sources")
    create_cmd.add_argument("episode")
    create_cmd.add_argument("brief", type=Path)
    words = sub.add_parser(
        "words", help="Write a draft of the spoken text, including year and pronunciation directions"
    )
    words.add_argument("episode")
    words.add_argument("--out", type=Path, required=True)
    take_cmd = sub.add_parser("take", help="Bring in the first performance without approving it")
    take_cmd.add_argument("episode")
    take_cmd.add_argument("--audio", type=Path, required=True)
    take_cmd.add_argument("--times", type=Path, required=True)
    take_cmd.add_argument("--spoken", type=Path, required=True)
    take_cmd.add_argument(
        "--for-planning",
        action="store_true",
        help="Import a long take for pause editing. The mix still needs a fitting edit.",
    )
    args = parser.parse_args(argv)
    if args.action == "blank":
        print(blank(args.path))
    elif args.action == "create":
        print(create(args.episode, read(args.brief), source_root=args.brief.parent))
        print(f"python -m studio --episode {args.episode} evidence --story")
    elif args.action == "words":
        print(draft(Episode(args.episode), args.out))
    else:
        print(
            take(
                Episode(args.episode),
                args.audio,
                args.times,
                args.spoken,
                for_planning=args.for_planning,
            )
        )
        if args.for_planning:
            print("Review the full read and fit the pause edits to the clock before mixing.")
        print("Listen and check the alignment before recording a transcript review.")


if __name__ == "__main__":
    main()
