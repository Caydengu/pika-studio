# Edit the film in Blender

[Download the final 60-second Blender edit](https://github.com/Caydengu/pika-studio/releases/download/habakkuk-v2/Habakkuk-Final-edit.zip). Unzip the complete folder and open `Edit.blend`. The 19 picture strips use a clean movie. Switch the Captions channel off to see the unobstructed frames. The final timeline has 34 caption cards and four stereo stems. [Build this edition](../episodes/habakkuk/edits/breath/README.md#rebuild-the-final-film). The Greenwich exercise and the labelled v1 files below illustrate the other workflows.

For a first change, unzip `Greenwich-edit.zip` into its own folder. Keep the directories beside `Edit.blend`. Open that file in Blender 4.2.9 LTS with **Load UI** enabled and automatic script execution disabled. Save a copy in the same directory. You can try this exercise without a GPU, a speech model or the production checkout.

## Try a five-minute edit

1. In the Video Editing workspace, press Space to listen. Pause at the first shot marker after the opening. Step back and forward with the arrow keys. The first view fills the screen with the seconds dial. The second reveals the pocket watch as the narrator explains the service.
2. Mute the Foley channel and play through the turn. Listen to what the ticking contributed. Restore the channel before judging another change.
3. Select the first orange card in **Captions**. Move its end handle by two frames. Check the empty beat before the next line and undo. A picture cut and a sound change can have different timing.
4. To change the wording, mute **Captions** and enable both **Live** channels. Select the first lower text strip. With the pointer over the timeline, press N and open Strip. Try replacing “sold time.” with “delivered time.” Read it in the picture and listen to the difference against the original recording.
5. Undo or reopen the supplied cut. A wording change needs matching speech, timing and evidence before it can go into a release. [Edit the source cues](CUES.md) to keep the original typography.

The same controls work in `Habakkuk-edit.zip`, `Habakkuk-45-edit.zip` and `Habakkuk-57-edit.zip`. In the longer cut, the strip for the archival photograph has a different colour from the reconstructions. To test the suspense in the longer version, jump to the plane, mute dialogue briefly, and look at the order of the project name, the runway measurement and the cut to the lake. Restore dialogue and check which image answers the question.

## Understand the layers

| Track | What you can change | Limits |
| --- | --- | --- |
| Live · upper and Live · lower | Words, scale, timing and placement | Muted on open. Blender approximates the final lettering with the supplied Source Sans 3 font. A one-line card uses the lower track. |
| Captions | Timing and visibility of the typeset phrases | Each card is an HD straight-alpha PNG. Its words are part of the image. |
| Picture | Cut points, order and transforms | Strips address the matching graphics movie. Editorial labels and the measurement stay in the picture. Extending a strip past a cut will show the neighbouring shot. |
| Dialogue and other sound tracks | Timing, fades, level and mute | These are continuous, mixed stereo stems at 48 kHz. Keep the initial gain at unity. Adding the movie's audio again doubles the mix. |

Use the **clean** edition or change the graphics in the production source to alter the labels. Restore the distinction between the proposal and the real test in any public cut. Use the [native scenes and ocean bakes](DELIVERY.md#large-ocean-shots-on-github) for extra frames or a new camera. The editorial file is a compact, encoded picture for editing. Use the supplied film for playback at release quality.

If the film includes a historical insert, open `Picture/Records` in the extracted folder. Each included insert has a catalogue link, locator, scan or clip hash, credit, treatment and terms. These tell you where the picture came from and how the filmmakers changed it. Only the edited movie travels with the timeline. Check the holding collection and the terms of any new use before cutting it into a different film.

## Work from the downloaded movies

For timing changes, the edit ZIP already contains the soundtrack and the picture you need. To rebuild that ZIP from released movies, use a fresh checkout of the release tag on the same ocean backend. Put **Habakkuk.mp4**, **Habakkuk-graphics.mp4**, **Habakkuk-review.zip** and **Habakkuk-feature-sound.zip** in `build/incoming/`. Compare their digests with the release before extraction. Use a new directory under the build root so a previous mix stays intact.

```sh
set -e
files=build/incoming
base=build/from-release
edit="$base/habakkuk/edits/feature"
mkdir -p "$edit"
mkdir "$edit/audio" "$edit/films"
python -m studio.archive --check "$files/Habakkuk-review.zip"
python -m studio.archive --check "$files/Habakkuk-feature-sound.zip" --current --episode habakkuk@feature
unzip -q "$files/Habakkuk-review.zip" -d "$edit/films"
unzip -q "$files/Habakkuk-feature-sound.zip" -d "$edit/audio"
cp "$files/Habakkuk.mp4" "$files/Habakkuk-graphics.mp4" "$edit/films/"
python -m studio.timeline "$edit/films/Habakkuk.mp4" --episode habakkuk@feature \
  --build-root "$base" --out "$edit/Recut.zip"
python -m studio.archive --check "$edit/Recut.zip"
```

Using the supplied WAVs preserves the original audio hashes across machines. The exporter checks the two movie files against their receipts and the edit. The photo, footage, title and scene records come from this checkout. No render cache is needed. The [frame finder](DELIVERY.md#find-the-right-blender-frame) translates a pin into local camera frames.

To rerun the release inspection separately, keep the original `.checks.json` beside each downloaded movie. Make a scratch copy with its cut record. Continue in the same shell.

```sh
mkdir "$edit/double-check"
cp "$edit/films/Habakkuk.mp4" "$edit/films/Habakkuk.cut.json" "$edit/double-check/"
python -m studio --episode habakkuk@feature --build-root "$base" verify \
  "$edit/double-check/Habakkuk.mp4" --release captioned
```

That report covers the current release settings and the decode. The original report also records verification against the rendered PNGs.

## Rebuild a project

Run [master assembly](DELIVERY.md#assemble-the-film-and-its-review-files) first. The HD captioned movie, its graphics-only partner, the cut receipts, release checks and active sound build must all refer to the same edit. Pick a fresh output name.

```sh
python -m studio.timeline build/greenwich/masters/Greenwich/Greenwich.mp4 \
    --episode greenwich --out build/greenwich/Greenwich-edit.zip

python -m studio.timeline build/habakkuk/edits/feature/masters/Habakkuk/Habakkuk.mp4 \
    --episode habakkuk@feature --out build/habakkuk/edits/feature/Habakkuk-edit.zip

python -m studio.timeline build/habakkuk/edits/short/masters/Habakkuk-45/Habakkuk-45.mp4 \
    --episode habakkuk@short --out build/habakkuk/edits/short/Habakkuk-45-edit.zip

python -m studio.timeline build/habakkuk/masters/Habakkuk-57/Habakkuk-57.mp4 \
    --episode habakkuk --out build/habakkuk/Habakkuk-57-edit.zip

python -m studio.archive --check build/greenwich/Greenwich-edit.zip
```

The last command checks the inner list of hashes. Compare the ZIP digest with the release independently. The `--current` mode of the archive command applies to scene and sound packages. Rebuild an editorial project if its source movie, cut points, audio or lettering changes.

## What is checked

* The exporter validates the two releases, loads the current caption plan and checks the printed audio stems. Each shipped media file is copied and hashed. It creates the scene in Blender’s Video Editing template, moves the folder to a new name, and reopens the scene in a separate Blender process with scripts off.
* `Timeline.json` records the captioned film hash, the exact graphics and sound inputs, and the connection to the original 3D frames. Film ranges start at zero and exclude the end. Blender ranges start at one and include the last listed frame. For example, film frames `[0, 24)` occupy sequencer frames 1 through 24.
* `Playback.json` lists every saved strip check by count, the sampled frames and the full audio comparison. Blender renders the first and last frame of every shot plus each card’s midpoint. The comparison uses the decoded graphics copy with the independent studio subtitle pass. It allows at most five code values per channel and a mean absolute difference below 0.2 on a 0–255 scale. A separate pass enables live text on the first, last and longest cards. It checks visible output as well as saved words and font paths. Sampled renders cannot catch every possible transient.
* The exported float mix is compared against the sum of the packaged stems over the exact film duration, with a peak tolerance of four 24-bit steps. Blender can append up to one 256-sample block after the picture ends. The report counts this tail separately. Trim it before replacing a mix. [Check a new bounce](NULL_TEST.md) against the printed track.
* The finished ZIP is opened and checked again. A video player still needs a real-time playback test on its destination machine. If preview stutters, drop the preview resolution and check the master separately.

For the 16-second Greenwich exercise, the moved project reopened with 31 strips and four markers. Across 18 sampled frames the worst pixel difference was one value out of 255. Across 768,000 samples per channel the largest mix residual was a quarter of one 24-bit step. The tested Blender build appended 256 samples outside the film. A second check opened the saved workspace in the graphical editor, changed the opening text on a copy, saved it and reopened it.
