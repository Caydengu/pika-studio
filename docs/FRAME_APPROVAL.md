# Frame approval and release checks

A successful render indexes only the frames written by that job. Each parent stage keeps a `frames.manifest.json` keyed by one-based local frame number. It binds the full recipe digest to each PNG hash, required projection JSON hash and origin (`rendered` or `approved`). Recipe keys and cache locations stay unchanged. Running a cached render leaves existing frames unapproved unless already indexed.

## Compare the finish to the rehearsal

Two frames can have valid dimensions and different camera positions. If both renders exist, compare them before approving older files. Choose a fresh report directory. This Habakkuk example checks two shots at the original sample budget against 24-sample rehearsals, one Blender frame at a time.

```sh
python -m studio.compare_renders --episode habakkuk --shots convoy,gap \
  --scale 200 --proof-scale 50 --proof-samples 24 --out build/habakkuk/chart-check
```

Open `chart-check/index.html` locally. The pictures on the left are the rehearsal. The pictures on the right are the full pass, reduced for the review page. The page shows the first and last frame of each shot, the frame with the largest difference and up to three further frames for inspection. The heading retains the shot number in the selected edit. The page works offline. Check the actual animation again before deciding.

* **Position.** The two takes use the same scene sources and have distinct recipe hashes. Compare ungraded RGB at 90 pixels wide using a box filter and the episode aspect ratio. Per frame, the error is the mean absolute channel difference on an eight-bit scale. If the previous or next rehearsal image beats the intended instant by more than 0.25, the page directs attention to that frame. A moving specular highlight can be sufficient. The number is an editorial starting point.
* **Motion.** A finishing frame identical to its predecessor on this small grid is marked for inspection. On locked shots, a repeated image may be intentional. Check for a repeated hold or an unmatched step in the actual image sequence.
* **Graphics.** On shots with locators, a projected point moving more than half a pixel in the finishing image merits a check. This uses the saved centre-of-shutter coordinates. Test the actual graphic at delivery size too.
* **Files.** `comparison.json` contains both recipes' identifiers, local one-based frame indices, PNG and projection hashes, any existing approval status and measurement rows. A stale indexed file, a conflicting recorded byte count or a damaged projection interrupts the comparison. Missing timing rows and unindexed frames remain visible. The comparison writes no approval records. Stop writers while making the report. If either take subsequently changes, regenerate it.

A shared camera mistake in both renders can pass all three visual comparisons. Use a source reference and a second viewer to check the staging. For a separate comparison between an editable motion package and a live calculation, see [motion recording](MESH_BAKE.md).

### Check a shortened or reordered shot

```sh
python -m studio.compare_renders --episode habakkuk@feature --shots brooklyn,afterspan \
  --scale 200 --proof-scale 50 --proof-samples 24 \
  --out build/habakkuk/edits/feature/insert-check
```

For an alternate, keep the output under that edit’s build folder. The command reads both takes from the source cache. You can compare the visible frames even if the trimmed ends were never rendered. The convoy print spans film frames 118–160 and camera frames 4–46. The continued runway move spans film frames 628–667 and camera frames 115–154. These ranges include their endpoints. Neither a previous shot nor a discarded frame is used as the first frame’s neighbour.

**Film** begins at zero. **Blender** begins at one in the original camera recording. In the JSON, each measurement includes both clocks. Its `local` field and the `inspect` and `worst` positions count from one within the selected passage. Each image record uses the camera number in its `local` field to match the PNG filename. The alternate report pins both episode files and stops if either changed. It never approves a source.

## Existing renders

First review the completed parent shots against a trusted reference. Stop writers to those stages during approval. This command accepts the current bytes as the baseline. It cannot establish their history or detect a pre-existing swap in a legacy cache. Choose the original build root, variant, scale and sample override. Omit options that used defaults.

```sh
python -m studio.frame_manifest --episode habakkuk --shots ice --approve-existing
python -m studio.frame_manifest --episode greenwich --approve-existing
```

Approval checks each complete shot and its recipe, decodes each PNG, validates projections and prints the manifest digest and path. Earlier completed shots stay indexed if a later shot fails. A changed indexed frame stops approval. Recover the original bytes or render that frame again. Keep the printed digests separately if comparing deliveries. These local checksums provide drift detection.

## Release

Assemble again after approval. A proof cut may contain unindexed frames and will fail release verification. A changed indexed frame or sidecar stops assembly. The cut receipt stores selected rows in output order alongside the source ranges and recipe digests, so a cold release check works after cache removal. Use `--check-frames` while the selected PNGs, required projections, stage recipes and manifests are available. Unselected PNGs may be offline.

```sh
python -m studio --episode habakkuk@short verify "$movie" --release captioned --check-frames
python -m studio.caption_parity --episode habakkuk@short "$movie" "$graphics" \
  --require-receipts --out build/habakkuk/edits/short/parity.json
```

Here `movie` and `graphics` name current captioned and graphics-only full cuts. Strict parity checks both release receipts, enforces matching source frames, projections, mix and encoding settings, and records both receipt hashes. The default mode checks decoded caption pixels only. Keep the full technical decode and editorial review as separate checks.
