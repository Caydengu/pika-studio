# What we learned from Project Habakkuk

[Watch the final cut](https://github.com/Caydengu/pika-studio/releases/tag/habakkuk-v2) · [Read the historical record](../episodes/habakkuk/source/NOTES.md) · [Browse the full revision log](REVISIONS.md) · [Start another film](../docs/START.md)

An early cut ended with a good picture of rusted pipes on a lake bed. A reviewer had a fair question. What did those pipes have to do with the story?

The fix started twenty seconds earlier. Show air travelling through a bend in a cooling pipe. Let the viewer see the bend again, half-buried in silt, after the narrator explains what melted. The survey supports the surviving ductwork. The particular bend is our invention. That distinction matters as much as the visual match.

**For the next film, choose the last shot while writing the first question.** Sketch both, then find the moment in the middle that makes the ending recognizable. A viewer who can describe what changed has understood more than the project's name.

## Watch the minute with an editor

The selected edit is [`habakkuk@breath`](../episodes/habakkuk/edits/breath/README.md), 1,440 frames at 24 fps with 34 spoken caption cues. These times follow that picture. The [58.04-second labelled edition](https://github.com/Caydengu/pika-studio/releases/tag/habakkuk-v1) and the experiments below have their own clocks.

| Time in the final film | What to watch | A test to repeat |
|---|---|---|
| 0–5.04 s | The whole carrier, then the deck edge. The voice starts at 0.25 s. | Pause before the ice appears. Can a new viewer tell which object Britain was planning? A tight opening made one reviewer think it was the plane. |
| 5.04–9.96 s | The archival photograph arrives before the date. The moving convoy takes over as the sentence continues. | Read the date once, look back at the photograph, then identify the subject. The earlier cut allowed just 1.79 seconds for the print. The print now gets 2.67 seconds and the moving ships get 2.25. |
| 9.96–22.75 s | The chart leaves a gap. A runway fills it. Clear ice cracks, then fibres appear in a block seen from the same angle. | Mute the film. Does the chart explain the need? Does the material change register without a second glance at the caption? |
| 22.75–29.17 s | The carrier stays in view through “So what actually floated?” | Wait for the end of the question. A 0.60-second pause separates it from the answer. The roof and little boat reveal the scale of the real test. |
| 29.17–43.00 s | The camera finds plain lake ice under the roof, shows the cooling system and returns outdoors for summer. | Ask what the team tested and what survived. Someone who says they built the model from pykrete has uncovered a storytelling problem. |
| 43.00–54.54 s | The expense of cooling, the return to the chart and the plane's arrival explain the decision. The roof returns before the melt. | Check the last caption on each object. An early edit let the expense attach to the plane. |
| 54.54–60.00 s | “Decades later” appears underwater. The camera settles, the particles keep moving and nearly a second remains after the last word. | Watch the end once, then loop it. Does the last noun have room to land? Does the time jump belong to the dive? |

### How to decide when to cut

Use **one second as the practical minimum for a new view** and **1.5–3 seconds for most shots**. Flag a quicker change for review. Let a map, physical demonstration or reveal run longer while something legible is happening. Time the viewer's experience across file boundaries. The overflight and the dive each use two adjoining takes. The ice specimen switches camera inside a single take at F487. That gives 18 distinct views from 19 source intervals. Twelve last 1.5–3 seconds. The shortest lasts 39 frames, or 1.625 seconds. Caption changes have a separate rhythm.

[Revision 158](REVISIONS.md#158--give-the-photograph-time-to-register) separated two decisions. First we removed the upper-left titles, rules and measuring line while keeping the old picture timing and sound. Then we compared two caption-only openings. The new cut keeps the earlier 1,393 frames in order and adds 47 from the existing renders. We moved whole spoken phrases, rebuilt the music and effects around them and left the speed of the voice alone. All three model reviewers preferred the revised opening. One reviewer wanted less time after the year. We kept that pause for the photograph.

## Before the next full render

1. **Check the pictures as closely as the script.** Start a [fresh brief](../docs/START.md). Give each spoken claim and each picture its own [source and locator](../docs/EVIDENCE.md), including silent inserts. Mark interpretation, uncertainty and rights. “Nearly 2,000 feet” describes a proposed 600 m runway. A true number under the wrong picture can still mislead. For five frames, an early caption implied that the giant ship had floated.
2. **Give the archive a specific job.** The February 1942 convoy photograph, U.S. Navy 80-G-2411, shows a convoy near New York. The image cannot establish a gap in air cover for these ships. The other scenes are illustrations or reconstructions. The description accompanying the captions-only version should distinguish the proposal from the experiment, credit the photograph and identify the invented details and synthetic narration. Save the [exact image, treatment and credit](../docs/ARCHIVE.md). Check full framing and movement before cropping historical footage for a phone.
3. **Build the sound while the camera is cheap to change.** Record continuous reads. Listen to “Habakkuk,” “pykrete” and “divers” in context before accepting word timings. Try [dry voice, isolated effects, mono and the complete mix](../docs/MIXROOM.md). The first isolated ice fracture sounded like a gunshot. Smaller contacts, the wooden surface and the spoken setup made it easier to place. Leave room for the surf to finish the question. End listening excerpts on a complete thought even when the picture cuts mid-sentence.
4. **Spend detail where a viewer judges scale.** Compare a familiar object at two distances. Inspect feet against the deck, the rowboat against the ripples and frost against the metal joint. Check the horizon, silhouette, contact shadows and reflections before changing the colour. Play the moment before, during and after a splash or cloud crossing. A still hid a lamp flare and a repeated spray pattern. [See the deck trials](DECK.md) and [the controlled colour comparisons](COLOUR.md).
5. **Reserve space for reading.** Block the shot with the real caption and inspect the [weakest background of each hold](../docs/TYPEPROOF.md) at phone width. Keep the subject and verb together when the viewer also needs to inspect an action. Try a graphic only when it explains something a viewer otherwise misses. In this film the narration and caption carry the qualified runway length. Keep a separate subtitle file for editing and check for double captions in playback.

![Four moments in the side view, with dark water separating the impacts in the revised lower row](plates/hits.jpg)

*Two layers were painting the same white water. Pulling back the general wash let the individual impacts read. Check the result at speed.*

## What to check before handing it over

| Risk from the pilot | Next production check |
|---|---|
| An impressive still hides a bad cut. | Make a [board](../docs/BOARD.md) with first, middle and last frames, then screen moving proofs. Ask for a silent first impression before revealing the alternatives. Swap screening order. Record whether the reviewer saw continuous motion, sampled frames or sound alone. |
| One costly camera distorts the budget. | Sample each setup. In the [earlier 4K survey](RENDER.md#full-size-pictures), flight and pipes accounted for 16% of the pictures and 43% of render time. Count reused frames across edits once. Logged render work excludes modelling, editing and rejected takes, and simultaneous jobs overlap. |
| A successful render contains black water. | Read the Cycles log and inspect the image. Test shader attributes against simple control patches. Verify the actual moving mesh and [shutter](SHUTTER.md) after reopening a relocated scene. A matching silhouette can hide a [100-fold scale error](../docs/LENS.md). |
| A review note points to another cut. | Record the movie hash, shot, source frame and image digest with each [pin](../docs/PINS.md). Preserve the approved take. Compare changes at the same source picture, then play both at normal speed to judge rhythm. |
| The file plays but the wrong sound or words travel with it. | Pair each edit with its own captions and mix. Check the [stem sum](../docs/NULL_TEST.md), decoded ending, picture timestamps, caption timing and audio peaks. Compare the encoded BT.709 luma directly when checking brightness. A grayscale conversion made the underwater scene appear darker in the test. |
| A handoff works only on the original machine. | Open a fresh checkout, relocate the assets, check private paths and credits, verify package hashes against the intended edit and reopen sample scenes. Inspect the compressed sharing copy for moving water, fine type and quiet speech. Give the viewer one obvious film to play. |

## The next screening

Ask a first-time viewer what they expect after five seconds. After the film, ask what actually floated and what the divers found. Save their wording before showing another cut. Agreement among model reviewers can guide an edit. It cannot predict audience retention. This study has no live audience results.

After publication, record the exact uploaded movie, date range and traffic source. Compare stayed-to-watch, viewing duration and replays with similar shorts. For a drop, inspect every picture and line in the [retention interval](../docs/RETENTION.md) and try one change at a time. A dip alone cannot identify its cause.

## Production records

- [Direction and visual references](../research/DIRECTION.md) · [Channel, software and workflow studies](../research/README.md) · [Next story candidates](../research/NEXT_FILMS.md)
- [Opening](OPENING.md) · [First full screening](ROUGH_CUT.md) · [Narration and effects](LISTENING.md) · [Competing edits](TEMPO.md) · [Final timings](../episodes/habakkuk/edits/breath/edit/holds.json)
- [Revision log](REVISIONS.md) · [Render measurements](RENDER.md) · [Offline review player](README.md) · [Directing exercises](../docs/DIRECTOR.md)
