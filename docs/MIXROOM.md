# Listen to the cut in layers

Open **Habakkuk-listen.html** or **Greenwich-listen.html** in a recent desktop browser. Use the downloaded HTML itself. It contains the sound, picture, controls, font and listening questions. Start at low volume. Playback stays local. It works offline in Chrome on the test machine.

## Hear the story once

Play the whole mix before using the controls. With the longer film, choose **The change in scale**, press **Hide picture** and listen once. Where did you end up? On the next pass, show the picture and watch when the expanse of runway becomes a small roof. Does the change in the sound lead you there too soon? Selecting a passage sets its start and stop. **Loop** repeats that span until you stop it. The displayed times are elapsed minutes, seconds and hundredths. The counter below the picture counts frames from zero.

| Question | Try this |
| --- | --- |
| Does the narrator have room to think? | In **The opening question**, solo Voice. Follow the pause after “carrier.” Bring Effects back with a second Solo button. |
| Can you hear the first and last consonants? | In **When ice cracks**, solo Effects. Find the light tap and the louder fracture. Add Voice and replay in mono. |
| What makes the name stick? | In **Two new names**, switch off the music. Say the name of the material and the project back in order. |
| How much work does the score do? | Solo Orchestra, then Motif. The sampled ensemble and the separate musical figure have different roles. Restore the full mix between passes. |
| Does the last shot need more explanation? | Play **The return** once. Listen through the last word and the tail before looping. See whether you remember the earlier pipe. |
| What is the smallest useful test? | In Greenwich, play **The change** with Effects isolated. Describe the mechanism before bringing Voice back. |

Choose one or more **Solo** buttons. **Mute** removes a track, even from the solo group. Soloing a muted track re-enables it. **Restore mix** clears both selections and returns to stereo. With every layer active, the desk plays the actual printed master. With a subset selected, it sums just those layers at their original levels. **Mono** sends the average of left and right to both speakers. A mono check cannot reproduce the frequency response or noise of a real phone.

Click a waveform to seek. The arrows move one frame when focus is outside the position slider. Space plays or pauses outside buttons and sliders. R restarts the selection, L toggles repetition, M toggles mono and H hides the picture. Tap the picture to enlarge it. The tab pauses when hidden.

## Prepare another screening

Start with a [checked HD film](DELIVERY.md) and its two JSON receipts, in a checkout with the original mix and all current stems. The exporter compares the movie and its inputs to the project and checks that the isolated tracks sum back to the master. An updated take, another clock or a cropped excerpt needs a new check.

```sh
python -m studio.mixroom build/greenwich/masters/Greenwich/Greenwich.mp4 \
  --episode greenwich --out build/Greenwich-listen.html
python -m studio.mixroom build/habakkuk/edits/feature/masters/Habakkuk/Habakkuk.mp4 \
  --episode habakkuk@feature --out build/Habakkuk-listen.html
```

For a new production, write `edit/listen.json` next to the caption file. Each row gives a zero-based in frame, exclusive out frame, title and listening question. Check the estimated word boundaries, then listen to both edges for an unfinished word. The [pilot’s passages](../episodes/habakkuk/edits/feature/edit/listen.json) leave short gaps around complete thoughts. The desk adds **Whole film** automatically.

```json
{
  "title": "The crossing",
  "guide": "When did you first hear the shore?",
  "scenes": [
    [12, 126, "First landfall", "What changes when the surf returns?"]
  ]
}
```

The layout supports one to six stereo tracks and up to twelve passages, each at least one second long. Supply a captioned 1080 × 1920, 24 fps film of one to ninety seconds and a 48 kHz stereo mix. Keep headings short. Set an unused output path. The sound alone can take tens of megabytes in a long listening file.

## What the comparison preserves

- The original 24-bit stereo master passes through lossless compression. Each 32-bit float track is rounded to 24 bits. Decodes are checked on export. Both the master and tracks use the same listening trim. The pilot has about 0.81 dB of attenuation, calculated from the highest sum of absolute sample values. This leaves room even when muting an instrument removes cancellation. No gain is added when soloing.
- The Web Audio clock starts all selected tracks together. The loop length is a whole number of 2,000-sample video frames. Five-millisecond edge fades suppress clicks. A short ramp smooths routing changes. The waveforms show stereo peaks per frame on one scale. Browser and hardware latency, volume processing and resampling can affect playback.
- Each frame of the captioned movie is present in a reduced 270 × 480 JPEG picture guide. If a picture is late, playback follows the audio clock. Use the original release to inspect detail, grade, final AAC sound or a precise sync dispute. The hashes in the footer identify the release and WAV files.
- The desk makes no changes to the edit. For a new mix, use the [Blender timeline](TIMELINE.md) or [WAV tracks](NULL_TEST.md). For a new performance, compare [anonymous reads](VOICE.md) and review the [word clock](SYNC.md).

Run `python -m pytest -q tests/test_mixroom.py` for the export checks. With Playwright available, set `PIKA_CHROME` to the Chrome executable and run `python -m pytest -q tests/browser_mixroom.py`. These tests render a controlled stereo signal through the page's Web Audio graph, seek one frame inside a passage and compare the output across two loop boundaries, outside the short fades. They cover the master, isolated voice, isolated effects, mono and silence.

## Reopen a captions-only cut

The listening room accepts the HD master with a passing picture report, technical checks and matching cut receipt. It checks the current edition, captions and locally verified house mix before building the page and checks all inputs again afterwards. A labelled master still uses its usual release check. Changing a mix, a caption, the picture report or the movie makes the prior combination invalid.

```bash
python -m studio.mixroom build/habakkuk/edits/breath/Habakkuk-Final.mp4 \
  --episode habakkuk@breath --out build/habakkuk/edits/breath/Listening.html
```

For a read-only preflight, call `studio.mixroom.inputs(ep, movie)` to verify the stems and picture before exporting a listening page.
