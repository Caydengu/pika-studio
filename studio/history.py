"""Review a sourced history short from first brief to captions-only cut. Never launch production."""

import argparse
import json
from pathlib import Path

from . import archive_desk, catalogue, checked_picture, direction as directions
from . import edit_events, evidence, holds, material_check, pacing, read_budget, start, titles
from .project import Episode, digest, fingerprint, need


def _relation(covered, left, right):
    """Only compare declared claim IDs. An overlap says nothing about factual support."""
    sides = bool(covered.intersection(left)), bool(covered.intersection(right))
    return {
        (True, True): "both",
        (True, False): "outgoing_only",
        (False, True): "incoming_only",
        (False, False): "neither",
    }[sides]


def needs_review(note):
    """A shared card may carry two separate assertions with different support."""
    return note["overlap"] in {"outgoing_only", "neither"} or any(
        key in {"outgoing_only", "neither"} for key in note.get("by_line", {}).values()
    )


def boundaries(index, views, lines, *, timed, aligned):
    """The spoken line, caption display and camera can all end at different times."""
    fps = index["fps"]
    captions = index["cards"]
    words = {row["id"]: row for row in lines if row["mode"] == "aligned"}
    owners = {i: [] for i in captions}
    for line, row in index["lines"].items():
        for i in row["cards"]:
            owners[i].append(line)
    changes = []
    crossed_cards = set()
    by_print = set()
    by_speech = set()
    for prior, after in zip(views, views[1:]):
        frame = after["start"]
        left, right = prior["clips"][-1], after["clips"][0]
        sides = [index["shots"][key]["picture"]["claims"] for key in (left, right)]

        def relation(ids):
            return _relation({c for key in ids for c in index["lines"][key]["claims"]}, *sides)

        caption = speech = None
        for i, cue in captions.items():
            if cue["start"] < frame < cue["end"]:
                crossed_cards.add(i)
                caption = dict(
                    number=int(i),
                    text=cue["text"],
                    lines=owners[i],
                    remaining_frames=cue["end"] - frame,
                    overlap=relation(owners[i]),
                )
                if len(owners[i]) > 1:
                    caption["by_line"] = {key: relation([key]) for key in owners[i]}
                break
        spanning = []
        for key, row in index["lines"].items():
            nums = row["cards"]
            if nums and captions[nums[0]]["start"] < frame < captions[nums[-1]]["end"]:
                spanning.append(key)
                by_print.add(key)
        at = round(frame / fps, 4)
        for key, word in words.items():
            if word["start_seconds"] < at < word["end_seconds"]:
                by_speech.add(key)
                speech = dict(
                    line=key,
                    remaining_ms=round((word["end_seconds"] - frame / fps) * 1000, 1),
                    overlap=relation([key]),
                )
                break
        changes.append(
            dict(
                frame=frame,
                left=left,
                right=right,
                kind="internal" if left == right else "cut",
                caption=caption,
                caption_lines=spanning if timed else None,
                speech=speech,
            )
        )
    return dict(
        picture_cuts=len(changes),
        cards_crossing=len(crossed_cards) if timed else None,
        timed_lines_crossing=len(by_print) if timed else None,
        spoken_lines_crossing=len(by_speech) if aligned else None,
        unplaced_lines=[r["id"] for r in lines if r["mode"] != "aligned"] if aligned else None,
        changes=changes,
    )


def _claims(lines, pictures, claims, refs, captions=None):
    used = {key for row in [*lines, *pictures] for key in row["claims"]}
    sources = {ref for key in used for ref in claims[key]["sources"]}
    return dict(
        lines=len(lines),
        captions=captions,
        claims=len(claims),
        active_claims=len(used),
        references=len(refs),
        active_references=len(sources),
    )


