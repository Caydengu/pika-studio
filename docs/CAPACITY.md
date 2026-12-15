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
