# Match a photograph to surveyed geometry

Use this when a still has a known or independently estimated lens and you can locate the same landmarks in a metric model. The [solver](../studio/photo_match.py) estimates a single camera position and orientation. It writes numbers only. With an unknown print crop, a lone facade or guessed dimensions, keep the view labelled as an interpretation.

## Try the known camera

Run from the checkout. The [sample](../examples/photo_match/synthetic.json) contains the first [Waterline](LENS.md) measurement set without the original camera pose. No picture or download is needed.

```bash
python -m studio.photo_match examples/photo_match/synthetic.json
python -m studio.photo_match examples/photo_match/synthetic.json --out pose.json
```

Look for six fit points, two checks and a position near `[63.3, -315, 2.73]` metres. Exit **0** gives a camera, **1** gives a review report with `camera: null`, and **2** indicates an invalid input, unusable projection or file error. Use a new output path each time. Without `--out` the report goes to standard output.

## Before measuring a real view

1. Copy the sample. Set `reference.kind` to `photograph`, give the still a source label and record its SHA-256 and original `[width, height]` in pixels. Use an upright single image. Keep the archive identifier, rights, date, any rectification recipe and original alongside your measurement sheet.
2. In `world_basis`, describe the survey, independent scale check and nearby origin. Use a right-handed, Z-up world in metres. Mark fixed details such as a doorway corner, a pier cap or a roof joint. Confirm each point is visible, then set `visible` to true. Geometry checks cannot see occlusion or identify the right building.
3. Reserve at least two `check` points before fitting. Spread at least six `fit` points across the image **and** in depth. Give every point a unique ID, `world_m`, `observed_px` and a positive `tolerance_px`. Base this maximum radial discrepancy on repeated picks and source quality. Keep the checks out of lens selection and model edits. If you tune against them, reserve new checks.
4. Record the lens evidence in `calibration.basis`. Use a common `focal_px` for both axes, zero skew, square pixels and the native `principal_px`. Set `sensor_width_mm` to the active horizontal gate for the **full reference**. A chosen virtual gate reproduces perspective. It gives no independent evidence of the physical lens.

```bash
sha256sum reference.tif
python -m studio.photo_match controls.json --reference reference.tif --out view.json
```

The photograph path is required. The tool checks its hash, dimensions, frame count and orientation. Synthetic records may omit the source path, in which case `reference_verified` is false. The report includes the parsed input fingerprint, tool and projection code hashes, OpenCV and NumPy versions, calibration, crop and control measurements.

### Keep the two pixel spaces explicit

