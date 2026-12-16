# Pika Studio · Review

Open **index.html** in a desktop browser and drop one MP4 on the window, or choose **Open film**. The whole tool lives in that HTML file. It runs offline without a server, account, install or external assets. For broad playback compatibility, use H.264 video with AAC audio in an MP4 container. Some phones open HTML in a limited file preview. Use a browser that runs local JavaScript.

## Review a cut

1. Check the frame-rate selector against the exported movie. The default is **24 fps**. Watch once at normal speed. Use the timeline, individual frame buttons or keyboard to return to a detail.
2. Press **N** or focus the note field for a time-only note. To point at a detail, choose **Pin detail** or press **P**, then click or tap the picture. Either action pauses playback. You can inspect neighboring frames without losing the note's position. Click its time to return, or **Use current frame** to retime the note.
3. Describe the observation and proposed change. Pick **Realism**, **Pacing**, **History**, **Captions** or **Sound** and a severity of **Note**, **Fix** or **Blocker**. Save with **Add note**. A useful example is “Cabin reflection jumps two frames before the cut. Carry the previous reflection through the cut and check at 1×.”
4. Use a marker or a note's timecode to return to the frame. Multiple notes on the same frame share one marker. Filtering the list also filters the markers. Edit the note to record the result or next check, then **Resolve** or **Reopen** it. Deleted notes have a short undo window.
5. Choose **+ B** to load a second film. Switch with **A**, **B** or the B key. The viewer follows elapsed time and clamps to the shorter cut's last frame. Each distinct cut keeps its own notes. **Open film** or dropping a movie replaces the active slot. Save or cancel drafts before switching. Export each distinct cut separately.

**Phone guides** shade the outer 7% on the left, 17% on the right, 11% at the top and 23% at the bottom of the displayed image. These are working margins for a vertical edit. Check captions against the intended platform's live controls before publishing. Toggling guides or markers never changes the movie.

## Compare the same picture in two editions

The ordinary player compares elapsed time. To follow a shot after a trim or reorder, generate a separate player for two complete releases from the same source episode revision and frame rate.

```sh
python -m studio.compare_edits FIRST.mp4 SECOND.mp4 --out compare.html
```

Keep each movie beside its matching `.cut.json` and `.checks.json` while exporting. For example, `FIRST.mp4` needs `FIRST.cut.json` and `FIRST.checks.json`. Run the [release check](../docs/DELIVERY.md) on each edition first. Technical checks and previews are insufficient for this export. The command checks the release results, movie bytes, receipt digests, clocks, approved image records and shot ranges. It uses the saved verification snapshots. To recheck the original render cache, include `--check-frames` during release verification.

Open `compare.html` offline. Choose either MP4, then press **B** and choose the other. The page needs only the two films for playback. It contains the two file IDs, frame counts, rate and shared ranges, without media, filenames, local paths or notes. The full movie digests must match in either slot order. If an earlier review used another frame rate, switch to that slot and select the indicated rate first.

- **Elapsed time** starts selected. **B** switches at the same elapsed time and clamps at the other film's end.
- **S** toggles **Source frame**. Press **B** or choose the other slot to pause at the matching picture. The readout shows the shot, one-based render number and the other cut's zero-based review frame. A match requires the same shot ID, render recipe, original local frame and PNG digest. Sound, captions and final encoding can differ.
- If the frame was trimmed or its source changed, switching pauses on the current frame. In **Source frame**, the arrow buttons show how many frames back or forward the nearest match lies. Choose either arrow to move within this movie. Press **B** again to see that picture in the other cut. No arrow appears in a direction without a match. Press **S** for elapsed time. Replacing a film returns to elapsed time.
- Each film keeps its own notes, pins and history. Source matching changes navigation only. Copying notes between films still uses elapsed time. Export notes before changing HTML files because local browser storage can be scoped to a page.

The map provides review coordinates. Browser seeks can land on a neighboring picture. Use decoded frames to settle exact timing questions. Checksums detect changes, and authorship still depends on the source of the files.

## Point to a detail

- **Pin detail** outlines the picture in amber. Choose one spot, describe it and save the note. A normal click on the movie still plays or pauses. Escape or **Cancel** above the picture leaves placement without changing the draft.
- While placing with **P**, start at the center or the current pin. Use the arrows to move one source pixel, Shift + arrows for ten and Enter to confirm. The percentages give horizontal position from the left and vertical position from the top.
- Choose a note's timecode with a pin icon to pause on its frame and highlight the point in amber. White rings show other visible notes on that frame. Pins disappear during playback and while seeking. The eye button hides or shows pins independently of guides and timeline markers. Selecting a pinned note brings its pin back.
- To change a saved point, choose **Edit**, then **Move pin** or **Clear pin** and **Save edit**. Clearing keeps the text and time. Moving returns to the draft's locked frame. **Use current frame** carries the same position to the new frame. Check that it still points to the intended detail.

## Return to a shot in Blender

After export, [build a handoff](../docs/PINS.md) from the JSON and its release-checked movie. The report shows each pin, adjacent decoded frames, the shot ID and the one-based render number. Optionally compare a second edition. A changed or trimmed picture still has its original Blender shot and frame number. The report never places a pin on the second film for you.

## Trace a note across passes

Choose **History** beside **Resolve** or **Reopen**. The number counts recorded actions. The current note appears at the top, followed by the newest changes first. An edit shows the previous wording and any changes to timing, pin, category or severity. Times in seconds refer to the movie. Dates use your device’s local time. Choose **Show earlier activity** for the next 20 entries.

Creation, edits, resolution, reopening, import and copying to another cut each add an entry. Saving an unchanged note adds nothing. A copy records the source movie ID and whether the original had been resolved. Older notes begin with their first recorded action. The desk never guesses a creation date.

