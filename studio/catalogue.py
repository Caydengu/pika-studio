"""Find archival leads from public catalogue metadata, or replay a local JSON report."""

import argparse
from contextlib import closing
from datetime import datetime, timezone
from http.client import HTTPException, HTTPSConnection
import json
import math
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from time import sleep
from urllib.parse import urlencode

from . import __version__
from .catalogue_sources import CATALOGUES, describe, landing, search_rows
from .project import need

MAX_LEADS = 5
MAX_INPUT = 8 * 1024 * 1024
MAX_RESPONSE = 1024 * 1024
HEADER = {"provider", "media", "query", "retrieved"}
STRINGS = {"id", "url", "title", "date", "creator", "description", "credit"}
LISTS = {"rights", "notes", "warnings"}
STAMP = "%Y-%m-%dT%H:%M:%SZ"


def _plain(value, length=8192):
    return (
        isinstance(value, str)
        and len(value) <= length
        and value.isprintable()
        and value == value.strip()
    )


def _check_request(provider, media, query):
    need(isinstance(provider, str) and provider in CATALOGUES, "Unknown catalogue")
    need(media in ("film", "photograph"), "Choose film or photograph")
    need(provider != "internet_archive" or media == "film", "Search Internet Archive for films only")
    need(
        _plain(query, 200)
        and any(c.isalnum() for c in query)
        and not any(c in query for c in ("//", "@", "=")),
        "Give a short, single-line public search phrase without URLs, addresses or credentials",
    )


def _check_header(data):
    _check_request(data["provider"], data["media"], data["query"])
    stamp = data["retrieved"]
    need(
        _plain(stamp, 20) and datetime.strptime(stamp, STAMP).strftime(STAMP) == stamp, "Use UTC seconds"
    )


def validate_report(data):
    """Validate the exact schema and record identity, without asserting that a claim is true."""
    need(
        isinstance(data, dict)
        and data.keys() == HEADER | {"version", "leads"}
        and type(data["version"]) is int
        and data["version"] == 1,
        "Unknown catalogue report",
    )
    _check_header(data)
    rows = data["leads"]
    need(isinstance(rows, list) and len(rows) <= MAX_LEADS, "Expected up to five leads")
    seen = set()
    for row in rows:
        need(isinstance(row, dict) and row.keys() == STRINGS | LISTS, "Check catalogue fields")
        need(all(_plain(row[key]) for key in STRINGS) and row["title"], "Check plain catalogue text")
        for key in LISTS:
            items = row[key]
            need(
                isinstance(items, list) and len(items) <= 40 and all(_plain(v) and v for v in items),
                f"Check catalogue {key}",
            )
        need(row["url"] == landing(data["provider"], row["id"]), "Catalogue link and ID disagree")
        need(row["id"] not in seen, "Repeated catalogue ID")
        seen.add(row["id"])
    return data


def normalize(capture):
    """Replay a single saved search with its item details, without fetching missing records."""
    need(
        isinstance(capture, dict) and capture.keys() == HEADER | {"search", "details"},
        "Unknown search capture",
    )
    _check_header(capture)
    provider, media = capture["provider"], capture["media"]
    rows = search_rows(provider, media, capture["search"], MAX_LEADS)
    details = capture["details"]
    expected = set() if provider == "commons" else set(rows)
    need(
        isinstance(details, dict) and details.keys() == expected, "Include exactly the matching details"
    )
    leads = [describe(provider, media, key, row, details.get(key)) for key, row in rows.items()]
    header = {k: capture[k] for k in sorted(HEADER)}
    return validate_report(dict(version=1, **header, leads=leads))


def _unique(pairs):
    obj = dict(pairs)
    need(len(obj) == len(pairs), "Duplicate JSON field")
    return obj


def _decode(raw):
    def finite(token):
        value = float(token)
        need(math.isfinite(value), "Non-finite number in catalogue JSON")
        return value

    try:
        return json.loads(
            raw.decode("utf-8"), object_pairs_hook=_unique, parse_constant=finite, parse_float=finite
        )
    except (RecursionError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("Expected complete UTF-8 catalogue JSON") from exc


def _load(path):
    path = Path(path)
    need(path.is_file() and not path.is_symlink(), "Use an ordinary local JSON file")
    with path.open("rb") as stream:
        raw = stream.read(MAX_INPUT + 1)
    need(len(raw) <= MAX_INPUT, "Catalogue input exceeds 8 MiB")
    return _decode(raw)


def read_report(path):
    return validate_report(_load(path))


def _new(path):
    need(
        path.suffix.lower() == ".json" and not path.exists() and not path.is_symlink(),
        "Choose a new JSON file",
    )


def _save(path, data):
    # Publish a complete file without replacing a destination created during the search.
    path.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=path.parent) as folder:
        temp = Path(folder) / "leads"
        temp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        path.hardlink_to(temp)