def _base(budget, stage, claims, views):
    fps, n = budget["fps"], budget["frames"]
    questions = list(budget["warnings"])
    in_range = 60 * fps <= n <= 90 * fps
    if not in_range:
        questions.append("Review the length against the 60–90 second series brief.")
    if views["under_1s"]:
        questions.append("Watch each view shorter than one second at normal speed.")
    questions.append(
        "Check the first second muted. Can a new viewer identify the subject and the question?"
    )
    questions.append(
        "Verify archival credits, stated uncertainty and reconstruction disclosure before release."
    )
    if budget["rights"]["over_one_minute"]:
        questions.append("Check for active copyright claims before releasing a Short over one minute.")
    return dict(
        schema="pika-history-v1",
        stage=stage,
        episode=budget["episode"],
        variant=budget["variant"],
        title=budget["title"],
        duration=dict(fps=fps, frames=n, seconds=budget["seconds"], in_series_range=in_range),
        claims=claims,
        views=views,
        reading={
            k: v
            for k, v in budget.items()
            if k not in {"lines", "shots", "episode", "title", "fps", "seconds", "frames", "variant"}
        },
        archives=[],
        direction=None,
        materials=None,
        events=None,
        boundaries=None,
        holds=None,
        picture=None,
        questions=questions,
        publication_approved=False,
    )


def brief(doc, **read_options):
    """A studio.start dictionary. No source, voice or archive bytes are opened."""
    budget = read_budget.brief(doc, **read_options)
    data, sources = start.outline(doc)
    counts = [s["frames"] for s in budget["shots"]]
    fps = data["fps"]
    views = dict(
        source_clips=len(counts),
        distinct_shots=len(counts),
        shortest_frames=min(counts),
        shortest_seconds=round(min(counts) / fps, 6),
        preferred_1_5_to_3s=sum(1.5 * fps <= n <= 3 * fps for n in counts),
        under_1s=sum(n < fps for n in counts),
    )
    claims = _claims(
        data["narration"], sources["pictures"].values(), sources["claims"], sources["references"]
    )
    result = _base(budget, "brief", claims, views)
    result.update(
        inputs={"brief.json": fingerprint(doc)},
        archives=[dict(shot=k, decision=None, publish=False) for k in sources.get("archives", {})],
    )
    result["questions"].append(
        "Check each planned view against a specific source. Record the visual interpretation before production."
    )
    return result


def archive_context(index, shot, lines):
    """Find all text over the record, including cards contained within a single view.

    The spoken interval is a line span, including any pauses. A claim missing from
    the shot calls for a human scope check. Neither outcome proves what was seen.
    """
    item = index["shots"][shot]
    first, end, fps = item["start"], item["end"], index["fps"]
    pictured = set(item["picture"]["claims"])

    def missing(line):
        return [k for k in index["lines"][line]["claims"] if k not in pictured]

    shown, spoken = [], []
    for n, card in index["cards"].items():
        a, b = max(first, card["start"]), min(end, card["end"])
        if a < b:
            owners = [key for key, line in index["lines"].items() if n in line["cards"]]
            shown.append(
                dict(
                    card=int(n),
                    text=card["text"],
                    start=a,
                    end=b,
                    lines=owners,
                    outside_picture={k: ids for k in owners if (ids := missing(k))},
                )
            )
    for line in lines:
        if line["mode"] != "aligned":
            continue
        a = max(round(first / fps, 4), line["start_seconds"])
        b = min(round(end / fps, 4), line["end_seconds"])
        if a < b:
            spoken.append(
                dict(
                    line=line["id"], start_seconds=a, end_seconds=b, outside_picture=missing(line["id"])
                )
            )
    return dict(cards=shown, lines=spoken)


def _archives(ep, idx, archives, lines):
    requests = {}
    available = {k: row["archive"] for k, row in idx["shots"].items() if "archive" in row}
    for key, lead, identifier, decision in archives:
        need(key in available, f"No archive shot named {key}")
        requests.setdefault(key, ([], Path(decision)))
        need(requests[key][1] == Path(decision), f"Supply one joint decision for {key}")
        requests[key][0].append((lead, identifier))
    result = []
    for key, r in available.items():
        note = dict(
            shot=key,
            identifier=r["identifier"],
            media=r["media"],
            date=r["date"],
            use=r["use"],
            decision=None,
            publish=False,
        )
        if key in requests:
            leads, path = requests[key]
            note.update(archive_desk.check(ep, key, leads, catalogue._load(path)))
        note["context"] = archive_context(idx, key, lines)
        result.append(note)
    return result


