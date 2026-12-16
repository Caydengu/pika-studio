# Open the Atlantic set in Blender

For an editable view of the whole unbuilt airfield, open **Habakkuk-carrier.blend**. Choose a scene in Blender's top bar. Press Numpad 0 for the active camera and F12 to render. Start at 25% resolution to judge the lighting. The graphic labels and captions live in the film editor, outside these cameras.

| Scene | Render ID | Pixels | Look for |
| --- | --- | --- | --- |
| 01 · The Atlantic proposal | `at_sea` | 6144 × 3012 | The runway runs diagonally between two different bands of weather. Follow the scale from the wheels down to the spray. |
| 02 · Above the runway | `approach` | 2160 × 3840 | A vertical composition with room for type in the water. |
| 03 · The exposed edge | `wash` | 4096 × 2008 | Airborne water, recesses and the ice below the deck. |
| 04 · The handover | `ground` | 3840 × 2160 | A worker carrying tools, a signal and a waiting cart. Watch their shadows on the wet surface. |
| 05 · Last light on the wing | `aircraft` | 3840 × 2160 | The low angle separates the shapes of the wing, landing gear and people. |
| 06 · Alongside | `waterline` | 4096 × 2016 | From 2.7 metres above the water the foam separates from the darker troughs. Follow the sunlight into the worn ice. |
| 90 · Film camera | — | 2160 × 3840 | The moving approach, plus the earlier steeper camera in the Cameras collection. |

These are separate camera scenes sharing the same objects, lights and materials. Changes to a shared material travel across views. Duplicate the file before experimenting. Each still has its own film gate, focus distance, lens shift and output. Motion blur is disabled in the stills. The print cameras hold frame 1. The film scene retains the camera path and native animation, with the procedural ocean and spray held at the first exposure. For the moving surface use the [separate ocean package](MESH_BAKE.md) for `threshold`.

[Light on the Atlantic](MATERIALS.md) pairs ten new renders across three cameras. Compare foam, light inside the ice, rain on the runway and aluminium by moving the same divider.

## Build the set

The [camera list](../episodes/habakkuk/art/cameras.json) uses metres for eye and target and millimetres for focal length. The long side of the sensor is 36 mm. The [builder](../studio/still_cameras.py) can also take a list of 1–12 views for a different shot. Use a single packed scene produced by Pika, with a shot ID matching the list. The base scene is read only. Choose unused destination paths.

From the repository root, after [setup](../README.md), on Bash with `BLENDER` pointing to the Blender 4.2 executable, run

```bash
python -m studio render --shots threshold --scale 200 --frames none --blend --device cpu
packed=$(python - <<'PY'
from studio.project import Episode
from studio.renderer import folder
ep = Episode("habakkuk")
print(folder(ep, ep.select("threshold")[0], 200) / "threshold.blend")
PY
)
camera_set() {
  "$BLENDER" -b --factory-startup --disable-autoexec --python-exit-code 11 \
    -P studio/still_cameras.py -- "$@"
}
camera_set "$packed" --build episodes/habakkuk/art/cameras.json --close-crew --waterline \
  --output build/Set.blend
camera_set build/Set.blend --inspect
python -m studio.prints build/Set.blend at_sea build/Atlantic-proof.png \
  --device cpu --scale 25 --samples 16
```

The optional `--close-crew` pass refines the two people nearest the runway camera before linking the print views. It is specific to this set. Omit it for the film's lighter background figures or a different episode. The [matched tests](../review/DECK.md#two-figures-at-print-size) show what changes. The inspection checks their recorded mesh counts on reopening.

