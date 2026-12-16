# Move one camera first

[Get the waterline camera](https://github.com/Caydengu/pika-studio/releases/download/habakkuk-v1/Habakkuk-Waterline.zip). Watch `reference.mp4`. Follow the dark seam under the deck as the camera sinks, then watch the horizon come back up. The 2.25 seconds cover the entire fourth shot of [the widescreen study](ANGLES.md). This is a reconstruction of the imagined carrier. The full-size ship never existed.

The ZIP contains a camera by itself in `waterline.fbx`, the full pose and eight control points in `waterline.json`, the expected coordinates in `expected.csv`, and a Blender reimport check in `roundtrip.json`. The preview is a 3840 × 1920 H.264 encode of the original 96-sample Cycles frames through AgX, before the final grade. It is silent. The [Blender set](ANGLES.md#revise-the-exterior-while-keeping-the-deck) is a separate download.

## A receiving editor’s first minute

1. Verify the files with `sha256sum -c SHA256SUMS` inside the extracted folder. Import the FBX into a fresh 24 fps sequence. The first sample in the record is **1**. Check the time ruler before assuming where the importer put it.
2. Use square pixels, the full 2:1 gate, 36 × 18 mm active sensor, 52 mm lens and f/5.6. Keep depth blur, stabilization, exposure changes, image jitter and distortion off for the geometry check. The principal ray should land at **1728, 810.24** in continuous coordinates measured from the top left. Centring it would lose the shift. Avoid applying a correction twice.
3. Place eight virtual points at the positions in `targets_m`. They are independent of the waves. They need no shaders. Transform the points and the camera into the same basis. Record all eight projected positions on every frame, once per frame at the central sample.
4. Check the physical distances in the table below. Restore focus and shutter only after the geometry agrees. Supply moving handles before and after the cut and inspect the first and last blurred frames. The released FBX carries keys at frame centres.

For an Unreal trial, use [Sequencer’s FBX camera import](https://dev.epicgames.com/documentation/en-us/unreal-engine/import-and-export-cinematic-fbx-animations-in-unreal-engine) and record whether the importer created the camera or matched an existing name. Blender records metres in a right-handed world. Unreal uses a [left-handed, Z-up basis](https://dev.epicgames.com/documentation/en-us/unreal-engine/coordinate-system-and-spaces-in-unreal-engine) and defaults to [centimetres for length](https://dev.epicgames.com/documentation/en-us/unreal-engine/units-of-measurement-in-unreal-engine). Verify the conversion the importer already performed. No Unreal installation or render is required for the supplied comparisons. The measurements here apply to Blender.

| Distance | Original metres | Expected centimetres |
|---|---:|---:|
| Control 1 to 2 | 52.165393 | 5,216.5393 |
| Camera, first position to last in a straight line | 15.323593 | 1,532.3593 |
| First focus | 94.320023 | 9,432.0023 |
| Last focus | 86.001244 | 8,600.1244 |

## Does the camera agree?

Save the measured points in a new CSV with columns `frame,target,u_px,v_px`. Count both frames and targets from one. Run these commands from a [Pika checkout](../README.md#inspect-a-story-before-rendering-it). The first command reads the measurements from your receiving application. The second uses only the extracted camera package to [reproduce the table](../examples/waterline/compare.py).

```bash
unit=build/Waterline
python -m studio.lens_match compare "$unit/waterline.json" build/measured.csv
python -m examples.waterline.compare "$unit"
```

| Check on this camera | Points | Worst error, px |
|---|---:|---:|
| Export from Blender, reimport in an empty Blender scene | 432 | 0.00263 |
| Project the saved camera matrices with NumPy | 432 | 0.00124 |
| Ignore lens shift | 432 | 243.50077 |
| Read one frame late, with no comparison on the last frame | 424 | 6.98361 |
| Make the scene, targets and camera translation 100 times larger | 432 | 0.00124 |

The default quarter-pixel tolerance is a production choice for this clean test. A time error changes with the speed of the move. A missing shift moves every point by nearly the same amount. A scale error can leave the picture unchanged. The distance checks distinguish that case. The largest discrepancy after reimport occurred on frame 2. See the [actual report](../review/benchmarks/lens.json).

## Export a new take

Use a verified [camera folder](ANGLES.md#prepare-from-the-shot-recording) and a new output file. The example assumes the revised shoreline package has all its 3840-pixel waterline pictures rendered at 96 samples. Omit both `--renders` and `--samples` to export the camera on its own. The worker reopens the original scene with automatic scripts disabled, evaluates its animation, then uses a new scene to export the camera and a third scene to read the FBX.

```bash
python -m studio.lens_match export build/Coast12 waterline \
  --renders build/renders --samples 96 --out build/Another-Camera.zip
```

The export includes hashes for the input scene, software and optional images. Treat FBX and ZIP hashes as identifiers of a particular export. Compare movement numerically across builds. The test checks the camera at frame centres. Check motion blur across subframes, the visible geometry, focus falloff, [water and sky](MATERIALS.md#would-unreal-help) and the cost of changing a shot separately.