def _metadata(ep):
    result = pacing.inputs(ep)
    for key in (
        "edit/captions.json",
        "edit/holds.json",
        "voice/timings.json",
        "voice/edits.json",
        "voice/transcript.json",
        "voice/take.json",
        "voice/take.flac",
    ):
        path = ep.home / key
        if path.exists() or path.is_symlink():
            need(path.is_file() and path.resolve() == path, "Use regular local edit and voice files")
            result[key] = digest(path)
    return result


def report(ep, *, direction=None, materials=None, archives=(), movie=None, **read_options):
    """Review whatever exists. Supplied decisions and optional material briefs must match this edit."""
    before = _metadata(ep)
    timed = "edit/captions.json" in before
    need(movie is None or timed, "A movie review needs timed captions")
    story = evidence.build(ep, story=True)
    idx = evidence.build(ep) if timed else story
    need(all(idx["inputs"].get(k) == v for k, v in story["inputs"].items()), "Evidence changed")
    notes_sha = digest(direction) if direction is not None else None
    notes = directions.load(ep, direction) if direction is not None else {}
    clock = pacing.report(ep)
    budget = read_budget.report(ep, **read_options)
    prepared = budget["mode"] == "aligned"
    shots = idx["shots"]
    claims = _claims(
        list(idx["lines"].values()),
        [r["picture"] for r in shots.values()],
        idx["claims"],
        idx["references"],
        len(idx["cards"]) if timed else None,
    )
    result = _base(budget, "timed" if timed else "story", claims, clock["summary"])
    result["inputs"] = idx["inputs"] | before
    result["direction"] = dict(covered=len(notes), missing=[k for k in shots if k not in notes])
    result["boundaries"] = boundaries(
        idx, clock["shots"], budget["lines"], timed=timed, aligned=prepared
    )
    result["archives"] = _archives(ep, idx, archives, budget["lines"])
    result["events"] = edit_events.project_events(ep) if ep.parent else None
    if direction is not None:
        result["inputs"]["direction.json"] = notes_sha
    if materials is not None:
        data = material_check.report(ep, materials)
        result["materials"] = {k: data[k] for k in ("files", "warnings", "input_sha256")}
    if "edit/holds.json" in before:
        if timed and prepared:
            _, _, timing, words = read_budget._aligned(ep, clock["shots"])
            need(timing["words_sha256"] == budget["timing"]["words_sha256"], "Word clock changed")
            result["holds"] = holds.assess(
                ep, catalogue._load(ep.home / "edit/holds.json"), words, titles.load(ep)
            )
        else:
            result["questions"].append(
                "Measure reveal pauses once captions and a reviewed performance are available."
            )
    if movie is not None:
        result["picture"] = checked_picture.snapshot(Path(movie), ep)
        result["stage"] = "checked_picture"
    questions = result["questions"]
    if result["direction"]["missing"]:
        questions.append(
            "Complete the missing shot directions before choosing assets or requesting a render."
        )
    for row in result["archives"]:
        scope = row["context"]
        unclear = {name for card in scope["cards"] for name in card["outside_picture"]}
        unclear.update(x["line"] for x in scope["lines"] if x["outside_picture"])
        if unclear:
            questions.append(
                f"Check {', '.join(sorted(unclear))} over the {row['shot']} archive. "
                "Could the viewer mistake context for something this record proves?"
            )
        if row["decision"] != "use_in_edit":
            questions.append(f"Resolve the archive source for {row['shot']} before using it.")
    if missing := result["boundaries"]["unplaced_lines"]:
        questions.append("Check spoken lines with unresolved boundaries by ear. " + ", ".join(missing))
    for row in result["boundaries"]["changes"]:
        for field in ("caption", "speech"):
            note = row[field]
            if note and needs_review(note):
                questions.append(
                    f"At frame {row['frame']} check the {field} against the new picture in {row['right']}."
                )
    if result["events"] and any(v["status"] != "same" for v in result["events"].values()):
        questions.append(
            "Check source events that moved or fell outside the retained frames. Check new cues in the edit separately."
        )
    if result["picture"]:
        checked_picture.recheck(movie, result["picture"])
    need(
        before == _metadata(ep)
        and evidence.build(ep, story=True) == story
        and (direction is None or digest(direction) == notes_sha),
        "Review inputs changed during inspection",
    )
    return result


