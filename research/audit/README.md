# Pika Studio · The next history Short

**Keep Blender Cycles. Start the next film by finding the piece of evidence that makes the ending surprising.** Spend the 3D budget on the view the camera could never have caught. The pilot’s strongest example is the change from the proposed runway to the roof of the object that actually floated. A continuous line across two pictures makes an argument about scale in a fraction of a second.

[Eight-page decision brief](History-Shorts.pdf) · [Run the updated workflow](../../docs/HISTORY.md) · [Check the existing minute](pilot.json) · [Trace the sixteen posts](POSTS.md) · [Look up a repository](REPOSITORIES.md) · [What else we tested](DISCOVERY.md)

This is a production audit of [the approved version](https://github.com/Caydengu/pika-studio/tree/bfe65797da6c9dfb6f03f852a766ea0600fad571), dated 16 December 2026 UTC. The film, mix and release remain unchanged. The new work consists of research, review tools and isolated numerical tests. No episode footage, new voice, paid generation, public upload or replacement master was produced.

## What to do differently

| Decision | Evidence behind it | What changed in Pika |
|---|---|---|
| Give a viewer one thing to follow. Start on the question. | [Kundel’s process, Sutro and 14 more posts](POSTS.md). The line in F699 and the ridge in F700 differ by about 2% in apparent length. | [Direction sheets](../../docs/DIRECTION.md) link the anchor, cue, camera, light, risk and check to the actual edition. The [cut sheet](../../docs/CUT_SHEET.md) lets an editor mark the line on both sides. |
| Use originals for what a camera witnessed. | Two [catalogue entries](ARCHIVES.md) citing NARA 80287 list 388.56 and 413.45 s. Even an accurate timecode can point to the wrong picture. | [Catalogue](../../docs/CATALOGUE.md) searches three collections. [Archive desk](../../docs/ARCHIVE_DESK.md) compares leads to the selected file, rights, crop and chosen frames. An editor decides. |
| Fit the viewpoint before adding detail. | In [89 camera records](CAMERAS.md), a twelve-point fit lowered reserved-point RMS error in 291 of 385 completed comparisons against six. The median gain was 0.64 px. Simply choosing the widest-spaced points was unreliable. | [Photo match](../../docs/PHOTO_MATCH.md) solves a calibrated camera, checks unused landmarks, describes coverage and withholds a failing pose. It cannot establish an unknown historical lens or scale. |
| Start with the surfaces that move or reflect. | [Material and engine audit](REALISM.md). The pilot’s asphalt repeats at 10.31 m versus a 3 m measured source patch. An [exposure check](../../docs/LINEAR.md) retained highlight distinctions that a display transform merged. | [Material checks](../../docs/MATERIAL_CHECK.md), a [water footprint study](../../docs/WATER_FIT.md) and an optional linear-light capture path. Only the data path was exercised for linear light. Visual acceptance awaits a new sequence. |
| Budget for looking and listening before adding more words. | [The selected minute](SOUND.md) has 45.86 s of reading and 14.14 s including the lead, tail and larger pauses. [Two other edits](CYRIL.md) using the same MP3 differed by more than a frame for 36 of 39 identical lines. | [Read budget](../../docs/READ_BUDGET.md) tests 60, 75 and 90 seconds. Keep the performance, pauses, captions and picture events on separate measured clocks. |
| Review camera changes independently of filenames. | The [decoded review](SIGNAL.md) corrects the old count. **19 clips, 18 views, 17 picture changes**. Twelve views last 1.5–3 s. The fastest opening disturbance happens inside a continuous view. | Shared view timing now handles internal camera changes and continuous joins. [Across the cut](../../docs/CUT_SHEET.md) samples 19 boundaries and labels both kinds. |
| Keep type restrained and use the richer UI for the editor. | [Motion review](MOTION.md) and [caption proofing](../../docs/CHECKED_PICTURE.md). A small label can compete with both the action and the spoken caption. | The caption-only edition now works in the review tools. Inspect at 270 and 360 px. Check changing light at native size and compare against the master. |

## Where to spend the next day of production

**First, test a photograph-to-reconstruction cut.** Pick a publicly usable place with a date, known scale and independent viewpoints. Keep the uncropped still and a second angle out of the artist’s final comparison until the geometry is fixed. Check how quickly a viewer recognizes the place and understands which image is archival. Keep the same light, framing, meaning and duration while changing one variable.

**Next, compare a moving surface and light.** The [frame records](REALISM.md#where-the-time-went) contain **39,013.118 seconds** of summed full-size frame work. Flight, the pipe scene and the archival print accounted for **54.13%** on only 298 of 1,440 pictures. Jobs overlapped. Do not turn that sum into a wall-time prediction. Test 36–72 consecutive frames around the highest-risk moment and time preparation, repair and review too. For a print, compare a simple faithful treatment against an elaborate physical staging. Pay for the elaborate treatment only when it helps us see something.

**Then audition the storyteller.** Keep the continuous, directed local read and independent dialogue, sound and music tracks. Compare a consenting human read or an original licensed ElevenLabs voice against the current voice on identical lines. The [audio study](SOUND.md) includes OpenAI and provider-specific limitations. Judge recall, pronunciation, warmth, pacing and edit effort blind before changing the default.

### Decisions that can wait

- **Unreal and custom rendering.** Keep the pilot’s Blender version available for replay. Compare a maintained LTS build before adopting it. Try Unreal when a recurring set needs rapid relighting or previs, with a matched camera and the same baked motion. Test custom C++, GPU or Metal code only on a diagnosed constraint. [Engine criteria](REALISM.md#which-engine-earns-a-trial).
- **Object and person generation.** Use a disposable non-identifying background object first. Compare proxy speed, hidden surfaces, dimensions, material repair and terms before selecting TripoSR or TRELLIS.2. Keep Anyone3D as a test candidate. No generated likeness carries a historical claim. [Asset alternatives](ALTERNATIVES.md) and [direct project review](WORKFLOW.md).
- **Edit interchange and analytic aids.** Keep the studio’s evidence and exact frame ranges authoritative. The [OTIO review export](../../docs/OTIO.md) is one-way. Use automated shot detection for finding material. [Independent repository tests](DISCOVERY.md) show why source checks have to survive the trim. Actual viewer retention remains unknown.

## Open the review

```sh
python -m studio.history --recipe examples/history/habakkuk.json --room first
```

After [setup](../../README.md#inspect-a-story-before-rendering-it), open `build/habakkuk/edits/breath/review-first/index.html`. This version works directly from the checkout. For the verified master, follow [the additional requirements](../../docs/HISTORY.md#5-inspect-the-actual-master). The [review recipe](../../examples/history/habakkuk.json) binds the edition, notes, material plan, archive decision and two word comparisons. The local report includes checksums and never approves publication.

Look at **F180–184** where the next caption appears over a historical photograph, **F370** where “Ice looked cheap” has no shared claim ID with either view, **F487** inside the specimen shot, **F700** where sight, speech and caption agree, and **F1084** where a cost caption crosses onto a different subject for 17 frames. These are editorial questions. The fact that a cue crosses an image is insufficient reason to move it.

## How much was checked?

- **References.** [16 distinct supplied post IDs](posts.json), with the duplicated Cyril link counted once and both targets of the ambiguous UI link included. [Channel guide](CHANNELS.md) separates direct samples from author reports. Of nine specific suggestions, three had earlier visual samples and six have film-specific creator records without verified playback. [Signal measurements](signals.json) cover 24,844 frames across nine existing files. Direct X access was unreliable. Original links, public mirrors and earlier studies are distinguished in the [post notes](POSTS.md).
- **Software.** [88 entries](repositories.json) resolve to 77 projects at pinned GitHub revisions. **30 use a practice, 22 trial, 25 pass.** The [303 cited file revisions](REPOSITORIES.md#which-code-was-actually-checked) cover all 77, 35 further projects and Pika itself. The decisions concern specific techniques. The work includes file inspection and selected reproductions, with no blanket installation or benchmark of every package. The [Cyril eight](CYRIL.md), [four direct links and workflow libraries](WORKFLOW.md), [motion and interface projects](MOTION.md) and [tool collections](TOOLS.md) retain the individual reasons. See [additional projects](ALTERNATIVES.md) for source-file pins beyond the supplied lists.
- **Production.** Rechecked the master identity, the [1,440 retained PNGs](REALISM.md), [12 selected material files](material_files.json), [numerical exposure calibration](calibration.json), [camera trial](cameras.json), [story and edit evidence](pilot.json), [archive workflows](ARCHIVES.md), [speech timing and mix](SOUND.md). Full data and method are linked per study. Publication, audience response, a new renderer’s speed and the realism of a future film remain unmeasured.

## Rebuild the study offline after setup

The regular production setup can verify the registers. Optional publishing packages are needed only to make the searchable edition or rebuild the PDF. From the repository root, use fresh output filenames.

```sh
python -m research.audit.inventory
uv run --frozen --with markdown-it-py==4.3.0 python -m research.audit.publish --out Pika-Audit.html
uv run --frozen --with reportlab==5.1.3 --with fonttools==4.69.1 python -m research.audit.brief --out Pika-Brief.pdf
```

The first use of `uv` can download optional packages. After caching them use `--offline`. The HTML contains 51 chapters, both project registers, the post notes and six [saved frames](plates/source.json) checked against their original hashes. The internal chapters work offline. External references and GitHub files need a connection and, for this project, repository access.

For an edition that also links to the checked pilot, put a copy of the [complete master review](../../docs/HISTORY.md#5-inspect-the-actual-master) beside the output as `Review/`, including its checksums, and add `--with-review` to the HTML command. It verifies the folder against `pilot.json` and reads the six pictures from the cut sheet. Keep the whole folder together. This option is specific to the saved study. For a new production, use the ordinary `studio.history` workflow.
