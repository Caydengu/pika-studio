# Make a 60–90 second history Short

**Choose the one change in understanding the film will deliver.** The pilot asks how far an apparently impossible proposal got. At 29.17 seconds a runway gives way to a roof. The first was proposed, the second represents the small test model. An uninterrupted line across the cut lets the audience see the difference in scale while the words identify what actually floated.

[Production audit](../research/audit/README.md) · [The pilot and its sources](../episodes/habakkuk/edits/breath/README.md) · [Test results](../research/audit/pilot.json)

## Start with one command

After the [normal Python setup](../README.md#inspect-a-story-before-rendering-it), run from the repository root. This first command reads the registered pilot sources, director’s notes, catalogue decision, material files, narration timings, pauses and captions. It needs no Blender, network, rendered frames, movie or local mix. It does not create or change production media.

```sh
python -m studio.history --recipe examples/history/habakkuk.json --room first
```

Open `build/habakkuk/edits/breath/review-first/index.html`. The story page lists the sourced picture plan. The front page compares actual views, text and word timing, then suggests what to review. For another pass, change the name. Omit `--room first` for JSON on standard output only. The [recipe](../examples/history/habakkuk.json) groups review inputs for one exact edit. It never chooses an executable, a master, a network request or a destination.

**A first outline.** Before creating an episode, estimate a script directly. The Hatteras exercise is deliberately shorter than the current series range. The second command simulates an estimated 41 seconds of reading plus six seconds reserved for the picture, which exceeds the example’s 44 seconds by three.

```sh
python -m studio.history --brief examples/hatteras/brief.json
python -m studio.history --brief examples/hatteras/brief.json --read-seconds 41 --pause-seconds 6
```

**After making your own [sourced plan](START.md)**, replace `hatteras` with its episode name. A board works without images, a sound recording or timed captions. Keep an incomplete voice folder out of estimates. If a recording exists, the studio requires its reviewed transcript, word clock and pause edits.

```sh
python -m studio.history --episode hatteras --room story
python -m studio.direction --episode hatteras --template > build/hatteras/first-notes.json
```

A minimal recipe contains `{"schema":"pika-history-recipe-v1","episode":"hatteras"}`. Copy the [pilot example](../examples/history/habakkuk.json) to add optional JSON paths relative to the checkout root. Use `episode@edit` or a source episode with `variant`. For a series of catalogue leads on one shot, repeat that shot with a common reviewed decision. Compare events to actual spoken words using `[event, line, word]`. Use the original CLI flags with `--episode` instead of a recipe for ad hoc checks.

## The production order

### 1. Decide what is worth seeing

Write a plain answer, then the question that would make the answer surprising. Identify a source that could prove it wrong. Rank the story against alternatives on the strength of the visible evidence, the consequence for a person, a credible reversal, the availability of permitted originals and the one thing only reconstruction can show. Record dated reach and exposure time separately. Reach can suggest what to explore. It cannot predict this film’s retention.

Make a first board with exactly one visual job per beat. Start with a visible contradiction already happening in the first second. Delay the answer long enough for the viewer to look. At the end, return to something familiar with a different meaning. Here is one possible 75-second structure. Move the boundaries to suit the evidence.

| Time | What an audience should be able to do | Likely material |
|---|---|---|
| 0–4 s | Recognize an object and see the puzzle. | One strong view, then its consequence. No logo. |
| 4–17 s | Know where and when the problem mattered. | A dated photograph, a witness or a short piece of film. |
| 17–33 s | Understand one relationship they could not see before. | A camera move, restrained map or matched section. |
| 33–47 s | Predict the outcome, then discover what actually happened. | One protected reveal. Let the image, key word and caption arrive deliberately. |
| 47–66 s | Understand the cost, exception or reason things changed. | A second record, human consequence or specific physical constraint. |
| 66–75 s | Recognize a trace of the opening image and answer the original question. | The surviving object, a dated record or a clearly stated interpretation. |

For 60 seconds remove a subordinate explanation. For 90 seconds use the additional space for another source or complication that changes the answer. Do not stretch a finished minute by default. Plan most views around **1.5–3 seconds**, flag sub-second changes, and allow **3–5 seconds or longer** when an unfolding action rewards attention. Watch for multiple redirects inside one view. A subject crossing the frame, a new caption, a light change and an edit can all compete.

### 2. Choose the evidence before the effect

1. Search [LOC, Commons and Internet Archive](CATALOGUE.md) for a specific place, period and visible action. Example `python -m studio.catalogue --replay examples/catalogue/brooklyn.json` reads only the saved lead. Live requests are explicit. A title is a lead.
2. Open the accession record and the chosen copy. Separate event date, recording or scan date, interview date and upload date. Verify what rights cover the actual picture and audio. Record creator, credit, collection, locator, stable URL, exact bytes and any restriction. Resolve conflicting durations by inspection. Do not apply an in-point from one transfer to another.
3. Record the [archive decision](ARCHIVE_DESK.md) with what the source establishes, what it leaves open and what the crop removes. For film check selected frames, playback rate, holds and replacement audio. [The pilot test](../research/audit/ARCHIVES.md) exercises both a photograph and moving footage. Use an unmodified original for evidence, preserve inscriptions, and identify any illustrative animation as such.
4. Use [picture claims and sources](EVIDENCE.md) separately from [direction](DIRECTION.md). Explain proposals, estimates or illustrative views in narration and the matching caption. Keep the spoken meaning legible with the sound off. Add credits and disclosure in the description. If a distinction would remain unclear, change the sentence or the shot before polishing.

### 3. Direct the reconstruction and lock the reading

Give each artist the validated shot packet. Include the exact source excerpt and its uncertainty, retained frame range, visual anchor, timing cue, camera, light, likely failure and one test. For example, use this as a starting brief for the next scene review.

> Find the single object that connects these two views. Identify the source of its dimensions, the surfaces that remain unseen and the period details we can actually verify. Decide where the eye should already be when the word arrives. Describe the light that should affect both the object and its surroundings. Name a visible error that could disprove the match. Show the closest approach and the two sides of the cut. Keep the camera fixed while comparing changes to a material.

The [60-second pilot](READ_BUDGET.md) has 131 displayed words, 138 expanded English units and 133 timed performance tokens. **45.86 seconds** includes small gaps within the delivery. **14.14 seconds** combines the lead, tail and 16 interior gaps of at least 0.5 s. It is not continuous dead air. Use a stopwatch read of the hardest passage, pronounce dates and place names aloud, and reserve a breath for each discovery. The [audio comparison](../research/audit/SOUND.md) explains how to try a different voice on the same lines. Keep the approved dry take, align the actual performance, protect the pauses and build music and effects around it. Review one quiet listen in mono and one on a phone.

### 4. Spend realism where viewers can test it

| Check in order | Tool and evidence to keep | Escalate when |
|---|---|---|
| Camera, chronology, scale | [Photo match](PHOTO_MATCH.md) with known calibration, dimensions, separate fit and check points. [Coverage experiment](../research/audit/CAMERAS.md). | No independent lens, scale or date. Use a labelled interpretation or a different view. |
| Material size, normals, weathering | [Material inspection](MATERIAL_CHECK.md). Match the repeat size to the object. [Check projected detail](MATERIAL_CHECK.md#does-the-camera-run-out-of-texture-detail) at both sizes. Check contact, a moving highlight and the smallest intended framing. | A wet patch, chipped edge or dent disagrees with a reflection, roughness or relief. |
| Light and headroom | [Linear EXR study](LINEAR.md) on selected risk frames. Keep the earlier view transform and a lower exposure proof using the same scene and lens. | A colour transform hides texture or the sky, shadow and mirror cues disagree. |
| Water, cloth and secondary movement | [Water response](WATER_FIT.md). Keep displacement and contact on a common clock. Use a consistent footprint for each object. | Fast motion, scale changes or a silhouette suggest floating, sliding or missing weight. |
| Appearance over time | [Preview](PREVIEW.md), [continuous motion](MOTION_CHECK.md), [local bright changes](GLINTS.md). Compare the ungraded frame, the grade and the decoded output. | A texture crawls, a bright point appears for one frame or a blur looks painted on. Diagnose before adding samples. |

Start in Blender Cycles. A specialized renderer is a candidate for a measured bottleneck. Keep lens, crop, colour, motion, duration and hardware fixed. Compare preparation, peak memory, iteration cost and a short sequence at final size. For a plan only, `python -m studio.linear --episode habakkuk --shot threshold --frames bookends` reports the storage budget without opening Blender. A pass on synthetic data or one still cannot certify a new sequence.

### 5. Inspect the actual master

The optional strict pass requires a [captions-only master and its three adjacent reports](CHECKED_PICTURE.md), the matching checkout and the matching **local house mix**, including its reviewed word and mix records. It reads the finished master. It does not need the PNG cache and does not turn a preview into an approved master. Use the [edit notes](../episodes/habakkuk/edits/breath/README.md) to restore the project. On a machine that has only the delivered files, the individual retention and light reports can do a narrower check.

```sh
folder=build/habakkuk/edits/breath
python -m studio.history --recipe examples/history/habakkuk.json \
  --movie "$folder/Habakkuk-Final.mp4" --room master
(cd "$folder/review-master" && sha256sum --check SHA256SUMS)
```

Open `review-master/index.html`. Each view on the strip links to the cut where it begins after the first. The export stages its checks, reads the inputs again and provides hashes. Keep this folder private when it contains restricted images or unreleased work.

| Review page | What to inspect |
|---|---|
| Story & sources | Follow a picture back to the claims, references, crop and artist’s instructions. The script here is intentionally untimed. |
| [Across the cut](CUT_SHEET.md) | F487 inside `pulp`, F700 where the test model appears, F1084 where a cost line continues over the chart. Compare a landmark in the frame pair and save your own measurement. |
| [Type at 270 and 360](TYPEPROOF.md) | Read every caption in context. Pay attention to short first and last words, busy highlights and the effect of two lines during transitions. |
| [Light & motion](GLINTS.md) | Watch the strongest changes at speed. The 20 diagnostic sections follow 19 source clips and the internal switch. The 18 uninterrupted views also combine two continuous joins. |
| [Audience intervals](RETENTION.md) | Follow any interval link to see the actual view, source clips, cards, aligned words and events. F numbers in this room and its cut sheet start at zero. Source frames count from one. Attach measured audience data only after release. No analytics are inferred. |

**Watch what the archive seems to prove.** The source section lists every card and aligned line over a record, even those entirely within one shot. In the pilot, “some Atlantic convoys” arrives at F180. The photograph stays through F184. The five frames before the change at F185 could imply we know what happened to those particular ships. The record establishes the convoy picture. Additional sources establish the broader claim. Ask a new viewer what they inferred. The list marks line claims missing from the picture notes, including the separate owners of shared cards. It does not determine their truth.

In `archives[].context` the intersection of a card and the archival shot uses `[start, end)` frames. The corresponding voice overlaps are clipped to the shot in seconds at word-clock precision. A line span can include silence. A missing take or unplaced line cannot supply that span. Look at the actual words before deciding to change the cut.

In the JSON, `caption` refers to one card covering both sides of the boundary. `caption_lines` spans from a line’s first card to its last, including any intervening gap. `speech` spans the first and last aligned token of a line, which can include a pause. Each uses strict crossings. The incoming frame belongs to the new view. Claim overlap compares declared IDs. A missing ID may be a deliberate transition or an editorial mistake. When several lines share a card, inspect each line separately. Unplaced lines need a manual listen. The evidence check also compares numeric signs, currency, leading decimals, percentages, degrees and prime marks between script and captions, allowing normal spacing and thousands separators. Spell out feet and inches for the read. Straight quotation marks attached to digits can also signify units. Review those edits in context. Inspect both. If speech is unavailable the corresponding total is null. Check `unplaced_lines` before interpreting it.

Hand the edit to another editor with the optional [OpenTimelineIO review copy](OTIO.md). For detailed sound work use the [listening room](MIXROOM.md). Before release verify [rights, disclosure and credits](UPLOAD.md), full-picture and audio checks and the exact selected file. For [Shorts over one minute](https://support.google.com/youtube/answer/15424877?hl=en), an active Content ID claim can block distribution globally. Keep the analytics export tied to the approved version and log corrections in [the revision history](../review/REVISIONS.md). A successful desk run always leaves `publication_approved` false.
