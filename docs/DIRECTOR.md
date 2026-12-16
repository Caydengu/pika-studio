# Direct a short in Pika Studio

Use one prompt at the point where a decision needs making. Each produces something small enough to inspect before committing the rest of the film. Replace bracketed fields for a new episode. For a first run on **Britain’s Ice Aircraft Carrier**, start at **4** to compare the two openings, or **6** to review the material change.

[Why these exercises](../research/WORKFLOWS.md) · [Film references](../research/DIRECTION.md) · [Edit and script](../episodes/habakkuk/episode.json) · [Review controls](../review/README.md)

## 1 · Find a question the camera can answer

> Read [source notes and claims]. Propose three openings to a [duration] documentary about [subject]. Give each a distinct way to reveal the same fact. Describe the first moving image, the first sentence, what a viewer might wrongly infer and the final image that answers the opening. Attach a source locator and estimate which existing objects could be reused. Drop an option if its surprise depends on hiding a historical qualification. Recommend the cheapest fair comparison between the two strongest openings. Return a page of pitches only.

For Habakkuk, ask **what actually floated?** A runway seen beside an aircraft and a roof reflected in a quiet lake offer two scales. The project’s name can wait until the viewer has a reason to remember it.

## 2 · Write a brief another director could shoot

> Turn [selected pitch] into five decisions, one sentence each. State what the viewer should understand by the end. Describe the physical sensation of the first move. Identify a shape or action that returns with changed meaning. Set the clock, format, approved assets, render allowance and protected inputs. Finish with a question for a cold viewer and a specific answer that would make us recut. Identify the one unresolved choice worth testing.

**Pilot brief**

- Establish why a runway at sea seemed useful, then show how little of the proposal reached the water.
- Feel air moving past metal before the eye can measure the deck.
- Hold a leading corner through a cut from runway to roof. Let the distant mountains and smaller waves change the sense of scale.
- Keep the 57-second vertical edit at 1080 × 1920, 24 fps and 48 kHz. Preserve the locked read and source notes. Test at half resolution before authorizing a full render.
- Ask what was built. An answer that puts an operational ice carrier in the Atlantic sends the cut back to the edit.

