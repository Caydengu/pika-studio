"""Translate public catalogue records into unverified leads. No network I/O."""

import re
from html.parser import HTMLParser

from .project import need


CATALOGUES = {
    "loc": (
        "www.loc.gov",
        r"[A-Za-z0-9][A-Za-z0-9._-]*(?:/[A-Za-z0-9][A-Za-z0-9._-]*){0,2}",
        "/item/{}/",
    ),
    "commons": ("commons.wikimedia.org", r"[1-9][0-9]{0,18}", "/w/index.php?curid={}"),
    "internet_archive": ("archive.org", r"[A-Za-z0-9][A-Za-z0-9._-]*", "/details/{}"),
}


def landing(provider, key):
    """Build a public record URL from a bounded ID, never a URL supplied by a result."""
    host, pattern, path = CATALOGUES[provider]
    need(isinstance(key, str) and len(key) <= 200 and re.fullmatch(pattern, key), "Invalid catalogue ID")
    return f"https://{host}" + path.format(key)


def _object(value):
    need(isinstance(value, dict), "Missing or malformed catalogue object")
    return value


def _rows(value):
    need(isinstance(value, list) and all(isinstance(x, dict) for x in value), "Expected catalogue rows")
    return value


def _response(value):
    _object(value)
    if {"error", "errors", "warnings"}.intersection(value):
        error = value.get("error")
        code = error.get("code") if isinstance(error, dict) else None
        label = (
            f" ({code})" if isinstance(code, str) and re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", code) else ""
        )
        raise ValueError(f"Catalogue returned an error or warning{label}")
    return value


def _loc_id(row, media):
    # An item can list both image and video previews, even for a silent film.
    kind = "film, video" if media == "film" else "photo, print, drawing"
    formats = row.get("original_format")
    need(isinstance(formats, list) and kind in formats, "Unexpected Library of Congress record type")
    link = row.get("url")
    prefix = "https://www.loc.gov/item/"
    need(isinstance(link, str) and link.startswith(prefix), "Expected Library of Congress item URL")
    key = link[len(prefix) :].removesuffix("/")
    expected = landing("loc", key)
    need(
        link == expected and row.get("id", link) in (link, link.replace("https:", "http:")),
        "Inconsistent Library of Congress item ID",
    )
    return key


def search_rows(provider, media, raw, limit):
    """Validate a single results page before using any of its IDs for detail requests."""
    _response(raw)
    if provider == "commons":
        need(raw.get("batchcomplete") is True, "Incomplete Commons search")
        if set(raw) == {"batchcomplete"}:
            return {}
        rows = _rows(_response(raw.get("query")).get("pages"))
        for row in rows:
            need(
                type(row.get("index")) is int
                and row["index"] > 0
                and type(row.get("pageid")) is int
                and row.get("ns") == 6
                and "missing" not in row,
                "Expected a ranked Commons file",
            )
        rows = sorted(rows, key=lambda r: r["index"])
        ids = [str(r["pageid"]) for r in rows]
        total = len(rows)
    elif provider == "internet_archive":
        header = _response(raw.get("responseHeader", {}))
        need(
            header.get("status", 0) == 0 and not header.get("partialResults"),
            "Incomplete Archive search",
        )
        response = _response(raw.get("response"))
        rows = _rows(response.get("docs"))
        total = response.get("numFound")
        ids = [row.get("identifier") for row in rows]
        need(all(row.get("mediatype") == "movies" for row in rows), "Expected Archive movies")
    else:
        rows = _rows(raw.get("results"))
        total = _response(raw.get("pagination")).get("of")
        ids = [_loc_id(row, media) for row in rows]
    need(
        type(total) is int and total >= len(rows) and bool(total) == bool(rows),
        "Inconsistent result count",
    )
    need(len(rows) <= limit, "Too many catalogue results")
    for key in ids:
        landing(provider, key)
    need(len(set(ids)) == len(ids), "Repeated catalogue ID")
    return dict(zip(ids, rows, strict=True))


class _Text(HTMLParser):
    """Extract visible words from provider HTML, excluding hidden sort keys and scripts."""

    # Void elements have no closing tag. Starting a hidden span here could swallow
    # a rights exception after an icon or a line break.
    VOID = frozenset("area base br col embed hr img input link meta param source track wbr".split())

    def __init__(self):
        super().__init__()
        self.words = []
        self.skip = None
        self.depth = 0

    def handle_starttag(self, tag, attrs):
        if self.skip:
            if self.skip == tag:
                self.depth += 1
            return
        attrs = dict(attrs)
        style = (attrs.get("style") or "").lower().replace(" ", "")
        if tag in ("script", "style", "template") or "hidden" in attrs or "display:none" in style:
            if tag not in self.VOID:
                self.skip = tag
                self.depth = 1
        elif tag in ("br", "p", "li", "div"):
            self.words.append(" ")

    def handle_endtag(self, tag):
        if self.skip == tag:
            self.depth -= 1
            if self.depth == 0:
                self.skip = None
        elif tag in ("p", "li", "div"):
            self.words.append(" ")

    def handle_data(self, data):
        if not self.skip:
            self.words.append(data)


