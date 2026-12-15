# Check burned captions after encoding

Make two full-length cuts from the same frames at the same size and quality. Leave the labels, measurement overlays and mix in both. Turn off the subtitles in the second cut with `--graphics-only`. Keep the caption file, font and renderer used for the first cut available in this checkout.

```sh
python -m studio.caption_parity captioned.mp4 graphics-only.mp4 \
  --episode habakkuk --out report.json
```

For another version of the picture, pass the same `--variant` name used for both edits. The JSON identifies the episode and variant selected for the comparison.

The Python call `studio.caption_parity.check(ep, captioned, graphics_only)` returns the same report as a dictionary. Both proofs and masters work without release receipts. Use the two SHA-256 values to identify the files checked. Run the delivery and audio checks separately.

## Read the result

- **pass** returns exit code 0. All decoded frames meet the pixel checks. Play the weakest contrast moments on a phone before approval.
- **fail** returns 1. Look up each number in `failure_frames` in the zero-based `frames` array. Check the two cuts side by side at that frame and one frame either side. A mismatch in the underlying picture can also cause a failure.
- **review** returns 1. In `review_frames`, neither the lettering nor its shadow provided enough evidence to establish parity. These frames remain listed even when a failure elsewhere determines the overall status.
- **invalid** returns 2 for input validation or decoding errors. Correct the input pair and rerun. The Python API raises on invalid input.

Each entry in `cues` indexes the frame before the cue, the first frame, a middle frame, the last frame and the frame immediately after. Missing neighbors at movie boundaries are null. Array indices and the `cue` field start at zero. `card` is one-based to match the [source review](EVIDENCE.md) and SRT. Ends are exclusive. Time in seconds is frame number divided by `fps`. For an adjacent cue change, the frame after one caption is the first frame of the next caption.

For delivery, add `--require-receipts` to compare current full-release cuts. This binds both files to the same source frames, projections, audio and settings. [Frame approval](FRAME_APPROVAL.md) explains how to prepare an older render. The lighter pixel check is also available for low-resolution proofs.

## What the check measures

FFprobe checks each video stream against the episode clock, including presentation timestamps and packet durations. The checker expects one video packet per frame, as in the studio's H.264 MP4s. Both movies must use the same dimensions at a supported integer percentage of the episode size and agree on color matrix and range. FFmpeg decodes each once without duplicating or dropping frames. The checker reads full-resolution luma in a full-width band spanning all caption plates, including blank intervals. It checks decoded counts and hashes both files before and after the comparison.

On each scheduled frame the checker applies the current `titles.plate` transparency and additive color to the decoded graphics-only luma. This works because the lettering uses the same transparency in each color channel. The checker uses Rec.709 weights for tagged studio footage and Rec.601 for untagged fixtures. It expects light type with a dark shadow.

- **ink** isolates bright interiors of the expected glyphs. **edge** samples the dark ring just outside them. For each mask, `baseline_mae` measures how much the expected lettering changes the graphics-only frame. `residual_mae` measures how far the actual decoded captioned picture is from this prediction. Both are mean absolute differences on a 0–255 luma scale.
- A mask fails if the residual exceeds both 10 levels and 40% of the baseline difference. A mask supports a pass when the baseline difference is at least 12 and the relative error is at most 40%. A bright background can leave very little evidence in the ink itself. In that case the shadow can still establish a match. Below 12 levels the relative error is null.
- **peak_fraction** finds concentrated errors that whole-line averages could hide. The checker moves a square about 2% of the picture width, at least five pixels, across the band. If more than 15% of the square differs from prediction by over 35 levels, the frame fails. During a gap the prediction is simply the graphics-only picture. A surviving caption then appears as `unexpected_pixels`.
- **contrast** subtracts the 90th percentile of decoded surrounding luma from the 10th percentile of decoded ink luma. Lower values indicate weaker separation. Each cue lists its minimum and the corresponding frame. Values below 60 appear in `low_contrast_frames` for viewing and do not independently fail parity.

These are editing thresholds. Compression noise, very small proofs and different grades can confound them. Tiny punctuation changes, similar glyphs or hue-only differences can escape detection. The comparison cannot establish the cleanliness of the reference cut, detect extra text outside the band, or catch a typography error shared by the plate and the burn. Check the script, line breaks, speech timing, platform controls and actual readability by eye and ear.

Run `python -m pytest -q tests/test_caption_parity.py` for the small encoded fixtures. They exercise missing, late, stale, shifted, clipped, substituted and lingering captions, a bright background, an inconclusive overlay, clock faults, mismatched dimensions and command-line retries.