For the original 57-second exercise, try starting close to the plane and then far enough away to see the runway immediately. The [release cut](ALTERNATES.md#the-photo-and-the-lake) opens wide. It adds the archival photograph and returns to the chart before the flight through cloud. Compare [the two final hooks](FIRST_LOOK.md#when-the-edits-part-company) after the single-variable exercise below.

## 3 · Check the script against the picture

> Read [claims file], [archive guide] and [script]. For every line, give the claim ID, exact source locator, what can be shown, what must be inferred and a misleading image to avoid. Distinguish proposals, reconstructions and explanatory examples in every shot. Recheck units against the source. List uncertainties that change a sentence or camera choice. Keep unsupported numbers out of the voice, captions and artwork. Return changes for review before replacing a locked recording.

| Pilot line or claim | The choice it controls |
|---|---|
| `proposal` and `runway` | Keep the conditional wording. The [600 m runway](https://doi.org/10.3189/S0022143000007796) is about 1,969 ft. Retain “nearly” in the spoken approximation. |
| `material` | The laboratory pair illustrates a material distinction. A stylized crack cannot establish strength or quantify a load. |
| `model` | Show the roofed 60-foot experiment. Describe ordinary lake ice in line with the excavation report and acknowledge the conflicting accounts in the notes. Avoid implying that this was a working carrier. Check [Langley, pp. 123–125](https://doi.org/10.7202/800233ar). |
| `wreck` | Show documented kinds of remnants. Treat placement, visibility and lighting as reconstruction. Avoid claims about the current state of the site. |

Use [the local record](../episodes/habakkuk/source/NOTES.md) for the detailed comparison. When revising the voice, check the actual reading of proper nouns in context and refresh [alignment](align.md) after every timing change.

## 4 · Hold a fair audition for the opening

> Render [A] and [B] with identical duration, grade, sample budget, narration, captions and sound. Change only the opening staging. Use separate filenames in a fresh review folder. First show the muted captioned versions at phone size, then play with sound. Ask a viewer what was proposed and what the aircraft tells them about scale. Record the first moment each answer becomes possible. If nobody was available, write an editor’s prediction and mark the viewer test pending. Prefer the cut that communicates the proposal accurately, breaking a tie on clarity of scale. Keep both.

Run from the project root after [setup](../README.md). These examples use a separate build folder for studies. Prepare the locked voice and caption inputs first. Use a fresh folder name for another pass.

```bash
python -m studio plan
python -m studio --variant wide plan
python -m studio --build-root build/audition01 mix
python -m studio --build-root build/audition01 captions
python -m studio --build-root build/audition01 render --shots threshold,island --scale 50 --samples 16
python -m studio --build-root build/audition01 cut --shots threshold,island --scale 50 --samples 16 --output build/audition01/near.mp4
python -m studio --build-root build/audition01 --variant wide render --shots establish,flyover --scale 50 --samples 16
python -m studio --build-root build/audition01 --variant wide cut --shots establish,flyover --scale 50 --samples 16 --output build/audition01/wide.mp4
```

Both pairs have 54 frames followed by 67 frames. The next shot, `convoy`, starts at frame 121 in either edit. In [Review](../review/index.html), load the near cut in A and the wide cut in B. Use **V** for mute, **G** for the phone margins and **B** to switch at the same elapsed time. These controls are for judging the cut. Confirm any suspected frame offset against decoded frames.

## 5 · Direct a three-dimensional shot

> Stage [shot ID] so [physical event] reveals [idea]. Give the camera a starting distance, destination and a reason to move. Put a familiar object at the middle distance and let a nearer edge pass it. Identify the surface that catches the key light and the surface that remains dark. Compare the camera view against [reference and locator] and list inferred details. Keep the geometry editable. Fix the seed for incidental variation. Show first, middle and last frames, plus a moving test. Reject intersections, visible tiling, sliding contacts or an occlusion that hides the decisive action. Change only one of camera, material or light per attempt.

For `lake`, start with the gable and waterline. Preserve the bright side of the roof against the darker treeline. Reflections should break on ripples. Keep the reflection of the roof edge clear of the caption line. Compare the roof to the historical photograph and evaluate the dramatic lighting separately.

## 6 · Make the demonstration earn the cut

Use the [three-part screening](CONTEXT.md) when you need to know whether an effect communicates the right cause. Ask what changed and what caused it. Save that answer before playing the explanation. Ask a different viewer to watch just the finished cut.

> Inspect [two shots] as a pair. Identify the feature that must stay in place and the one property that must become unmistakably different. Compare the final outgoing and first incoming pictures at the same size. Mark the shared corner and inspect its displacement, focus, horizon and screen direction. Watch half a second on either side at normal speed. State the inference the cut invites and whether it exceeds the evidence. If it fails, alter one variable and return the same comparison.

Start with these stills. A sheet needs only the selected bookends. A movie requires all frames of the selected shots and a sound mix in the same build folder.

```bash
python -m studio --build-root build/audition01 mix
python -m studio --build-root build/audition01 render --shots ice,pulp --frames bookends --scale 50 --samples 16
python -m studio --build-root build/audition01 sheet --shots ice,pulp --scale 50 --samples 16 --output build/audition01/blocks.jpg
python -m studio --build-root build/audition01 render --shots ice,pulp --scale 50 --samples 16
python -m studio --build-root build/audition01 cut --shots ice,pulp --scale 50 --samples 16 --silent --clean --output build/audition01/picture.mp4
```

Use the silent picture first. In a CPU build from the source archive, the two shots gave a 7⅓-second motion study at 540 × 960. Their picture boundaries fall inside “cheaper” and “Under” on the original voice track. A straight cut through both will leave fragments of those words. Play the full edit for the audio review, or choose a passage whose first and last words have room to finish. The [voice clock](CUES.md) and [excerpt check](DELIVERY.md#take-a-clean-excerpt) help with that decision.

**First comparison** · Global frames 465 and 466 are `ice` local 58 and `pulp` local 1. The pose should persist as the visible interior changes. In the 176-frame excerpt, this edit is at **2.417 seconds**. Add 408 to a zero-based excerpt frame to locate it in the film.

**Second comparison** · At frames 697 and 698, anchor attention to a corner as the location changes. A perfect shape match would be misleading if viewers read the roof as a miniature runway. Review the whole `long,match,lake` sequence and listen for the change from open ocean to enclosed water. In the longer sequence the roof arrives at **4.750 seconds** and the water-level shot starts at **6.375 seconds**. The excerpt begins at master frame 584. Subtract that number from the first master frame of either shot before dividing by 24.

## 7 · Give picture and sound the same clock

> Read the selected edit and its named events. For each important action report its global frame, shot-local frame, first visible change, intended sound onset and any deliberately early or late entry. Compare the effects stem, voice and combined movie. Test in mono at low volume. If a transient masks a consonant, move or soften that sound and compare both versions at equal playback gain. Leave picture timing fixed for this test. Distinguish scheduled events from observations of the encoded movie.

Global frames start at zero. Blender starts at one for each shot. Ends are exclusive in the edit. At this rate one frame spans 2,000 samples per channel. For a local frame `n`, the global frame is `shot.start + n - 1`. Multiply that value by 2,000 for the first sample of the frame.

| Event | Global frame | Shot and local frame | Seconds | First sample per channel |
|---|---:|---|---:|---:|
| ice_break | 445 | ice 38 | 18.5417 | 890,000 |
| pulp_reveal | 466 | pulp 1 | 19.4167 | 932,000 |
| runway | 584 | long 1 | 24.3333 | 1,168,000 |
| roof_top | 698 | match 1 | 29.0833 | 1,396,000 |
| roof | 737 | lake 1 | 30.7083 | 1,474,000 |
| cooling | 850 | pipes 1 | 35.4167 | 1,700,000 |
| summer | 978 | summer 1 | 40.7500 | 1,956,000 |
| ledger | 1030 | cost 1 | 42.9167 | 2,060,000 |
| aircraft | 1082 | flight 1 | 45.0833 | 2,164,000 |
| lake_return | 1188 | lake_end 1 | 49.5000 | 2,376,000 |
| dive | 1253 | wreck 1 | 52.2083 | 2,506,000 |

These are editorial targets. A lap that starts 0.1 s before the aerial roof reveal begins at sample 1,391,200. Keep that offset if it helps the viewer anticipate the new space. The 57-second programme ends just before sample 2,736,000. Run `python -m studio events` after any recut and review [voice and Foley together](SYNC.md).

## 8 · Review, repair and hand off

> Work for at most [minutes] on [shot or sequence] in [new build folder]. Protect [approved cut, script, voice, assets]. Reserve the last [minutes] for playback and reporting. Measure a few frames before committing the remainder. If the estimate exceeds the allowance, finish the most informative short passage and report what remains. Keep work local. Never replace an approved export or publish.
>
> Watch the full available cut without pausing. Review a second time with captions and phone guides. Log film version, frame, observation, likely cause, proposed change and how to check it. Rank factual ambiguity first, then missed action or speech, then texture. Fix the most consequential issue within scope. Replay the same span plus the neighbouring shots. Save both versions and export the notes. State what improved, what regressed, which checks were unavailable and the next exact command. A still review, a successful decode and a watched film are three different results.

For a full pass, retain a clean master, a captioned review, the matching sidecar, source notes and verification report. Follow [the project instructions](../README.md) for the selected render budget. Record durable decisions in [the revision history](../review/REVISIONS.md). When a cut succeeds twice, save the camera settings, the shared feature and the reason the audience followed it. That is the useful part of a motion library.