- Measure from the **upper-left boundary**, right and down. Pixel centres start at `(0.5, 0.5)`. If your calibration puts the first centre at `(0, 0)`, add half a pixel to both principal coordinates and to the native picks before cropping.
- Enter `crop_xywh_px` as integer left, top, width and height on the reference. Enter `size_px` as the final measurement dimensions. Supply picks and tolerances in this final space. Only uniform resizing is accepted. With scale `s = output_width / crop_width`, the effective focal length is `s × focal_px` and the effective principal point is `s × (principal_px − crop_origin)`.
- Choose `model: pinhole` with `distortion: []` for a rectified image or ideal perspective. Hash the rectified source and use its updated calibration. Choose `model: opencv5` for raw measurements with [OpenCV coefficients](https://docs.opencv.org/4.x/d9/d0c/group__calib3d.html) in order `[k1, k2, p1, p2, k3]`. A conservative check rejects potentially folded mappings across the ideal gate. Rectify strong distortion separately.
- The solver scores `projected_px` in measurement space. Blender sees `ideal_px`, the undistorted projection on the same effective gate. Compare Blender against a matching rectified plate or apply the measured distortion to the CG before comparing to raw pixels. This tool leaves the images untouched.

## Read the result

[Iterative PnP](https://docs.opencv.org/4.x/d5/d1f/calib3d_solvePnP.html) uses all fit points equally, with the lens held fixed. The fit coordinates are centred first. In 2D and 3D the smallest centred singular value must exceed 0.001 times the largest, a practical guard against lines and nearly flat surveys. Observations and both projected versions must lie inside the frame. All depths must be positive.

- Inspect `fit` and `check` separately. Both give RMS, maximum radial error and the worst ID. A positive `delta_px` means the projected mark is to the right or below the pick. Any point beyond its own tolerance withholds the camera.
- `sensitivity` estimates how much **one** fit click anywhere inside its tolerance disk could move the camera. It uses the largest translation and rotation responses in the linearized inverse projection Jacobian. These are local estimates. They exclude simultaneous errors, uncertain surveys and lens error. A passing screen check can survive scaling the entire scene by 100.
- `float32_drift_px` estimates the change from rounding world points and camera position to single precision. `float32_error_px` compares that projection to the actual pick. Either can exceed tolerance and put the point in `review_ids`. Move the origin closer and check again. Adding 450,000 m east and 4,000,000 m north to the example preserved a subpixel fit yet caused **2.92 px** of estimated drift.
- Compare the silhouette, horizon and unused edges before locking the shot. Verify the next angle independently. A good single view can hide an invented rear wall.

## Check the camera in Blender without rendering

The [camera helper](../examples/photo_match/check_blender.py) builds an unsaved scene, evaluates the camera transform and uses [Blender's projection](https://docs.blender.org/api/5.2/bpy_extras.object_utils.html#bpy_extras.object_utils.world_to_camera_view). It checks the position and axes and rejects discrepancies of 0.01 px or more from the ideal projections. The solver's own `max_projection_delta_px` compares [NumPy](../studio/lens_match.py) and OpenCV in double precision.

```bash
blender -b --factory-startup --disable-autoexec --python-exit-code 1 \
  --python examples/photo_match/check_blender.py -- pose.json
```

The typed `BlenderCamera` uses `PERSP`, horizontal sensor fit even in portrait, square pixels and the crop's active gate. For output `W × H` and effective principal point `(cx, cy)`, Blender shift is `[0.5 − cx/W, (cy − H/2)/W]`. The rows of `world` encode the camera-to-world matrix. Given OpenCV world-to-camera rotation `R` and translation `t`, the centre is `−Rᵀt` and the axes are `Rᵀ diag(1, −1, −1)`. The helper's `install(scene, report)` sets the camera and output gate. Choose production clipping, focus, aperture and shutter separately.

### Reproduce the synthetic check

If you already have the original [Waterline record](LENS.md), run the [comparison](../examples/photo_match/waterline.py) on its JSON alone. The script checks the source digest. It solves each sample independently, reserving P1 and P8 throughout.

```bash
python -m examples.photo_match.waterline build/Waterline/waterline.json --reports poses
blender -b --factory-startup --disable-autoexec --python-exit-code 1 \
  --python examples/photo_match/check_blender.py -- poses/camera-*.json
```

| Test | Maximum observed |
|---|---:|
| Fit, 324 measurements | 0.000259 px |
| Held out, 108 measurements | 0.000621 px |
| Camera centre against 54 saved poses | 0.0000509 m |
| Evaluated Blender camera against 432 ideal projections | 0.001683 px |

These figures are rounded up from OpenCV 5.1.0, NumPy 2.5.5 and Blender 4.2.9. [Tests](../tests/test_photo_match.py) also cover a hand-projected 9∶16 crop with distortion, wrong lens assumptions, displaced checks, scale ambiguity and a corrupted camera shift. **The evidence is synthetic.** No historical camera has been recovered here.

## How far does the fit reach?

The [community photograph test](../research/audit/CAMERAS.md) used the numeric observations of 89 cameras. Start with twelve or more recognizable points for a close historical match when possible. Reserve at least four additional checks if the source allows. This tool requires six fit points plus two reserved checks. Four checks is a production suggestion. The paired trials held back sixteen. If you lack a lens estimate or independent scale, keep that uncertainty visible.

The new `coverage` entry gives the area of the convex hull of fit clicks divided by the measured frame area and the near and far fit depths along the camera axis. It lists which reserved IDs are more than 0.01 px outside that hull or beyond the depth interval. Those checks are valuable. When all checks fall inside both ranges, a reminder asks whether the intended crop and depths are represented. Inspect any mismatch against the intended crop. The counts and area describe the marks you chose. They never change the fit, increase tolerance or approve the scene.
