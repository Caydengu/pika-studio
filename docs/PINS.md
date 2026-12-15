# Return a review note to Blender

A pin on a film is an instruction to inspect one picture. The same second in two editions can show entirely different shots. This exporter reads a [review](../review/README.md) and builds a contact sheet with the actual movie frames and the original Blender frame numbers. It leaves the review history, scene and movies untouched.

## With just a release

1. Open the offline [review desk](../review/index.html) in a current browser. Load the captioned MP4. Let the film ID finish computing, check the frame rate and mark a point. Save the note and use **Export notes**.
2. Put the movie beside its `.cut.json` and `.checks.json` from the matching [master set](DELIVERY.md). Renaming all three to share one stem is fine. Keep the review export separate.
3. Generate the handoff. The following example uses the 16-second Greenwich film. The optional comparison is its graphics-only copy.

```sh
python -m studio.pin_handoff notes.json Greenwich.mp4 \
  --against Greenwich-graphics.mp4 --out build/watch-notes
```

Open `build/watch-notes/index.html` locally. Each item has its own note and the preceding, selected and following frames if present. A ring marks only the original pin. At a cut the neighbouring picture has its own source label. The final column shows the comparison if one is available. For a single film omit `--against`.

The handoff also writes `handoff.json` with source identities, the original coordinates and the current text. It omits earlier drafts, the browser's filename and local paths. Keep the original JSON for imports or note history. Check the text and the embedded film stills before sharing a handoff.

## Read the frame numbers

**F55 · seconds 0056** in Greenwich means frame 55 in the assembled MP4. To inspect the image, open the `seconds` scene and set Blender's timeline to 56. The next film frame opens a different shot at 1. Blender counts from one. Pika counts assembled movie frames from zero. Trims in a named edit also shift the start. A pin belongs to the delivered composition, so check crops, the finish and any added titles before changing a model.

The exporter checks the full movie identity, the two release receipts, review version, frame rate, note times and exported frames. It decodes the film for the stills. Browser playback can show a neighbouring picture at a seek. Resolve disagreements against the decoded strip.

| Message | What to do |
|---|---|
| Same source picture | The shot, render number, recipe and PNG digest agree. Check the relevant layer. Sound, colour and titles can differ on the same picture. |
| Picture changed | The same shot and render number now point to a different PNG. Check the candidate visually before placing a new pin. |
| Recipe changed · identical PNG | The production recipe changed but the PNG bytes stayed the same. Confirm which recipe the artist should use. |
| Frame trimmed | This shot remains in the new cut. That particular source frame does not. |
| Shot removed | The second cut contains no shot with that ID. |
| Different source revision | The underlying episode changed. Inspect the shot manually before pairing. |

The exporter lists unresolved changed or missing pictures ahead of matching ones. Resolved notes remain available at the end. It never moves notes between films. If an older import lacks its own film ID, the report flags the source as unverified. A note previously copied in the player gets a reminder to check its time and position again. Inspect the export from the earliest review if a later copy points to a different scene.

## When the render cache is available

Add `--build-root build` to check the original projected landmarks. The Habakkuk aerial uses `aft` and `fore` to draw the runway measurement. The exporter looks for the precise local PNG and projection identified by the release, then checks the hashes of both. It skips points outside the picture or behind the camera. It offers every remaining point within 3% of the picture width, in output pixels. A nearer point can be hidden by an object. Confirm the choice visually even if only one point is listed.

Without a matching cache the pin stays at its saved coordinates. A failed verification removes the suggestions and leaves the shot, local frame and original hashes available. The check uses release metadata as supplied. Verify the provenance of downloaded files separately.

[Where the idea came from](../research/HUASHU.md) · [How the runway stays attached](MEASUREMENT.md) · [Reopen a moving ocean](MESH_BAKE.md)
