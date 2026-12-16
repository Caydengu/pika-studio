# Direct a second camera over a recorded sea

A director can compare camera moves after the waves and spray have been recorded. The [camera plan](../episodes/habakkuk/art/angles.json) gives six ways to shoot the **same 54 frames**. At 24 fps each angle lasts 2.25 seconds. They cover the same instant from different positions. Editing them together suggests successive events. Use that device for an impression, with no claims about a continuous observation.

| Camera | Lens | What to judge |
| --- | ---: | --- |
| `rain` | 82 mm | Find the first drop between the dark tyre and the bright streak. Follow focus into the tread as the second transport enters the top of the picture. |
| `wing` | 45 mm | Watch the bag handles clear the frame, revealing the wheel and the people beneath the wing. |
| `ground` | 48 mm | Follow the hand and the bag. The camera moves with the walker so the silhouettes stay separate. |
| `waterline` | 52 mm | Look along the exposed edge just above the sea. The camera dips into the trough, then rises. |
| `at_sea` | 32 mm | Climb and drift across the end of the runway. The scale of the distant island becomes clearer as the horizon rises. |
| `wash` | 56 mm | Follow the fractures at the corner and watch the water retreat. This is an alternative to the low shot. |

For the [finished widescreen study](../review/DECK.md#from-the-engine-to-the-raised-hand), the camera rises and moves in with a 44 mm lens. Compare the original 48 mm camera in `Views.blend` and the [35 mm rehearsal](../episodes/habakkuk/art/handover.json). The opening frame after the cut makes the choice clearest.

For a different engine, start with the [2.25-second waterline camera](LENS.md). Compare all 54 frames and check physical scale separately.

## Open an artist copy

Keep `Views.blend`, `manifest.json` and `cache/` together. Leave Auto Run Python Scripts off. In the Outliner open **Moving cameras**. Select the intended camera and use **Ctrl Numpad 0** to switch the scene camera. Set Resolution Percentage to 25 for a small test. Press **F12**. Scrub between 1 and 54 with the original frame rate. The recording includes an extra sample on each side for motion blur. Keep an untouched copy for verification. Renders or edits made inside the verified folder will change its inventory.

## Prepare from the shot recording

Start with the `threshold` directory inside the [motion archive](MESH_BAKE.md) or a local recording produced by the same workflow. Use Blender 4.2.9 LTS for the supplied cache. The new folder needs room for another copy of the recording. Run from the repository root after [setup](../README.md).

```sh
unit=build/habakkuk/wide/Views
python -m studio.angles prepare build/habakkuk/motion/threshold \
  episodes/habakkuk/art/angles.json "$unit"
python -m studio.angles verify "$unit"
python -m studio.angles render "$unit" rain --width 640 --samples 16
python -m studio.angles render "$unit" rain --width 640 --samples 16 --check
```

The default render covers first, middle and last. Use `--frames 1,6,10,54` to review specific frames or `--frames all` for animation. Set `--width 3840` and omit `--samples` to use the per-camera settings. The height is half the width. `--device cpu` and `--device optix` force a specific device. Use a dedicated `--target` per device when comparing them. A frame receipt records the actual backend, Blender version, render time, recipe and PNG digest. A check reruns the file comparisons without invoking Blender. The command prints the folder containing numbered frames.

Preparation checks the original recording, installs camera actions in a fresh file, reopens it, measures each keyed lens and pose and compares every copied cache file with the source. A separate verification repeats the structural inspection after copying or relocating the package. Test the opening and closing pictures with a render as well. File integrity cannot tell you whether the fill light was visible in an unwanted reflection.

## Check the free hands

The pilot’s `wet_deck` preset gives the two people under the wing [extra detail](../review/DECK.md#two-figures-at-print-size). Check the free hand against the rest of its owner and the tool bag for every frame of the action after changing a pose.

```sh
"$BLENDER" -b --factory-startup --disable-autoexec "$unit/Views.blend" \
  --python-exit-code 11 -P episodes/habakkuk/art/check_gloves.py
```

This test compares the rigid mesh triangles at integer frames. It excludes the grip on the bag and the hand held to the head. Check those poses by eye. Also watch the rendered exposure for any visible problems between frames.

## Check the waterline

The low camera is close enough to reveal individual faces on the water and the shape of a splash. [This finishing pass](../episodes/habakkuk/art/near_sea.py) adds short waves to a fixed area of the recorded sea. It keeps the coast, rig, base mesh and recording in place. The falling spray and wall mist become point clouds. A mesh-only conversion can leave the spray empty. Render in Cycles first.

```sh
"$BLENDER" -b --factory-startup --disable-autoexec "$unit/Views.blend" \
  --python-exit-code 11 -P episodes/habakkuk/art/check_waterline.py -- --all
```

The [test](../episodes/habakkuk/art/check_waterline.py) compares the fine patch boundary with the original moving grid and the centroid of each group of seven drops with the centre of the recorded parcel. It checks whether the original inactive marks stay inactive and whether a repeated seek gives the same coordinates and radii. Removing `--all` gives a shorter set of probes. This in-memory diagnostic toggles modifiers and changes frames. It does not save the file. It covers geometry, leaving the check of skin, foam and reflections to [picture review](../review/DECK.md#the-crest-by-the-wall).

## Send a copy to another artist

```sh
python -m studio.archive --views build/habakkuk/wide/Views --out build/Views.zip
python -m studio.archive --check build/Views.zip --current
```

The export reopens the scene, matches the recording, its clock and the camera scripts to the current production sources and writes the scene, cache, manifest, credits and a camera list. Keep the ZIP outside the directory being checked. Verify the archive digest against the copy you received, extract the whole ZIP to an empty location and run `python -m studio.angles verify /absolute/path/to/Views` on the copy. A checksum confirms the bytes. A successful reopen also checks Blender’s view of the recordings and animated cameras.

## A lighting check

![Two views of a too-bright wing followed by the same views with the bounce restricted to the tyre](../review/plates/local-light.jpg)

The same two camera positions appear in each row at 448 pixels and 12 samples. Look at the underside of the near wing in the top row. The rubber needed a bounce light to separate it from the wet deck. With the light enabled across the set, it also painted a bright stripe on the aircraft. The lower row shows the light linked to the rubber alone. Check the reloaded file from **every** camera whenever a new prop or source of light is installed.

## Control the hot reflection

![Two renders of the rain close-up with the same framing and exposure. The puddle retains more detail at right.](../review/plates/rain-return.jpg)

At left the wheel and its reflection blend together. In a material trial the white streak on the wet deck spread as roughness increased. At right a [linked sun](../episodes/habakkuk/art/rain_light.py) reaches the puddle at 12% of its original strength and two local sources lift the shoulder and the reflection. Leave the brightest core and the dark point of contact. Puddle light linking is an artistic adjustment to this scene.

These are 960 × 480 CPU trials of frame 8 at 32 samples before finishing. We measured the original PNGs prior to resizing for this page.

| Area measured | Original | Revised |
| --- | ---: | ---: |
| Display luma ≤4, share of pixels | 20.1% | 7.7% |
| All three channels at 255 | 5.3% | 0.7% |
| Mean luma at contact | 0.6 | 0.8 |
| Mean luma in the reflection | 1.7 | 8.1 |
| Mean luma on the warm rim | 86.6 | 85.8 |
| Mean luma at the ripple | 111.1 | 110.1 |

That comparison holds for one exposure. Replay the full camera move and look up under the wing in the reverse shot before making a final choice.

## Cut a ten-second study

Start at tyre height and end far enough away to see the extent of the proposal. The [edit](../episodes/habakkuk/art/reel.json) uses all six angles. Its frame numbers are local Blender frames with both ends included. The second view ends on frame 24 and the reverse starts on frame 25. Count the footsteps. The remaining cuts deliberately jump perspective in the same brief recording.

For a test use a fresh audio and output directory and a 640-pixel render. Run from the project root.

```sh
wide=build/habakkuk/wide
for eye in rain wing ground waterline wash at_sea
do
  python -m studio.angles render "$wide/Views" "$eye" --frames all \
    --width 640 --samples 20 --target "$wide/renders" || exit 1
done
python -m episodes.habakkuk.art.tide --out "$wide/sound"
python -m studio.reel "$wide/Views" episodes/habakkuk/art/reel.json \
  "$wide/renders" "$wide/sound/master.wav" "$wide/first" --width 640 --samples 20
```

Play `first/film.mp4` at normal speed. Watch for a second step accidentally replayed in the reverse angle. Listen to how far the footfalls are from the camera. `film.study.json` identifies every retained camera, local frame and PNG. `film.checks.json` reports decoded motion, brightness transitions, sound level and mono compatibility. This is a standalone camera experiment without main-film labels or captions. Flag the project as an imagined proposal in any presentation. The full documentary uses its own [release verification](DELIVERY.md).

To change the timing, make a copy of the edit and give its path both to the sound program with `--plan` and to the reel command. The [music](../episodes/habakkuk/art/tide.py) is written for these cameras in this order. Its mix folder contains five float stems, a 24-bit master and a list of cue times. The dry clicks of water become the upper harp part, while the bodies of the steps and the broad wave occupy the low end. The [sample bank](../episodes/habakkuk/assets/sound/CREDITS.md) is the same as on the pilot. Another story can supply its own 48 kHz stereo WAV of exactly the cut length.

For a larger study, choose a fresh output directory, use `--width 3840` on both commands and remove both sample overrides. The render then uses each camera’s sample budget. For a single selected range, `--frames` on the render command accepts explicit comma-separated numbers. You can omit frames that will be trimmed.

## Revise the exterior while keeping the deck

In the low view, an even strip of blue cut across protrusions and deep cavities. The [matched trials](../review/DECK.md#blue-under-the-ledge) show why the middle treatment won. Changes made at one angle need to hold up in the remaining views. Keep the original camera package for the tyre, wing and ground shots.

Create the revised set only once. The [surfacing command](../studio/surfacing.py) reopens the first recording, duplicates its cache into an independent folder and checks that the mesh and recording remain the same. Allow space for a full second copy. With two supplied camera archives, unzip them to separate locations and point `primary` and `shore` at their respective `Views` folders. Skip the creation step when both folders are already available.

```sh
wide=build/habakkuk/wide
primary="$wide/Views"
shore="$wide/Shore"
python -m studio.surfacing "$primary" "$shore"
python -m studio.angles verify "$shore"
```

The released edit has a [new reverse angle](../episodes/habakkuk/art/signal.json). `--reframe` reads the replacement path keyed by the camera name. The worker checks the original camera at both ends, installs the move in memory and checks the new pose and focus. It leaves the saved scene untouched. A separate frame folder keeps the trial apart from the first version. The other five cameras keep their original recipes. Use the same width and per-camera sample counts at both ends of the edit. Here the three exterior cameras use 96 samples and the original deck cameras keep their authored counts. Pick an unused destination for the mix and the finished study. The `seq` commands produce inclusive local frame numbers.

```bash
plan=episodes/habakkuk/art/signal.json
take_frames() {
  python -m studio.angles render "$1" "$2" --width 3840 \
    --frames "$(seq -s , "$3" "$4")" --target "$wide/renders" "${@:5}"
}
take_frames "$primary" rain 1 46
take_frames "$primary" wing 1 24
take_frames "$primary" ground 25 54 --reframe "$plan"
take_frames "$shore" waterline 1 54 --samples 96
take_frames "$shore" wash 9 40 --samples 96
take_frames "$shore" at_sea 1 54 --samples 96
python -m episodes.habakkuk.art.tide --out "$wide/study-mix" --plan "$plan"
python -m studio.reel "$primary" "$plan" \
  "$wide/renders" "$wide/study-mix/master.wav" "$wide/final" \
  --width 3840 --revised "$shore" --revised-samples 96
```

Use Bash for this example. The new file carries a report of the original scene, coordinates, material field and scripts. Its manifest ties this report to the saved Blender file. Verification opens the scene again with automatic scripts disabled. The assembler checks the pairing and selects the revised unit only for `waterline`, `wash` and `at_sea`. Check the original and revised unit IDs in `film.study.json`. The sound stays on the same frame and sample clock.

## Check the footsteps

The [score](../episodes/habakkuk/art/tide.py) reads the four impact times directly from the numeric drop table in the Blender scene source. The mix file keeps its hash and the sample of each action. The editor checks both against the camera recording and the picture trim. This can still be wrong if an action was timed to the passing swing of the boot. Use the [sole check](../episodes/habakkuk/art/check_boot_contacts.py) on the actual animated recording after a change of camera or gait.

```sh
"$BLENDER" -b --factory-startup --disable-autoexec "$primary/Views.blend" \
  --python-exit-code 11 -P episodes/habakkuk/art/check_boot_contacts.py -- \
  "$wide/study-mix/mix.json" "$plan"
```

Use the rehearsal mix and `episodes/habakkuk/art/reel.json` instead for the original camera. On the new cut the check also replays the changed path at all 54 positions before projecting either boot. The [four footfalls](../review/DECK.md#find-the-footfall) should land one per measured interval. The first projects off the left side of the image. The following three project inside the frame. Projection alone cannot test occlusion. Look for the bag, heels and wet reflection together in the reverse shot.

## Check the silhouette

After setting `primary` and `plan` in the [exterior exercise](#revise-the-exterior-while-keeping-the-deck), project the glove, watch cap and whole head independently through the reverse camera. Choose a new CSV name. This runs in memory before any expensive render.

```sh
"$BLENDER" -b --factory-startup --disable-autoexec "$primary/Views.blend" \
  --python-exit-code 11 -P episodes/habakkuk/art/check_silhouette.py -- \
  "$plan" "$wide/signal.csv"
```

Each row of the [30-frame example](../review/benchmarks/signal.csv) measures the percentage of the glove’s projected convex hull shared with each other hull. A hull bridges the space between fingers. Depth order, motion blur, light and other objects can change the result on screen. Use the peaks to choose [frames to examine](../review/DECK.md#from-the-engine-to-the-raised-hand). Do the [mesh test](#check-the-free-hands) separately.

The [probe](../episodes/habakkuk/art/check_silhouette.py) selects vertices by material on the rigid models in this set. For a different gesture, replace those selections and the shot name. Keep the image aspect ratio and camera shift of the intended film. For deforming characters sample the evaluated mesh at each frame.

## Change the move

Copy the JSON outside the source tree. Every `eye`, `aim` or optional `focus` path holds three vectors in metres. The first two are endpoints. The third is the offset from the straight line at the midpoint. A value of `[0, 0, -0.53]` drops the camera 53 centimetres before it recovers. `roll` takes start, end and middle deviation in degrees. `ease` blends constant travel at zero with a smooth step at one. `shift` is the two-axis Blender lens shift, with horizontal sensor fit and a 36 mm sensor. The optional focus runs on its own easing curve. The signed distance along the optical axis sets the focus plane.

Use `"preset": "none"` for another Pika motion package and match its source name, frame count and fps. The optional [wet deck](../episodes/habakkuk/art/wet_deck.py) adds compressed rubber, a shallow reflective patch, animated ripples, droplets and a local bounce light. It is specific to the Habakkuk approach. The angle list contains data only. It cannot select an arbitrary Python module.

## Hand the sound to an editor

The widescreen study has no speech. In **Habakkuk-runway-sound.zip**, play the 24-bit master by itself or mute it and bring in the five 32-bit float tracks together. Every file starts with the first picture. The small sounds follow the action, including when the camera changes from `wing` to `ground`. **Cues.csv** gives film frames from zero, Blender frames from one and audio positions from sample zero. In the supplied cut the second heel plant falls at film frame 70.544, about 23 milliseconds after that cut. Do not repeat the previous step at the new angle.

To pack a fresh mix, point this command at the output of `episodes.habakkuk.art.tide` from the full exterior exercise. Use the same `--plan` on both commands. To audition a stronger bag sound on a separate copy of the mix, pass `--detail-db 2.8` or `--detail-db 5.7` to `tide` with a fresh `--out` directory. The released version uses the default zero.

```sh
python -m episodes.habakkuk.art.tracks "$wide/study-mix" --plan "$plan" \
  --out build/Habakkuk-runway-sound.zip
python -m studio.archive --check build/Habakkuk-runway-sound.zip
```

The [packager](../episodes/habakkuk/art/tracks.py) compares the edit, animation cues, file hashes and sample counts. It adds the five tracks and checks the result against the master. The peak difference on the supplied mix was 1.16 steps or less at 24 bits. **Sum.json** identifies the sample of maximum difference. The six WAVs also matched a separate render byte for byte in the production environment. The ZIP includes instrument credits and hashes. See [the contact review](../review/DECK.md#find-the-footfall) to compare the scheduled and visible events.

## Match a finished study to its sources

Two mixes can sound much the same while pointing to different versions of the walk. Verify the edit, camera manifests, sound and retained frame records against the exported cut. After the [full exterior exercise](#revise-the-exterior-while-keeping-the-deck), use the same camera folders, sample settings and build paths.

```sh
python -m studio.reel_review "$primary" "$plan" \
  "$wide/renders" "$wide/study-mix/master.wav" "$wide/final/film.mp4" \
  --revised "$shore" --revised-samples 96 --name Habakkuk-runway.mp4 \
  --out "$wide/Habakkuk-runway-review.zip"
python -m studio.archive --check "$wide/Habakkuk-runway-review.zip"
```

For the 640-pixel rehearsal use the original unit, `episodes/habakkuk/art/reel.json`, rehearsal mix and rehearsal movie with `--samples 20`. Leave out both revision flags. The exporter reads all the retained PNGs and their sidecars, decodes a temporary copy, compares the resulting technical report with the original and repeats the checks on the source list. Keep the decoder environment the same for repeat measurements.

- **Frames.csv** follows the edit. Frame 69 uses Blender 24 under the wing. Frame 70 uses Blender 25 by the crew and starts at sample 140,000. Each row includes the camera manifest fingerprint, render settings and SHA-256 of the original image.
- **Timing.json** separates the number of images in the edit from the number with recorded render durations. Two simultaneous cameras share wall time. The sum of their logged times measures work.
- **MOVIES.sha256** uses the delivery name supplied by `--name`. The download contains the reports and the picture plan. Keep the MP4 separate. The movie’s original name, `film.mp4`, remains in the technical report.

This is an independent camera exercise without the documentary's research labels. In the report `scope` is `technical`. Only a film on the [documentary delivery path](DELIVERY.md) can carry its source and caption checks. The camera report ties the recorded edit to a particular movie. It cannot prove how a frame was rendered from a Blender file without a separate reproduction test.
