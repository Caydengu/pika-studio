# Decide what an archival source can show

Search with the [catalogue](CATALOGUE.md). Open the item and the holding institution’s record, inspect the original, and save the permitted local copy with the [archive record](ARCHIVE.md). A matching title alone does not establish identity. The search can be repeated after the file enters the brief. One item can have multiple copies with different clocks, crops or terms.

## Rehearse the decision offline

The example pairs a short, edited Commons record with the actual pilot photograph. From the checkout, run

```bash
python -m studio.archive_desk --episode habakkuk@breath --shot brooklyn \
  --lead examples/catalogue/brooklyn.json 17867667 --draft build/photo-decision.json
```

Open that **local** file. Only edit `decision` and the four fields in `review`. A draft is incomplete until these contain the editor’s own reasoning. Choose `reject`, `study` or `use_in_edit`. The last choice records an editorial preference. It never changes the source distribution flag or authorizes publication.

| Review field | What to resolve |
|---|---|
| `identity` | Which accession and visible details tie this copy to the intended event? If the pages differ, explain how their identifiers relate or decline to use it. |
| `date` | Distinguish the date depicted, date recorded, catalogue date, digitization and upload. Keep uncertainty in the spoken claim. |
| `scope` | Quote no permission from memory. Record where it applies, the proposed treatment, attribution, distribution and unresolved rights or privacy questions. |
| `changes` | Describe trim, crop, stabilization, new artwork, restored frames and any invented motion or sound. Decide what must be visible or explained in the narration. |

Check it against the same report, holding record, cut and exact local bytes.

```bash
python -m studio.archive_desk --episode habakkuk@breath --shot brooklyn \
  --lead examples/catalogue/brooklyn.json 17867667 --check build/photo-decision.json
```

Add another `--lead REPORT ID` for a different record supporting or challenging the identification. The order does not matter. The review fixes the contents of each normalized JSON report, including its search and retrieval time. It also fixes the brief, active sources, selected shot and local copy. A new search, changed source, updated treatment or retrim needs another review. Keep separate decision files per edition. Report hashes identify the parsed data, not whitespace. They do not authenticate a provider or the reviewer.

## Two checks on existing collections

- The [Commons lead](https://commons.wikimedia.org/w/index.php?curid=17867667) supplies a day. For the **740 × 505** image of the Brooklyn convoy, use the more cautious month and uncertainty in the [Navy record](https://www.history.navy.mil/our-collections/photography/numerical-list-of-images/nara-series/80-g/80-G-00001/80-G-2411.html). A photographed sailing cannot establish that these particular vessels entered a coverage gap. The top 21 scan rows hold a later caption and its edge. Keep the photographic field below them intact as the camera moves. See the [completed example](../examples/catalogue/brooklyn-review.json).
- The [Sutro film](https://www.loc.gov/item/00694313/) has several descriptions of its running time. In the existing [framing study](../examples/sutro/brief.json), transfer `00045665` contains **741** pictures over **30.875 seconds**. The chosen interval `[13042, 29875)` milliseconds uses frames **314–717**, inclusive, for **404** pictures at 24 fps. The selected sample table had zero held or omitted pictures. This describes the digital copy and says nothing about original camera speed. The record remains `film_only`. No film bytes are included in this example.

For moving images, the desk reads actual video presentation times, checks the complete source-shot duration and applies the selected trim. It binds a digest of every selected picture’s timing and reports held, skipped and partial edges. Use the [clip tool](../studio/archive_clip.py) to inspect actual pictures separately. Audio is excluded from the decision. Check provenance, release and synchronization separately before any reuse of the soundtrack.

With no `--live` call, search reports, decisions and proof files stay local. A decision cannot automatically identify an item, resolve a date conflict, certify permission, change an episode or distribute a copy. See [the archive study](../research/audit/ARCHIVES.md) for live query failures and examples with misleading dates.
