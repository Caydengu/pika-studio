# Find an archival picture

Start with a question a viewer could answer from the picture. Can we see people gathered at the rail of a transport in 1942? A catalogue description can suggest where to look. Confirm the people, place, date and action in the original record and copy before writing the line.

`studio.catalogue` lists up to five leads from one catalogue. It reads metadata only. It has no media downloader, episode writer, licence classifier or publishing step.

## Try a local example

From the repository root, run the following with the studio’s Python environment.

```sh
python -m studio.catalogue --replay examples/catalogue/brooklyn.json
```

[Brooklyn](../examples/catalogue/brooklyn.json) is an **edited example** from a Commons search. It preserves the search time, query, page ID, revision, supplied date, creator, size, upload date and two rights fields. The description is condensed, a link-only source field is blank and the warnings include editorial context. The [file page](https://commons.wikimedia.org/w/index.php?curid=17867667) gives a specific day. The [Navy catalogue](https://www.history.navy.mil/our-collections/photography/numerical-list-of-images/nara-series/80-g/80-G-00001/80-G-2411.html) qualifies that departure. The [film’s description](UPLOAD.md) says February 1942.

To compare the lead with the already registered image in the 60-second edit, create a local draft for the [archive desk](ARCHIVE_DESK.md).

```sh
python -m studio.archive_desk --episode habakkuk@breath --shot brooklyn \
  --lead examples/catalogue/brooklyn.json 17867667 --draft build/research/brooklyn-review.json
```

The desk checks the chosen local copy separately. A search can suggest several plausible sources for the same shot. Describe why they agree or disagree before making the decision.

## Make a live search

Only `--live` sends a request. Use public terms, never private notes, URLs, credentials or personal contact details. Each example is a separate query. Pick one, inspect its report and reuse the saved result.

```sh
python -m studio.catalogue --live --provider loc --media film \
  --query 'Sutro Baths' --limit 2 --out build/research/baths.json

python -m studio.catalogue --live --provider commons --media photograph \
  --query '"G2411 troopship convoy 1942"' --limit 1 --out build/research/convoy.json

python -m studio.catalogue --live --provider internet_archive --media film \
  --query '"North Atlantic Convoy" transports cruisers troops' --limit 2 \
  --out build/research/ships.json
```

When an AI agent makes a live request, include `--agent 'MODEL-NAME'` with the actual model name, following the [Internet Archive guidance](https://archive.org/developers/bots.html). The client identifies Pika Studio, version and project URL. Use letters, digits, spaces, periods, hyphens or underscores for the model. Search terms must be a single printable line of at most 200 characters. The client rejects `//`, `@` and `=`.

| Provider | `--media` | What to inspect in the JSON |
|---|---|---|
| `loc` | `film` or `photograph` | One [search](https://www.loc.gov/apis/json-and-yaml/requests/parameters/) plus [item and resource metadata](https://www.loc.gov/apis/json-and-yaml/responses/item-and-resource/) for each hit. Check the published date or range, index date, material notes, digital ID, item advisory and collection exceptions. Photos can include prints and drawings. Films can include later interviews. |
| `commons` | `film` or `photograph` | One [file-namespace search](https://www.mediawiki.org/wiki/API:Imageinfo) for video or bitmap files. Check the description revision, upload date, source and [template-derived fields](https://www.mediawiki.org/wiki/Extension:CommonsMetadata#Returned_data). The creator, subject and uploader can differ. Check every applicable licence and restriction on the page. |
| `internet_archive` | `film` | One [movie search](https://archive.org/advancedsearch.php) plus [item metadata](https://archive.org/developers/md-read.html) for each hit. Check the supplied date, upload publication date, transfer names, lengths, original/derivative labels, uploader claims and holding number. A file designated original may itself be a later transfer. |

The search takes the first page only. The default limit is three, with a range of one to five. Matching records can change order. Check the entire JSON before choosing an ID. The console shows just the search, titles, links, dates and warnings. The [archive audit](../research/audit/ARCHIVES.md) follows the examples above through the source catalogues.

## Read the report

```sh
python -m studio.catalogue --replay build/research/ships.json
```

Replay never contacts a provider. Add `--out NEW.json` to write another copy. Every output needs a fresh `.json` path. Keep reports private until you have checked any third-party text, names and terms.

A version 1 report has exactly `version`, `provider`, `media`, `query`, `retrieved` and `leads`. The UTC timestamp records receipt of the search, before any detail requests. An empty list means the search returned no matches. Each lead has the following fields.

| Fields | Meaning |
|---|---|
| `id`, `url`, `title` | Provider ID as text, canonical record link and catalogue title. Preserve leading zeroes. Use the institution’s own accession number when registering the item. |
| `date`, `creator`, `description`, `credit` | Catalogue text. An empty string means unavailable. A Commons custom attribution takes precedence over the source field. The fallback can be only a source. A Library credit can appear inside its collection notice. Confirm the required wording manually. |
| `rights` | Provider statements or conditions, including exceptions. An empty list means no statement was captured. Even a public-domain label needs verification for the intended use and territory. |
| `notes` | Separate dates, identifiers and technical clues. The summary shows up to four Library resources or four recognized visible movie transfers, prioritizing Internet Archive files marked original. Treat displayed durations as clues for finding a copy. |
| `warnings` | Checks prompted by this record. Other issues can remain, including identification, consent, donor terms, cultural restrictions, music and later edits. |

The adapter turns HTML into plain text, collapses whitespace and replaces many links with `[link in record]`. Consult the record for exact language, links and credits. Replayed JSON is untrusted input. Schema validation checks shape, canonical link and ID consistency. It cannot prove the origin or completeness of a local edit. Keep the original report alongside any edited explanation.

For an existing permitted capture of public JSON, `--replay` can also normalize a single page offline. Supply exactly `provider`, `media`, `query`, `retrieved`, `search` and `details`. Put the original search response object in `search`. For the Library and Internet Archive, `details` maps each matching ID to its full item response. For Commons, include `imageinfo` in the search and use `{}` for `details`. Missing, extra or mismatched records stop the conversion. The [offline tests](../tests/test_catalogue.py) include small examples. Live mode saves only the normalized report.

## Limits and errors

- Requests use direct HTTPS GETs to the three named hosts. The client reads no credentials and follows no redirects, result links, pagination or media URLs. It accepts uncompressed JSON up to 1 MiB per response, with a 35-second socket timeout. Local input must be an ordinary UTF-8 JSON file up to 8 MiB.
- The client waits 3.5 seconds before each Library detail request and one second before each Internet Archive detail request. Multiple processes do not share a rate counter. Run one search at a time. Respect [Library limits](https://www.loc.gov/apis/json-and-yaml/working-within-limits/) and [Wikimedia’s request policy](https://foundation.wikimedia.org/wiki/Policy:Wikimedia_Foundation_User-Agent_Policy).
- A busy service, rate limit, CAPTCHA, malformed page, unsupported response or failed detail request stops the run. No automatic retry or partial report follows. Wait for service recovery or the supplied retry interval. An error leaves the search unresolved.

After screening the full source, follow the [archive guide](ARCHIVE.md) to register the file hash, holding record, rights basis and treatment. Measure any moving extract on that exact copy. The same holding number can lead to different running times.