def _reference(match):
    # Keep useful catalogue and licence references in text. Never carry arbitrary source links,
    # delivery tokens, media paths or the surrounding HTML into a review.
    address = match.group().split("?", 1)[0].split("#", 1)[0]
    if re.fullmatch(
        r"https?://(creativecommons\.org/(licenses|publicdomain)/[a-zA-Z0-9./_-]+"
        r"|rightsstatements\.org/(vocab|page)/[a-zA-Z0-9./_-]+"
        r"|hdl\.loc\.gov/loc\.[a-zA-Z0-9./_-]+|www\.loc\.gov/item/[a-zA-Z0-9./_-]+"
        r"|archive\.org/details/[A-Za-z0-9][A-Za-z0-9._-]{0,199}/?"
        r"|catalog\.archives\.gov/id/[0-9]+)",
        address,
    ):
        return address
    return "[link in record]"


def _text(value):
    if value is None:
        return ""
    if isinstance(value, list):
        need(not any(isinstance(v, list) for v in value), "Unexpected nested metadata field")
        return " · ".join(filter(None, (_text(v) for v in value)))
    need(isinstance(value, (str, int, float)), "Unexpected catalogue metadata field")
    parser = _Text()
    try:
        parser.feed(str(value))
        parser.close()
        need(parser.skip is None, "Unclosed hidden section in catalogue metadata")
    except AssertionError as exc:
        raise ValueError("Malformed HTML in catalogue metadata") from exc
    words = "".join(c if c.isprintable() else " " for c in "".join(parser.words))
    return re.sub(r"(?:[a-zA-Z]{1,16}:)?//\S+", _reference, " ".join(words.split()))


def _title(item):
    value = item.get("title")
    need(isinstance(value, str), "Expected a catalogue title")
    title = _text(value)
    need(title, "Expected a catalogue title")
    return title


def _append(entries, name, value):
    content = _text(value)
    if content:
        entries.append(f"{name} · {content}")


def _flagged(value):
    return value is not None and str(value).strip().lower() not in ("", "0", "no", "false")


def _shape(resource, notes):
    if resource.get("width") and resource.get("height"):
        _append(notes, "Listed dimensions", f"{resource['width']} × {resource['height']}")
    duration = resource.get("duration")
    if duration is not None:
        if isinstance(duration, float):
            duration = format(duration, ".12g")
        _append(notes, "Listed duration", f"{duration} s")


def _loc(key, media, result, detail):
    item = _object(_response(detail).get("item"))
    need(_loc_id(item, media) == key, "Mismatched Library of Congress item")
    nested = _object(item.get("item", {}))
    date = _text(item.get("created_published_date") or nested.get("date") or item.get("date"))
    rights, notes, warnings = [], [], []
    advisory = _text(item.get("rights_advisory"))
    info = _text(item.get("rights_information"))
    if advisory:
        rights.append(f"Item advisory · {advisory}")
    if info and info != advisory:
        rights.append(f"Item information · {info}")
    _append(rights, "Collection notice", item.get("rights"))
    if not (advisory or info):
        warnings.append("No item rights advisory supplied. Review collection exceptions.")
    if _flagged(item.get("access_restricted")) or not _flagged(item.get("display_offsite", True)):
        warnings.append("The Library flags access or offsite display restrictions.")
    if detail.get("traditional_knowledge_labels"):
        warnings.append("Consult the record's Traditional Knowledge labels before any use.")
    if "personal narrative" in item["original_format"]:
        warnings.append("Personal narrative. Check the interview date separately from dates of service.")
    index = _text(item.get("date"))
    if index and index != date:
        notes.append(f"Index date · {index}")
        warnings.append("Check the catalogue date or range against the Library's index date.")
    if _text(result.get("date")) not in (date, index):
        _append(notes, "Search date", result.get("date"))
    for label, field in (
        ("Issued", "created_published"),
        ("Call number", "call_number"),
        ("Digital ID", "digital_id"),
        ("Materials", "materials"),
        ("Notes", "notes"),
    ):
        _append(notes, label, item.get(field))
    resources = _rows(detail.get("resources", item.get("resources", [])))
    if any(_flagged(resource.get("download_restricted")) for resource in resources):
        warnings.append("The Library flags a restricted download.")
    if len(resources) > 4:
        warnings.append(f"Only the first four of {len(resources)} resources are summarized.")
    for resource in resources[:4]:
        _append(notes, "Resource", resource.get("caption"))
        _shape(resource, notes)
    return dict(
        title=_title(item),
        date=date,
        creator=_text(item.get("contributor_names")),
        credit=_text(item.get("credit_line")),
        description=_text(item.get("summary") or item.get("description")),
        rights=rights,
        notes=notes,
        warnings=warnings,
    )


