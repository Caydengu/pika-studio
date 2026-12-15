# Put a historical image on screen

A photograph can do something a reconstruction cannot. It can establish that a particular thing looked a particular way on a particular occasion. Write down that sentence before you decide how to frame the picture.

In *Habakkuk* the [photograph](https://commons.wikimedia.org/wiki/File:G2411_troopship_convoy_1942.jpg) establishes that transports left Brooklyn in convoy in February 1942. It offers no view of the proposed ice carrier. It cannot tell us where these vessels lost air cover. The next ship is an illustration, and the moving chart explains the wider problem. The lower caption identifies the convoy the instant the photograph appears. The upper caption ends at the cut to the moving ship.

## Before cutting

1. **Identify the item.** Match the image itself to the holding institution, catalogue number, caption, date, place and creator. Preserve qualified dates. Distinguish the photographer from a later publisher or government agency that copied the print.
2. **Check what you may do with this copy.** Consider the film, trailer, cover, paid promotion, public repository, packed Blender file, music and any people shown. Save the source and use terms with your research. Record any mandatory wording exactly. If a question remains open, keep it as a research lead and make a disclosed illustration.
3. **Inspect the surrounding frames.** Check for a press caption outside the photograph, a later edit, an unidentified location or an unrelated reaction. For moving material mark the beginning and end of the extract on the source clock. Review who appears in it and whether the accompanying audio belongs to the event.
4. **Lay the pictures against the narration.** Play the transition without sound. When the preceding image shows a proposal, a bare label like “Archive” can suggest the next image proves it was built. Identify the subject. With sound on, flag a change of time or place before the viewer has to guess.
5. **Keep the treatment legible.** A camera may move over a physical print. The people and waves inside it should stay where the photographer recorded them. Describe crops, retiming, added sound, colour work and reconstruction. Show original frames and any interpretation separately when a change affects the claim.

## Bring a copy into an episode

The [source ledger](../episodes/habakkuk/source/claims.json) has a worked example. Follow the entry `archives.brooklyn` through `pictures.brooklyn`, `claims.convoy_photo`, `references.brooklyn` and `references.brooklyn_copy`. The [camera scene](../episodes/habakkuk/scenes/print_on_atlas.py) puts a facsimile on paper. Only the unaltered downloaded JPEG is stored as a source.

For an existing episode, add the record to `source/claims.json`. Set the shot kind to `archive`. List the file explicitly in the shot's `inputs` alongside every imported scene helper. Add the `archive` entry to `context_rules` and a matching `editorial_labels` interval over the image. Keep that label on the photograph. Each edit that uses the shot must preserve the source rule.

For a [new brief](START.md), put the same `archives` map at the top level. Name the shot in the brief, add its reference, claim and interpretation, then put the media at its declared path under `assets/` beside the brief. Creation stages a local copy, checks its hash, declares the input and adds an Archive label. Review the wording after creation. The editor supplies the scene and any sound. The importer does not download anything or infer a licence.

| Fields | Contents |
|---|---|
| `reference`, `identifier` | Reference key from the shot's picture claim and the institution's catalogue identifier. Give the reference a public HTTPS page and locator. |
| `file`, `sha256`, `copy` | Ordinary relative path beginning with `assets/`, lowercase SHA-256 of those exact bytes and public HTTPS source for the copy. Keep private download tokens out of the record. |
| `media`, `date`, `subject` | Use `photograph`, `document` or `film`. Include uncertainty in the date and subject. |
| `credit`, `terms`, `basis` | Credit as it should appear, public HTTPS terms page, and the reason the intended use is allowed. |
| `use` | Choose `film_only` for a limited grant or `redistributable` when the original may accompany the film. |
| `treatment` | Describe what you did and what a viewer might otherwise mistake for original evidence. |
| `interval` | Required only for `film`. Give two integer source milliseconds, including the start and excluding the stop. For example `[9200, 12700]` describes a 3.5-second extract. |

A film interval is a declaration. Compare the actual cut against the source. No automatic edit or rights determination occurs. Keep restricted media in `assets/references-raw/`, which Git ignores in this repository. Keep the brief and any private contracts out of public directories. Check staged paths and packed files separately before sharing.

## Check the handoff

```sh
python -m studio.records --episode habakkuk --pickups
python -m studio.records --episode habakkuk --pickups --distribute
python -m studio --episode habakkuk render --shots brooklyn --scale 50 --samples 24
```

The first command checks local bytes, claim links and metadata. The second also refuses a source handoff for a film-only item. To check a finished edit, give its exact `episode@edit` name and omit `--pickups`. The [evidence report](EVIDENCE.md) includes the acquisition, treatment and credit of each image in that edit. The offline programme includes those credits and excludes unused sources. The Blender archive includes a copy of each relevant source record under `Sources/` and checks it when verifying the package.

Keep a rejection log. The [historical notes](../episodes/habakkuk/source/NOTES.md#photographs-drawings-and-research-leads) explain why a different, striking Atlantic photograph and the most useful photographs of the lake experiment remain research references.