**Exports include earlier wording.** Editing a note keeps the text it replaces. Deleting the note also removes its history from the active review and future exports. **Undo** restores both during the short undo window. Existing downloads, separate source reviews and older browser backups keep their copies. Check the storage status before closing.

## Shortcuts

| Key | Action |
| --- | --- |
| Space | Play or pause |
| Left / Right | Step one review frame |
| Shift + Left / Right | Move one second |
| N | Pause and mark the frame |
| P | Pause and place a pin |
| Escape | Cancel placement or leave the note field |
| Ctrl + Enter or Command + Enter | Save a note while typing |
| [ / ] | Previous or next visible note time |
| G / M | Toggle phone guides or timeline markers |
| V | Mute or unmute |
| B | Add or switch the comparison cut |
| S | Toggle time and source matching in a generated comparison |
| ? | Open the shortcut sheet |

While typing or using a menu, ordinary keys stay with that control. Escape leaves the note field while preserving text. Space on a focused button activates that button. On small screens, **Notes** jumps to the list below the picture.

## Identify a cut

The ten characters beside the storage status identify the open movie. Click or tap them for the full SHA-256. The desk compares all 64 characters. Renaming a film or loading the same bytes in A and B gives you the same notes and review rate. Changing even one byte starts a separate review, including changes to container metadata. A digest identifies the movie bytes. Anyone with the JSON can edit its contents, so check who supplied it.

You can play, pin and add notes while **Checking cut** is visible. Notes stay in memory until the check finishes. The desk then combines them with any saved review for that cut and enables Import, Export and the frame-rate selector. Films up to 8 MiB can use Web Crypto. Larger films use a local background worker that reads 2 MiB at a time.

**Export before closing** and check that the download completed. Browser storage can be cleared or scoped to a particular HTML file. Drafts stay in the open page. If storage fails or an existing record changed elsewhere, export a separate copy. If the movie cannot be identified, the desk turns off automatic recall and saving. **Export unverified** creates a version 1 backup without a cut ID. Reopen the movie in a browser that permits local workers to import a review with an ID.

## Move notes between reviews

- **Export** normally writes a version 2 Pika review JSON with the full `film.sha256`, base name, byte count, duration, review rate and notes. Each note includes an ID, elapsed seconds, frame, timecode, category, severity, plain text and resolution state. There is no movie data or directory path. Review the file before sharing.
- Both versions accept an optional `history` array on each note. Actions are stored oldest first with a UTC timestamp from the device. Edit entries keep only the fields they replaced in `before`. Import and copy entries record `sourceSha256` and `wasResolved`. An invalid history stops the entire import. Older players may drop this field when saving. Keep the original export.
- **Import** accepts version 2 and older version 1 files. A matching digest works across renames. A difference in rate, size or duration asks for confirmation. A missing version 2 digest or malformed digest stops the import. The page never uploads movies or notes.
- **Different cut** defaults to Cancel. To carry feedback onto a revision, choose **Copy for recheck**. Copies reopen at the same elapsed times and retain the previous movie's full ID in `sourceSha256`. Inspect the timing and pin on the new edit, then resolve each note. The source review stays unchanged.
- **Unverified review** requires confirmation even when the file details match. This applies to version 1 JSON without a digest and to **Recover**, which offers older browser notes found by name, byte count and last-modified date. Check the movie yourself. Recovery keeps resolution states and leaves the original browser record in place. Notes without a known source show **Unverified source**.
- Imports keep the active review rate. Duplicate IDs and times outside the film are skipped. Existing notes win, including earlier versions of an edited note. For an exact restore, use a fresh browser profile and set the matching rate. Import accepts up to 5,000 notes and 8 MiB per file.
- A pinned note adds an optional `"pin": {"x": 0.25, "y": 0.75}` field. This points one quarter across and three quarters down the picture, excluding player margins. Each coordinate must be a finite number from 0 through 1. A malformed pin stops the entire import. Older time-only notes still load.

## Frame precision

- The clock reads **HH:MM:SS:FF** and the frame count begins at zero. Time is measured from the start of the file. The player uses a manually selected integer frame rate, independent of playback speed. It does not read embedded timecode or detect variable rates. A 24 fps file should remain set to 24 fps even when playing at half speed.
- Stepping requests a browser seek just inside a frame interval. The displayed frame number is the requested review position while seeking. Wait for the picture to settle before judging a cut. Browser decoders, seek latency, fractional or variable frame rates and timestamp rounding can produce adjacent or repeated pictures. Verify critical edits against the timeline or decoded source frames.

## Quick playback and pin tests

1. Open a local clip. Click to play, click to pause and step a frame. No note should appear. Start a pin and cancel it. The picture should still toggle playback.
2. Save two pins on different details of one frame. Step away and back, then select each timecode. The amber ring should switch between details. Resize the window and toggle guides, markers and the eye independently. Both points should stay aligned.
3. Edit one note, clear its pin and save. Export, then import into a fresh browser profile with the same clip. Check that both notes return, one with a pin and one without. A second import should add no duplicates.
4. Compare the full movie ID with `sha256sum movie.mp4` on Linux or `shasum -a 256 movie.mp4` on macOS. Open a renamed copy in B and change one note. Switch to A and check that the edit is there.
5. Replace B with a different export under the same filename. Check for a different ID and separate notes. Import A's review and cancel. Repeat with **Copy for recheck** and verify the notes are open in B and unchanged in A.
6. Edit the wording in B, move a pin, resolve the note and reopen it. **History** should show each change and the earlier copy. Export and import in a fresh profile. Check that the timeline gained an import entry. Delete the note, export again and confirm that the note and its earlier wording are absent.
