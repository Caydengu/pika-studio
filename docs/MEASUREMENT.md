# Track a length in the original camera

A length needs two physical endpoints, a little time to read and one number. Let the spoken caption carry that number. A line with square terminal marks can show which distance was meant.

## Declare the anchors

The shot can carry `locators` in Blender world coordinates. The studio assumes one metre per Blender unit for a measurement. Here the endpoints line up with a nominal 600 m span. Both are offset to the side so the line does not hide the runway. Ship and runway lengths have different historical sources.

```json
{
  "locators": {
    "aft": [-75, -300, 15.8],
    "fore": [-75, 300, 15.8]
  }
}
```

Choose on, hold and exclusive exit in the episode's master clock. The pilot uses the cues below at frames 626, 656 and 695. The shot covers frames 584 through 697. Using cue names lets another cut set its own timings.

```json
{
  "measurements": [
    {
      "shot": "long", "a": "aft", "b": "fore", "metres": 600,
      "start": "draw", "full": "span", "end": "clear"
    }
  ]
}
```

The endpoints are fixed in the scene. The outline is a graphic placed on top, so the editor must watch where objects pass in front. The renderer evaluates the live camera at the centre of every shutter and writes normalized image position, camera depth and a SHA-256 of the matching PNG alongside each measured frame. The studio checks the length of the world segment, the frame identity, the camera projection, the reserved space for platform controls, motion between frames and the actual caption ink. A damaged projection triggers a fresh render of the affected frame. Changing only the timing of the graphic leaves the camera images reusable.

## Make the call at phone size

Use `cut --shots long` for the measured version, `cut --shots long --no-graphics` for captions alone and `cut --shots long --clean` for a plate with no added type or graphics. Give them separate output names. Resize the encoded result to phone scale. Ask which distance is being measured before discussing color or style. If the line suggests the wrong object, reframe it or leave it out.

Default delivery stays at the project dimensions when the render scale exceeds 100%. For a double-resolution delivery, render at `--scale 200`, use `cut --scale 200 --native` and check it with `verify FILE --uhd`. This is separate from verifying the 100% master.

## Protect the bow before the line appears

A camera can pass both measurement checks and still run the ship into a heading. The pilot therefore records three extra world-space locators along the bow. The episode's optional `label_clearance` sets a minimum distance from each projected point to the rectangle enclosing the lettering and the short rule. Distances use a fraction of the image width. The measurement checks still use their own two endpoints.

```json
{
  "label_clearance": {
    "long": { "bow": 0.021, "bow_left": 0.021, "bow_right": 0.021 }
  }
}
```

Every graphics-bearing assembly checks every frame of the label hold against the camera projections bound to that frame’s PNG, including the interval before the measurement animation starts. The frame-comparison release check repeats this step. The test uses the design resolution. Inspect smaller exports for rounding, blur and contrast.

A few marked points can protect important corners of a static object. The edge of a moving aircraft, propellers and drifting spray still need a visual pass. The camera and the picture must be evaluated together. If either changes, render the affected shot and repeat the comparison.

## Try three timings with one soundtrack

[Open the finished study](https://github.com/Caydengu/pika-studio/releases/download/habakkuk-v1/Habakkuk-Line.html) in a local browser. It contains ten seconds of the film and works offline. Choose one version. Watch to the end. What did the line measure? How long was the thing that actually floated?

**Line** cues the aircraft just before the drawing begins. Play, press A, B or C and watch how the first few frames change. Pause, reveal the timings and use the arrow keys to inspect the near terminal. Each letter identifies the same treatment while the page is open. The next load shuffles them. No feedback is recorded. For a first impression, give each viewer one version before explaining the alternatives.

To build a study from an existing HD release, keep the editing project, mix, original PNGs, camera projections, approvals and verification reports together. The following command uses the [feature](ALTERNATES.md#the-photo-and-the-lake).

```sh
python -m studio.line_test habakkuk@feature \
  build/habakkuk/edits/feature/masters/Habakkuk/Habakkuk.mp4 \
  --frames 514 752 --delay 6 --out build/line.html
```

Choose a window containing one complete measurement. End on a speech break after the reveal. The second frame number is exclusive. The command rejects partial captions, a changed source, or a window longer than twenty seconds. For other edits use a checked captioned 1080 × 1920 release with the original house mix. The optional delay is measured in frames.

The renderer uses the approved projection at every exposure. It grades each picture once, applies each timing at the release resolution and reduces the three pictures to 576 × 1024 each. The player shows one third of a single 1728 × 1024 movie. Changing letters moves the viewing window, with no jump in sound or time.

The JSON alongside the page records the original film and the embedded movie digests, the source approval digest, every projected endpoint, the opacity and fraction drawn, and the pixel counts that differ before compression. Its order is always original, constant speed, late start. All three share the same audio samples. Lossy compression can make the three pictures differ slightly even outside the draw. The player displays the requested master frame when paused. For an exact check use decoded pictures and the JSON, as browser seeks can be a frame out.

Run `python -m pytest -q tests/test_line_test.py`. With Playwright and an H.264-capable Chrome build, use `PIKA_CHROME=/path/to/chrome python -m pytest -q tests/browser_line.py` for the offline phone and desktop tests.

See [the independent viewing notes](../research/movement/README.md#what-the-timing-test-changed) for the decision and its limits.
