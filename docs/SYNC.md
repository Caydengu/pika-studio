# Review picture cues against the voice and Foley

From the studio root, after mixing the reviewed take, run the following.

```sh
python -m studio.sync_report
python -m studio.sync_report --variant wide
```

Open `build/habakkuk/sync.html` or `build/habakkuk/sync-wide.html` locally. Each is a standalone HTML file with inline plots and a print layout. Choose a time in the index to jump to a card. Select its timecode to return. For a paper review, use the browser’s Print command and switch off browser headers and footers.

Use `--episode NAME`, `--build-root PATH` and `--variant NAME` to match the edit. The build root is the directory containing the episode’s build folder. Use `--output FILE.html` to save a distinct snapshot.

## Review with picture

For a full cut assembled from the current house mix, keep its matching `.cut.json` beside the movie. This example creates a separate report with excerpt links.

```sh
python -m studio.sync_report --movie build/habakkuk/habakkuk.mp4 --output build/habakkuk/picture-sync.html
```

This option needs FFmpeg. It checks the movie hash, cut receipt checksum and current cut inputs, including the active variant, source recipes and house audio. A matching full-length proof is acceptable. Partial cuts, silent cuts and external mixes do not qualify. The command makes fresh diagnostic clips extending up to one second on either side of each moment. Coincident labels share one clip. Keep the HTML and the newly named sibling clips folder together when moving the report. Earlier clips are left alone. These excerpts are re-encoded. Inspect the original movie before judging a one-frame difference.

## Read one card

- The clock shows hours, minutes, seconds and frames. Global frames and per-channel samples begin at zero. Blender shot frames begin at one. The heading distinguishes a cut from an event inside a shot. Event IDs remain visible even when they match the shot name.
- The dashed line is the scheduled frame. The top plot measures the edited dry narration and the bottom measures the stereo Foley stem. Bars use root mean square amplitude over 5 ms, with both channels contributing to Foley energy. The fixed scale runs from −60 to 0 dBFS. Time beyond the movie stays blank.
- The top triangle marks the closest estimated word start from 125 ms before the cue up to, but excluding, 175 ms after. Ties go to the earlier word. The phrase shows nearby **spoken** tokens, which can include pronunciation spellings. A dash means no aligned start in range. A word already underway at the cue may still be shown. Words are selected by proximity. Verify their meaning before treating one as the intended anchor.
- The lower triangle marks the beginning of the strongest Foley bin in that interval. Equal peaks use the earliest bin. A silent or subthreshold window has no marker. Negative offsets occur before the scheduled frame. A peak may be a tail, ambience or another effect.

On the 1,368-frame Habakkuk edit, frame 99 carries both `ice_word` and `crest`. Frame 737 carries the `lake` cut and `roof` event. At frame 445 the first ice knock and the louder fracture are deliberately separated. Listen for the consonant in “cracks” and watch for the first visible split. Moving the largest peak onto the frame would change the design.

## Trust and limits

The report requires a reviewed English take, dry timings, pause edits, current house master and receipt, and the conformed `voice.flac` and `voice.words.json`. If `mix` names a Foley stem, the matching stereo `foley.wav` must also be available. A narration-only mix (`"mix": {}`) displays just the voice and ignores old effects files. It rebuilds the voice and word clock in temporary storage and compares them to the active files. It checks source and mix inputs before and after analysis. It never changes the active mix. If the take has changed, review the transcript and timing before mixing again.

The hashes at the end describe one snapshot. A failed retry leaves any earlier report in place. Check the command result and regenerate after changes. The plots measure pre-encode audio. They cannot establish first visible action, speech intelligibility, or what survived AAC encoding. Watch and listen to the full cut and run the separate [delivery checks](DELIVERY.md).

The 57-second edit has 31 named events and 14 internal picture cuts. Several share a timestamp. The report preserves the 45 labels across 30 unique moments. The section at frame 800 and the air in the duct at 900 have separate checks. For any new edit, derive these from `python -m studio events`.

## Shape the spoken line

`level_rides.dialogue` uses the same timing as the other stems. Each point gives an event or zero, a signed offset in seconds and a gain in dB. The mixer interpolates in dB, holds the first and last values beyond the curve, and sends the adjusted dialogue to the music ducking circuit. Restore zero at the end of a local correction. For instance, the pilot eases the attack of “Project” and returns to unity as the next clause begins.

A ride does not change the transcript, word alignment or edit clock. A breath edit only affects space between words. Rebuild the mix and listen in context whenever either changes.
