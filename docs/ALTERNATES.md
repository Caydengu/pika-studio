# Make another edition from existing takes

The [final minute](../episodes/habakkuk/edits/breath/README.md) uses `habakkuk@breath`. Its 19 source intervals make 18 continuous views. Two source joins preserve a move, and one [internal camera change](../episodes/habakkuk/edit/camera_cuts.json) divides the specimen shot. Run `python -m studio.pacing --episode habakkuk@breath` to see the shot lengths. The examples below document its predecessors and how to reuse their picture sources.

Use `--episode habakkuk@short` for an edit with its own clock, script, audio and subtitles. Keep a same-duration replacement opening on the existing `--variant` workflow. A named edit takes its pictures from the base episode only.

## The photo and the lake

The first labelled release was [habakkuk@feature](../episodes/habakkuk/edits/feature/episode.json). It has 1,393 frames at 24 fps, just over 58 seconds. Its 19 takes include the 15 original scenes. Use the full episode name for editing, audio and delivery. The base name `habakkuk` alone selects the earlier, 57-second source edit.

```sh
python -m studio --episode habakkuk@feature evidence
python -m studio --episode habakkuk@feature mix
python -m studio.holds --episode habakkuk@feature
python -m studio.takes --episode habakkuk@feature --scale 50 --samples 24
# Set the device to match your machine.
python -m studio.takes --episode habakkuk@feature --scale 50 --samples 24 --render --device optix
python -m studio --episode habakkuk@feature cut --scale 50 --samples 24 \
  --output build/habakkuk/edits/feature/proof.mp4
python -m studio --episode habakkuk@feature verify build/habakkuk/edits/feature/proof.mp4 --proof-scale 50
```

Four additional takes change how the investigation unfolds. Film frames begin at zero. Blender frames begin at one. Both ranges in this table include the last frame.

