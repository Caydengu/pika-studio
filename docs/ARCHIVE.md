# Put a historical image on screen

A photograph can do something a reconstruction cannot. It can establish that a particular thing looked a particular way on a particular occasion. Write down that sentence before you decide how to frame the picture.

In *Habakkuk* the [photograph](https://commons.wikimedia.org/wiki/File:G2411_troopship_convoy_1942.jpg) establishes that transports left Brooklyn in convoy in February 1942. It offers no view of the proposed ice carrier. It cannot tell us where these vessels lost air cover. The next ship is an illustration, and the moving chart explains the wider problem. The earlier labelled edition used an upper caption. The selected [60-second cut](../episodes/habakkuk/edits/breath/README.md) uses speech captions alone. The photograph enters at F121. The date appears at F130. The words “some Atlantic convoys” begin at F180 and continue across the change to the illustrative ship at F185. Check the two images separately when deciding what that sentence proves.

Use the [catalogue](CATALOGUE.md) to find leads, then the [archive desk](ARCHIVE_DESK.md) to compare the exact local copy with each item record.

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

A film interval is a declaration. The [moving-picture check](#trace-a-film-insert) tests it against the supplied file. Compare the finished cut against the source and confirm the right to use it. Keep restricted media in `assets/references-raw/`, which Git ignores in this repository. Keep the brief and any private contracts out of public directories. Check staged paths and packed files separately before sharing.

## Check the handoff

```sh
python -m studio.records --episode habakkuk --pickups
python -m studio.records --episode habakkuk --pickups --distribute
python -m studio --episode habakkuk render --shots brooklyn --scale 50 --samples 24
```

The first command checks local bytes, claim links and metadata. The second also refuses a source handoff for a film-only item. To check a finished edit, give its exact `episode@edit` name and omit `--pickups`. The [evidence report](EVIDENCE.md) includes the acquisition, treatment and credit of each image in that edit. The offline programme includes those credits and excludes unused sources. The Blender archive includes a copy of each relevant source record under `Sources/` and checks it when verifying the package.

Keep a rejection log. The [historical notes](../episodes/habakkuk/source/NOTES.md#photographs-drawings-and-research-leads) explain why a different, striking Atlantic photograph and the most useful photographs of the lake experiment remain research references.

## Trace a film insert

This procedure takes a local viewing copy. It never downloads from a catalogue. Use a progressive, upright video on the first picture track. Review the source at its native aspect ratio and inspect the beginning, end, title cards, original sound and any separate soundtrack permission. Use a short extract for a first test.

For an unregistered file, give the **first and exclusive stop in milliseconds**. This [Sutro Baths example](../research/SUTRO.md) selects only the pool action from one specific transfer.

```sh
python -m studio.archive_clip --file /path/to/00045665.mp4 \
  --interval 13042 29875 --fps 24 --out build/sutro-check
python -m studio.archive_clip --file /path/to/00045665.mp4 --verify build/sutro-check
```

Open `index.html` locally. Compare the full frame with the 9∶16 guides. The shading shows what a vertical crop would remove. The source, thumbnails and output images retain the complete photographed field. Even a crop with sharp lettering and recognizable people can put the apparent cause of a splash outside the screen.

For an archive shot already in your ledger, keep the registered interval and frame rate. The following example assumes an episode named `sutro_review` with the [sample brief](../examples/sutro/brief.json) and the exact file listed there. Copy the brief into a private working folder. Put the MP4 below it at `assets/references-raw/00045665.mp4` before creating the episode.

```sh
python -m studio.start create sutro_review /path/to/private/brief.json
python -m studio.archive_clip --episode sutro_review --shot baths --out build/sutro-logged
```

Each run needs a fresh destination. An `episode@edit` selection preserves the parent's clip clock. The source interval must cover the full original shot at the original playback rate. Shorten it with a trim, or declare a different transfer and describe any speed change. The tool refuses a duration mismatch. A photo and a film are different record types.

### Read the frame map

- `frames.csv` ties every one-based insert frame to its one-based parent shot frame, the one-based source picture and the exact integer video timestamp. Seconds are rational numbers relative to the **first displayed picture**. A file's first video timestamp need not be zero.
- The extractor reads [FFprobe frame records](https://ffmpeg.org/ffprobe.html#Main-options) in display order. It samples halfway through each destination frame up to the exclusive stop. If the midpoint lands on a change, the later picture wins. Runtime rounds to the nearest edit frame, with exact half frames rounded down. The signed difference appears in `tail_adjustment_seconds`. A held source picture may appear several times. Fast arrivals can pass between sample times. The output never invents an intermediate pose.
- The report counts omitted whole pictures separately from tiny overlaps at the in or out point. These are timing comparisons, not an assessment of whether a similar-looking image is a duplicate or an artefact of telecine. A previous transfer may already contain repeated frames.
- `manifest.json` includes the original SHA-256, source time base, sample positions, declared frame range, any retained trim and the reviewed record’s hash. `--verify` compares the saved timing with a fresh probe, checks the report and listed images against their hashes and refuses unexpected pictures. It does not authenticate a catalogue item or re-render the footage.
- To take pictures to an editing application, add `--plates` to a new export. It writes `frames/000001.png` onward at the coded dimensions, with independent files for repeated samples. Conform the sequence to the stated project rate and respect the original pixel aspect ratio. A [second decode](https://ffmpeg.org/ffmpeg.html#Advanced-options) checks the actual [presentation times](https://ffmpeg.org/ffmpeg-filters.html#showinfo) before the pictures are used. There is no added sound, scaling of the output plates, interpolation, mirroring, stabilization or colourization.

These are 8-bit RGB working pictures from an SDR access copy. The local decoder performs the colour conversion. Keep the original, respect its colour tags and compare the grade on the actual waveform. A full PNG window plus the selected sequence need temporary space. Probe time depends on the whole file. For large collections, ask the archive for a short identified access copy. Keep the sheet and all frames under the same restrictions as the source.
