# Keep an object on the moving water

In the [pilot crossing](../episodes/habakkuk/scenes/flight.py#L167-L217), four copies of a merchant ship have different root scales. The wake follows the individual ships. Their height and tilt use one shared 110 × 15 metre sampling footprint. This is a consistency issue in the inputs. It may be hard to see from the existing high camera. The final film and its scene recipe remain unchanged.

## Test without making a picture

```sh
python -m examples.waterline.response
python -m pytest -q tests/test_water_fit.py
PIKA_TEST_BLENDER=1 python -m pytest -q tests/test_water_fit.py
```

The [numerical study](../examples/waterline/response.py) reads the four scales from the published scene text and exercises the existing [weighted plane fit](../episodes/habakkuk/scenes/swell/motion.py). The opt-in test also drives the adapter through Blender 4.2.9's data API, using four unlinked empty controls and an analytic test surface. Two controls share a scale to check ordering. There is no shot, ocean simulation, scene export or render.

A flat plane should produce the same height for every footprint. A tilted plane should return the expected local slopes at any yaw. The 48 combinations of four scales, four headings and three planes agreed to below 10⁻¹⁰ in each component. A curved surface responds differently. For a unit-amplitude cosine with 110 m wavelength along the local forward axis, measured at the same crest and aligned with the wave, the raw results are

| Root scale | World footprint in metres | Common fit | Per-object fit |
|---:|---:|---:|---:|
| 1.085 | 119.35 × 16.275 | 0.146 m | 0.063 m |
| 0.930 | 102.30 × 13.950 | 0.146 m | 0.220 m |
| 0.835 | 91.85 × 12.525 | 0.146 m | 0.328 m |
| 0.990 | 108.90 × 14.850 | 0.146 m | 0.156 m |

These are values before the artistic response filter. A smaller footprint averages over less of the wave. The test isolates the effect of scale. It provides no estimate of a visible error in the pilot or of real vessel dynamics.

## Use in a future scene

Take the [adapter](../examples/waterline/scaled.py) into the new episode’s scene directory beside a compatible copy of the local `swell` package. Include the helper and package in the shot’s hashed inputs. Keep the previously authored horizontal translation and yaw, start with zero waterline height and tilt, and specify the dimensions of the **unscaled** model. If the mesh has scale applied already, measure the altered mesh. Local Y runs along the long axis. Local X runs across it.

```python
from scaled import couple

keys, response = couple(sea, floating_objects, length=110.0, beam=15.0)
```

Use the same base geometry for one call. The adapter applies the X and Y scales once, rejects animated scale, parented, constrained or delta-transformed roots and groups roots by effective dimensions. It uses one legacy probe pass per distinct size and returns the tracks in input order. Profile the extra cost on dense shots. Work in a disposable scene build. As with any action bake, discard a partial build if a later group fails.

**Couple before baking.** The probe reads the live `build_sea` handler. Its XY coordinates are in world space and the displacement is mesh-local. Use an unparented, unanimated ocean at the identity transform, with no constraints, shape keys or modifiers. The adapter rejects a translated or deformed surface. A two-metre origin change would otherwise move the sea while leaving the fitted heights behind. Solve both tracks against the same wave settings, record the motion, then compare on the matching water bake. A baked mesh alone cannot answer these probes.

**Check the wake separately.** The [pilot wake](../episodes/habakkuk/scenes/wash.py) records the initial heading, uses the X scale along both axes and culls on world axes. Reuse it only on nearly straight paths along local and world +Y with uniform scale. The fit supports more general headings and scales. That does not extend the wake model. An object with X scale 0.6 and Y scale 1.2 would get half the intended wake length. The analytic probes exclude the extra wake displacement. For a turn, test oriented bounds, both dimensions and changing yaw independently.

Before adopting it for an actual shot, compare the original and new fits on the same baked water, using identical lighting, crop, shutter and camera. Inspect at least one crest, trough and direction change, including subframes. Check where the hull meets the water, how foam detaches, whether paint moves with the surface and whether the wake follows the same centre and scale. If the view passes below the surface, evaluate submerged geometry, refraction and absorption separately.