The optional `--waterline` pass is specific to the original 1,220-interval Swell grid. It gives the near surface shorter waves, adds lather at the top of a break, resolves the frozen wall and replaces the nearest spray with native point clouds. Keep point components when exporting. You can run the [edge and centre check](ANGLES.md#check-the-waterline) with your still set in place of the moving file. It tests frame 1. The [comparison](../review/DECK.md#the-crest-by-the-wall) shows the same portion of the original and revised low view.

For the full 16-bit PNG, omit `--scale` and `--samples`. On a compatible NVIDIA system choose `--device optix`. The Linux generator uses [Swell](../episodes/habakkuk/scenes/swell) for the original sea state. Other generators can fall back to Blender's native ocean. Opening the packed file lets an artist work with the original geometry directly.

## Add the revised ice and horizon

To reproduce the final [material study](../review/DECK.md#blue-under-the-ledge), start from a prepared set made with `--waterline`. Run the following after the camera setup above.

```sh
python -m studio.surfacing build/Set.blend build/Shore.blend
camera_set build/Shore.blend --inspect
python -m studio.prints build/Shore.blend waterline build/Alongside.png
```

This pass leaves all geometry in place. It measures the field again after reopening the copy. The supplied **Habakkuk-carrier.blend** already includes the pass. For the moving ocean use [the recording workflow](ANGLES.md#revise-the-exterior-while-keeping-the-deck).

## Try a portrait lens on the completed set

For the cover, use the [alternate camera list](../episodes/habakkuk/art/cover-cameras.json) against **Habakkuk-carrier.blend** or the matching `Shore.blend` built above. Changing the eye, target and field of view together can make the slab legible while preserving the horizon. At phone size, a steep view can hide most of the exposed ice.

```sh
python -m studio.prints build/Shore.blend north build/cover-proof.png \
  --lenses episodes/habakkuk/art/cover-cameras.json --scale 25 --samples 16
python -m studio.prints build/Shore.blend north build/cover.png \
  --lenses episodes/habakkuk/art/cover-cameras.json
```

The command checks the linked set first. It stages the selected camera in a fresh scene in memory, renders once, then exits. It never saves the new scene over the set. The JSON receipt records the complete pose, the camera list hash, the output size, the sample count and the unchanged Blender file hash. A list for another source shot fails validation.

Use `turn` and `channel` to compare the two high angles that survived the first small-screen review. The `north` view splits the difference between them. `spray` gives a closer look at the edge, where a viewer can lose the outline of the runway. For a new story, copy the JSON and use your own shot name and camera coordinates.

## Prepare the print for sharing

The [print command](../studio/prints.py) checks the renderer’s output before handing off a picture. It catches Cycles shader failures even when Blender saves a valid PNG. The log and a JSON receipt sit next to the exported image. The receipt identifies the packed scene, camera, scale, renderer, samples, actual image dimensions and pixel data. Keep the log private. A rejected render can leave a log and a quarantine folder for diagnosis. Choose a new output name after investigating the failure.

The print command also removes source metadata. If you rendered a still directly in Blender, you can apply the same check to an existing PNG. Some versions of Blender include a source path in the PNG text even when the picture has no visible stamp. Make a separate copy for publication.

```sh
python -m studio.print_export build/Atlantic-proof.png build/Atlantic-public.png
```

The tool keeps RGB or RGBA data at the original eight or sixteen bits per channel. It checks chunk CRCs, removes text, EXIF and time chunks and verifies that the compressed image data and dimensions have stayed the same. The report includes a SHA-256 for each file and another for the compressed picture. Use an unused output path. This deliberately narrow exporter stops on unknown chunk types including embedded ICC profiles. Check those in your color workflow before publishing. Also inspect the image itself for baked watermarks or stamps.

## Verify a copy

Move the result to an empty directory and run `camera_set /path/to/Set.blend --inspect`. The tool reopens the file with scripts disabled. It checks the opening scene, packed assets, shared objects and all camera settings. It switches the active scene and checks the evaluated camera transform. Reading an inactive camera's stored world matrix in a headless session can give the identity transform before evaluation. The tests also open the file outside the source tree and render its two test cameras in different aspect ratios. The checks describe the original handoff. An artist's edited version can legitimately differ.

The re-creation is an artistic explanation of a proposed project. The exposed side, aircraft, ground activity, structure and weather are illustrative. See the [visual sources and editorial limits](../episodes/habakkuk/source/claims.json).

## Look through the forward window

The [separate 4K print](https://github.com/Caydengu/pika-studio/releases/download/habakkuk-v1/Habakkuk-Pilot.png) and [single-camera scene](https://github.com/Caydengu/pika-studio/releases/download/habakkuk-v1/Habakkuk-Pilot.blend) revisit camera 05 with a fictional civilian pilot. The original [seven-camera file](https://github.com/Caydengu/pika-studio/releases/download/habakkuk-v1/Habakkuk-carrier.blend) and the film use the earlier figure. At full resolution look between the black window frame and the peaked cap. The rear pane catches the sky through the cabin. The near pane partly obscures the face.

The camera has a 50 mm lens. In the Outliner select **Civilian flight crew | profile**, **Light over the nose** or **Side pane**. For quick lighting experiments, render a small border in camera view. Restore the whole frame before making a print. This seated figure is posed for the shot and has no facial animation.

To make the study again, use the original carrier file or the final `Shore.blend` from above. Start in the repository root. Use new names for the results.

```sh
cabin_copy() {
  "$BLENDER" -b --factory-startup --disable-autoexec --python-exit-code 1 \
    -P episodes/habakkuk/art/cabin.py -- "$@"
}
cabin_copy build/Shore.blend --out build/Pilot.blend
cabin_copy build/Pilot.blend
"$BLENDER" -b --factory-startup --disable-autoexec build/Pilot.blend \
    -o "//Pilot-####" -F PNG -f 1
python -m studio.print_export build/Pilot-0001.png build/Pilot-print.png
```

The second call reopens the study to check the guide, model size, linked lights, parentage, lens, render format and packed images. A match cannot tell whether a reflection looks right. See [the material and figure comparison](../review/DECK.md#behind-two-panes) and [the record for this copy](../review/benchmarks/cabin.json).
