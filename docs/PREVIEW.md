# A smaller copy for a first viewing

[The final minute for sharing](https://github.com/Caydengu/pika-studio/releases/download/habakkuk-v2/Habakkuk-Share.mp4) is 9,565,559 bytes at 540 × 960. It keeps all 1,440 frames and the burned English captions. The two-pass H.264 encode targets 1,100 kb/s. The AAC audio comes directly from the 48 kHz stereo mix. [Use the captions-only workflow](../episodes/habakkuk/edits/breath/README.md#rebuild-the-final-film) to make another copy.

## Earlier labelled edition

The [14.28 MB preview](https://github.com/Caydengu/pika-studio/releases/download/habakkuk-v1/Habakkuk-preview.mp4) has every shot, label and caption in the 58-second film. The original AAC track travels with it. For publication or a final texture review use the [179.57 MB HD film](https://github.com/Caydengu/pika-studio/releases/download/habakkuk-v1/Habakkuk.mp4) or [4K original](https://github.com/Caydengu/pika-studio/releases/download/habakkuk-v1/Habakkuk-4K.mp4). A preview is a second encode.

## Try it with the finished film

After [setup](../README.md#inspect-a-story-before-rendering-it), put `Habakkuk.mp4` and its [review ZIP](https://github.com/Caydengu/pika-studio/releases/download/habakkuk-v1/Habakkuk-review.zip) in `build/screen`. The two small JSON files tie the frame list and the mix to that exact movie. Keep them beside it. The process needs FFmpeg with libx264, FFprobe and a new destination. You can leave Blender closed.

```sh
unzip -n build/screen/Habakkuk-review.zip Habakkuk.cut.json Habakkuk.checks.json -d build/screen
python -m studio.preview build/screen/Habakkuk.mp4 --out build/screen/preview.mp4 \
  --boost 0 54 1.27 --boost 161 207 1.1 --boost 513 668 1.1
```

This command reproduced the delivered preview byte for byte here. A different encoder build can change the compressed file. The exporter checks the source both before and after encoding. It decodes the result, checks the H.264 timestamps, duration of each stream, dimensions, colour tags and audio format, and compares decoded stereo samples. Read `preview.preview.json` for the hashes. It will keep existing MP4 and JSON files intact.

For a different captioned portrait release at 24 fps and 48 kHz, leave off the boosts and set a smaller width divisible by 18. Try `--width 540 --rate 1020` for the lower data rate in G below. Rate means target video kilobits per second. If a face or a moving water surface has lost detail, use `--boost FIRST STOP WEIGHT`. Frame zero starts the film. STOP is the first frame outside the range. Weights above one and up to two favour that section in the two-pass encode. List ranges in time order without overlap. Check the other shots again. At a fixed target rate they may have less detail.

## Where the difference shows

Compare the caption edge and the wake on the left of the runway around frame 47. Then watch the wheel shapes against the sky around frame 104. Finish at frame 667, just before the abrupt change of scale. For H, the three weighted ranges cover the opening, the merchant ships and the approach to the long pass including its one-frame lead. We judged the wake in motion, the lift of the aircraft wing and the readability of the disclosure as well as the numbers.

The last four columns are mean VMAF against the HD source at each **display width** in pixels. The two decodes use the same scaling filters. A dot means that size was not measured. The [measurement file](../review/benchmarks/mobile.json) includes the lower tail, first 54 frames, float SSIM and audio comparison. Every measurement covered all 1,393 frames. No platform transcode or viewer retention was measured.

| Trial | Encoded width | kb/s | Weighted | MB | 270 | 540 | 720 | 1080 |
|:--|--:|--:|:--|--:|--:|--:|--:|--:|
| A | 540 | 968 | No | 9.45 | 97.78 | 95.77 | · | · |
| B | 540 | 1120 | No | 9.51 | 98.10 | 96.55 | · | · |
| C | 432 | 968 | No | 9.45 | 98.18 | 94.38 | · | · |
| D | 720 | 968 | No | 9.46 | 97.08 | 94.72 | · | · |
| E | 720 | 1640 | No | 14.31 | 98.39 | 97.65 | 96.52 | 89.80 |
| F | 540 | 1020 | Yes | 9.81 | 97.97 | 96.21 | · | · |
| G | 540 | 1020 | No | 9.82 | 98.01 | 96.30 | · | · |
| H | 720 | 1640 | Yes | 14.28 | 98.47 | 97.78 | 96.68 | 89.95 |
| I | 540 | 1640 | No | 14.31 | 98.72 | 98.08 | 94.84 | 86.93 |

A through E use the slow x264 preset, F through I use veryslow. Only B re-encodes the sound, from the studio mix at 176 kb/s. F and G isolate the weighting change. The first shot scores better with the extra bits at 540 pixels, even though the full-film mean falls slightly. E and H change both preset and allocation, so they cannot identify which made the difference.

We chose **H**. I came closest in mean VMAF on the two smallest screens and also had slightly higher average SSIM on all four. H retained more of the fine edge detail at wider playback sizes and scored better there in VMAF. This is a choice for a mixed audience of phones and large screens. Either way, watch the full master before signing off on the light and water.
