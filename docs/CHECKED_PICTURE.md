# Review a captions-only HD master

Start with the [approved minute](../episodes/habakkuk/edits/breath/README.md). It has 34 speech captions. Its source still contains cues for upper labels and a runway graphic. The finished picture omits them, so a type proof should show 34 holds and no labels.

Keep [Habakkuk-Final.mp4](https://github.com/Caydengu/pika-studio/releases/download/habakkuk-v2/Habakkuk-Final.mp4) with the three files below from the [review ZIP](https://github.com/Caydengu/pika-studio/releases/download/habakkuk-v2/Habakkuk-Final-review.zip). Check the movie and ZIP against the [published SHA-256 values](../episodes/habakkuk/edits/breath/SHA256SUMS) before relying on a copy. Use a trusted copy of the manifest. The reports detect mismatches. Someone who replaces all four files can also rewrite their checksums.

| Sibling | What it establishes |
| --- | --- |
| `Habakkuk-Final.cut.json` | The cut identifies the assembled movie, caption settings, house mix, complete shot ranges, source PNG digests and per-frame approvals. |
| `Habakkuk-Final.checks.json` | The technical check identifies the movie bytes, 1080 × 1920 picture at full size, codecs, frame count, clock and stereo sample count. Its scope stays `technical` and `delivery_verified` stays false. |
| `Habakkuk-Final.picture.json` | The original [picture audit](../studio/caption_delivery.py) compared the graded sources and scheduled lettering against the decode. The saved pass binds the exact movie and cut file. It must identify the same edit and frame count, report upper-third error below 3 and contrast of at least 60, and contain no flags. |

Use the same stem for all four files. A checksum of the JSON bytes includes whitespace. Obtain the matching set if a file is missing or changed. The separate 58.04-second `Habakkuk-Captions.mp4` has no matching picture report in this ZIP. Neither its comparison record nor the clean film’s release checks can fill that gap.

## Make the offline reports

Use the [studio environment](../README.md#inspect-a-story-before-rendering-it) with FFmpeg and FFprobe. Run from the repository root. The following examples assume the four files are already in the edit’s build folder. Use direct paths and a fresh destination. The reports include stills or text, so keep them as private as the material under review.

```sh
edit=habakkuk@breath
folder=build/habakkuk/edits/breath
movie="$folder/Habakkuk-Final.mp4"
review=$(mktemp -d "$folder/review.XXXXXX")
python -m studio.retention "$movie" --out "$review/retention.html"
python -m studio.typeproof --episode "$edit" --movie "$movie" \
  --width 270 --out "$review/type-270.html"
python -m studio.typeproof --episode "$edit" --movie "$movie" \
  --width 360 --out "$review/type-360.html"
python -m studio.glints "$movie" --out "$review/glints/native.html"
```

The [retention map](RETENTION.md) needs the matching edit, parent and captions. The [type proof](TYPEPROOF.md) needs the matching edit, captions, typeface, active caption style and lettering code. Both can use the saved reports without a render cache or local mix. A bare preview without any cut or picture receipt remains an unconfirmed preview.

Where the local caption sheet is available, the map and type proof check the exact number of cues. Tools working solely from the four delivered files can check that the saved count is positive and within the frame count. They cannot reconstruct the original cue list from its hash.

The [native-size light check](GLINTS.md) uses the saved motion boundaries and a fresh decode. The HTML shows the strongest candidate in each section. Its companion JSON records every three-frame comparison and the movie and report digests. Use a new output name for each pair.

On the assembling checkout, add `--require-receipts` to each type proof command. This also checks the current cut inputs, sample budgets, source projections and house mix, including `audio/master.wav`, `audio/master.json` and the inputs identified there. It checks again before publishing the report. This reads the existing assembly without rebuilding it. The [reader](../studio/checked_picture.py) compares saved hashes and counts. Repeating the original pixel audit would require the source frames.

For a comparison with the **earlier labelled release**, keep its movie, cut receipt and release checks together. The [local player](../review/README.md) asks for the movies when opened. The comparison page embeds the matching ranges and movie IDs only.

```sh
earlier=build/habakkuk/edits/feature/masters/Habakkuk/Habakkuk.mp4
python -m studio.compare_edits "$movie" "$earlier" --out "$review/compare.html"
```

If you export notes on the final cut from the player, replace `notes.json` below with that verified review file. The [pin handoff](PINS.md) checks both movies and their receipts again after extracting stills. Only the original image receives a pin. Inspect the match before moving a note to another cut.

```sh
python -m studio.pin_handoff notes.json "$movie" \
  --against "$earlier" --out "$review/notes"
```

Use the [first-look tool](FIRST_LOOK.md) only with two to six openings at the same stage. Its private key includes each picture report digest for captions-only masters. Keep labelled masters and previews in their own tests. Creating a first-look test encodes excerpts and is outside the read-only checks above. Tools requiring a [verified release](DELIVERY.md) still require one of the original release modes.

## What the checks found on Habakkuk

The 60-second master has 1,440 frames at 24 fps. The saved picture audit reports a maximum upper-third mean absolute error of 1.79 at frame 593, a minimum caption contrast of 163 and no flags. The phone strips use a different measurement. Each shows the frame with the smallest local luma gap near the lettering in that hold. Frame numbers below start at zero.

| Caption | 270 px, frame and Δ | 360 px, frame and Δ |
| --- | ---: | ---: |
| 03 · made of ice? | 87 · 142 | 89 · 141 |
| 13 · The plan? | 545 · 144 | 545 · 154 |
| 04 · In 1942, | 169 · 152 | 161 · 160 |

These three rose to the top at both widths. Inspect each strip at its own size, then play the phrase in motion. The score ranks local contrast within a report. [Reading time](../research/audit/MOTION.md#a-reading-test-on-the-final-minute) points to three different cues.

The map has 100 stills and no audience figures until an owner imports a report. In the interval ending at 49%, the still shows `afterspan` at frame 698, displayed as edit frame 699 in the standalone page or F698 in the [history review](HISTORY.md#5-inspect-the-actual-master). That interval also contains `match` and “A 60-foot test model”, which begin two frames after the sampled picture. Check the transition in motion before interpreting a dip.

The player matched 1,393 source frames across 19 runs. For example, the photograph first matches at frame 124 in the final minute and 118 in the labelled release, both at source frame 4. Matching requires the same source revision, shot, recipe, offset and PNG digest. Overlays, sound and encoded pixels can differ. The other 47 frames in the final minute have no counterpart in the older cut.

### Which small changes came back

There are **18 continuous views**. The 19 source clips include two joins in continuing movements at frames 660 and 1424. The switch to a close-up inside `pulp` at 487 adds a camera angle. The light check conservatively splits at all clip boundaries and that internal switch. This gives 20 sections and 1,400 three-frame comparisons. A separate check of the four omitted windows across those two joins gave adjusted scores of 0.133, 0.154, 0 and 0 at frames 659, 660, 1423 and 1424.

I compared the native HD results with the [earlier 4K graphics measurements](https://github.com/Caydengu/pika-studio/releases/download/habakkuk-v1/Habakkuk-Glints.json) after checking each report against its own movie and receipts. Ten of the 20 selected moments matched the same original frame. The five strongest matched in the same order. The scores below belong to the HD decode only. The earlier file used different lettering, timing and resolution.

| Feature visible in the three crops | HD frame | Earlier 4K frame | Shot and one-based source frame | HD score |
| --- | ---: | ---: | --- | ---: |
| Painted stripe passing below the aircraft | 56 | 56 | island 3 | 91.37 |
| Coastline moving out of the chart | 1125 | 1093 | reach 42 | 75.97 |
| Diagonal timber crossing the bottom edge | 838 | 806 | lake 100 | 67.66 |
| End of the model runway passing over the chart | 342 | 310 | gap 181 | 46.46 |
| Highlight moving among the fibres | 533 | 501 | pulp 106 | 35.82 |

**Inspect the motion before changing the material.** At frame 551 the aircraft’s tail passed through the measured 32-pixel square. Comparing the same coordinates gave 96.91. The neighbouring patches matched at offsets (+8, +46) and (−7, −44) pixels. Following that movement reduced the score to zero.

Two of the HD selections had no counterpart in the earlier cut. Frame 179 shows the photograph’s edge just before the next caption enters. Frame 187 shows a bright spot in the water. Review those newly included frames individually. These scores help choose moments to play back. They cannot certify visual quality or safety.

## Recheck the tools

```sh
python -m pytest -q tests/test_checked_picture.py
```

On 16 December 2026 UTC, the 109 receipt tests passed within a 17-module compatibility run of 395 passing tests. The optional Blender round trip stayed off. Repeating the two strict phone proofs, retention map, comparison page and native HTML/JSON pair on the same machine reproduced all six files byte for byte. The MP4 and three original reports kept their SHA-256 values. An additional saved-only 270 px proof differed solely in the sentence describing which inputs were checked.
