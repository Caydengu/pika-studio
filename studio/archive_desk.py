"""Compare search leads with the actual picture chosen for one archive shot.

A decision records editorial reasoning. It does not license, fetch or publish media.
"""

import argparse
import json
from pathlib import Path

from PIL import Image

from . import archive_clip, catalogue, evidence
from .project import Episode, digest, fingerprint, need

QUESTIONS = ("identity", "date", "scope", "changes")
CHOICES = ("reject", "study", "use_in_edit")


def _lead(path, key, media):
    data = catalogue.read_report(path)
    need(data["media"] == media, "Catalogue media differs from the local source")
    found = next((r for r in data["leads"] if r["id"] == key), None)
    need(found is not None, f"Lead {key} absent from report")
    return dict(
        provider=data["provider"],
        query=data["query"],
        retrieved=data["retrieved"],
        report_sha256=fingerprint(data),
        **found,
    )


def _inspect(ep, shot, record):
    path = (ep.parent or ep).home / record["file"]
    if record["media"] == "film":
        take, skip = ep.take(shot)
        selection = archive_clip.sample(
            archive_clip.probe(path),
            record["interval"],
            ep.fps,
            count=take.count,
            trim=(skip, skip + shot.count),
        )
        result = {k: v for k, v in selection.items() if k != "frames"}
        result.update(
            audio="excluded",
            selection_sha256=fingerprint(selection["frames"]),
            selected_pictures=len(selection["frames"]),
        )
    else:
        with Image.open(path) as picture:
            need(getattr(picture, "n_frames", 1) == 1, "Use a single still photograph")
            result = dict(dimensions=list(picture.size), format=picture.format)
            picture.verify()
        # Header validation alone accepts truncated JPEG scan data.
        with Image.open(path) as picture:
            picture.load()
    need(digest(path) == record["sha256"], "Archive source changed during review")
    return result


def draft(ep, shot_id, leads):
    """Keep the provider's date, the editor's wording and source clock separate."""
    shot = next((s for s in ep.shots if s.id == shot_id), None)
    need(shot and shot.kind == "archive", "Choose an active archive shot")
    index = evidence.build(ep, story=True)
    entry = index["shots"][shot_id]
    rec = entry["archive"]
    need(rec["media"] in ("film", "photograph"), "Catalogue lookup supports photos and film")
    need(1 <= len(leads) <= 8, "Choose one to eight leads for this source")
    candidates = [_lead(path, key, rec["media"]) for path, key in leads]
    need(len({c["url"] for c in candidates}) == len(candidates), "Remove duplicate catalogue leads")
    candidates.sort(key=lambda row: row["url"])
    return dict(
        schema="pika-archive-desk-v1",
        episode=ep.name,
        variant=ep.variant,
        shot=shot_id,
        inputs=index["inputs"],
        leads=candidates,
        holding=index["references"][rec["reference"]],
        source=rec,
        picture=_inspect(ep, shot, rec),
        interpretation=entry["picture"]["interpretation"],
        decision=None,
        review=dict.fromkeys(QUESTIONS, ""),
    )


def check(ep, shot_id, leads, doc):
    need(isinstance(doc, dict), "Expected an archive review")
    decision = doc.get("decision")
    need(decision in CHOICES, "Record a decision of reject, study or use_in_edit")
    answers = doc.get("review")
    need(
        isinstance(answers, dict) and answers.keys() == set(QUESTIONS),
        "Answer all four review questions",
    )
    for k, v in answers.items():
        need(
            isinstance(v, str) and v == v.strip() and v.isprintable() and 0 < len(v) <= 1500,
            f"Supply a short, plain answer for {k}",
        )
    expected = draft(ep, shot_id, leads) | {"decision": decision, "review": answers}
    need(
        fingerprint(doc) == fingerprint(expected),
        "Evidence or selected copy changed. Review a fresh draft",
    )
    return dict(
        episode=ep.name,
        shot=shot_id,
        decision=decision,
        use=doc["source"]["use"],
        publish=False,
        review_sha256=fingerprint(doc),
    )


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--episode", required=True)
    p.add_argument("--shot", required=True)
    p.add_argument("--lead", action="append", nargs=2, metavar=("REPORT", "ID"), required=True)
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--draft", type=Path)
    mode.add_argument("--check", type=Path)
    args = p.parse_args(argv)
    try:
        ep = Episode(args.episode)
        if args.draft:
            catalogue._new(args.draft)
            catalogue._save(args.draft, draft(ep, args.shot, args.lead))
            print(f"Complete decision and review in {args.draft}. No publication clearance.")
        else:
            data = check(ep, args.shot, args.lead, catalogue._load(args.check))
            print(json.dumps(data, indent=2))
    except (OSError, ValueError, KeyError, Image.DecompressionBombError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
