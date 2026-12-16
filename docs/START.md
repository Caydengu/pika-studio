# Start with a new story

Read [the pilot debrief](../review/PILOT.md) before picking a subject. Write the opening question and the last picture together. Find the evidence or visual detail that makes the last picture answer the question. Make a timed rough cut with a scratch read, captions and a sketch of the sound before committing to long renders.

Run `python -m studio.pacing --episode NAME` on the plan. Use one second as a practical minimum and aim for 1.5–3 seconds for most new views. An unusually brief flash deserves a specific reason. Keep longer shots when a changing map, demonstration or reveal earns the time. If a continuous move spans two files, list the adjacent clip IDs under `continuations` in [edit/pacing.json](../episodes/habakkuk/edits/breath/edit/pacing.json). Check the [pauses](../episodes/habakkuk/edits/breath/edit/holds.json) against speech, picture and captions after the mix. Listen through the next complete phrase before deciding whether the cut works.

A pitch becomes a usable plan when the editor knows what was said, what the camera shows and what each source establishes. The first pass needs two files in the episode. `episode.json` holds the narration, shots and provisional clock. `source/claims.json` holds the evidence and the visual assumptions. The [first lesson](DIRECTOR.md#1--find-a-question-the-camera-can-answer) helps choose the opening.

For a full history episode, use the [60–90 second workflow](HISTORY.md). You can read a brief before creating anything with `python -m studio.history --brief examples/hatteras/brief.json`.

## Try one before writing your own

From the [project root after setup](../README.md#inspect-a-story-before-rendering-it), use a name you have not used before.

```sh
python -m studio.start create hatteras examples/hatteras/brief.json
python -m studio --episode hatteras plan
python -m studio --episode hatteras evidence --story
python -m studio.start words hatteras --out build/hatteras/spoken.txt
```

Open `build/hatteras/story.md`. Find the shot called **roof**. The film covers 2,900 feet on the way to the keeper’s house. That number describes the trip. An editor joining an aerial view to a beach shot could accidentally imply a new distance from the ocean. The [aerial photograph and moving history](https://www.nps.gov/caha/learn/historyculture/movingthelighthouse.htm) and [history at the old site](https://www.nps.gov/places/000/historic-cape-hatteras-lighthouse-site.htm) let you check those facts separately. The brief cites the records. It includes no third-party photographs.

The written sentence uses 1870. The [recording copy](../examples/hatteras/spoken.txt) spells it out as “eighteen seventy.” Check the proposed reading of each date before recording.

This makes a 44-second plan. The supplied Blender scene stages only its final four seconds. The seven shots use 1,056 frames at 24 fps. The first two are reconstructions, the third is a distance illustration and the remaining four are reconstructions. Check the two long disclosure labels in `episodes/hatteras/episode.json`. A label can remain across consecutive shots. Keep it readable for at least one second.

## Direct the last four seconds

Try a single shot from the plan you just made. **evening** starts at film frame 960. It is the last four seconds, when the light returns to service. Blender numbers the pictures in this shot from 1 to 96. The [move history](https://www.nps.gov/caha/learn/historyculture/movingthelighthouse.htm) puts this in November 1999. The [light station guide](https://www.nps.gov/caha/planyourvisit/chls.htm) describes the two opposing lamps, the rotating unit, the bronze frame and the copper roof. The camera position, evening sky, mechanical dimensions and surface wear are imagined. The director’s clock follows the recording copy. The [early pitch](../research/NEXT_FILMS.md) tried a different ending with surf at the old site.

For this shot and the separate miniature below, put Blender, FFmpeg with libx264 and FFprobe on PATH or set `BLENDER`, `FFMPEG` and `FFPROBE`. The exercises use Blender 4.2.9 LTS. They need no C++ compiler, ocean caches or voice service. Use the empty scenes folder from the first example above.

```sh
cp examples/hatteras/tableau.py episodes/hatteras/scenes/
python -m studio --episode hatteras render --shots evening --scale 30 --samples 12 --device cpu --blend
python -m studio --episode hatteras cut --shots evening --scale 30 --samples 12 --silent --graphics-only --output build/hatteras/evening.mp4
```

[Watch the rehearsal](https://github.com/Caydengu/pika-studio/releases/download/habakkuk-v1/Hatteras-evening.mp4) or [open the packed scene](https://github.com/Caydengu/pika-studio/releases/download/habakkuk-v1/Hatteras-evening.blend) with automatic script execution disabled. The little 324 × 576 film is silent. The text arrives in the cut. Only this camera is staged in [the example](../examples/hatteras/tableau.py). Watch as the lamp goes behind a metal post. Its output stays steady. We see the change because the assembly turns and the camera moves.

Try moving the camera a little higher. Play the beginning and the end with the disclosure label on. At what point does the tip of the tower meet the letters? In an early pass, that happened as we approached the tower. Raising the framing left clear sky above it. Save your changes in your episode’s copy of the Python file and repeat the last two commands.

## Rehearse four seconds before recording

Try a separate, single-shot exercise from the [same source](https://www.nps.gov/caha/learn/historyculture/movingthelighthouse.htm). The [brief](../examples/first/brief.json) starts with the blank template below. The documented fact is which building moved first. The miniature reconstructs that sequence in a few seconds. It shows an earlier event than **roof**, when the keeper’s house is already in place. In the seven-shot film, **first** is a line of narration. The opening camera is **roller**. Only in this separate one-shot exercise is **first** the camera name. Its rails, spacing, colours and proportions are artistic choices.

To look around first, download [Hatteras-start.zip](https://github.com/Caydengu/pika-studio/releases/download/habakkuk-v1/Hatteras-start.zip) and follow the [camera exercise](../examples/first/README.md).

From the project root after setup, with Blender and FFmpeg available, run these lines once for a fresh `practice` folder.

```sh
python -m studio.start create practice examples/first/brief.json
python -m studio --episode practice plan
python -m studio --episode practice evidence --story
cp examples/first/tableau.py episodes/practice/scenes/
python -m studio --episode practice doctor
python -m studio --episode practice render --shots first --scale 30 --samples 12 --blend
python -m studio --episode practice cut --shots first --scale 30 --samples 12 --silent --graphics-only --output build/practice/motion.mp4
```

Watch `build/practice/motion.mp4` before reading the script. Is the tower still in relation to the board? Does the keeper’s house finish clear of the base? Can you read “Reconstruction” throughout? To adjust the movement, edit the two location keys in `quarters` in [tableau.py](../examples/first/tableau.py) in your episode and repeat only the render and cut. Blender also saves a packed `first.blend` in the render directory printed by the command. Use the Python file to reproduce a change.

Add two example cards to the newly created exercise, then watch the same motion with the words in place.

```sh
cp examples/first/captions.json episodes/practice/edit/
python -m studio --episode practice captions
python -m studio --episode practice cut --shots first --scale 30 --samples 12 --silent --output build/practice/words.mp4
python -m studio --episode practice evidence
```

These are silent timing proofs. When a voice arrives, revisit the card boundaries. The studio keeps proofs separate from checked releases. The film selection defaults to Habakkuk, so keep `--episode practice` before the command throughout this exercise.

## Make a blank brief

```sh
python -m studio.start blank build/my_story.json
```

The following examples reserve `newfilm` for your own story. Leave the `practice` and `hatteras` projects intact. If `newfilm` already exists, choose another unused name. Fill out the file using the [worked brief](../examples/hatteras/brief.json) as a model. Each ID for a shot or a line starts with a lowercase letter. Use lowercase letters, digits and underscores. Keep a separate row for every line and shot. They do not have to correspond one to one.

| Field | Decision to make |
|---|---|
| `title` | Give the edit a working title that a new viewer can understand. |
| `references` | Identify each public HTTPS source with a title and a usable locator such as a page number, diagram or photograph caption. |
| `claims` | For each reported fact, explain the evidence in your own words and cite one or more reference IDs. |
| `narration` | Write the spoken sentences in order. Attach claim IDs to every line. |
| `shots` | Give each view a purpose, a frame count and a kind. Cite the facts behind the picture and explain which details are invented, simplified or uncertain. |
| `years` and `pronunciations` | List four-digit numbers read as years and single-word pronunciation guides for the transcript check. Both fields are optional. |

The four picture kinds are `proposal`, `reconstruction`, `illustration` and `archive`. Proposals, reconstructions and archival material get on-screen labels. For an archival shot, include a top-level `archives` map and local media as described in the [archive guide](ARCHIVE.md). A generated image of a historical event needs an interpretation and appropriate disclosure. Check the links yourself. No content is fetched or cleared by creating a brief.

```sh
python -m studio.start create newfilm build/my_story.json
python -m studio --episode newfilm plan
python -m studio --episode newfilm evidence --story
```

Creation is a one-time conversion. From now on edit `episodes/newfilm/` directly. The clock starts at frame zero and the end of each interval is excluded. Each shot has a matching start event and defaults to the `tableau` scene module. Give a camera its own module or add a branch to `build(shot_id)` in `scenes/tableau.py`. Declare additional inputs on each affected shot. The [Greenwich set](../episodes/greenwich/scenes/desk.py) demonstrates several cameras around the same objects. The [four-second rehearsal](#rehearse-four-seconds-before-recording) shows how to populate the empty scene and edit folders. In your copy, change the shot name accepted by `build(shot_id)`, stage the action in your brief and use the same name in both `--shots` arguments. For example, **roller** would need a low camera and a moving tower base. Changing the ID alone leaves the wrong scene on screen. The story review works before any of these assets exist.

## Bring in the first voice

Use `python -m studio.start words newfilm --out build/spoken.txt` to write a proposed reading from the display script. Inspect it first. A different pronunciation or year reading also needs a corresponding transcript rule.

Record dry mono audio and keep it as FLAC. Use a UTF-8 text file with the words as read. Preserve the recording credit and any generation prompt, seed, model and usage terms with your source materials. The import below takes just the performance, spoken words and alignment. It does not copy a provider’s settings, audio edits, credits or approvals.

```sh
# Use the alignment environment for this command.
python -m studio.align build/read.flac build/spoken.txt --out build/times.json

# Return to the studio environment.
python -m studio.start take newfilm --audio build/read.flac \
  --times build/times.json --spoken build/spoken.txt
```

See the [alignment setup](align.md) for the separate dependencies. The first take runs from the beginning of the file to its true end, starting at zero in the edit. A shorter take leaves silence after the recording ends. If a take is too long, revise the clock, reread or take the pause editing route below. The importer never cuts a syllable to meet a duration. An existing `voice/` folder stays intact. Audition further readings separately.

Listen to the entire take. Check the words, numbers, proper nouns and file boundaries against the supplied word clock. The transcript receipt records a review of this combination of files. Only after that review, run

```sh
python -m studio --episode newfilm transcript --record
python -m studio --episode newfilm mix
```

The first mix contains narration alone. It requires no anchors or inherited breath decisions. Check `build/newfilm/audio/voice.words.json` before setting the boundaries in `episodes/newfilm/edit/captions.json`. Each row holds a start frame, an exclusive end frame and the spoken phrase to display. The [practice cards](../examples/first/captions.json) read as follows.

```json
[
  [0, 48, "They moved\nthe keeper’s house"],
  [48, 96, "before the lighthouse."]
]
```

At 24 fps each card needs at least 12 frames. Keep to two lines and 28 characters per second or fewer. Use the display script in order, with the written forms of dates and names. Check the words, width and timing before adding optional [picture rules](CUES.md). Review the timed evidence and make a first cut with the new voice at the same settings used to render.

```sh
python -m studio --episode newfilm captions
python -m studio --episode newfilm evidence
python -m studio --episode newfilm cut --shots first --scale 30 --samples 12 --output build/newfilm/first.mp4
```

For your own story substitute your first shot ID and its render settings. Make the [programme notes](SCREENING.md), media credits and any [sound decisions](VOICE.md) specific to the new production. Watch that short rehearsal at normal speed before booking the full render.

## Fit an overlong reading

Suppose the narration is five seconds long, the planned scene lasts four seconds and a large pause separates the first two words. Add `--for-planning` to the rejected import. This preserves the full original duration. The mixer still rejects the overrun. Listen to the file and review the alignment before recording approval of the dry take.

```sh
python -m studio.start take newfilm --for-planning --audio build/read.flac \
  --times build/times.json --spoken build/spoken.txt
python -m studio --episode newfilm transcript --record
```

Make `episodes/newfilm/voice/anchors.json`. Suppose “At” starts at 0.17 seconds, finishes at 0.40, and “sea.” starts at 2.25. Keep the opening in place and aim for 1.0 second on “sea.” These tokens and times belong only to this exercise.

```json
[[1, "At", 0.17], [2, "sea.", 1.0]]
```

Run `python -m studio.pause_plan --episode newfilm`. Inspect the [proposed edits](VOICE.md#place-a-fresh-take-on-an-existing-cut) under `build/newfilm/pause-plan/`. In the exercise the recording now ends at 3.75 seconds. Keep the first uncut edit available. Place the chosen `edits.json` and `breaths.json` in that episode’s `voice/`, mix and listen again. Preserve pauses that help the story. If the performance cannot fit comfortably, change the script or the picture clock.