def _commons(key, media, result, detail):
    versions = _rows(result.get("imageinfo"))
    need(
        len(versions) == 1 and "filehidden" not in versions[0],
        "Expected a visible Commons file revision",
    )
    file = versions[0]
    need(
        file.get("mediatype") == ("VIDEO" if media == "film" else "BITMAP"), "Unexpected Commons medium"
    )
    fields = _object(file.get("extmetadata", {}))

    def field(name):
        return _object(fields.get(name, {})).get("value")

    rights, notes = [], []
    warnings = ["Check the file history and holding institution against the Commons description."]
    for name in ("LicenseShortName", "LicenseUrl", "UsageTerms", "Permission"):
        _append(rights, name, field(name))
    if not rights:
        warnings.append("No Commons licence or permission supplied.")
    for name in ("AttributionRequired", "Copyrighted", "Restrictions"):
        _append(rights, name, field(name))
    if field("DeletionReason"):
        warnings.append("Check the deletion discussion before considering this file.")
    attribution = _text(field("Attribution"))
    if attribution:
        _append(notes, "Source", field("Credit"))
    _append(notes, "Description page revision", result.get("lastrevid"))
    _append(notes, "File upload", file.get("timestamp"))
    _append(notes, "File type", file.get("mime"))
    _shape(file, notes)
    return dict(
        title=_title(result),
        date=_text(field("DateTimeOriginal")),
        creator=_text(field("Artist")),
        credit=attribution or _text(field("Credit")),
        description=_text(field("ImageDescription")),
        rights=rights,
        notes=notes,
        warnings=warnings,
    )


def _transfers(detail, notes, warnings):
    files = [
        file
        for file in _rows(detail.get("files", []))
        if not _flagged(file.get("private"))
        and isinstance(file.get("name"), str)
        and re.search(r"\.(mp4|mov|m4v|avi|mpg|mpeg|ogv|mkv|webm)$", file["name"], flags=re.I)
    ]
    files.sort(key=lambda file: file.get("source") != "original")
    if not files:
        warnings.append("No visible video transfer identified in the metadata.")
    if len(files) > 4:
        warnings.append(f"Only four of {len(files)} listed video transfers are summarized.")
    for file in files[:4]:
        length = file.get("length")
        if re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", str(length)):
            length = f"{length} s"
        _append(notes, "Transfer", [file["name"], file.get("source"), file.get("format"), length])


def _archive(key, media, result, detail):
    item = _object(_response(detail).get("metadata"))
    need(item.get("identifier") == key and item.get("mediatype") == "movies", "Mismatched Archive movie")
    rights, notes = [], []
    warnings = [
        "Check the original institution. An uploader's record can describe a different transfer."
    ]
    _append(rights, "Licence URL", item.get("licenseurl"))
    _append(rights, "Rights", item.get("rights"))
    date = _text(item.get("date") or item.get("year"))
    if _text(result.get("date")) != date:
        _append(notes, "Search date", result.get("date"))
    _append(notes, "Published on Internet Archive", item.get("publicdate"))
    if _flagged(item.get("access-restricted-item")) or _flagged(detail.get("is_dark")):
        warnings.append("Archive access may be restricted.")
    else:
        _transfers(detail, notes, warnings)
    return dict(
        title=_title(item),
        date=date,
        creator=_text(item.get("creator")),
        credit=_text(item.get("credit")),
        description=_text(item.get("description")),
        rights=rights,
        notes=notes,
        warnings=warnings,
    )


def describe(provider, media, key, result, detail):
    adapter = {"loc": _loc, "commons": _commons, "internet_archive": _archive}[provider]
    row = adapter(key, media, result, detail)
    if not row["rights"]:
        row["warnings"].append("No rights statement supplied.")
    if not row["date"]:
        row["warnings"].append("No creation date supplied.")
    row["warnings"].append(
        "Check the filming date and exact transfer before timing any extract."
        if media == "film"
        else "Check whether this image is a photograph, drawing or later reproduction."
    )
    return dict(id=key, url=landing(provider, key), **row)