def _file(name):
    from .project import ROOT

    need(
        isinstance(name, str) and name.strip() == name and name.endswith(".json"),
        "Use a local JSON path",
    )
    path = ROOT / name
    need(
        not Path(name).is_absolute()
        and ".." not in Path(name).parts
        and path.resolve() == path
        and path.is_relative_to(ROOT)
        and path.is_file(),
        "Use a local file inside this checkout",
    )
    return path


def recipe(path):
    """Group existing review inputs. This file can never select a command, an output, or a master."""
    from .project import NAME

    data = catalogue._load(path)
    need(
        isinstance(data, dict)
        and data.get("schema") == "pika-history-recipe-v1"
        and data.keys() <= set("schema episode variant direction materials archives compare".split()),
        "Check the history recipe schema and fields",
    )
    name = data.get("episode")
    variant = data.get("variant")
    need(
        isinstance(name, str) and name.count("@") <= 1 and all(map(NAME.fullmatch, name.split("@"))),
        "Choose an episode or episode@edit",
    )
    need(
        variant is None or (isinstance(variant, str) and NAME.fullmatch(variant) and "@" not in name),
        "Choose a single episode variant",
    )
    opts = {key: _file(data[key]) for key in ("direction", "materials") if key in data}
    if "archives" in data:
        need(isinstance(data["archives"], list), "Supply an archive list")
        leads = []
        for row in data["archives"]:
            need(
                isinstance(row, dict)
                and row.keys() == {"shot", "report", "id", "decision"}
                and all(isinstance(row[k], str) and row[k].strip() for k in ("shot", "id")),
                "Check the archive entry",
            )
            leads.append((row["shot"], _file(row["report"]), row["id"], _file(row["decision"])))
        opts["archives"] = leads
    if "compare" in data:
        queries = data["compare"]
        need(
            isinstance(queries, list)
            and all(
                isinstance(q, list) and len(q) == 3 and all(isinstance(k, str) and k.strip() for k in q)
                for q in queries
            ),
            "Compare an event, a line and a word",
        )
        opts["compare"] = queries
    return name, variant, opts


def review(ep, *, room=None, **opts):
    """Optional offline HTML room. All media inputs remain read-only."""
    if room is None:
        return report(ep, **opts)
    from .history_room import export

    return export(
        ep, room, lambda: report(ep, **opts), direction=opts.get("direction"), movie=opts.get("movie")
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--brief", type=Path)
    source.add_argument("--episode")
    source.add_argument("--recipe", type=Path)
    parser.add_argument(
        "--room", metavar="NAME", help="Create a new offline review folder inside the episode build"
    )
    parser.add_argument("--variant")
    parser.add_argument("--direction", type=Path)
    parser.add_argument("--materials", type=Path)
    parser.add_argument("--movie", type=Path)
    parser.add_argument(
        "--archive", action="append", nargs=4, metavar=("SHOT", "REPORT", "ID", "DECISION")
    )
    parser.add_argument("--read-seconds", type=float)
    parser.add_argument("--pause-seconds", type=float)
    parser.add_argument("--compare", action="append", nargs=3, metavar=("EVENT", "LINE", "WORD"))
    a = parser.parse_args(argv)
    opts = dict(read_seconds=a.read_seconds, pause_seconds=a.pause_seconds, compare=a.compare or ())
    try:
        if a.brief:
            need(
                not any((a.variant, a.direction, a.materials, a.archive, a.movie, a.room is not None)),
                "Use episode review options only with an episode",
            )
            result = brief(catalogue._load(a.brief), **opts)
        elif a.recipe:
            need(
                not any(
                    x is not None for x in (a.variant, a.direction, a.materials, a.archive, a.compare)
                ),
                "Set the edition, sidecars and comparison words in the recipe",
            )
            name, variant, kwargs = recipe(a.recipe)
            result = review(
                Episode(name, variant=variant),
                room=a.room,
                movie=a.movie,
                read_seconds=a.read_seconds,
                pause_seconds=a.pause_seconds,
                **kwargs,
            )
        else:
            result = review(
                Episode(a.episode, variant=a.variant),
                room=a.room,
                direction=a.direction,
                materials=a.materials,
                archives=a.archive or (),
                movie=a.movie,
                **opts,
            )
        print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))
    except (OSError, ValueError, KeyError, TypeError, RuntimeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
