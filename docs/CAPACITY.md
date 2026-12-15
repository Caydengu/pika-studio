# How long will this film take to render?

Price one pass of the frames you actually want. A slow pipe close-up occurs once in the short. It should carry the cost of its own frames, even if the much cheaper chart has more test images. Start with a frame from both ends and the middle of each shot at the exact final settings.

```sh
python -m studio.capacity --scale 200
python -m studio render --scale 200 --frames bookends
python -m studio.capacity --scale 200 --check
python -m studio.capacity --scale 200 --check --json > build/estimate.json
```

The first command only reads existing data. The render command uses Blender. For a phone proof change all four calls to `--scale 50 --samples 24`. An alternate edit uses the retained frame numbers in the parent, so work already available in the source cache need only be counted once. To inspect a subset, add `--shots long,pipes`. A new build directory can be selected with `--build-root`.

## Read the estimate

| Field | Meaning |
| --- | --- |
| Frames | The available PNGs and total frames requested for the selected edit. Missing or incomplete frames need rendering. |
| Timed | Frames with a valid matching byte count in the render log. Each gets the last complete valid entry for that frame in the current recipe. The log has no cryptographic link to a particular machine or device. |
| Median s and P90 s | The middle and the nearest-rank 90th percentile of those measured frame times. With three observations the latter is the slowest. |
| Left min | Missing frames multiplied by that shot's median. A dash means there is no usable measurement. For the slower scenario the totals use each shot's P90 instead. Neither projection is a completion deadline. |
| PNG MiB | Space in use by the counted PNGs. The projected additional space uses the median file size per shot. Leave room for textures, Blender files, motion caches, delivery copies and intermediate movies. |
| Untimed probes | The local, one-based numbers of any bookend or midpoint frames still needing a usable timing. |

When an unfinished shot has no observations the report withholds a whole-film time estimate. The partial figure covers only the measured shots. A new recipe starts with an empty history. Keep device, machine load and sampling settings consistent when comparing trials. Time includes frame render calls and PNG writes. Add your own allowance for scene construction, loading, queueing, revisions, retakes, animation exports, grading, recording, fact checking and review.

## Counted, indexed, approved

For a quick read the survey checks dimensions and the end of each image as well as any required projection file. Add `--check` to compare indexed assets with their recorded digests. Files with missing entries appear as unindexed. A mismatched indexed frame is set aside for investigation and excluded from usable observations and projections. Unindexed images may still inform cost. The survey does not update or approve anything. Follow the [approval procedure](FRAME_APPROVAL.md) before a release.

## A small example

In one Linux run of [The Woman Who Sold Time](../episodes/greenwich/README.md) on an RTX 4090, the 384 selected 1080 × 1920 frames required 8.35 minutes inside render calls and approximately 872 MiB of PNG storage. The median cost in the opening close-up of the seconds hand was 1.72 seconds per frame. The telephone shot needed 1.03. Check the same four scenes after building with `python -m studio.capacity --episode greenwich --check`. A sea surface, floating spray and wide cast shadows have very different costs. Sample those in their own scene before allocating time.

## Price a second length

A 45-second cut made after a longer film rarely needs another 45 seconds of rendering. Compare all the complete timelines in the order you would make them.

```sh
python -m studio.capacity --episode habakkuk@feature --also habakkuk@short \
  --also habakkuk --scale 200 --check
python -m studio.capacity --episode habakkuk@feature --also habakkuk@short \
  --also habakkuk --scale 50 --samples 24 --check --json > build/portrait-preview.json
```

Use the same build root and source episode for all edits. Each **New** picture is assigned to the first edition that requests it. **Shared** counts later uses of the same local frame, even if the picture has yet to be made. A changed source recipe needs a fresh survey. **Found** and **Timed** show how many of the new pictures have usable files and timing records. The table gives only measured time for those pictures. For an estimate of unfinished work, run the single-edition survey.

Under the table, look for the additional local frame ranges. These numbers are one-based with both ends included. For the two main Habakkuk cuts the second length adds `convoy` frames 2 to 6 and 53, plus `gap` frames 209 to 225. A [trim-aware render](ALTERNATES.md#ask-blender-for-the-frames-that-survive-the-edit) after the first cut can reuse the other pictures. Running a render on the alternate edit still needs the parent scene directory. Keep its existing frame cache.

The JSON includes the full scene recipe hash per addition and the time and storage of the pictures found. An entry without an index cannot be rehashed against a saved record. Read `checked_indexed_files`, `all_indexed` and `all_timed` together. Do not add the durations of whole cuts to estimate a combined job.

Read [the pilot figures](../review/RENDER.md) for an example of when to reuse a camera move, when to reshoot it and where this approach stops saving time.
