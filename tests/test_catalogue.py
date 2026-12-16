"""Catalogue searches stop at a small, unapproved list of source records."""

from io import BytesIO
import json
import subprocess
import sys
from urllib.parse import parse_qs, urlsplit

import pytest

from studio import catalogue


STAMP = "2026-12-16T06:49:40Z"
LOC = "https://www.loc.gov/item/00694313/"


def report():
    return {
        "version": 1,
        "provider": "loc",
        "media": "film",
        "query": "Sutro Baths",
        "retrieved": STAMP,
        "leads": [
            {
                "id": "00694313",
                "url": LOC,
                "title": "Sutro Baths, no. 1",
                "date": "1897",
                "creator": "Blechynden, Frederick, camera",
                "description": "Bathers and a slide in San Francisco.",
                "credit": "",
                "rights": [],
                "notes": ["Digital ID ntscrm.00045665"],
                "warnings": ["No item rights supplied."],
            }
        ],
    }


def test_cli_replays_the_record_and_preserves_its_date_and_warnings(tmp_path):
    before = tmp_path / "leads.json"
    before.write_text(json.dumps(report()))
    out = tmp_path / "copy.json"
    result = subprocess.run(
        [sys.executable, "-m", "studio.catalogue", "--replay", str(before), "--out", str(out)],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    assert json.loads(out.read_bytes()) == report()
    assert "00694313" in result.stdout and "Sutro Baths, no. 1" in result.stdout
    assert LOC in result.stdout and "No item rights supplied." in result.stdout
    assert "clearance" in result.stdout.lower()


@pytest.mark.parametrize(
    "change",
    [
        {"version": True},
        {"provider": "file"},
        {"provider": []},
        {"media": "audio"},
        {"media": []},
        {"provider": "internet_archive", "media": "photograph", "leads": []},
        {"extra": "ignored"},
        {"query": ""},
        {"query": "Sutro\nBaths"},
        {"query": "https://example.org/path?key=hidden"},
        {"query": "x" * 301},
        {"retrieved": "2026-12-15"},
        {"retrieved": "2026-11-31T23:59:59Z"},
        {"retrieved": "2026-12-15T12:00:00-03:00"},
        {"leads": {}},
        {"leads": [False]},
        {"leads": report()["leads"] * 2},
        {
            "leads": [
                dict(report()["leads"][0], id=str(n), url=f"https://www.loc.gov/item/{n}/")
                for n in range(6)
            ]
        },
    ],
)
def test_invalid_report_cannot_enter_review(change):
    with pytest.raises(ValueError):
        catalogue.validate_report(report() | change)


@pytest.mark.parametrize(
    "change",
    [
        {"id": "00694314"},
        {"id": "../x", "url": "https://www.loc.gov/item/../x/"},
        {"id": "00%2f1", "url": "https://www.loc.gov/item/00%2f1/"},
        {"id": 694313},
        {"url": "https://www.loc.gov.evil.example/item/00694313/"},
        {"url": LOC + "?key=private"},
        {"title": "  "},
        {"title": "Line\u202eB"},
        {"credit": "x\nInjected"},
        {"description": {}},
        {"creator": None},
        {"date": 1897},
        {"rights": "free"},
        {"warnings": [True]},
        {"notes": [""]},
        {"notes": ["x" * 10000]},
        {"use": "redistributable"},
        {"file": "assets/a.mp4"},
    ],
)
def test_lead_schema_rejects_bad_links_unsafe_text_and_rights_decisions(change):
    data = report()
    data["leads"][0].update(change)
    with pytest.raises(ValueError):
        catalogue.validate_report(data)


def test_only_ordinary_bounded_json_with_unique_fields(tmp_path):
    path = tmp_path / "a.json"
    path.write_text(json.dumps(report()))
    assert catalogue.read_report(path) == report()
    link = tmp_path / "alias.json"
    link.symlink_to(path)
    with pytest.raises(ValueError):
        catalogue.read_report(link)
    for content in (
        '{"provider":"commons",' + json.dumps(report())[1:],
        '{"ignored":NaN}',
        "[" * 2000 + "]" * 2000,
        " " * (9 * 1024 * 1024) + json.dumps(report()),
    ):
        path.write_text(content)
        with pytest.raises(ValueError):
            catalogue.read_report(path)


def test_replay_does_not_replace_a_file_or_follow_a_symlink(tmp_path):
    path = tmp_path / "old.json"
    path.write_text(json.dumps(report()))
    link = tmp_path / "not-there.json"
    link.symlink_to(tmp_path / "absent.json")
    for bad in (path, link, tmp_path / "mislabelled.mp4"):
        with pytest.raises(SystemExit) as stop:
            catalogue.main(["--replay", str(path), "--out", str(bad)])
        assert stop.value.code == 2
    assert path.read_text() == json.dumps(report())
    assert not link.exists() and link.is_symlink()
    assert not (tmp_path / "mislabelled.mp4").exists()
    out = tmp_path / "fresh" / "leads.json"
    catalogue.main(["--replay", str(path), "--out", str(out)])
    assert catalogue.read_report(out) == report()


def capture(provider, media, search, details=None):
    return dict(
        provider=provider,
        media=media,
        query="Atlantic convoy",
        retrieved=STAMP,
        search=search,
        details={} if details is None else details,
    )


def loc_capture(media="film", key="00694313", **fields):
    url = f"https://www.loc.gov/item/{key}/"
    row = {
        "url": url,
        "id": url.replace("https:", "http:"),
        "date": "1897",
        "original_format": ["film, video" if media == "film" else "photo, print, drawing"],
        "title": "Sutro Baths, no. 1",
        "online_format": ["image", "video"],
    }
    detail = dict(item=row | fields, resources=[])
    return capture("loc", media, {"pagination": {"of": 1}, "results": [row]}, {key: detail})


def test_loc_offline_envelope_preserves_work_and_transfer_and_sanitizes_html(tmp_path):
    raw = loc_capture(
        contributor_names=["Frederick Blechynden, camera", "James H. White, production"],
        digital_id=["https://hdl.loc.gov/loc.mbrsmi/ntscrm.00045665"],
        created_published=["Edison Manufacturing Co., 1897."],
        summary=["A slide &amp; a swimming pool."],
        notes=["Filmed August 22, 1897.", "Duration 24 seconds at 30 fps."],
        rights=["<p>Many films are reusable.</p><p>Restrictions may apply.</p>"],
    )
    raw["details"]["00694313"]["resources"] = [
        {
            "caption": "Digital viewing copy",
            "duration": 30,
            "width": 1440,
            "height": 1080,
            "download_restricted": False,
            "video": "https://example.org/secret.mp4",
            "files": [[{"mimetype": "video/mp4", "url": "https://example.org/secret.mp4"}]],
        }
    ]
    source = tmp_path / "local.json"
    source.write_text(json.dumps(raw))
    out = tmp_path / "results.json"
    catalogue.main(["--replay", str(source), "--out", str(out)])
    result = catalogue.read_report(out)
    assert result == catalogue.normalize(raw)
    assert result["retrieved"] == STAMP and result["media"] == "film"
    (row,) = result["leads"]
    assert row["url"] == LOC and row["id"] == "00694313"
    assert row["creator"].startswith("Frederick Blechynden") and row["credit"] == ""
    assert row["description"] == "A slide & a swimming pool."
    assert all(
        t in " ".join(row["notes"]) for t in ("00045665", "24 seconds", "30 s", "August 22", "1440")
    )
    assert "Restrictions may apply." in " ".join(row["rights"])
    assert "item" in " ".join(row["warnings"]).lower()
    assert "<p>" not in out.read_text() and "secret.mp4" not in out.read_text()
    with pytest.raises(ValueError):
        catalogue.read_report(source)


def test_loc_photograph_prefers_range_to_search_date_and_keeps_copy_advisory():
    data = loc_capture(
        "photograph",
        "2011632977",
        title="Lighthouse",
        date="1980-01-01",
        created_published_date="[between 1980 and 2006]",
        notes=["Press agency original."],
        rights_advisory="Copies may carry restrictions.",
        rights_information="Copies may carry restrictions.",
        rights=["Broad collection statement."],
        access_restricted=True,
        display_offsite=False,
    )
    data["details"]["2011632977"]["traditional_knowledge_labels"] = [{"label": "Seasonal access"}]
    (row,) = catalogue.normalize(data)["leads"]
    assert row["date"] == "[between 1980 and 2006]"
    assert "1980-01-01" in " ".join(row["notes"])
    assert "Press agency" in " ".join(row["notes"])
    rights = " ".join(row["rights"])
    assert rights.count("Copies may carry restrictions.") == 1 and "Broad collection" in rights
    warnings = " ".join(row["warnings"]).lower()
    assert "access" in warnings and "traditional knowledge" in warnings


def test_loc_oral_history_is_not_date_verified_period_film():
    data = loc_capture(
        key="afc2001001.43041",
        title="Oral history collection",
        date="1942",
        materials=["Oral history interview collected 2005-10-07"],
        original_format=["film, video", "personal narrative"],
    )
    (row,) = catalogue.normalize(data)["leads"]
    assert "2005-10-07" in " ".join(row["notes"])
    assert "personal narrative" in " ".join(row["warnings"]).lower()
    assert row["rights"] == [] and "rights" in " ".join(row["warnings"]).lower()


@pytest.mark.parametrize(
    "provider,media,payload",
    [
        ("loc", "film", {"pagination": {"of": 0}, "results": []}),
        ("commons", "film", {"batchcomplete": True}),
        ("internet_archive", "film", {"response": {"numFound": 0, "docs": []}}),
    ],
)
def test_explicit_no_matches(provider, media, payload):
    data = capture(provider, media, payload)
    assert catalogue.normalize(data)["leads"] == []


@pytest.mark.parametrize(
    "provider,payload",
    [
        ("loc", {"results": []}),
        ("loc", {"pagination": {"of": 1}, "results": []}),
        ("loc", {"pagination": {"of": 0}, "results": [], "error": "bad query"}),
        ("commons", {"error": {"code": "cirrussearch-too-busy-error"}, "batchcomplete": True}),
        ("commons", {"warnings": {"query": "ignored"}, "batchcomplete": True}),
        ("commons", {"batchcomplete": True, "query": {}}),
        ("commons", {}),
        ("internet_archive", {"response": {"docs": [], "numFound": 3}}),
        ("internet_archive", {"response": {"docs": [], "numFound": 0}, "responseHeader": {"status": 1}}),
        ("internet_archive", {"error": "invalid query"}),
    ],
)
def test_provider_errors_are_not_empty_results(provider, payload):
    with pytest.raises(ValueError):
        catalogue.normalize(capture(provider, "film", payload))


@pytest.mark.parametrize(
    "change", ["extra", "missing", "swapped", "kind", "link", "missing-title", "metadata"]
)
def test_reject_mixed_search_and_detail(change):
    data = loc_capture()
    item = data["details"]["00694313"]["item"]
    if change == "extra":
        data["details"]["00694314"] = {}
    elif change == "missing":
        data["details"].clear()
    elif change == "swapped":
        item["url"] = LOC.replace("13/", "14/")
    elif change == "kind":
        data["media"] = "photograph"
    elif change == "link":
        data["search"]["results"][0]["url"] = "https://bad.example/item/00694313/"
    elif change == "missing-title":
        item["title"] = ""
    else:
        item["rights_advisory"] = {"unexpected": True}
    with pytest.raises(ValueError):
        catalogue.normalize(data)


def commons_page(key, index, media="VIDEO", **fields):
    info = {
        "mediatype": media,
        "timestamp": "2012-01-01T02:25:36Z",
        "mime": "application/ogg" if media == "VIDEO" else "image/jpeg",
        "extmetadata": {name: {"value": v} for name, v in fields.items()},
        "width": 1440,
        "height": 1080,
    }
    if media == "VIDEO":
        info["duration"] = 16.833
    return dict(pageid=key, title="File:Pool clip", ns=6, index=index, lastrevid=712, imageinfo=[info])


def commons_capture(*pages, media="film"):
    return capture("commons", media, {"batchcomplete": True, "query": {"pages": list(pages)}})


def test_commons_credits_dates_rights_and_video_sort_by_search_position():
    pool = commons_page(
        151042175,
        1,
        ImageDescription="<i>Pool</i><script>alarm()</script> &amp; slide.",
        Artist='<a href="//example.org/?token=secret">James White</a>',
        DateTimeOriginal='circa 1897<div style="display: none;">date QS:P,1897</div>',
        Credit="<b>Library of Congress</b>",
        LicenseShortName="Public domain",
        AttributionRequired="false",
        Restrictions="Additional conditions",
    )
    data = catalogue.normalize(commons_capture(commons_page(80934562, 2), pool))
    first, second = data["leads"]
    assert (
        first["id"] == "151042175"
        and first["url"] == "https://commons.wikimedia.org/w/index.php?curid=151042175"
    )
    assert first["creator"] == "James White" and first["credit"] == "Library of Congress"
    assert first["date"] == "circa 1897" and first["description"] == "Pool & slide."
    assert "secret" not in json.dumps(data)
    notes = " ".join(first["notes"])
    assert all(t in notes for t in ("16.833", "712", "2012-01-01", "application/ogg"))
    assert all(
        t in " ".join(first["rights"]) for t in ("Public domain", "false", "Additional conditions")
    )
    assert second["date"] == "" and second["rights"] == [] and second["warnings"]


def test_commons_bitmap_keeps_specific_licence_and_attribution():
    pic = commons_page(
        78,
        1,
        "BITMAP",
        Attribution="Caption credit",
        LicenseShortName="CC BY 4.0",
        LicenseUrl="https://creativecommons.org/licenses/by/4.0/",
    )
    (row,) = catalogue.normalize(commons_capture(pic, media="photograph"))["leads"]
    assert "Caption credit" in row["credit"]
    assert "https://creativecommons.org/licenses/by/4.0/" in " ".join(row["rights"])


@pytest.mark.parametrize(
    "change", [{"ns": 0}, {"imageinfo": []}, {"pageid": True}, {"index": False}, {"missing": True}]
)
def test_commons_rejects_missing_or_misidentified_pages(change):
    with pytest.raises(ValueError):
        catalogue.normalize(commons_capture(commons_page(5, 1) | change))


def test_commons_wrong_medium_or_repeated_key():
    with pytest.raises(ValueError):
        catalogue.normalize(commons_capture(commons_page(5, 1, "BITMAP")))
    with pytest.raises(ValueError):
        catalogue.normalize(commons_capture(commons_page(5, 1), commons_page(5, 2)))


def archive_capture():
    docs = [
        dict(identifier=key, date="1942-01-01T00:00:00Z", mediatype="movies")
        for key in ("NPC-16081", "428-npc-16081")
    ]
    details = {}
    for doc, length in zip(docs, ["388.56", "413.45"], strict=True):
        name = doc["identifier"]
        details[name] = {
            "metadata": dict(
                doc,
                date="1942",
                title="North Atlantic convoy",
                creator=["Navy"],
                uploader="private@example.org",
                publicdate="2015-03-02",
                description="NARA 80287, transports underway.",
                collection=["wwIIarchive", "fav-someone"],
            ),
            "files": [
                {"source": "original", "name": name + ".mov", "format": "QuickTime", "length": length},
                {"name": "ignore.jpg", "format": "JPEG Thumb"},
            ],
        }
    details["NPC-16081"]["metadata"]["licenseurl"] = "http://creativecommons.org/publicdomain/mark/1.0/"
    return capture("internet_archive", "film", {"response": {"docs": docs, "numFound": 5}}, details)


def test_two_uploads_keep_their_own_transfer_length_and_rights_claims():
    data = catalogue.normalize(archive_capture())
    a, b = data["leads"]
    assert a["url"] == "https://archive.org/details/NPC-16081"
    assert a["date"] == b["date"] == "1942"
    assert a["creator"] == "Navy" and "80287" in a["description"]
    assert "388.56" in " ".join(a["notes"]) and "413.45" in " ".join(b["notes"])
    assert "2015-03-02" in " ".join(a["notes"])
    assert "publicdomain/mark" in " ".join(a["rights"]) and b["rights"] == [] and b["warnings"]
    assert all(t not in json.dumps(data) for t in ("private@", "fav-someone", "ignore.jpg"))


@pytest.mark.parametrize(
    "change",
    [
        {"identifier": "other"},
        {"mediatype": "texts"},
        {"identifier": "../bad"},
    ],
)
def test_archive_detail_must_match_search(change):
    raw = archive_capture()
    raw["details"]["NPC-16081"]["metadata"].update(change)
    with pytest.raises(ValueError):
        catalogue.normalize(raw)


def test_archive_restricted_or_unavailable_details():
    raw = archive_capture()
    detail = raw["details"]["NPC-16081"]
    detail["metadata"]["access-restricted-item"] = "true"
    detail["files"][0]["private"] = "true"
    first = catalogue.normalize(raw)["leads"][0]
    assert "restrict" in " ".join(first["warnings"]).lower()
    assert "388.56" not in json.dumps(first)
    for missing in ([], {"error": "offline"}, {"metadata": {}}, "timeout"):
        raw["details"]["NPC-16081"] = missing
        with pytest.raises(ValueError):
            catalogue.normalize(raw)


class Reply(BytesIO):
    """Only the small response surface used by http.client is simulated."""

    def __init__(self, data, status=200, **headers):
        super().__init__(data if isinstance(data, bytes) else json.dumps(data).encode("utf-8"))
        self.status = status
        self.headers = {"Content-Type": "application/json; charset=utf-8", **headers}

    def getheader(self, key, default=None):
        return self.headers.get(key, default)


@pytest.fixture
def network(monkeypatch):
    replies, calls, delays = [], [], []

    class Stub:
        def __init__(self, host, timeout):
            self.host = host
            assert 0 < timeout <= 45

        def request(self, method, path, headers):
            assert method == "GET" and path.startswith("/") and not path.startswith("//")
            assert headers["Accept"] == "application/json" and "Pika" in headers["User-Agent"]
            assert set(headers) <= {"Accept", "User-Agent", "Accept-Encoding"}
            url = urlsplit(path)
            calls.append((self.host, url.path, parse_qs(url.query), headers["User-Agent"]))

        def getresponse(self):
            response = replies.pop(0)
            if isinstance(response, Exception):
                raise response
            return response

        def close(self):
            pass

    monkeypatch.setattr(catalogue, "HTTPSConnection", Stub)
    monkeypatch.setattr(catalogue, "sleep", delays.append)
    return replies, calls, delays


def live_args(path, provider="loc", media="film"):
    return [
        "--live",
        "--provider",
        provider,
        "--media",
        media,
        "--query",
        "Sutro & Baths",
        "--out",
        str(path),
    ]


@pytest.mark.parametrize("media, route", [("film", "/film-and-videos/"), ("photograph", "/photos/")])
def test_live_loc_only_uses_the_selected_page_and_reconstructed_item_url(
    network, tmp_path, media, route
):
    replies, calls, delays = network
    raw = loc_capture(media)
    raw["search"]["pagination"]["next"] = "https://other.example/secret"
    raw["search"]["results"][0]["resources"] = [{"video": "https://other.example/file.mp4"}]
    replies.extend([Reply(raw["search"]), Reply(raw["details"]["00694313"])])
    out = tmp_path / "new.json"
    catalogue.main(live_args(out, media=media) + ["--limit", "1"])
    data = catalogue.read_report(out)
    assert data["query"] == "Sutro & Baths" and data["leads"][0]["url"] == LOC
    assert all(h == "www.loc.gov" for h, *_ in calls)
    assert [call[1] for call in calls] == [route, "/item/00694313/"]
    q = calls[0][2]
    assert q["fo"] == ["json"] and q["q"] == ["Sutro & Baths"] and q["c"] == ["1"]
    assert "traditional_knowledge_labels" in calls[1][2]["at"][0]
    assert len(delays) == 1 and delays[0] >= 3
    catalogue.main(["--replay", str(out)])
    assert len(calls) == 2


@pytest.mark.parametrize("media,kind", [("film", "video"), ("photograph", "bitmap")])
def test_live_commons_one_read_per_search(network, tmp_path, media, kind):
    replies, calls, delays = network
    replies.append(Reply(commons_capture(commons_page(78, 1, kind.upper()))["search"]))
    out = tmp_path / "commons.json"
    catalogue.main(live_args(out, "commons", media) + ["--limit", "2"])
    assert catalogue.read_report(out)["leads"][0]["id"] == "78"
    ((host, route, q, ua),) = calls
    assert (host, route) == ("commons.wikimedia.org", "/w/api.php")
    assert q["action"] == ["query"] and q["gsrnamespace"] == ["6"] and q["gsrlimit"] == ["2"]
    assert "filetype:" + kind in q["gsrsearch"][0] and "mediatype" in q["iiprop"][0]
    assert "github.com/" in ua and not delays


def test_live_internet_archive_requests_only_search_and_matching_metadata(network, tmp_path):
    replies, calls, delays = network
    raw = archive_capture()
    replies.extend([Reply(raw["search"])] + [Reply(detail) for detail in raw["details"].values()])
    out = tmp_path / "archive.json"
    catalogue.main(live_args(out, "internet_archive") + ["--agent", "Model-1.0"])
    assert len(catalogue.read_report(out)["leads"]) == 2
    assert all(host == "archive.org" and "Model-1.0" in ua for host, _, _, ua in calls)
    assert [c[1] for c in calls] == [
        "/advancedsearch.php",
        "/metadata/NPC-16081",
        "/metadata/428-npc-16081",
    ]
    assert "mediatype:movies" in calls[0][2]["q"][0] and "mediatype" in calls[0][2]["fl[]"]
    assert len(delays) == 2 and min(delays) >= 1


@pytest.mark.parametrize(
    "bad",
    [
        Reply({}, 302, Location="https://archive.org/download/abc/x.mp4"),
        Reply({}, 429),
        Reply({}, 503),
        Reply({}, **{"Content-Type": "video/mp4"}),
        Reply({}, **{"Content-Type": "text/html"}),
        Reply({}, **{"Content-Encoding": "gzip"}),
        Reply({}, **{"Content-Length": "99999999"}),
        Reply({}, **{"Content-Length": "34"}),
        Reply(b"not JSON"),
        Reply(b" " * (2 * 1024 * 1024 + 1)),
        TimeoutError("provider timeout"),
        Reply({"error": "internal"}),
        Reply({"results": []}),
    ],
)
def test_bad_http_or_search_stops_without_partial_output(network, tmp_path, bad):
    replies, calls, _ = network
    replies.append(bad)
    out = tmp_path / "bad.json"
    with pytest.raises(SystemExit) as stopped:
        catalogue.main(live_args(out))
    assert stopped.value.code == 2 and not out.exists() and len(calls) == 1


@pytest.mark.parametrize(
    "key", ["../download", "foo?bar", "file%2Fetc", "www.example.org/a", "media#id"]
)
def test_ids_from_untrusted_results_cannot_change_the_request_path(network, tmp_path, key):
    replies, calls, _ = network
    raw = archive_capture()["search"]
    raw["response"]["docs"][1]["identifier"] = key
    replies.append(Reply(raw))
    out = tmp_path / "bad.json"
    with pytest.raises(SystemExit):
        catalogue.main(live_args(out, "internet_archive"))
    assert len(calls) == 1 and not out.exists()


def test_item_request_failure_is_not_a_shorter_valid_report(network, tmp_path):
    replies, calls, _ = network
    replies.extend([Reply(loc_capture()["search"]), Reply({}, 404)])
    out = tmp_path / "partial.json"
    with pytest.raises(SystemExit):
        catalogue.main(live_args(out))
    assert len(calls) == 2 and not out.exists()


def test_no_network_until_explicit_complete_request_and_new_destination(network, tmp_path):
    _, calls, _ = network
    out = tmp_path / "leads.json"
    args = live_args(out)
    for bad in [
        args[1:],
        ["--liv"] + args[1:],
        args + ["--replay", "local.json"],
        args[:-2],
        args + ["--limit", "0"],
        args + ["--limit", "6"],
        args + ["--query", "https://example.org"],
        args + ["--agent", "header\nbreak"],
        live_args(out, "internet_archive", "photograph"),
    ]:
        with pytest.raises(SystemExit):
            catalogue.main(bad)
    out.write_text("before")
    with pytest.raises(SystemExit):
        catalogue.main(args)
    assert out.read_text() == "before" and not calls


def test_library_keeps_date_precision_and_checks_restrictions_beyond_displayed_copies():
    raw = loc_capture(
        "photograph",
        date="1942-01-01",
        created_published_date="[date unknown]",
        created_published=["1942."],
        rights_advisory="Check &lt;original&gt; source.",
    )
    raw["search"]["results"][0]["date"] = "1942"
    raw["details"]["00694313"]["resources"] = [
        {"caption": f"Plate {i}", "download_restricted": i == 17} for i in range(18)
    ]
    (row,) = catalogue.normalize(raw)["leads"]
    assert row["date"] == "[date unknown]"
    assert "original" in row["rights"][0]
    notes = " ".join(row["notes"])
    assert "1942." in notes and "Index date · 1942-01-01" in notes and "Search date · 1942" in notes
    warnings = " ".join(row["warnings"]).lower()
    assert "restricted download" in warnings and "18" in warnings and "date" in warnings


def test_commons_separates_custom_attribution_from_source_and_collects_permission():
    raw = commons_capture(
        commons_page(
            100,
            1,
            Artist="Author",
            Attribution="<b>Preferred wording</b>",
            Credit="From Museum 1931",
            Permission="Check the donor agreement",
            DeletionReason="Ownership disputed",
        )
    )
    (row,) = catalogue.normalize(raw)["leads"]
    assert row["credit"] == "Preferred wording" and row["creator"] == "Author"
    assert "From Museum 1931" in " ".join(row["notes"])
    assert "donor agreement" in " ".join(row["rights"])
    assert "deletion" in " ".join(row["warnings"]).lower()


def test_commons_restrictions_are_not_a_licence():
    raw = commons_capture(
        commons_page(100, 1, AttributionRequired="false", Restrictions="Check privacy")
    )
    (row,) = catalogue.normalize(raw)["leads"]
    assert "Check privacy" in " ".join(row["rights"])
    assert "licence" in " ".join(row["warnings"]).lower()


def test_commons_requests_both_licence_and_permission_fields(network):
    replies, calls, _ = network
    replies.append(Reply({"batchcomplete": True}))
    catalogue.live("commons", "film", "Sutro")
    fields = calls[0][2]["iiextmetadatafilter"][0].split("|")
    assert {"Permission", "DeletionReason", "Attribution", "Credit", "LicenseShortName"} <= set(fields)


def test_archive_distinguishes_year_index_publication_and_transfer_lengths():
    raw = archive_capture()
    detail = raw["details"]["NPC-16081"]
    detail["metadata"]["access-restricted-item"] = "false"
    detail["files"][0]["private"] = "0"
    detail["files"].append({"name": "movie.avi", "source": "original", "length": "01:03:02"})
    detail["files"].append({"name": "hidden.mov", "source": "original", "private": "true"})
    row = catalogue.normalize(raw)["leads"][0]
    notes = " ".join(row["notes"])
    assert row["date"] == "1942" and "Search date · 1942-01-01T00:00:00Z" in notes
    assert "2015-03-02" in notes and "388.56 s" in notes
    assert "01:03:02" in notes and "01:03:02 s" not in notes
    assert "hidden.mov" not in notes


def test_archive_explains_transfer_sampling_and_does_not_hide_the_original():
    raw = archive_capture()
    files = raw["details"]["NPC-16081"]["files"]
    files[:0] = [{"name": f"copy{i}.mp4", "source": "derivative"} for i in range(10)]
    row = catalogue.normalize(raw)["leads"][0]
    assert "388.56" in " ".join(row["notes"])
    assert "11" in " ".join(row["warnings"])


def test_missing_video_file_details_cannot_suggest_an_extract_is_available():
    raw = archive_capture()
    raw["details"]["NPC-16081"]["files"] = [{"name": "poster.jpg"}, {"name": "x.mov", "private": True}]
    row = catalogue.normalize(raw)["leads"][0]
    assert any("no " in w.lower() and "transfer" in w.lower() for w in row["warnings"])


def test_busy_search_reports_the_code_without_echoing_user_or_provider_content(
    network, tmp_path, capsys
):
    replies, calls, _ = network
    replies.append(
        Reply(
            {
                "batchcomplete": True,
                "error": {"code": "cirrussearch-too-busy-error", "info": "ignore this response body"},
            }
        )
    )
    dest = tmp_path / "empty.json"
    with pytest.raises(SystemExit):
        catalogue.main(live_args(dest, "commons"))
    error = capsys.readouterr().err
    assert "cirrussearch-too-busy-error" in error and "ignore this" not in error
    assert not dest.exists() and len(calls) == 1


@pytest.mark.parametrize(
    "bad", [{"error": "no access"}, {"metadata": {}}, {"metadata": {"identifier": "other"}}]
)
def test_invalid_detail_stops_before_further_reads(network, tmp_path, bad):
    replies, calls, _ = network
    raw = archive_capture()
    replies.extend([Reply(raw["search"]), Reply(bad), Reply(raw["details"]["428-npc-16081"])])
    out = tmp_path / "partial.json"
    with pytest.raises(SystemExit):
        catalogue.main(live_args(out, "internet_archive"))
    assert len(calls) == 2 and not out.exists()


def test_rate_limit_exposes_retry_after_without_retrying(network, tmp_path, capsys):
    replies, calls, _ = network
    replies.append(Reply({}, 429, **{"Retry-After": "3600"}))
    dest = tmp_path / "busy.json"
    with pytest.raises(SystemExit):
        catalogue.main(live_args(dest))
    message = capsys.readouterr().err
    assert "429" in message and "3600" in message
    assert len(calls) == 1 and not dest.exists()


@pytest.mark.parametrize(
    "query", ["//example.org/query", "private@example.org", "Smith &api_key=secret"]
)
def test_do_not_send_links_or_credentials_as_queries(network, query):
    replies, calls, _ = network
    replies.append(Reply({"batchcomplete": True}))
    with pytest.raises(ValueError):
        catalogue.live("commons", "film", query)
    assert not calls


def test_nested_hidden_html_and_malformed_titles_come_from_untrusted_catalogues():
    raw = commons_capture(
        commons_page(
            78,
            1,
            Artist='A.<span style="display: none"><span>sort key</span> hidden</span> Author',
            Credit="Presented by <em>First</em> &amp; <em>Second</em>",
        )
    )
    (row,) = catalogue.normalize(raw)["leads"]
    assert row["creator"] == "A. Author" and row["credit"] == "Presented by First & Second"
    page = raw["search"]["query"]["pages"][0]
    for bad in (False, 7, [["bad"]], "<![invalid]>"):
        page["title"] = bad
        with pytest.raises(ValueError):
            catalogue.normalize(raw)


def test_overflowed_date_never_becomes_an_infinite_date(tmp_path):
    raw = loc_capture()
    raw["details"]["00694313"]["item"]["date"] = "overflow"
    source = tmp_path / "input.json"
    source.write_text(json.dumps(raw).replace('"overflow"', "1e999"))
    with pytest.raises(SystemExit):
        catalogue.main(["--replay", str(source)])


def test_publishing_a_report_does_not_replace_a_file_created_during_the_search(monkeypatch, tmp_path):
    out = tmp_path / "new.json"

    def completed(*args):
        out.write_text("created by somebody else")
        return report()

    monkeypatch.setattr(catalogue, "live", completed)
    with pytest.raises(SystemExit):
        catalogue.main(live_args(out))
    assert out.read_text() == "created by somebody else"
    assert list(tmp_path.iterdir()) == [out]


def test_edited_example_stays_offline_and_preserves_the_disputed_day(network, tmp_path):
    report_path = "examples/catalogue/brooklyn.json"
    out = tmp_path / "brooklyn.json"
    catalogue.main(["--replay", report_path, "--out", str(out)])
    data = catalogue.read_report(out)
    assert not network[1] and data == catalogue.read_report(report_path)
    assert data["provider"] == "commons" and data["media"] == "photograph"
    (row,) = data["leads"]
    assert row["id"] == "17867667" and row["date"] == "1942-02-19"
    assert "80-G-2411" in row["description"] and "1264239178" in " ".join(row["notes"])
    assert "day" in " ".join(row["warnings"]).lower()


def test_cli_calls_dates_catalogue_claims_and_keeps_zero_results_specific(tmp_path, capsys):
    path = tmp_path / "search.json"
    path.write_text(json.dumps(report()))
    catalogue.main(["--replay", str(path)])
    text = capsys.readouterr().out
    assert "1 lead\n" in text and "Search · Sutro Baths" in text
    assert "Catalogue date · 1897" in text
    path.write_text(json.dumps(report() | {"leads": []}))
    catalogue.main(["--replay", str(path)])
    text = capsys.readouterr().out
    assert "0 leads" in text and "this search" in text.lower()


def test_commons_lists_approximate_duration_without_float_noise():
    page = commons_page(151042175, 1)
    page["imageinfo"][0]["duration"] = 16.833000000000002
    (row,) = catalogue.normalize(commons_capture(page))["leads"]
    assert "Listed duration · 16.833 s" in row["notes"]


def test_keep_a_crossed_catalogue_reference_without_following_it(network):
    reels = []
    for index, key, wrong_reel in ((1, 18256305, 2), (2, 19844788, 1)):
        record = f"https://archive.org/details/gov.archives.arc.40149.{wrong_reel}"
        page = commons_page(
            key,
            index,
            Credit=f'<a href="{record}">{record}?token=secret</a>',
            ImageDescription="See https://archive.org/download/other/clip.ogv",
        )
        page["title"] = f"File:Iceland reel {index}.ogv"
        reels.append(page)
    first, second = catalogue.normalize(commons_capture(*reels))["leads"]
    assert first["credit"] == "https://archive.org/details/gov.archives.arc.40149.2"
    assert second["credit"] == "https://archive.org/details/gov.archives.arc.40149.1"
    assert "secret" not in json.dumps([first, second]) and "download" not in first["description"]
    assert not network[1]


def test_library_interview_resource_can_live_inside_the_item_only():
    capture = loc_capture(
        key="afc2001001.43041",
        title="Oral history",
        display_offsite="false",
        resources=[{"caption": "Interview / Recording", "duration": 5377}],
        original_format=["film, video", "personal narrative"],
    )
    del capture["details"]["afc2001001.43041"]["resources"]
    (row,) = catalogue.normalize(capture)["leads"]
    assert "Listed duration · 5377 s" in row["notes"]
    assert "offsite" in " ".join(row["warnings"])


@pytest.mark.parametrize(
    "provider,body",
    [
        (
            "internet_archive",
            {
                "response": {"numFound": 0, "docs": []},
                "responseHeader": {"status": 0, "partialResults": True},
            },
        ),
        ("internet_archive", {"response": {"numFound": 0, "docs": [], "error": "timeout"}}),
        ("commons", {"batchcomplete": True, "query": {"pages": [], "warnings": "unsupported"}}),
        ("loc", {"pagination": {"of": 0, "error": "timeout"}, "results": []}),
    ],
)
def test_nested_search_errors_cannot_become_zero_matches(provider, body):
    with pytest.raises(ValueError):
        catalogue.normalize(capture(provider, "film", body))


@pytest.mark.parametrize(
    "tag", ['<img hidden src="badge">', "<br hidden>", '<input style="display:none">', "<hr hidden/>"]
)
def test_hidden_void_element_keeps_following_exceptions(tag):
    from studio.catalogue_sources import _text

    assert _text(f"Public domain{tag} except soundtrack") == "Public domain except soundtrack"


@pytest.mark.parametrize(
    "bad", ["<span hidden>none", "<script>nothing", '<div style="display:none"><div></div>']
)
def test_incomplete_hidden_sections_cannot_silently_discard_qualifiers(bad):
    from studio.catalogue_sources import _text

    with pytest.raises(ValueError, match="hidden"):
        _text(f"Public domain{bad} except soundtrack")
