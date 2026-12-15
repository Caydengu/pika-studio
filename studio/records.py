"""Check the exact archival copy, its source links and the intended use.

These are consistency checks. The editor still has to inspect the item,
identify it, read the licence or permission and approve the actual use.
"""

import argparse
from pathlib import Path
from urllib.parse import urlsplit

from .project import Episode, need, digest

COMMON = {
    "file",
    "sha256",
    "media",
    "reference",
    "copy",
    "identifier",
    "credit",
    "date",
    "subject",
    "basis",
    "terms",
    "use",
    "treatment",
}


def _public_link(value):
    if not isinstance(value, str) or "\\" in value or any(ord(c) < 33 or ord(c) == 127 for c in value):
        return False
    try:
        url = urlsplit(value)
        _ = url.port
    except ValueError:
        return False
    return (
        url.scheme == "https"
        and bool(url.hostname)
        and url.username is None
        and url.password is None
        and not any(ch.isspace() for ch in value)
    )


def media_path(value):
    """Only plain relative asset paths can be imported from a brief."""
    need(
        isinstance(value, str) and value and "\\" not in value and value.isprintable(),
        "Use an ordinary archive path under assets/",
    )
    rel = Path(value)
    need(
        not rel.is_absolute()
        and rel.as_posix() == value
        and len(rel.parts) >= 2
        and rel.parts[0] == "assets"
        and not any(part.startswith(".") or ":" in part for part in rel.parts),
        "Use an ordinary archive path under assets/",
    )
    return rel


def record_for(ep, shot, *, distribute=False):
    """Return the declared record, checking the original before any packaging."""
    source = ep.parent or ep
    rows = source.sources.get("archives", {})
    need(isinstance(rows, dict), "Expected an archives map keyed by shot ID")
    record = rows.get(shot.id)
    if shot.kind != "archive":
        need(shot.id not in rows, f"Archive record on a non-archive shot {shot.id}")
        return None
    need(
        isinstance(record, dict) and COMMON <= record.keys(),
        f"Add the archival source record for {shot.id}",
    )
    need(
        all(isinstance(record[k], str) and record[k].strip() for k in COMMON),
        f"Complete the archival credit, subject, treatment and rights for {shot.id}",
    )
    need(
        all(c in "0123456789abcdef" for c in record["sha256"]) and len(record["sha256"]) == 64,
        "Supply the SHA-256 of the unaltered source copy",
    )
    media = record["media"]
    need(media in {"photograph", "document", "film"}, "Use photograph, document or film")
    if media == "film":
        need(
            set(record) == COMMON | {"interval"}
            and isinstance(record["interval"], list)
            and len(record["interval"]) == 2
            and all(type(x) is int for x in record["interval"])
            and 0 <= record["interval"][0] < record["interval"][1],
            "Give a film interval as [first, stop] in source milliseconds",
        )
    else:
        need(set(record) == COMMON, "Use a source interval only for film")
    need(record["use"] in {"film_only", "redistributable"}, "Specify film_only or redistributable")
    need(
        not distribute or record["use"] == "redistributable",
        f"Permission for {shot.id} does not include source distribution",
    )
    need(
        _public_link(record["copy"]) and _public_link(record["terms"]),
        "Supply public HTTPS copy and terms links",
    )
    ref = record["reference"]
    picture = source.sources.get("pictures", {}).get(shot.id, {})
    claims = source.sources.get("claims", {})
    item = source.sources.get("references", {}).get(ref, {})
    need(
        isinstance(item, dict)
        and isinstance(item.get("locator"), str)
        and item["locator"].strip()
        and isinstance(picture, dict)
        and isinstance(picture.get("claims"), list)
        and _public_link(item.get("url", ""))
        and any(ref in claims.get(k, {}).get("sources", []) for k in picture.get("claims", [])),
        f"Link the holding record to the picture claim for {shot.id}",
    )
    rel = media_path(record["file"])
    path = source.home / rel
    need(
        path.resolve() == path and path.is_file() and rel.as_posix() in ep.take(shot)[0].inputs,
        f"Declare an ordinary episode file in the shot inputs for {shot.id}",
    )
    need(digest(path) == record["sha256"], f"Archive source changed for {shot.id}")
    return record


def audit(ep, *, pickups=False, distribute=False):
    """Inspect active selections, plus optional unused source material."""
    if pickups:
        ep.require_source()
    source = ep.parent or ep
    rows = source.sources.get("archives", {})
    allowed = {
        s["id"] for s in source.data["shots"] + source.data.get("pickups", []) if s["kind"] == "archive"
    }
    for variant in source.data.get("variants", {}).values():
        for s in source.data["shots"]:
            alternative = s | variant.get(s["id"], {})
            if alternative["kind"] == "archive":
                allowed.add(alternative["id"])
    need(isinstance(rows, dict) and rows.keys() <= allowed, "Unknown archive shot in source records")
    shots = ep.shots + (ep.pickups if pickups else [])
    return {s.id: r for s in shots if (r := record_for(ep, s, distribute=distribute)) is not None}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--episode", required=True)
    parser.add_argument("--pickups", action="store_true")
    parser.add_argument("--distribute", action="store_true")
    args = parser.parse_args()
    try:
        ep = Episode(args.episode)
        records = audit(ep, pickups=args.pickups, distribute=args.distribute)
        for k, r in records.items():
            print(f"{k} · {r['date']} · {r['identifier']} · {r['use']}")
            print(r["subject"])
            print(r["credit"])
            print(f"{r['sha256']}  {r['file']}")
        print(
            f"Checked {len(records)} archival copies. Confirm identification and usage terms separately."
        )
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
