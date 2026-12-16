# Read a surface at the size it will appear

Put a known object beside the surface. At the closest intended camera position, is the asphalt grain the size of pebbles or boulders? Does a rust patch stay attached when its parent moves? Can the eye follow the same light from the sky into a shadow and a reflection? Ask those questions before increasing samples.

```sh
python -m studio.material_check --episode habakkuk@breath --plan examples/materials/habakkuk.json
```

The [worked plan](../examples/materials/habakkuk.json) is a manual reading of selected scene and shader files. The checker decodes the local images, checks SHA-256 for both maps and specified code, and reports shot input declarations. A directory declared by a shot can include unused assets. The checker does not execute materials, inspect an evaluated node tree or assert which maps contributed to a pixel.

## What to record

| Field | Meaning |
|---|---|
| `bindings` | Hash the local scene files that determine mapping, light and overrides. Recheck a claim if its code changes. Include late overrides, such as [the July scene](../episodes/habakkuk/scenes/summer.py). |
| `source`, `credit`, `terms` | Record a public asset page, creator and terms for the actual copy. Check each model, texture, font, sound and likeness separately. |
| `patch_mm` | Physical coverage of one tiling sample, width and height in millimetres. Use `null` for a panorama. We followed [Poly Haven’s importer](https://github.com/Poly-Haven/polyhavenassets/blob/014da32f2e3a3ac81782451c802efbdc5a00de93/operators/tex_scale_fix.py). |
| `maps` | Identify each file once. Colour uses sRGB in this recipe. Roughness, height, normal, metallic and mask use Non-Color. Use a 2∶1 RGBE sky in linear Rec.709. Other encodings require an explicit adaptation. |
| `uses` | Name each combination and purpose. Give effective repeat frequency in cycles per scene metre for both texture axes, including object scale. For a normal, name the basis. A world projection over uneven geometry has only an approximate local scale. |

For measured surfaces, repeat length is the inverse frequency. Texels per metre use the lowest-resolution map on each axis. Compare these estimates to **projected pixels per metre in the closest view**. A difference outside 0.8–1.25 times the sample scale prompts a review. That range is an editorial convention. A large breakup mask can work at a very different scale from the material itself. The same OpenGL tangent-space map applied as an object-space vector can appear reasonable on one aligned plane and fail on a bevel or rotated object. Turn the subject, move a hard light across it, and inspect the sign and continuity of the relief.

## What the pilot actually uses

| Surface | Measured patch | Authored repeat in metres | Next visual comparison |
|---|---|---|---|
| [Wet runway](https://polyhaven.com/a/asphalt_02) | 3 × 3 m | 10.31 × 10.31 | Roughly 199 texels/m. Check aggregate against footwear, test a tangent basis, keep damp variation separate. |
| [Ice wall relief](https://polyhaven.com/a/rock_face_03) | 2.7 × 2.7 m | 8.62 × 6.85 | This is a stylised use of rock breakup. A closer view needs independent references for ice fracture, translucency and sediment. |
| [Painted strip](https://polyhaven.com/a/rusty_painted_metal) | 2.2 × 2.2 m | 5.26 × 5.56 | Check repeated patches at the rail and roughness continuity under the low sun. |
| [Deck frost](https://polyhaven.com/a/snow_02) | 2 × 2 m | 12.5 × 12.5 | Treat colour as broad variation under a mask. The wall uses a separate 3.125 m height repeat. |

### Does the camera run out of texture detail?

The [runway sample](../examples/materials/runway.json) binds two wet depressions, a specific retained source frame and the camera code to the measured asphalt maps. Run the check with no scene build.

```sh
python -m studio.material_check --episode habakkuk@breath \
  --plan examples/materials/habakkuk.json --probe examples/materials/runway.json
```

The original map has 2,048 samples across 3 m of pavement. The wet runway repeats the map every 10.31 m on both axes. This produces **198.656 texture samples per metre**. A texture sample is also called a texel. On the first `island` view, source frame 1 and movie F54, the same asphalt covers very different amounts of the screen.

| Point in the shader | Size checked | Screen pixels per metre, X · Y | Greatest pixels per texel |
|---|---|---:|---:|
| Near depression | 2160 × 3840 | 136.07 · 273.73 | 1.467 |
| Near depression | 1080 × 1920 | 68.03 · 136.87 | 0.734 |
| Far depression | 2160 × 3840 | 107.98 · 154.69 | 0.933 |
| Far depression | 1080 × 1920 | 53.99 · 77.35 | 0.467 |

At the near position a single texel may cover more than one source pixel. At both sampled positions it projects below one delivered pixel in every direction. **The grain remains 3.44 times the measured physical size at both resolutions.** First compare a 3 m repeat against footwear while keeping the patchy wet layer and wear at their own scale. A higher-resolution copy alone preserves oversized stones. A very small repeat can introduce obvious tiling. Inspect the moving result and preserve broad variation.

The [saved calculation](../research/audit/sampling.json) uses an ideal, centred, square-pixel pinhole with a vertical 36 mm gate, 32.56 mm lens, world Z up and the initial roll in [camera.reveal](../episodes/habakkuk/scenes/camera.py). The later [lift](../episodes/habakkuk/scenes/island_view.py) starts at zero. Coordinates come from [the two hollows](../episodes/habakkuk/scenes/ramp.py) on the nominal height in [carrier.py](../episodes/habakkuk/scenes/carrier.py). The report verifies source files and the trim. A human supplied the camera and surface coordinates.

For another planar use, copy the JSON, update the paths and hashes, and record the effective height of the gate, roll and two perpendicular unit axes in world space. The tool rejects a missing frame, an unsupported shift or a point behind or outside the camera. It computes the local derivative of the perspective projection along both axes, divides each column by the coarsest map density along that axis, then takes the largest singular value to include diagonal stretch. `magnified` indicates a value above one. The [independent check](../examples/materials/check_blender.py) evaluated four projections with Blender 4.2.9 and a finite difference over 10 cm. Centres agreed within 0.004 px and both stretches within 0.1%.

This is a local scale estimate. It cannot establish visibility or appearance. Reflections, occlusion, focus, filtering, displacement, masks and motion can change what reaches the viewer. A warped UV, moving mesh, shifted gate or distorted lens needs the corresponding evaluated transform. No pictures were rendered for this comparison.

### Where is the light?

The brightest column is a reference **inside the source image**. `map_column_offset_deg` is the shortest longitude difference from a specified column in that map. A zero does not resolve orientation in the scene. `key_minus_peak_deg` compares a separately authored key elevation to the panorama’s brightest pixel centre. A difference above one degree asks the artist to look. Project the reflected sky and cast shadow in the camera view before deciding whether anything is wrong.

| Panorama | Elevation of peak | Share of integrated Y within 1° radius | Observed use |
|---|---:|---:|---|
| [Industrial sunset](https://polyhaven.com/a/industrial_sunset_puresky) | 4.00° | 1.3871% | Opening 9.3°, deck 10.69°, convoy 7.1°, length 9°, flight 8.2° |
| [Kloppenheim 06](https://polyhaven.com/a/kloppenheim_06_puresky) | 4.61° | 0.0445% | Winter 21.89°, summer 33.68°, rain 27.61°. All three versions have different sky rotations and saturation. |
| [Kloppenheim 01](https://polyhaven.com/a/kloppenheim_01_puresky) | 3.30° | 0.2371% | Rain preset available in the source library |
| [Citrus orchard](https://polyhaven.com/a/citrus_orchard_road_puresky) | 3.47° | 0.0311% | Break preset available in the source library |

The measurement sums relative linear Rec.709 luminance across the raw latitude–longitude panorama, weighting each row by the sine of its polar angle. The numerator uses pixel centres inside the spherical cap, including across the map seam. This is a full-sphere relative integral. It excludes surface orientation, occlusion, weather shaders and any extra lights. A tiny peak can sit in a broad luminous sky. Use [exposure brackets](LINEAR.md) and inspect full-speed glints before choosing a correction.

## Provenance

[Powered by Poly Haven](https://polyhaven.com/). During the audit, eight asset metadata records and their file listings established the available sizes, authors and sample scale. All **12** selected local JPG and HDR files matched the provider's byte lengths and MD5 identifiers. The studio uses local SHA-256 for repeat checks. See the [file comparison](../research/audit/material_files.json), [asset licence](https://polyhaven.com/license) and [separate live API terms](https://github.com/Poly-Haven/Public-API/blob/a9237895924ecef0bc4eb4412e44d8571ef27330/ToS.md). No artwork was fetched for this test. The command above is offline.
