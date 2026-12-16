# Check and deliver a cut

**For the 60-second Habakkuk master**, follow [the captions-only recipe](../episodes/habakkuk/edits/breath/README.md#rebuild-the-final-film). It uses `habakkuk@breath`, `cut --no-graphics` and `studio.caption_delivery`. The lake reveal is film frame 700, or frame 701 in the Blender timeline. The following examples describe the original labelled editions.

Use the same episode, variant and build root throughout. Work from the project root after setup. These commands assume complete 100% renders at each shot's own sample budget. The mix and caption commands prepare the house soundtrack and SRT.

```sh
python -m studio mix
python -m studio captions
python -m studio cut
python -m studio verify build/habakkuk/habakkuk.mp4 --release captioned --check-frames
```

For a handoff, copy the **MP4, matching `.cut.json` and `.checks.json` together**. Include the SRT, the source revision, and `audio/master.wav` with `audio/master.json` for rechecking. The SRT comes from the caption export. The release check covers the burned captions when enabled. Check any separately delivered SRT against a fresh export.

## Assemble the film and its review files

When all selected source frames have [approval records](FRAME_APPROVAL.md) and the house mix is current, one command builds the delivery. For an example with no external Blender assets, finish the four [Greenwich scenes](../episodes/greenwich/README.md), then run

```sh
python -m studio.masters Greenwich --episode greenwich
cd build/greenwich/masters/Greenwich
sha256sum -c SHA256SUMS
```

The name selects a fresh folder and the filename prefix. The command checks the approved source range and the audio receipt before encoding. It then decodes each movie, verifies the source images, compares the burned captions against the matching graphics export on every frame and generates the editorial reports. Any parity failure or review flag stops the handoff. See [caption comparison](CAPTION_CHECK.md) for the diagnostic command. Type and picture judgments still require screening.

For the [photo and lake edit](ALTERNATES.md#the-photo-and-the-lake), use the following after the scenes and pickups have been approved.

```sh
python -m studio --episode habakkuk@feature mix
python -m studio.holds --episode habakkuk@feature
python -m studio.masters Habakkuk --episode habakkuk@feature --scale 200 --crf 14 --clean
python -m studio.masters Habakkuk-4K --episode habakkuk@feature --scale 200 --native --crf 14
```

Each edit owns its own output directory. These files appear under `build/habakkuk/edits/feature/masters/`.

For the 45-second film, render the source episode at double size, approve the frames and mix the short edition. From the repository root, the following commands use those same 2160 × 3840 images to make two independent sets. The first scales to HD before grading. The second keeps the original dimensions.

```sh
python -m studio --episode habakkuk@short mix
python -m studio.masters Habakkuk-45 --episode habakkuk@short --scale 200 --crf 14 --clean
python -m studio.masters Habakkuk-45-4K --episode habakkuk@short --scale 200 --native --crf 14
```

Find these under `build/habakkuk/edits/short/masters/`. Keep the editions in different folders. Here is what the editor receives.

| Item | Purpose |
|---|---|
| Main MP4, `-graphics.mp4` and optional `-clean.mp4` | Captioned, graphics without captions and a clean plate with sound. All carry the same mix. |
| `.cut.json` and `.checks.json` for each | Reproduce the exact selection and check its delivery properties. |
| SRT and `-sources.md` | Add subtitles to the graphics version. Read the timed source index while watching. |
| `-holds.json` when an edit specifies timing | Check [the silence before the answer and the last word against the picture](CUES.md#keep-the-answer-behind-the-cut). |
| `-type.html`, `-parity.json` and `-retention.html` | Check the weakest type holds, inspect the comparisons and [relate audience data to the edit](RETENTION.md). |
| `-review.zip` | All reports, the subtitle file and a checklist of the exact MP4s to download separately. |
| `plan.json` and `SHA256SUMS` | Identify the production inputs and check the complete local set. |

If a job stops **between encodes**, run the same command with `--resume`. The hidden working directory is a checkpoint. Matching movie and cut-receipt pairs are reverified against source frames. A changed setting, orphaned MP4, partial write or foreign file requires inspection. Preserve any material under investigation and choose a new name to start over. A completed set is never updated in place. If the picture or audio changes, start a new edition.

For a download, extract the review ZIP alongside its MP4s in a fresh folder. Run `sha256sum -c SHA256SUMS` for the reports and `sha256sum -c MOVIES.sha256` for the videos. On macOS replace `sha256sum` with `shasum -a 256`. Inspect a ZIP alone using `python -m studio.archive --check FILE.zip`. Keep the [sound delivery](#pack-the-edit-sources) for the master WAV and its receipt.

**Keep the download intact.** The `verify` command clears the current `.checks.json` before testing, even with a separate report path. A verification with no source cache cannot restore the original `frames_rechecked` result. Use the checksum lists on the original folder. For a fresh technical decode, copy the movie into a separate build directory. For a new release check copy its cut receipt as well. The [download walkthrough](TIMELINE.md#work-from-the-downloaded-movies) includes a complete example.

To show a cut with its source notes, make an [offline film programme](SCREENING.md) from the checked captioned MP4. Either embed the film or send a small HTML companion that recognises the matching download.

## Compare the two sizes on a phone

The two exports use the same plates but the smaller movie scales each one *before* grading, drawing lines and setting type. Check the actual decoded results. On a download, unpack the matching review ZIP in each movie’s own directory. Keep each MP4 beside its cut and verification files.

```sh
base=build/habakkuk/edits/feature/masters
python -m studio.sizes "$base/Habakkuk/Habakkuk.mp4" \
    "$base/Habakkuk-4K/Habakkuk-4K.mp4" --out build/phone
```

Open `build/phone/index.html` locally. Every row compares one moment at phone size. Swipe across on small screens. The third image shows the absolute difference amplified five times. Look inside the gold square first. Check whether a line wraps, a letter loses a counter or a patch of sky changes brightness. Replay both films to see whether the discrepancy draws attention in motion.

The command checks the release files and their verification reports, the complete source-frame correspondence and the matching finish settings. It requires identical decoded 32-bit floating-point stereo, including any final AAC padding. The JSON distinguishes decoded samples from the intended timeline. Use one FFmpeg installation for both sides of the comparison.

For a 9:16 film, FFmpeg converts both BT.709 pictures to 270 × 480 RGB with area averaging. At each frame the tool slides an 18 × 18 square by one pixel across the entire picture, edges included, and records the highest mean absolute channel difference. Each row shows the strongest local change for that shot. The adjacent `frames.json` includes both file hashes, the stereo hash, the full frame series, and the extreme box in each frame. Coordinates are in phone pixels with exclusive right and bottom edges. One outlying frame calls for inspection. It does not establish bad typography, bad compression or a display-specific problem. A phone-width review also misses detail that can be seen at full resolution. Inspect [small native highlights](GLINTS.md) separately.

## Replace one camera after screening

Keep the first master directory. Give the replacement a fresh directory and the same settings. The command reads the MP4s and both sets of adjacent cut and release receipts. It works even when an old render cache has been retired.

```sh
python -m studio.retake prior/Habakkuk-45.mp4 next/Habakkuk-45.mp4 \
  --shot match --out build/lake-change.json
```

Use this for a change in surface, set dressing or light within a single scene. The command expects an actual change to that scene's recipe and at least one new source picture. It rejects changes to other cameras, the cut, caption design, grade, projected marks, audio inputs or delivery settings. It compares both decoded stereo tracks sample by sample using a hash of the raw floating-point streams, including any trailing encoder padding. The output lists the zero-based timeline frames with changed **source PNGs**. Ordinary video compression can alter decoded pixels in nearby pictures.

The [lake example](../review/TEMPO.md#when-the-boat-looks-too-small) preserves the pause as the camera crosses from the paper runway to the roof. If the revision calls for trimming or changing the narration, use the [two-edition player](../review/README.md) to compare the resulting edits.

## Change a disclosure after screening

A label can pass a width check and still leave a viewer unsure whether a scene is photographic. Use the [cover test](../review/TEMPO.md#what-the-cover-has-to-say) on the first image and where the nearest object passes the text. Keep the old edition, its reports and its exact episode JSON before changing the label in the parent episode and its edits. Rebuild under a fresh name.

```sh
python -m studio.relabel old/Film.mp4 new/Film.mp4 \
  --prior old/episodes --current episodes --kind proposal \
  --pictures --out build/label-comparison.json
```

Use the **episodes directory** as the argument, with the episode and edit subdirectories inside it. Each movie needs both adjacent receipts from a release checked against the source frames. The check compares the actual JSON bytes with the receipts. The plan may change one context rule and the matching cues. Source pictures, approvals, caption design, projected graphics, clocks, audio inputs and the decoded stereo must match. On a clean export the MP4 itself must match.

For a labelled movie, `--pictures` decodes both films and compares the union of the two label boxes at 270 pixels wide. The JSON gives the weakest change during the label, the strongest difference in that region outside the cue and the largest change elsewhere in the picture. Read the individual frames in context. The values measure average differences in RGB code values between two lossy encodes. A large change can still be a misspelling. Check the lettering and clearance on a phone.

## Take a clean excerpt

The four-shot lake review reached the right exterior, but the final eight frames began the next caption. Start with the desired first shot. Keep its `.cut.json` beside the movie. From a built copy of the selected edit, try the following.

```sh
p=build/habakkuk/edits/feature
python -m studio --episode habakkuk@feature cut \
  --shots match,lake,pipes,summer --scale 200 --native --crf 14 \
  --output "$p/Lake4K.mp4"
python -m studio.excerpt "$p/Lake4K.mp4" "$p/LakeSynopsis.mp4" \
  --episode habakkuk@feature --frames 324 --slack 3 --fade-ms 187
```

The command keeps a prefix of that movie, starting on the first frame. Count frames **from the start of the supplied cut**. Here the first image is film frame 668. The requested length stops before “But keeping a whole ship”. H.264 can store later pictures ahead of earlier ones. The last complete group on the tested encode ended at **321 frames**, so the excerpt runs 13.375 seconds. The precise boundaries can differ with encoder versions. Omit `--slack` to insist on the requested frame count. With an allowance the tool can shorten the excerpt, never lengthen it.

The program checks the source receipt and active mix, trims from the corresponding sample of the original WAV, applies a short end fade, and encodes new AAC. It rejects cuts and fades through aligned words. It copies the picture packets, then verifies the decoded image sequence, timestamps and both stream lengths. The new `.excerpt.json` contains the source identity, chosen frame count, audio range and decoded picture digest. The excerpt is a review file. Watch both boundaries to catch a partial caption, room tone, or an abrupt change of thought. A complete film still needs its own release checks.

## Find the right Blender frame

Open [Habakkuk-Frames.html](https://github.com/Caydengu/pika-studio/releases/download/habakkuk-v1/Habakkuk-Frames.html) locally. Choose the edition first. Enter a film frame from a review pin, a frame from Edit.blend, or a local scene frame after choosing a camera. Press Enter. Each card under **Across cuts** offers the same camera position in another edition when available. The picture is one representative frame for the shot. The number under it identifies that still. The frame fields above the slider give your selection.

At the reveal, film frame 668 in the 58-second edit is frame 669 in Edit.blend. Open `08-match.blend` from `Habakkuk-native.zip` at **scene frame 1**. Use the corresponding frame 553 for the 45-second edition or 698 for the 57-second source cut. For the extended overflight, scene frame 114 in the continuation was only a comparison. The visible continuation begins at 115.

To produce a guide from the checkout without any media, run

```sh
python -m studio.frame_guide --episode habakkuk --prefix Habakkuk \
  --also habakkuk@feature --also habakkuk@short --out build/Frames.html
```

Include `--previews` for indexed 50% renders with 24 samples. The prefix should match the published packages. This is a map of the selected shot lists. If you move a strip in Blender, update the edit and export a new guide before circulating frame numbers. To check the exact media identity, use the [verified movie comparison](../review/README.md).

## Edit a delivered film

Make an [editable Blender timeline](TIMELINE.md) from the HD captioned and graphics-only releases. The project includes shot markers, printed overlays, editable text, the typeface and separate sound stems. Use the original 3D files for camera and lighting changes.

## What a release check establishes

A passing check establishes the media properties and, with `--release`, the connection from those bytes to the specified edit. It cannot tell a narrated story from a level tone or decide whether a reference supports a statement. The JSON always reports `editorial_review` as `separate`. Keep the dated editorial record alongside it.

Use the [evidence index](EVIDENCE.md) to read the passages behind the script. Review the movie once without a script to catch omissions, once muted on a phone, then through a single speaker. Compare every proposal and reconstruction with the record. Log the version, what was heard or seen, uncertain details, sources checked, reuse terms and any outstanding decision. Identify the reviewer as a person or an automated review. A producer can then make a release decision on the exact file.

## Select the layers

| Assembly option | Burned captions | Editorial graphics | Default 100% file | Verify option |
| --- | --- | --- | --- | --- |
| Default | Yes | Yes | `habakkuk.mp4` | `--release captioned` |
| `--clean` | No | No | `habakkuk-clean.mp4` | `--release clean` |
| `--graphics-only` | No | Yes | `habakkuk-graphics-only.mp4` | `--release graphics-only` |
| `--no-graphics` | Yes | No | `habakkuk-captions-only.mp4` | Separate `studio.caption_delivery` picture audit |

All four keep the house soundtrack by default. Graphics include the projected measurement and any editorial labels. The clean cut retains lettering photographed in the 3D scene. Variants, shot ranges, nonstandard scales, sample overrides, native output, alternate CRFs, silent reviews and external mixes get distinct filenames. `cut --output FILE.mp4` overrides that naming protection. Use a fresh path to keep an earlier version.

```sh
python -m studio cut --clean
python -m studio verify build/habakkuk/habakkuk-clean.mp4 --release clean
python -m studio cut --graphics-only
python -m studio verify build/habakkuk/habakkuk-graphics-only.mp4 --release graphics-only
```

For double dimensions, render at 200%, cut with `--scale 200 --native` and add `--uhd` to the matching release check. Without `--native`, supersampled images are reduced to the project size.

## Understand the check

The renderer records each successful frame and its projection data in the source shot directory. For older or interrupted jobs with unindexed frames, [review and approve the existing stage](FRAME_APPROVAL.md) before assembling a release. A short [alternate edit](ALTERNATES.md) reads the relevant frames in that same stage.

- **Technical review** runs with `verify FILE`. It checks the full clock, decodes picture and stereo sound, measures levels and flags brightness changes for review. Use `--proof-scale 50` for a half-size full-length proof. External sound can pass these tests. The report has `scope: technical` and `delivery_verified: false`. The older `kind` field describes the size class. A partial or silent review needs separate inspection.
- **Release** adds `--release MODE`. It requires indexed source frames, the whole edit in order, source scale of at least 100%, each shot's sample budget or higher, the selected layers, and the current house mix and its receipt. It compares the assembled MP4, edit, shot recipes, active font and caption inputs, finishing code and audio with the cut receipt. The receipt records output size, native sizing, frame rate, scale, sample override and CRF. Inspect compression quality visually. A passing check writes `scope: release` and `delivery_verified: true`.
- **Frame comparison** adds `--check-frames` to a release check. Assembly hashes the exact PNG bytes it decodes, in timeline order, and records the projected measurement positions, progress and opacity as a digest. Frame comparison rereads every PNG and recomputes the projected graphics. This can require many gigabytes of reads. Without it, a matching source checkout and house mix can check the delivered movie without a render cache. The current renderer must select the same backend for each shot recipe.

For cuts ending between whole milliseconds, the exporter uses the audio sample rate for the MP4 movie clock. The episode requires an integral number of samples per frame. This keeps a partial final AAC packet addressable. One 1,237-frame cut at 24 fps needs 2,474,000 samples per channel at 48 kHz. The previous MP4 edit list stopped at 2,473,968. The decoder returned 2,473,984 and failed the length check. The corrected edit list ends at 2,474,000. A decoder may expose the remainder of the final block. The check still requires every intended sample and permits fewer than 1,024 extra samples before trimming for measurement. The [85-frame regression](../tests/test_provenance.py) reproduces the same boundary.

Each new cut invalidates its previous default checks report. Verification clears that report before retrying. Treat exported copies as snapshots. Compare the movie and cut receipt SHA-256 values with the report and rerun the release check after changing sources. If the mix is stale, rerun `mix`. If a shot recipe changed, render the affected shots before cutting again. Never patch a receipt to fit a new edit.

The hashes detect local changes. Anyone able to replace the files can also regenerate the receipts. The checks cannot establish authorship, prove the origin of a supplied PNG or substitute for listening and watching. Review the exact encoded file at phone size, inspect flagged frames and confirm the claims and source rights before publication.

## Pack the edit sources

Each package stands on its own. The loop below makes a fresh [motion recording](MESH_BAKE.md) for each ocean shot. If a current recording already exists, omit its recording step. The remaining scenes use Blender’s native animation. The following commands use the pilot's default episode. Start with new archive names on each pass.

```sh
python -m studio render --blend --scale 200 --device cpu --frames none \
  --shots gap,ice,pulp,match,lake,pipes,summer,cost,lake_end,wreck,brooklyn,reach,linger

mkdir -p build/delivery
python -m studio.archive --native --pickups --also habakkuk@feature --also habakkuk@short \
  --out build/delivery/Habakkuk-native.zip
python -m studio.archive --stems --out build/delivery/Habakkuk-sound.zip
python -m studio.archive --episode habakkuk@feature --stems --out build/habakkuk/edits/feature/Habakkuk-feature-sound.zip
python -m studio.archive --episode habakkuk@short --stems --out build/habakkuk/edits/short/Habakkuk-45-sound.zip
for shot in threshold island convoy long flight afterspan
do
  python -m studio.package_motion --shot "$shot" --output "build/habakkuk/motion/$shot"
  python -m studio.archive --motion "$shot" --also habakkuk@feature --also habakkuk@short \
    --out "build/delivery/Habakkuk-$shot.zip"
done
```

The packager checks current inputs and receipts, writes only the selected payload, adds credits, a readme and an inner checksum list, then reopens every member before making the ZIP visible. The printed digest covers the entire ZIP. Record it separately. Keep enough free space for both the bake directory and the archive. The longest shots can exceed a host’s single-file size limit.

After a transfer, verify the archive’s external digest against the release record. Then check the inner list without extracting it.

```sh
python -m studio.archive --check build/delivery/Habakkuk-convoy.zip
```

A file can pass its internal checks even when the script or scene has changed. To check against a production checkout, add `--current` and choose the episode that produced the ZIP. Run this check on the whole ZIP after joining any split parts.

```sh
python -m studio.archive --check build/delivery/Habakkuk-convoy.zip --current
python -m studio.archive --episode greenwich --check build/delivery/Greenwich-sound.zip --current
```

This compares credits, membership and the saved receipts with the source files in the checkout. For sound, it checks the edit and every stem. For native scenes, it checks the full set and every scene hash. For motion, it checks the shot, writer, cache list and recorded reopen result. For a [set of moving cameras](ANGLES.md) it also checks the lens plan. Supply `--camera-plan path/to/plan.json` if the set uses a custom plan. Match the ocean backend used to build the files. On a different backend, use the transfer checks above and compare the full ZIP digest with a trusted release record. Neither check rerenders any frame.

Extract each scene package to a separate directory. Keep each motion cache next to its Blender file. Open with automatic script execution disabled. Check the first, middle and last frames after moving the directory. The source and cache manifests provide a way to diagnose differences after moving between machines. A second copy of a complete folder with the same checksums still needs to be opened to check playback on its destination device.

All audio files start on the first sample. Use the master on its own or sum the stems at unity. [Compare an editor’s export against the print](NULL_TEST.md) before replacing audio. Keep the SRT available for the graphics-only version. The captioned version already contains the words.

## Large ocean shots on GitHub

[GitHub’s release limit](https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases) applies to each asset. The studio can send a large ZIP as consecutive raw byte ranges. Each has a three-digit suffix. The part files on their own do not open as scenes.

Download every part of the same shot into one directory. In a checkout with the studio dependencies installed, run the following with the SHA-256 of the **whole ZIP** from the release. Replace the quoted placeholder.

```sh
python -m studio.parts join Habakkuk-long.zip.001 "full SHA-256 of long from the release"
python -m studio.parts join Habakkuk-afterspan.zip.001 "full SHA-256 of afterspan from the release"
```

The command checks the sequence, reconstructs a fresh ZIP, compares the entire file against the supplied digest and verifies each stream without extracting anything. Keep the parts until the scene plays. Ordinary binary concatenation in numeric order also works. On macOS or Linux, use a new directory and `cat Habakkuk-long.zip.[0-9][0-9][0-9] > Habakkuk-long.zip`. Compare `shasum -a 256 Habakkuk-long.zip` with the full digest before extraction. Leave enough free space for the parts, the ZIP and the extracted scene.

To make a release, run `python -m studio.parts split build/delivery/Habakkuk-long.zip build/delivery/parts`. Save both the whole ZIP digest and the per-file digests. Publish a verified copy of each part under its exact name. Send smaller ZIPs intact.
