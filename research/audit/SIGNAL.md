# The opening feels fast even though both shots last over two seconds

The first view of the pilot lasts **2.25 s**. The next lasts **2.79 s**. A close pass over the edge of the ice changes the image so much that a simple cut detector reports four extra edits in under half a second. The clean master behaves similarly. The first experiment for a new cut should hold the words and edit points fixed while reducing **camera travel during the reveal**. Extending every shot or removing captions would change the wrong variable.

The 60-second [Sutro reference](https://x.com/sharifshameem/status/2131470229683548483) uses only seven sustained views. Its editor can keep a room on screen long enough for several discoveries. Our [approved minute](../../episodes/habakkuk/edits/breath/README.md) has a spoken argument, a change of evidence, and a comparison between the imagined object and an experiment. We need more views. We can still give each new shape time to register.

## What was measured

I used [the measurement script](signal_study.py) with existing local study copies and the two production masters. The [raw result](signals.json) includes file hashes, dimensions, frame counts, exact transition indices where independently located and candidate peaks. The nine copies contain **24,844 decoded frames**. Every frame contributes to a numerical comparison. The visual studies are samples and the listening notes have their own scope. A complete decode does not imply a person watched each frame or that the encoding is the original upload.

| Copy and evidence | Size | Frames / fps | All pairs · median | 90th percentile | Within a view · median |
|---|---:|---:|---:|---:|---:|
| [Final captions only](../../episodes/habakkuk/edits/breath/SHA256SUMS) | 1080 × 1920 | 1440 / 24 | 14.63 | 49.92 | 13.24 |
| [Clean master](../../episodes/habakkuk/edits/breath/SHA256SUMS) | 1080 × 1920 | 1440 / 24 | 14.63 | 49.82 | 13.15 |
| [Sutro Baths](https://x.com/sharifshameem/status/2131470229683548483) | 1280 × 720 | 1440 / 24 | 11.83 | 33.28 | 11.21 |
| [Kundel early example](https://x.com/dkundel/status/2131522632688291959) | 1280 × 720 | 3120 / 60 | 14.70 | 79.61 | — |
| [Ngo demo and breakdown](https://x.com/kevin_t_ngo/status/2132492085748265166) | 1920 × 1080 | 12000 / 60 | 11.02 | 38.26 | — |
| [Rossark screen demo](https://x.com/rossark0/status/2132202507527135535) | 1280 × 720 | 1800 / 60 | 8.46 | 75.61 | — |
| [Stopslop reel](https://x.com/stopslopai/status/2132502133333242105) | 720 × 900 | 574 / 30 | 8.58 | 28.14 | — |
| [Shared Isagi example](https://x.com/isagi1000x/status/2132426206830088466) | 858 × 720 | 2130 / 30 | 15.88 | 27.87 | — |
| [Kairovth map](https://x.com/Kairovth/status/2132372501351039300) | 1280 × 720 | 900 / 30 | 16.91 | 43.96 | — |

The script checks the packet clock for regular integer frame rates, decodes the first video stream with FFmpeg, and reduces each full frame to 96 × 96 grayscale using area sampling. At every possible starting frame, measure the average absolute change per cell **half a second later**, on a 0–255 scale. The final column excludes pairs crossing a known picture change. Dashes mark copies without independent cut annotations. For the two pilot copies 1,224 of 1,428 pairs are within a view. For Sutro 1,356 of 1,428 are. The first new frame after each Sutro cut is 192, 408, 600, 816, 1008 or 1224, confirmed on the two sides of the changes at 8, 17, 25, 34, 42 and 51 seconds.

These comparisons collapse colour, direction and depth. Global illumination, screen area, aspect ratio, compositing, locked-off graphics and different encodings all affect the numbers. They are unsuitable for ranking beauty, motion smoothness, realism, pace of comprehension, loudness or retention. The Kundel reference repeatedly crosses from dark photographic imagery into white interface space. Its high 90th percentile is not a target exposure change. A fixed promotional panel in the Isagi composite limits how much of the measured picture can change.

## Where the clock was wrong

The earlier review counted 19 source clips minus two continuous joins. It missed the view change **between F486 and F487** inside `pulp`. The [authored camera annotation](../../episodes/habakkuk/edit/camera_cuts.json) and the pictures agree. The shot changes from the outline of the whole specimen to its fibres, while the sentence holds. Frame 487 is local source frame 60. The source, feature, short and selected edits put that event at different output frames. Carry the camera change through each trim.

| Frame span in the final | Duration | Median half-second change | Interpretation |
|---|---:|---:|---|
| 0–53 | 2.250 s | 14.79 | Establish size against the waves. |
| 54–120 | 2.792 s | 30.24 | The moving subject crosses the frame rapidly. Without captions the value is 30.88. |
| 121–184 | 2.667 s | 20.96 | Even a still can move rapidly as a camera crosses a physical mount. |
| 428–486 | 2.458 s | 11.21 | Hold the identity of the block. |
| 487–545 | 2.458 s | 29.58 | A different camera inspects the interior. |
| 546–699 | 6.417 s | 4.22 | The long view spans the source join at 660. Let the size register. |
| 699 → 700 | One edit | — | The long axis survives the change of scale. [Manual screen measurement](../../docs/CUT_SHEET.md). |

This gives **19 clips, two continuous joins, one internal camera change, 17 picture cuts and 18 views**. Twelve views sit in the preferred 1.5–3 second range. The shortest lasts 39 frames or 1.625 seconds. The 16-frame `linger` extension is part of a longer view. It is not a separate flash cut.

Eight caption cards cross at least one picture change. Ten distinct script lines cross on the span of their scheduled captions. Ten cross on the measured first-to-last speech clock. These counts concern different units. The same number of lines does not imply identical timing. The [history report](../../docs/HISTORY.md) gives the exact two-sided measurements for every change.

## Why threshold cuts cannot drive the edit

For this separate diagnostic compare only adjacent frames. Take the strongest local change first and suppress weaker candidates less than ⅛ second away. A match here requires the exact frame. The following results are specific to these copies.

| Threshold | Pilot peaks / matched of 17 | Clean peaks / matched of 17 | Sutro peaks / matched of 6 |
|---:|---:|---:|---:|
| 12 | 33 / 17 | 33 / 17 | 23 / 6 |
| 18 | 21 / 17 | 20 / 16 | 6 / 6 |
| 24 | 16 / 16 | 16 / 16 | 6 / 6 |
| 30 | 15 / 15 | 14 / 14 | 6 / 6 |

The four unmatched pilot peaks at 18 are F80, 85, 88 and 91, from 3.33 to 3.79 seconds. They sit on one continuous pass. The threshold is a diagnostic choice made while inspecting the same material. It is not calibrated on independent films. Use the result to ask which frames deserve attention. Keep the edited clock and verified source camera changes authoritative.

## Reproduce on a local master

```sh
python -m research.audit.signal_study build/habakkuk/edits/breath/Habakkuk-Final.mp4 \
  --cuts 54 121 185 239 370 428 487 546 700 739 852 980 1032 1084 1138 1244 1309
```

The input must be a local, constant-rate file with an even integer fps. Cut numbers start at zero and indicate the first frame of a new view. Omit `--cuts` to leave the view structure unknown. Use a bare `--cuts` only for an independently checked continuous take. The [automated tests](../../tests/test_reference_signal.py) exercise the maths and failure cases without needing any third-party video.
