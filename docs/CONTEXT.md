# What can a picture explain by itself?

[Open the screening file](https://github.com/Caydengu/pika-studio/releases/download/habakkuk-v1/Habakkuk-Air.html) in a browser after download. Let someone see the unlabelled shot first. Ask them to describe what happened before the next clip supplies a noun. Then play it with its line, and finally in the finished edit. Each answer is optional. **Skip the questions and compare** is the fast route for an editor. The [companion JSON](https://github.com/Caydengu/pika-studio/releases/download/habakkuk-v1/Habakkuk-Air.json) identifies the clips and the page.

In the film the shot does two jobs. It shows chilled air moving inside a pipe. It also gives the audience something to recognise when the camera finds the ruins. The second job makes that dark, rounded elbow worth showing even before the diagram opens.

## What changed in the pipe

![Three moments across four ways to show moving cold air inside the pipe](../review/plates/air.png)

*Left to right, the original treatment, thinner mist, thinner mist with moving light, and moving light alone. Top to bottom, feature frames 888, 904 and 923. These crops use the decoded 360 × 640 trials. The lining is the same in all four.*

| Key | How the picture works | What two independent model reviewers saw before hearing the line |
|---|---|---|
| N5 | [Original animated volume](../episodes/habakkuk/scenes/circulation.py) | The reviewers saw a cold gas or vapour in a sectioned pipe. Movement was easier to see than its direction. |
| C8 | Multiply the common density and emission field by 0.5 | Both still saw vapour. One of the two in each of the first two groups described its smoky appearance. Neither could follow a sustained direction in C8. |
| D2 | Keep C8 and move a soft blue highlight along the exposed lining | Both saw the initial motion to the right. Both suggested that the ice was chilling the air. That reverses the relationship the film needs to convey. |
| P7 | Hide the illustrative volume. Keep the highlight | Both tracked the blue patch to the right. One thought it might be a reflection. The last part of the shot leaves a dark hollow just as the viewer can look back up from the caption. |

The moving light is an explanatory effect. A camera-ray mask in the [material study](../episodes/habakkuk/art/air_study.py) moves a soft patch along the interior surface. It never flashes the room. The cutaway is a drawing convention. No photograph established that a visible cloud travelled through the equipment.

**Decision.** Keep the original. We wanted to make the cooling legible and give the eye a way back from the caption. The viewer never needs to know which way the air travels around this particular elbow. No extra particles or arrow earned their place. The [motion reference trial](../research/movement/DIMENSION.md#tsparticles--let-the-pipe-carry-the-motion) suggested testing the density and lighting separately. A bare reflection made direction easier to see at the expense of the last second of the explanation.

## What the line and the edit add

The sample was eight GPT-6.3 Astra model reviewers, two per version. For each treatment one read the silent frames at four per second and one at three. They gave separate impressions before hearing the full sound and seeing sampled captioned pictures of the same treatment. All eight understood the cold air with the line. Several saw a possible crack in the dark lower fastening. In a new close shot, separate the edges of the fastening from the shadow under it. Nobody needed a larger caption to read the line.

The word “it” needs the preceding sentence. Two further viewers saw the actual film with sound, one from the question over the runway and the other from the opening. Neither had seen the isolated test. Both understood that circulating cold air kept ordinary lake ice frozen. Both briefly wondered if the roof concealed a miniature ship. The opening in the roof resolved the doubt. One wanted to know how long the descent took. [The historical record](../episodes/habakkuk/source/NOTES.md#what-sank-and-what-divers-found) does not support a precise interval.

These impressions come from separate viewings, with no human watch-time data. The new page reproduces the order for a single reviewer. Repetition and prior knowledge matter. Give another viewer just the released cut before drawing conclusions about context. A judgement about meaning sampled at a few frames per second cannot settle motion smoothness or brief flicker.

## Run the test again

1. Give the HTML a neutral name. Leave the answer key out of the introduction. The first test is randomly assigned on load. To rotate through this edition in order, add `#1`, `#2`, `#3` or `#4` to the file URL. The order is C8, D2, N5, P7.
2. In **Picture** the 78 samples at 24 fps occupy feature frames 870 through 947, without words. **With words** uses 858 through 943. Its first twelve images are a shared lead-in from the approved cut. Its 172,000 stereo sample frames cover the complete line. **In the film** starts at frame 617, just before the question, and goes through frame 1392. It always uses the approved version.
3. Select **Save notes** after the third viewing. The JSON records the study, assigned version, exact clip IDs, responses and playback events. No identifying questions, automatic uploads or local database. A play event cannot establish what somebody heard. Keep the notes private. The comparison shortcut collects no answers.
4. Compare the [measured clips](../review/benchmarks/flow.json). The decoded sound matched across all four spoken lines. The lead-in pictures matched before compression. The [three-frame detector](GLINTS.md) tested 76 windows in each silent source. All four leading candidates landed on frame 887 at the moving edge of the opening, close to the right of the image. Inspection of 886–888 showed the edge travelling across the frame.

### Rebuild the pilot study

Use a local checked feature master. Keep the original 4K source render directory for `pipes` including its saved Blender file and the twelve preceding PNGs. Set `scene` to that file. Run these commands from the checkout with Blender 4.2.9 LTS. Use a fresh destination.

```bash
movie=build/habakkuk/edits/feature/masters/Habakkuk/Habakkuk.mp4
base=build/air
mkdir -p "$base"
for mode in original thin light clear
do
  "$BLENDER" -b --factory-startup --disable-autoexec -t 12 "$scene" \
    --python-exit-code 1 -P episodes/habakkuk/art/air_study.py -- \
    "$mode" "$base/view$mode" --frames 51 128 --width 360 --samples 16 || exit 1
done
python -m episodes.habakkuk.art.air_pairs "$movie" "$scene" "$base" "$base/proofs"
```

The study uses CPU renders for every treatment. The [proof builder](../episodes/habakkuk/art/air_pairs.py) checks the scene, worker, source frames and house mix. It runs the same grade, captions and label at the smaller resolution, so these are material trials. The film footage in the third part is downsampled directly from the finished master. For the shared final passage, the exporter checks word and caption boundaries before trimming.

### Use another shot

Supply two to six pairs of silent and captioned MP4s, plus one longer extract from the finished cut. Choose two-character codes. Use square pixels, 9:16, H.264 4:2:0 at 24 fps and the same frame dimensions throughout. Keep the versions of each short passage equally long, no more than twelve seconds. Include exactly the same stereo AAC at 48 kHz for each line. Use clips with no private metadata. This tool embeds their original bytes. Tell viewers the pictures are 3D illustrations only when that is true. For other media update the disclosure in the [template](../studio/context_test.html).

```bash
python -m studio.context_test \
  --pair A1 picture-a.mp4 spoken-a.mp4 \
  --pair B2 picture-b.mp4 spoken-b.mp4 \
  --scene sequence.mp4 --out build/reading.html
```

The [exporter](../studio/context_test.py) checks the movie clocks, decodes every picture, rejects repeated versions at a given stage and compares the full decoded audio. Compression can change the decoded pixels. Confirm visually that the intended difference exists. For a different question about the **first** seconds of a story, see [testing an opening](FIRST_LOOK.md).
