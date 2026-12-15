# How much did the first shot promise?

Show one opening before asking anyone to compare edits. In the Habakkuk test the camera starts over a proposed runway. One version goes to a 1942 convoy photograph. The other goes straight to the moving ships. Stop at the end of the ice wall shot, before either version gives the explanation. When someone tells you what they expect next, listen for the promise the film actually keeps.

## Try it

Open `Habakkuk-First-Look.html` as a file in a current browser. It includes four 540 × 960 work prints, an open font and the questions. Set the device volume first. **Just compare the clips** is the fast path for an editor. It never records a first impression. **Watch once** hides the clip label, plays one opening and asks whether you would stay and what you expect to learn. Save the response before closing the page. Answers remain on the device unless the viewer shares a file.

This is an editorial check. The clips vary in line reading, timing, cut point and title dwell. They run for 92, 100, 108 and 121 frames at 24 fps. No honest comparison isolates a single change here. Every cut identifies the imagined carrier as a proposed design. Never test a version that hides this distinction.

## Collect a small round

1. Keep the key separate. Use a neutral file name when sharing the HTML. Leave the comparison, the subject and the team's preference out of the introduction.
2. For a new viewer, open the file afresh. By default the page draws one opening at random. For balance within a group, append `#1`, `#2`, `#3`, then `#4` to the file URL and reload between viewers. `#5` starts the next group. The URL number rotates through the clips sorted by hash. A new export can change the order.
3. Decide in advance how many people to approach and how to split sound-on and muted screenings. Check what the person really heard. A browser cannot measure the room or the phone's speaker switch. Prefer an interruption-free setting. Prior viewers and interrupted sessions can still leave notes.
4. Offer the answer download after the first viewing. **Finish** locks it in that page before showing comparisons. Never ask for personal details. If people want to contribute their JSON, review it privately. A reload can generate a new ID. Agree on one response per person. The app does not identify viewers.
5. Read expectations before revealing the directors' choices. Someone expecting a floating runway built in full has read the image differently from someone asking how far the proposal went. Look for that difference even in enthusiastic answers.

From the checkout, substitute the saved key and response paths in this command.

```sh
python -m studio.firstlook read build/trial/key.json \
  build/answers/first-look-*.json > build/first-reactions.json
```

The release key for the included four openings is `Habakkuk-First-Look-key.json`. Each row of `first_uninterrupted` contains counts for one clip and sound setting. `all_answers` retains the comments and interruption flags. Treat the files as private feedback. No upload, cookies or local database are involved. Duplicate response IDs, out-of-range assignments, unknown fields, foreign studies and changed key receipts fail import. Checksums catch mistakes. A person with file access can edit or fabricate a response.

## Make the next test

Start from two to six captioned edits of the same story. For each, keep the checked `.mp4`, `.cut.json` and `.checks.json` side by side. Use one resolution, frame rate, parent revision and stage throughout. For checked full-length previews run `studio verify` with the applicable proof scale before export. Delivery files use the [master checks](DELIVERY.md). Choose a shot boundary one to twelve seconds from the start that leaves the question intelligible. The boundary can land at a different time in each cut.

```sh
python -m studio.firstlook build build/proof.mp4 \
  build/habakkuk/edits/short/proof.mp4 \
  --before convoy --out build/trial
```

The exporter decodes and trims at the exact frame and corresponding sample. It makes a phone-size H.264/AAC excerpt, retains the film's audio level, strips source metadata and checks the decoded frame count and duration. Listen to the final syllable before sharing. An AAC boundary that measures correctly can still clip speech. The test page checks its embedded clips locally. The separate key binds them to the sources, their technical reports, the question template and the type assets. Keep both original files to interpret earlier results.

**Interpretation.** An answer measures a stated intention after forced exposure. Participants cannot swipe in the middle of this test. Self-selection, device familiarity, playing sound and phrasing can all influence the result. The browser checks used synthetic answers. They provide no evidence about a real audience. For observed drop-off, compare a published cut to its own [retention report](RETENTION.md).

## When the edits part company

**Habakkuk-Two-Openings.html** compares the two release hooks. The first asks how far Britain got. The second announces what Britain planned. A test that stopped both edits before the moving convoy would reveal a photograph, a year and part of the next line only in the longer clip. Use the *last shared shot* as the endpoint instead.

```sh
p=build/habakkuk/edits
python -m studio.firstlook build \
  "$p/feature/masters/Habakkuk/Habakkuk.mp4" \
  "$p/short/masters/Habakkuk-45/Habakkuk-45.mp4" \
  --through island --out build/two-openings
```

The two clips show 118 and 97 frames, respectively. They include the entire last shot as trimmed in each edit. `--through` requires a following shot and keeps its identity in the private key. The end must fall between one and twelve seconds from the start. The alternative `--before` still works for a shared first excluded shot. Both options preserve the original edit order and audio timing.

Keep **Habakkuk-Two-Openings-key.json** with this pair. The answers from the older four-way viewing use a different key. To compare the two hooks with cold viewers, assign two fresh people to each sound condition, one per edit, then repeat in blocks. Ask what they expected *before* showing the other version. Check whether they ask what actually floated or assume Britain built the ship. Keep those answers alongside the yes/no decision. A misleading hook can win the latter.
