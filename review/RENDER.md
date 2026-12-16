# How much work does a second cut add?

A few extra seconds of storytelling can cost more than a large change in length. In the Habakkuk film, the long pass above the proposed runway ran out of picture before the question “So what actually floated?” had room to land. Continuing that camera move took 40 new frames. The entire 45-second version uses just **23** pictures outside the 58-second version.

## Three edits, one set of sources

The [measured preview survey](benchmarks/portrait-preview.json) covers the frames shown in the three edits at 540 × 960 and 24 samples. Each row counts only images still needed after the rows above it. The order is an editorial comparison. During production the source film and its revisions came first.

| Cut | Timeline frames | Already used | Additional | Render calls and PNG writes | Additional PNGs |
|---|---:|---:|---:|---:|---:|
| Photo and lake, 58.04 s | 1,393 | 0 | 1,393 | 53 min 40.80 s | 870.2 MiB |
| Short, 45.00 s | 1,080 | 1,057 | 23 | 15.33 s | 14.2 MiB |
| Source, 57.00 s | 1,368 | 1,278 | 90 | 28.54 s | 55.3 MiB |
| **All three** | **3,841** | **2,335** | **1,506** | **54 min 24.67 s** | **939.7 MiB** |

These totals use the [replacement lake surface](TEMPO.md#when-the-boat-looks-too-small). The 39 updated previews took 28.81 seconds in the renderer while it was sharing the GPU. The original take took 7.74 seconds under different load. The difference is useful for the production log, but it cannot isolate the cost of the new shader.

The [capacity command](../docs/CAPACITY.md#price-a-second-length) also ran with the shortest film first and with the source film first. The combined picture count, bytes and time were identical in all three surveys. The counts shift between editions.

- **Feature first.** The six extra ship frames and seventeen chart frames give the short version its own pace. About 98% of the short cut’s pictures already exist.
- **Short first.** The longer story adds 336 frames including a convoy photograph, the continuation of the overflight, a return to the chart and a longer view underwater.
- **Source first.** The short version can use the existing pictures. The feature needs 138 more. This is a useful order when the recording is still changing and the time to record alternate versions is available.

We found 618 previews that had been made before the frame index was in place. SHA-256 comparisons against the saved cuts matched 610 in the photo edit, six more in the short edition and two more in the original source timeline. Both selected editions also matched their runway measurement tracks. After the [approval pass](../docs/FRAME_APPROVAL.md), all 1,506 preview images passed the combined file check with a timing record.

## Full-size pictures

The [4K survey](benchmarks/portrait-4k.json) reread the files and checked their hashes. All 1,506 distinct pictures at 2,160 × 3,840 have timings. These are the 19 camera setups used by the longer cut, including its 43 frames of the historical photograph, plus the extra ranges used in the other two edits.

| Order of use | New frames | Time in render calls and writes | New PNGs |
|---|---:|---:|---:|
| Photo and lake | 1,393 | 10 h 12 min 50.95 s | 11,335.3 MiB |
| 45 seconds | 23 | 4 min 3.56 s | 176.1 MiB |
| Source | 90 | 9 min 27.64 s | 690.5 MiB |
| **All three** | **1,506** | **10 h 26 min 22.16 s** | **12,201.9 MiB** |

The three orders of use agreed to the byte and the millisecond. The 106-frame pass beside the wing alone used just over three hours of that sum. The 128 frames among the pipes took another hour and a half. Those two moves account for 16% of the images and 43% of the time. Give those moves their own motion, edge and light review before scheduling them in full.

The convoy photograph ran through Blender on the CPU while the graphics card handled other shots. The 43 frames took about 53 minutes under that load. An archive insert can save modelling and add evidence. It still deserves a render test. For a later production with no depth changes, try a flat resampling pass first and compare the grain and framing in motion. Lock the photograph to the original framing if the motion creates a false impression of depth.

## What the clock includes

The timing lines come from Blender 4.2.9 LTS on Linux with an RTX 4090 and an i9-13900K. The main 15-shot design used Cycles with OptiX for most of the rehearsals. Several additional scenes, including the continuation of the runway and the sinking model, used the CPU while the GPU worked on full-resolution pictures. Adding those render durations gives a measure of work. Simultaneous jobs overlap in real time. The log matches a frame number and byte count to a render duration. It does not prove which processor handled each individual frame.

No time in the table covers research, modelling, scene compilation, recording, revisions, repeated takes, sound, encoding, delivery or the widescreen study. PNG size excludes ocean caches, packed scenes, audio stems and editing copies. The [Greenwich example](../docs/CAPACITY.md#a-small-example) shows why duration alone is a poor predictor. A short film of desktop objects and a camera moving through cloud cost very different amounts per second.

## What to repeat

1. Block the opening and the final discovery together. Check the item that a viewer should recognize at the end. For this story it was a bend in the cooling pipe.
2. Record the read before spending time on dense cloud and translucent water. Mark the last stressed word, the picture that answers it and the first frame of the next question. Compare them with the [hold checks](../docs/CUES.md#keep-the-answer-behind-the-cut).
3. Let a fast review render expose missing frames. If one shot runs out of time, continue its motion or change the edit. Do not slow all the footage to fit.
4. Use the [ordered survey](../docs/CAPACITY.md#price-a-second-length) after choosing the story. A new voice, caption position or grade often leaves every expensive camera frame untouched. A revised camera path changes the rendering work. Check a shot's start, middle and end at full size before booking the rest.
5. Judge the second version at speed. Budget separately for a redrafted script, recorded read, timed captions, effects, music, finished outputs and a phone screening. A count of reused PNGs alone says nothing about retention.

## What came back from GitHub?

We cloned [the production checkout](https://github.com/Caydengu/pika-studio/tree/488a9da2f6f7c7f753dd5baa48a5cff8266c32a4), extracted its tracked files into an empty folder and installed the frozen environment using the local uv package cache. The test used the same Linux host and tool binaries with no existing project build directory. This tests the delivered sources. It does not establish portability to a different Blender version or operating system.

* **Habakkuk.** Following the [quick start](../README.md#see-five-seconds-in-motion) rebuilt the full 58-second mix, compiled the wave code and rendered all 118 frames of the opening on OptiX at 540 × 960, 24 samples. A repeated render request used all 118 cached frames. The cut contains 236,000 audio samples per channel over the programme interval.
* **Greenwich.** We rendered [the entire desk film](../episodes/greenwich/README.md) on CPU at 324 × 576 and 14 samples. The 384-frame edit passed its technical checks. The production cache at that preview setting held three reference images per camera, so there are twelve direct picture comparisons.
* **Sound.** Both rebuilt mix WAVs matched their production versions byte for byte.

Both image readers agreed on the [rebuild measurements](benchmarks/rebuild.json). Comparing individual red, green and blue values on a scale of 0 to 255 gave a mean absolute difference of 0.0112 in the carrier opening and 0.00012 on the desk. The largest changes were 10 and 2 respectively. None of the compared PNGs matched exactly. The readers worked on the full raster before colour finishing. An embedded metadata warning in one decoder had no effect on the comparison.

For an unchanged delivery use the released movie and check its hash. When rebuilding a shot, compare it visually and make a fresh record of its actual frames. Substituting the old approval because the scene recipe matches would break the [source frame checks](../docs/FRAME_APPROVAL.md). The [smaller viewing copy](../docs/PREVIEW.md) starts from the checked movie and can be made without rerendering the scenes.
