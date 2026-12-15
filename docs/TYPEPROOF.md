# Review type on a phone

Use the full captioned MP4 and the checkout that set its lettering. The report embeds one actual decoded PNG strip per speech cue and per upper context hold. Repeated words get separate strips each time they appear.

```sh
python -m studio.typeproof --episode habakkuk \
  --movie build/habakkuk/habakkuk.mp4 --out build/habakkuk-type.html --width 270
```

Open the HTML locally at 100% zoom. Review each section from the top left, then replay those moments at speed. Can you tell a proposal from a reconstruction immediately? Do letters merge with bright sky or ice? Does the shadow hide picture detail? Read the speech once with audio off, then listen for awkward breaks. A second report at `--width 180` tests a smaller display.

## Read the strips

Numbers after # give the original order within each role. The timestamp and zero-based frame identify the smallest measured gap during that hold. The printed hold range includes both endpoints. Exact ties use the earliest frame, then original cue order across holds.

The tool decodes every frame at the requested width. It maps the current studio lettering from the movie resolution onto that same grid. It samples light letter interiors, omitting the gold rule. For each core pixel it subtracts the brightest nearby pixel in a ring outside the strokes. The radius is 0.9% of phone width rounded to the nearest pixel, with a two-pixel minimum. **Δ** is the lower tenth percentile of those differences in approximate Rec.709 display luma on a 0–255 scale. A smaller gap moves the strip earlier in its section. A negative value can indicate brighter surroundings or a misplaced mask.

This is a diagnostic for choosing moments to inspect. It has no pass threshold or WCAG interpretation. A single tiny punctuation mark can escape it. Compression, font rasterization, source scale, phone width and resampling all affect the result. Compare treatments on matching frames, at matching source and phone sizes. For wording, placement and timing checks against a second cut, see [caption parity](CAPTION_CHECK.md).

## Inputs and limits

- Use FFmpeg and FFprobe with a full-length studio MP4. The clock, packet timestamps, dimensions and decoded count must agree with the episode. Width defaults to 270 and must be 160–720 px, no wider than the movie.
- Keep the adjacent `.cut.json` when available. The report shows the movie and receipt SHA-256 values. A missing receipt leaves the plate match unconfirmed. A stale style, edit or renderer can put the masks on the wrong pixels. Treat a flagged report as a crop preview only and recut before ranking.
- Add `--require-receipts` for the current captioned release cut check at 100% or 200%. Run delivery verification separately. Use `--variant` for a named picture variant or `--episode name@edit` for a separate edit. Set `--build-root` to the same build root used for assembly.
- Use direct local paths without symlinks. Save a new HTML file or replace a prior type proof under `build/` or outside the checkout. Separate edits must use their own build directory. Read-only hardlinked movies are supported. The command publishes the report atomically and leaves a prior report untouched on error. It never modifies the edit or movie.

## What changed in Habakkuk

![Four label and caption treatments on the same photographic backgrounds](../review/plates/phone-contrast.jpg)

Each column is 270 pixels wide at full size. The first treatment lost definition against the summer sky. The second adds a soft local shadow. The third, chosen for the edit, increases the label from 55 to 58 at the 1080 design width and narrows the dark halo. The fourth keeps the larger setting with the broadest shadow. A separate 60-pixel trial made “Illustrative cutaway” particularly easy to read, but both reviewers thought it competed with the spoken words. The captions stay at 77 with the last baseline 74.6% down the frame. These matched trials use source plates. Run a fresh decoded report on each delivered file.

The review of the 16-second [Greenwich](../episodes/greenwich/README.md) exercise found the year over the telephone dial at frame 192 and the next line over the pocket watch at frame 246. Both were legible in the actual crops and in samples at half-second intervals. No additional shadow was applied.

## A second check against the moving aircraft

![Three labels on control plates, in four width and contrast combinations](../review/plates/label-phones.png)

The rows use the V5 [screening cut](../review/TEMPO.md#a-second-screen-for-the-cost-of-the-ship). Times at the left give seconds and frames at 24 fps. These are phone-width simulations from graded frames before encoding. Read across each row from 58 pixel type with the earlier shadow to 58 with a deeper shadow, then 62 with the earlier shadow and 62 with a deeper shadow.

Check the third row. Both larger designs touch the tip of the wing. The bow still clears the heading in all four. On the pale sky in row five, deepening the shadow at 58 made the label easier to read without extending the lettering into the aircraft. We chose column two. A further test resizes an all-white background with each label to a scale equivalent to a 270 pixel wide film, checks for separation and confirms that the local shadow fades before the boundary of the compositing tile.

Check a moving object at the closest approach even if a marker attached to the static scene passes. On silent review, watch the two frames on either side of a change of status. On a real phone, play once at normal speed with platform controls present before signing off.
