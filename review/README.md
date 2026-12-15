# Pika Studio · Review

Open **index.html** in a desktop browser and drop one MP4 on the window, or choose **Open film**. The whole tool lives in that HTML file. It runs offline without a server, account, install or external assets. For broad playback compatibility, use H.264 video with AAC audio in an MP4 container. Some phones open HTML in a limited file preview. Use a browser that runs local JavaScript.

## Review a cut

1. Check the frame-rate selector against the exported movie. The default is **24 fps**. Watch once at normal speed. Use the timeline, individual frame buttons or keyboard to return to a detail.
2. Press **N** or focus the note field for a time-only note. To point at a detail, choose **Pin detail** or press **P**, then click or tap the picture. Either action pauses playback. You can inspect neighboring frames without losing the note's position. Click its time to return, or **Use current frame** to retime the note.
3. Describe the observation and proposed change. Pick **Realism**, **Pacing**, **History**, **Captions** or **Sound** and a severity of **Note**, **Fix** or **Blocker**. Save with **Add note**. A useful example is “Cabin reflection jumps two frames before the cut. Carry the previous reflection through the cut and check at 1×.”
4. Use a marker or a note's timecode to return to the frame. Multiple notes on the same frame share one marker. Filtering the list also filters the markers. Edit the note to record the result or next check, then **Resolve** or **Reopen** it. Deleted notes have a short undo window.
5. Choose **+ B** to load a second film. Switch with **A**, **B** or the B key. The viewer follows elapsed time and clamps to the shorter cut's last frame. Each film keeps its own notes. **Open film** or dropping a movie replaces the active slot. Save or cancel drafts before switching. Export each film separately.

**Phone guides** shade the outer 7% on the left, 17% on the right, 11% at the top and 23% at the bottom of the displayed image. These are working margins for a vertical edit. Check captions against the intended platform's live controls before publishing. Toggling guides or markers never changes the movie.

## Point to a detail

- **Pin detail** outlines the picture in amber. Choose one spot, describe it and save the note. A normal click on the movie still plays or pauses. Escape or **Cancel** above the picture leaves placement without changing the draft.
- While placing with **P**, start at the center or the current pin. Use the arrows to move one source pixel, Shift + arrows for ten and Enter to confirm. The percentages give horizontal position from the left and vertical position from the top.
- Choose a note's timecode with a pin icon to pause on its frame and highlight the point in amber. White rings show other visible notes on that frame. Pins disappear during playback and while seeking. The eye button hides or shows pins independently of guides and timeline markers. Selecting a pinned note brings its pin back.
- To change a saved point, choose **Edit**, then **Move pin** or **Clear pin** and **Save edit**. Clearing keeps the text and time. Moving returns to the draft's locked frame. **Use current frame** carries the same position to the new frame. Check that it still points to the intended detail.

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
| ? | Open the shortcut sheet |

While typing or using a menu, ordinary keys stay with that control. Escape leaves the note field while preserving text. Space on a focused button activates that button. On small screens, **Notes** jumps to the list below the picture.

## Precision and storage

- The clock reads **HH:MM:SS:FF** and the frame count begins at zero. Time is measured from the start of the file. The player uses a manually selected integer frame rate, independent of playback speed. It does not read embedded timecode or detect variable rates. A 24 fps file should remain set to 24 fps even when playing at half speed.
- Stepping requests a browser seek just inside a frame interval. The displayed frame number is the requested review position while seeking. Wait for the picture to settle before judging a cut. Browser decoders, seek latency, fractional or variable frame rates and timestamp rounding can produce adjacent or repeated pictures. Verify critical edits against the timeline or decoded source frames.
- Saved notes and the review rate use browser storage keyed by the movie's base name, byte count and last-modified time. This is a convenience identifier. Distinct movies can share those values. Changing the file, moving the HTML, using another browser or clearing storage can break recall. When storage is unavailable, notes stay in memory for the open page. Drafts are not saved. **Export notes before closing** for a durable copy.
- **Export** writes a version 1 Pika review JSON. It includes the film's base name, byte count, duration, review rate and each note's ID, elapsed seconds, frame, timecode, category, severity, text and resolution state. It contains no movie data or directory path. Note text is plain text. Review the file before sharing.
- A pinned note adds an optional `"pin": {"x": 0.25, "y": 0.75}` field. This example points one quarter across and three quarters down the picture, excluding player margins. Each coordinate must be a finite number from 0 through 1. A malformed pin stops the entire import. Older time-only notes still load. Older players may discard pins when saving. Keep the original export.
- **Import** merges this JSON into the active film by elapsed seconds. A different name, size, duration or rate prompts for confirmation. Duplicate IDs and times outside the current film are skipped. Existing notes win, including earlier versions of an edited note. For an exact restore use a fresh browser profile. Import accepts up to 5,000 notes and 8 MB per file. The page never uploads movies or notes.

## Quick playback and pin tests

1. Open a local clip. Click to play, click to pause and step a frame. No note should appear. Start a pin and cancel it. The picture should still toggle playback.
2. Save two pins on different details of one frame. Step away and back, then select each timecode. The amber ring should switch between details. Resize the window and toggle guides, markers and the eye independently. Both points should stay aligned.
3. Edit one note, clear its pin and save. Export, then import into a fresh browser profile with the same clip. Check that both notes return, one with a pin and one without. A second import should add no duplicates.
