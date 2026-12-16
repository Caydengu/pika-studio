# Project Habakkuk · final cut

Open [Habakkuk-Share.mp4](https://github.com/Caydengu/pika-studio/releases/download/habakkuk-v2/Habakkuk-Share.mp4) for a small copy or [Habakkuk-Final.mp4](https://github.com/Caydengu/pika-studio/releases/download/habakkuk-v2/Habakkuk-Final.mp4) for the approved HD film. [Habakkuk-Captions.mp4](https://github.com/Caydengu/pika-studio/releases/download/habakkuk-v2/Habakkuk-Captions.mp4) is the 58.04-second comparison, with the earlier soundtrack and the same caption treatment. The spoken captions are part of the picture. The SRT files are separate copies for editing. Leave the extra subtitle track disabled when viewing an MP4 that already displays the words.

[Release checksums](SHA256SUMS) · [Full review package](https://github.com/Caydengu/pika-studio/releases/download/habakkuk-v2/Habakkuk-Final-review.zip) · [Credits and publication notes](../../../../docs/UPLOAD.md)

## What to watch

| On screen | First cut | Final cut | Reason |
|---|---:|---:|---|
| First aerial view | 2.25 s | 2.25 s | The first spoken word now lands at 0.25 s. |
| From the deck to the ice | 2.67 s | 2.79 s | Let the surf finish the question. |
| Convoy photograph | 1.79 s | 2.67 s | The picture appears before the date. The next phrase starts as we leave the print. |
| Moving convoy | 1.92 s | 2.25 s | Follow the ship until the narration reaches the planes on the chart. |
| Return to the chart | 1.83 s | 2.25 s | Give the explanation of the cost a moment before the return flight. |

The longer cut uses 47 additional frames from the original renders. It preserves the order of every frame used in the first cut. Timing changes come from moving whole phrases within the original pauses and rebuilding the score, ambience and effects. No voiced syllable was stretched. There are 34 caption cues, including a short separate date cue.

The first chart holds until the runway appears. Watch the question about what really floated, then the roof on the lake at 29.17 s. The change of scale should answer the question before the narrator gets to the location. At the end, give the drifting silt nearly a second after the last word.

For future edits, review pictures shorter than one second in context. Aim for 1.5 to 3 seconds for most new subjects, with extra time for geography, reveals and coordinated action. Count a continuous pass across two render files once. The overhead pass joins `long` to `afterspan`. The last underwater shot joins `wreck` to `linger`. In this edit the shortest distinct view lasts 39 frames, or 1.625 seconds.

## Context for the description

The full-size ice carrier was a proposal. The 1943 Patricia Lake experiment was real. The convoy photograph is U.S. Navy image 80-G-2411 from February 1942. The other scenes are 3D illustrations or reconstructions. The narrator is synthetic. Keep this distinction and the [source credits](../../source/NOTES.md) in the description when showing a captions-only edition.

## Rebuild the final film

Use the [source tree at habakkuk-v2](https://github.com/Caydengu/pika-studio/tree/habakkuk-v2) and [set up the studio](../../../../README.md#inspect-a-story-before-rendering-it). Run from the repository root. The supplied take, word timings, edits, sound code and source notes are enough for the first block. The [story record](../../source/NOTES.md) explains the boundaries of the reconstruction.

```sh
ep=habakkuk@breath
out=build/habakkuk/edits/breath
python -m studio --episode "$ep" evidence
python -m studio --episode "$ep" captions
python -m studio --episode "$ep" mix
python -m studio.pacing --episode "$ep"
python -m studio.holds --episode "$ep"
python -m studio.sync_report --episode "$ep"
```

Open `sync.html` in the output folder. Read the questions in [the pilot debrief](../../../../review/PILOT.md) alongside the shots. The five pause checks use the end of the spoken phrase. The 19 source intervals form 18 continuous views. The original pacing count of 17 missed [the camera change](../../edit/camera_cuts.json) at frame 487 inside the specimen shot. Use [the small proof](../../../../README.md#build-the-entire-proof) to try another timing.

### Assemble and check the picture

The first command below renders the required frames if unavailable. It can take hours. Use the same Linux ocean backend and Blender build for a close comparison. The 2160 × 3840 frames are reduced to 1080 × 1920 before grading and captions. The original source labels and scale markers remain in the edit for reference. `--no-graphics` keeps them out of the picture.

```sh
python -m studio.takes --episode "$ep" --scale 200 --render
python -m studio --episode "$ep" cut --scale 200 --crf 14 --no-graphics --output "$out/Habakkuk-Final.mp4"
python -m studio.caption_delivery --episode "$ep" "$out/Habakkuk-Final.mp4"
python -m studio.share --episode "$ep" "$out/Habakkuk-Final.mp4" --out "$out/Habakkuk-Share.mp4"
```

Keep the three JSON files beside the master. The cut receipt identifies the inputs. The technical report covers timing, picture decoding and loudness. The separate picture report compares every decoded frame to a freshly graded source frame plus its scheduled caption. It checks the upper third for unexpected changes and looks for clusters of mismatched pixels across the frame. The stored BT.709 luma plane keeps saturated blue-green water comparable to the original plate. Inspect any flagged frames in context. Review historical accuracy, attribution and pacing separately.

### Reopen the film for editing

The [editable Blender timeline](https://github.com/Caydengu/pika-studio/releases/download/habakkuk-v2/Habakkuk-Final-edit.zip) includes the clean picture and separate captions. Extract the complete folder before opening `Edit.blend`. For [sound alone](https://github.com/Caydengu/pika-studio/releases/download/habakkuk-v2/Habakkuk-Final-sound.zip), use the 60-second master and stems. To build these packages from the frames and mix above, use fresh output names.

```sh
python -m studio --episode "$ep" cut --scale 200 --crf 14 --clean --output "$out/Habakkuk-Final-clean.mp4"
python -m studio --episode "$ep" verify "$out/Habakkuk-Final-clean.mp4" --release clean --check-frames
python -m studio.timeline --episode "$ep" "$out/Habakkuk-Final.mp4" --captions-only --out "$out/Habakkuk-Final-edit.zip"
python -m studio.archive --episode "$ep" --stems --out "$out/Habakkuk-Final-sound.zip"
python -m studio.archive --check "$out/Habakkuk-Final-sound.zip" --current --episode "$ep"
```

The comparison movie uses `habakkuk@feature` and `--no-graphics`. The [first labelled release](https://github.com/Caydengu/pika-studio/releases/tag/habakkuk-v1) remains available with its own 4K picture, timing, labels and sound.
