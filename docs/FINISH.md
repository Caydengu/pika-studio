# Light on water

The cold Atlantic and the interior desk share one print treatment. The highlight on a moving aircraft should slide along the curved fuselage while the exposure of the sky holds. In the lake sequence, follow the small dark line where the wood meets its reflection. In the submerged shot, the eye should move from the nearer crosspiece to the broken opening. Look at the shot in motion before deciding how bright to make that detail.

## Check a shader before a sequence

```sh
python -m studio.mask_check
```

This asks the installed Blender to shade a row of known values in Cycles on the CPU. Open `build/habakkuk/masks/target.png` next to `target.json`. The upper row should be white, the lower row black. A black upper cell means a value got lost between the mesh and the shader. Check reserved attribute names first. Our fine spray failed this test under the name `density` and passed as `mist_coat`.

The probe collects literal names from the pilot’s graph builders and tests a point field on two flat faces. It cannot see names constructed at runtime, check the values produced by a particular wave, assess motion blur or guarantee agreement on other devices. For a new effect, render the onset, peak and retreat on the actual device. Look for a fold at grazing angles, disconnected glints, regular tiling, intersecting geometry and a mismatch between the wave and the wet edge. Play the sequence again at normal speed.

## Finish after the plate

Blender has already applied AgX when it writes the display-referred plates. [The finishing pass](../studio/look.py) keeps one exposure response per shot. A warm local glow draws only on bright parts of that frame. The grain seed follows the absolute master frame, so cutting the same excerpt again preserves the texture. Graphics and captions are drawn after this pass.

The [episode](../episodes/habakkuk/episode.json) holds a base setting and small shot overrides. Omitting `look` bypasses the pass. An empty `base` starts from neutral. Recut after changing the look. The renderer can keep the same PNGs.

| Control | What to watch |
|---|---|
| `strength`, `lift` | Hold midtone contrast without crushing the underside of the deck. Check clouds and white ice for flat patches. |
| `falloff` | Follow moving objects into the corners. If an aircraft appears to dim on exit, back off. |
| `crisp`, `grain` | Read the grain at full size. Then encode the motion. Check shadows, railings and sea foam for pulsing. |
| `chroma`, `balance` | Keep the camera moves continuous. Check neutral objects across neighboring shots before changing saturation or temperature. |
| `bloom` | Let highlights soften nearby pixels. A bright frame should have a visible source. Inspect actual transitions with the [light report](LIGHT.md). |

## Review in three passes

1. Watch the muted vertical cut at phone width. Can someone follow the gap, the proposed size, the floating test and the final trace without reading a tiny label?
2. Check the decoded master and the clean export at full size. Distinguish a shader seam visible in both from a halo introduced by typography. Inspect the cut frames, the brightest water glints and the smallest moving figures.
3. Listen with eyes shut, then with the image. Play a filtered mono version. Preserve ambience around the short phrases. Listen to the actual transition between the last frame and the opening if the film loops.

A useful note records the specific frame, what a viewer inferred, what caused it, the correction and a check to run on the next film. Keep a timecoded before and after pair when the change is subtle. Use [the review player](../review/README.md) to keep the two edits and their notes distinct.