| Take | Film frames | Blender frames | What to watch |
| --- | ---: | ---: | --- |
| `brooklyn` | 118–160 | 4–46 | The [1942 convoy print](../episodes/habakkuk/source/NOTES.md#the-convoy-print) precedes the 3D illustration. Only the print is archival. |
| `afterspan` | 628–667 | 115–154 | The earlier pass ends at local frame 114. Continue its movement until the speaker has finished the question. |
| `reach` | 1052–1095 | 1–44 | The aircraft reaches the ship on the chart. Compare this with the turn in the first map. |
| `linger` | 1382–1392 | 1–11 | The debris keeps drifting after the camera stops. Leave time to see the same shape from the cutaway. |

The submerged elbow is a visual rhyme. The reconstruction cannot establish the identity of one particular length of pipe. The [historical notes](../episodes/habakkuk/source/NOTES.md) distinguish the photographed remains from the choices in these shots.

## The 45-second edition

Keep the picture labels on both distribution cuts. The convoy, block test, drafting desk and flying aircraft carry “3D illustration” throughout. The two chart views already read as graphics. The [upload descriptions](../episodes/habakkuk/art/upload.txt) distinguish the real photograph from the created scenes and qualify the matching pipe bend. The shorter version has a separate Canadian source for the line about steel.

[The short edit](../episodes/habakkuk/edits/short/episode.json) uses all fifteen source shots, a dedicated voice performance and 27 caption cues. It runs for 1,080 frames. A quiet view of the roof separates the decision from the dive. “Decades later” starts on the first underwater frame. For a half-resolution build, use the commands below. After the [58-second proof](../README.md#build-the-entire-proof) the render command will fill the 23 missing frames. On a fresh setup it will render the whole short.

```sh
python -m studio --episode habakkuk@short mix
python -m studio.takes --episode habakkuk@short --scale 50 --samples 24 --render
python -m studio --episode habakkuk@short cut --scale 50 --samples 24 \
  --output build/habakkuk/edits/short/proof.mp4
python -m studio --episode habakkuk@short verify build/habakkuk/edits/short/proof.mp4 --proof-scale 50
```

## Author another edit

Put this example in `episodes/habakkuk/edits/crack/episode.json`. Supply the corresponding narration files before mixing.

```json
{
  "title": "Ice cracks",
  "shots": [{"id": "ice", "in": 2, "out": 56}],
  "events": {"ice_break": 35},
  "narration": [{"id": "crack", "text": "Ice cracks.", "claims": ["material"]}],
  "caption_guards": {"Ice cracks": "ice"},
  "transcript": {"required": true},
  "mix": {}
}
```

The matching `edit/captions.json` in the same edit directory contains `[[0, 54, "Ice cracks."]]`. Put the reviewed dry performance, metadata, timings and dialogue edits under this edit's `voice/`. When the parent requires a reviewed transcript, keep `transcript.required` true and review the edit's own take. Pronunciations and year readings can follow the new script. The example's empty mix map gives dialogue alone.

List each selected source shot once, in playback order. Offsets are zero-based within that shot. The interval includes `in` and excludes `out`. In the example, the 54 retained source files run from `0003.png` through `0056.png`. The edit concatenates ranges directly, one output frame per source frame. It derives duration and inherits frame rate, sample rate, dimensions, shot status, sample budgets, grade and claims. Omit these fields from the edit file. Grain uses the original picture frame number.

### Add footage without disturbing the source edit

A pickup is an additional shot with its own Blender clock. Declare it on the source episode in `pickups`. Give it a unique ID, module, positive integer `frames`, purpose, kind and inputs. Samples and world-space locators are optional. Its first rendered file is always `0001.png`. Add the picture note, any look overrides, [archival record](ARCHIVE.md) and programme heading alongside the other sources.

```sh
python -m studio --episode habakkuk render --shots brooklyn,reach,linger --scale 50 --samples 24
python -m studio --episode habakkuk render --shots afterspan --frames 114,115 --scale 50 --samples 24
```

The original `all` selection excludes pickups. Name one explicitly when rendering. To use it, include its source ID, `in` and `out` once in an edit. For instance, a shot ending with `{"id":"long","in":0,"out":114}` can continue with `{"id":"afterspan","in":114,"out":138}`. Render 115 through 138 from the continued take for that edit. Render its frame 114 as an extra check against the last frame of the first take. The ocean solver, lens, shutter, lighting and grade must agree across the join. Never show frame 114 twice.

For an artist handoff, use `studio.archive --native --pickups` after saving the native scenes. Record and package an ocean pickup by name in the same way as the primary ocean shots.

### Ask Blender for the frames that survive the edit

Use `studio.takes` to follow the trim list back to the source scenes. Add `--render` to run it. A clean checkout can begin with an alternate edit.

```sh
python -m studio.takes --episode habakkuk@short --scale 50 --samples 24
python -m studio.takes --episode habakkuk@short --scale 50 --samples 24 --bookends --render
python -m studio.takes --episode habakkuk@short --scale 50 --samples 24 --render --device optix
python -m studio.capacity --episode habakkuk@short --scale 50 --samples 24 --check
```

The first command lists the Blender intervals. The second renders up to three retained frames in each shot. The third fills the gaps using the original scene length so the lens, shutter and animation stay in sync. For a different machine, select an available device or omit `--device`. Add `--blend` to save packed versions. The last command compares indexed bytes and reports missing or unindexed frames. A changed indexed image interrupts the render before any shot starts. Recheck the source after an interruption, then repeat the command.

The edit is the selection. The shared plates remain under the parent episode, where another version can use them. Keep the original `studio render` command for artist work outside an edit, including a pickup that does not yet appear in any version.

### Place sound and graphics

Events, captions, guards, level rides, editorial labels, context rules, label clearances and measurements belong to the new clock. Author them explicitly. Review the parent's picture evidence and carry over the disclosures applicable to the selected images. The evidence index includes only selected shots.

Preserve the parent's `context_rules` text for every retained picture kind that has a rule. Start a matching `editorial_labels` cue at each transition into that kind, including frame zero. Keep each label for at least a second and preserve any applicable `label_clearance` points and minimum margins while a label is visible. Check extra disclosures such as an illustrative cutaway against their actual source images separately.

To match a picture cue, subtract the source shot start from its original event frame. When that offset lies inside the retained interval, subtract `in` and add the new shot start. The source ice fracture at offset 37 lands on output frame 35 here. An `out` of 37 excludes it. Its animation beat stays in the original render recipe in both cases. No sound cue is created automatically. An independently authored cue may use the same name at a different time. Check the visual match during playback. The events command and sync report show source-local render numbers alongside output frames and sample positions.

Run `python -m studio.edit_events --episode habakkuk@short` to compare the two clocks before editing sound. The JSON report lists parent cues in source order. A cue at its projected picture frame is `same`. A `shifted` cue gives the signed difference in frames, with positive values meaning later sound. An `omitted` row distinguishes an omitted shot, a trimmed picture frame and a missing cue. A reused name on a trimmed frame retains its authored time for review. New names appear under `new_events`. This read-only comparison leaves timing decisions to the editor.

Use the usual `mix` level map. By default each stem runs the edit's own `edit/<stem>.py`. For example, to reuse a parent's score module and keep a local Foley module, set `"mix": {"score": [-22.5, 6.5], "foley": [-25, 5]}` and `"parent_stems": ["score"]`. Reused code runs against the new duration and events. Check its required cue names, ordering and tail lengths. The full Habakkuk score needs many more cues than the example. The master receipt hashes the selected modules, edit voice files and sound banks, including the parent sound bank when opted in. Use the established WAV, FLAC and JSON asset layout.

Keep each stem as an ordinary file with its samples and data in its own episode's `assets/sound/` tree. Select parent code through `parent_stems` exclusively. Linked modules and symlinked voice or bank inputs are rejected. Receipts cover the selected modules, the declared audio trees and the listed studio engines. Arbitrary imported helpers and data elsewhere are outside that dependency list. Extend the receipt inputs before introducing those dependencies.

## Build and check

Use the same build root and scale as the source PNG cache. The default root is `build`. For an alternate root, pass `--build-root PATH` before the main command and to both review modules. Keep build roots outside `episodes/` and explicit outputs under the selected edit's own build directory.

```sh
episode=habakkuk@short
folder=build/habakkuk/edits/short
movie="$folder/$episode.mp4"
python -m studio --episode "$episode" plan
python -m studio --episode "$episode" evidence
python -m studio --episode "$episode" events
python -m studio --episode "$episode" captions
python -m studio --episode "$episode" transcript
python -m studio --episode "$episode" mix
python -m studio --episode "$episode" cut
python -m studio --episode "$episode" cut --graphics-only
python -m studio --episode "$episode" verify "$movie" --release captioned --check-frames
python -m studio.sync_report --episode "$episode" --movie "$movie"
python -m studio.caption_parity --episode "$episode" "$movie" \
  "$folder/$episode-graphics-only.mp4" --require-receipts --out "$folder/parity.json"
```

The selected takes need [indexed source frames](FRAME_APPROVAL.md) for release. Only retained PNGs and their required projection sidecars need to be present. A missing or damaged frame stops assembly. Run rendering, scene diagnostics and artist packaging on the parent. The edit never requests a Blender render.

The cut receipt records the edit, parent episode digest, source bounds, original recipe hashes, ordered image hashes, graphics and edit mix. Verification without `--check-frames` can run after removing cached frames if the source files, mix and receipts remain available. With the flag it reopens selected images and checks projected graphics. Review the finished sound, narration and picture alignment separately.

Engine files participate in mix and cut receipts. Keep the original checkout for reproducing prior delivery checks when upgrading tools. The render cache remains reusable.