def _search_path(provider, media, query, limit):
    if provider == "loc":
        path = "/film-and-videos/" if media == "film" else "/photos/"
        params = dict(fo="json", q=query, c=limit, at="results,pagination")
    elif provider == "commons":
        path = "/w/api.php"
        kind = "video" if media == "film" else "bitmap"
        params = dict(
            action="query",
            format="json",
            formatversion=2,
            generator="search",
            gsrnamespace=6,
            gsrsearch=f"{query} filetype:{kind}",
            gsrlimit=limit,
            prop="imageinfo|info",
            iiprop="mediatype|mime|size|timestamp|extmetadata",
            iiextmetadatalanguage="en",
            iiextmetadatafilter="Artist|Attribution|Credit|DateTimeOriginal|ImageDescription|LicenseShortName|"
            "LicenseUrl|UsageTerms|AttributionRequired|Copyrighted|Restrictions|Permission|DeletionReason",
        )
    else:
        path = "/advancedsearch.php"
        params = {
            "q": f"mediatype:movies AND ({query})",
            "fl[]": ["identifier", "mediatype", "date"],
            "rows": limit,
            "output": "json",
        }
    return path + "?" + urlencode(params, doseq=True)


def _request(provider, media, query, limit, agent, key=None):
    # A direct HTTPS connection has no redirect handler, cookie jar, proxy or password lookup.
    host = CATALOGUES[provider][0]
    if key is None:
        path = _search_path(provider, media, query, limit)
    else:
        landing(provider, key)
        need(provider != "commons", "Commons details come with the search")
        path = (
            f"/item/{key}/?fo=json&at=item,resources,traditional_knowledge_labels"
            if provider == "loc"
            else f"/metadata/{key}"
        )
    label = f"; {agent}" if agent else ""
    headers = {
        "Accept": "application/json",
        "User-Agent": f"PikaStudioCatalogueBot/{__version__} (https://github.com/Caydengu/pika-studio{label})",
    }
    with closing(HTTPSConnection(host, timeout=35)) as connection:
        connection.request("GET", path, headers=headers)
        with connection.getresponse() as response:
            if response.status != 200:
                wait = response.getheader("Retry-After", "")
                hint = (
                    f"Wait at least {wait} seconds."
                    if re.fullmatch(r"[0-9]{1,9}", wait)
                    else "Check availability or limits."
                )
                raise ValueError(f"{host} returned HTTP {response.status}. {hint}")
            mime = response.getheader("Content-Type", "").partition(";")[0].strip().lower()
            need(
                mime == "application/json"
                and response.getheader("Content-Encoding", "identity") == "identity",
                f"Expected uncompressed JSON from {host}",
            )
            length = response.getheader("Content-Length")
            if length is not None:
                need(
                    length.isdecimal() and int(length) <= MAX_RESPONSE,
                    "Invalid or oversized metadata response",
                )
            raw = response.read(MAX_RESPONSE + 1)
            need(
                len(raw) <= MAX_RESPONSE and (length is None or len(raw) == int(length)),
                "Oversized or incomplete metadata response",
            )
    return _decode(raw)


def live(provider, media, query, limit=3, agent=None):
    """Make one bounded search plus at most one metadata request for each selected item."""
    _check_request(provider, media, query)
    need(type(limit) is int and 1 <= limit <= MAX_LEADS, "Choose a limit of 1 to 5")
    need(
        agent is None
        or (isinstance(agent, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 ._-]{0,63}", agent)),
        "Use a short model name for the agent",
    )
    search = _request(provider, media, query, limit, agent)
    stamp = datetime.now(timezone.utc).strftime(STAMP)
    rows = search_rows(provider, media, search, limit)
    leads = []
    for key, row in rows.items():
        detail = None
        if provider != "commons":
            sleep(3.5 if provider == "loc" else 1.0)
            detail = _request(provider, media, query, limit, agent, key)
        leads.append(describe(provider, media, key, row, detail))
    return validate_report(
        dict(version=1, media=media, provider=provider, query=query, retrieved=stamp, leads=leads)
    )


def _summary(data):
    print("Catalogue leads only. Identification and rights clearance require editorial review.")
    n = len(data["leads"])
    print(
        f"{data['provider']} · {data['media']} · {data['retrieved']} · {n} {'lead' if n == 1 else 'leads'}"
    )
    print(f"Search · {data['query']}")
    if not n:
        print("No matches for this search. Try another spelling, place or collection.")
    for lead in data["leads"]:
        print(f"{lead['id']} · {lead['title']}")
        print(lead["url"])
        print(f"  Catalogue date · {lead['date'] or 'unknown'}")
        for warning in lead["warnings"]:
            print(f"  {warning}")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--live", action="store_true", help="Send a public search to one catalogue")
    mode.add_argument("--replay", type=Path, help="Read a local report or saved API responses offline")
    parser.add_argument("--provider", choices=tuple(CATALOGUES))
    parser.add_argument("--media", choices=("film", "photograph"))
    parser.add_argument("--query", help="Public search words")
    parser.add_argument(
        "--limit", type=int, help="Maximum results for a live search (1 to 5, default 3)"
    )
    parser.add_argument("--agent", help="Include your model name when an AI agent is making the request")
    parser.add_argument("--out", type=Path, help="New JSON report, required for live searches")
    args = parser.parse_args(argv)
    try:
        if args.out:
            _new(args.out)
        if args.live:
            need(
                args.out and args.provider and args.media and args.query,
                "A live search needs --provider, --media, --query and --out",
            )
            data = live(
                args.provider,
                args.media,
                args.query,
                3 if args.limit is None else args.limit,
                args.agent,
            )
        else:
            need(
                all(v is None for v in (args.provider, args.media, args.query, args.limit, args.agent)),
                "Use search settings only with --live",
            )
            raw = _load(args.replay)
            data = normalize(raw) if isinstance(raw, dict) and "search" in raw else validate_report(raw)
        if args.out:
            _save(args.out, data)
        _summary(data)
    except (OSError, ValueError, HTTPException) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
