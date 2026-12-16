# Light on the Atlantic

[Download the interactive study](https://github.com/Caydengu/pika-studio/releases/download/habakkuk-v1/Habakkuk-Materials.html) and open it locally. The images, controls and type are all in one file. It has seven comparisons across ten new Cycles renders. Use **Without**, **Finished** and **Detail**. At a keyboard, use 1–7 to pick a view, C to switch the material and Z to magnify the same place on both sides. The [companion record](https://github.com/Caydengu/pika-studio/releases/download/habakkuk-v1/Habakkuk-Materials.json) names the connected materials, images, attributes, switches, cameras and render settings.

![A matching crop of the sunlight on the sea with the bump normal disconnected above and restored below](../review/plates/ripples.png)

Cover the lower half of the crop. You can still tell which way the water rises. Now cover the upper half. The same sun seems to catch many more surfaces. That difference is the first thing to preserve if this shot moves to another engine.

## Which shaders are in the picture?

The short was rendered in Blender 4.2.9 LTS using Cycles. The comparisons use the [seven-camera carrier set](STILLS.md) with the later shoreline refinements. They are a study of those materials at frame 1. The portrait film has its own cameras, animation, finishing and, in some shots, earlier versions of the surfaces. The [new cabin print](STILLS.md#look-through-the-forward-window) is another separate copy.

| Subject | What to look for in Blender |
|---|---|
| Waves | The [C++ ocean](../episodes/habakkuk/scenes/swell/sea.cpp) moves the geometry. [Shorter waves](../episodes/habakkuk/art/short_waves.py) add relief near the low camera. **Atlantic &#124; white water** uses a Principled BSDF with IOR 1.337 and zero transmission. The deep colour, changing normals, roughness and sky build the impression of depth from above. This surface would need a separate treatment for an underwater camera. [Water](../episodes/habakkuk/scenes/water.py) · [Light on the surface](../episodes/habakkuk/scenes/sea_light.py) |
| Broken water | The shader reads the mesh fields **foam** and **Wash &#124; entrained air**. [Residual foam](../episodes/habakkuk/scenes/offing.py) and wind detail interrupt the reflective film. The near-wall wash and airborne [spray](../episodes/habakkuk/scenes/breakers.py) can still show white in a test without those fields. Keep the point clouds in the newer camera set. |
| Frozen wall | **Frozen section** uses Principled BSDF with IOR 1.31, shallow subsurface scattering, a wet coat and a bump map. Relief, snow and stone displacement textures break up the face. [Fractures](../episodes/habakkuk/scenes/glaze.py) and [draining ledges](../episodes/habakkuk/art/shore.py) alter more than colour. The exposed section is an artist’s interpretation. |
| Runway | The [deck](../episodes/habakkuk/scenes/apron.py) combines packed asphalt and snow maps with procedural seams, worn paint and wet patches. The [soles](../episodes/habakkuk/scenes/surface_wear.py) interrupt the water film. Backlighting makes small differences in roughness and coat easy to see. |
| Aircraft | Four [cladding materials](../episodes/habakkuk/scenes/airliner.py) vary metal response, oil streaks, salt, colour, surface waviness and polish. Fine marks stay in object space. Fresnel controls the mix between transparent and reflective shaders on the windows. The close cabin uses [additional reflections and two area lights](../episodes/habakkuk/art/cabin.py). |
| Air | The two local condensation plumes over the runway use Volume Scatter. Distance and sky light come from the [marine layer](../episodes/habakkuk/scenes/marine_layer.py) and the horizon setup. The section through the pipe in the documentary uses [Principled Volume](../episodes/habakkuk/scenes/circulation.py) to illustrate an otherwise invisible flow. |

In the shared set, 145 distinct materials appear in object slots. We followed the links backwards from the active Cycles output of each one. Of these, 139 have an outer Principled BSDF node, nine have a Transparent BSDF and two have Volume Scatter. A material can have multiple shader types. The count includes objects outside the view, counts an outer group as one node and does not count operations inside that group. It cannot say which surface occupies the most pixels or costs the most time.

## Where to spend a revision

The first test for this camera is water. The second, on deck, is how wet asphalt carries shadows. Ice colour and large shapes still matter even though these two particular ice switches made smaller changes. Keep changing one thing at a time. Removing every material from the ship would prove very little.

| Layer removed or changed | Camera | Whole-image mean | 99th percentile |
|---|---|---:|---:|
| Wind ripple normal | Alongside | 5.66 | 59.54 |
| Two foam fields | Alongside | 4.78 | 67.03 |
| Subsurface scattering | Alongside | 0.81 | 5.45 |
| Draining ledges | Alongside | 0.38 | 7.99 |
| Wet coat and roughness | The handover | 12.76 | 63.01 |
| Local condensation | The handover | 0.19 | 2.78 |
| Cladding wear | Last light on the wing | 0.63 | 10.81 |

At each pixel take the absolute change in the three stored colour channels, average them and express the result on a 0–255 scale. The table gives the mean and the 99th percentile of those pixel values. See the [measurements and hashes](../review/benchmarks/materials.json). Changing the area of the subject in the frame changes these numbers. A small reflection at an eye can matter more to a viewer than half the background. Sampling and denoising can also introduce differences. The measurements do not rank beauty, realism or performance.

The sheet checks the Blender log, input and worker digests, dimensions, bit depth, filenames, camera settings and compressed PNG hashes. The HTML drops text and EXIF chunks while retaining 16-bit RGB samples. For the recorded experiment, Cycles on OptiX used 64 fixed samples, seed 1943 and 40% of the original width and height. The colour transform is AgX with Medium High Contrast. Several jobs shared the workstation. Per-render elapsed times cannot isolate the cost of an individual shader.

### Reproduce it

Run from the checkout with a copy of the finished set at `build/Carrier.blend`. Keep the raw log private. Choose new names every time.

```bash
set -o pipefail
"$BLENDER" -b --factory-startup --disable-autoexec -t 5 build/Carrier.blend \
  --python-exit-code 1 -P episodes/habakkuk/art/material_study.py -- \
  build/materials --device optix --samples 64 --percent 40 2>&1 | tee build/materials.log
python -m studio.material_sheet build/Carrier.blend build/materials \
  --log build/materials.log --out build/Habakkuk-Materials.html
python -m studio.material_stats build/Habakkuk-Materials.html
```

Change the device to `cpu` if needed. Use `--inspect` on the Blender command alone to check assignments and camera bases without rendering. Each comparison restores the previous connections before the next render. For another subject, adapt the [named Blender controls](../episodes/habakkuk/art/material_study.py) and [view notes](../episodes/habakkuk/art/material_study.json) together. For a quick independent check on a downloaded edition, place the HTML and its matching JSON together and run only the last command.

## Would Unreal help?

The [waterline camera test](LENS.md) gives the receiving editor a 52 mm camera, a silent 4K reference and eight points to check at every frame.

I would try Unreal first for camera and lighting decisions on a set the channel will use again. The repeat test matters. Measure time from an empty project to the first acceptable sequence, then from a director requesting a change to seeing a revised one. Include material rebuilding, imports, warm-up, render, denoising and review. An editor who can try five camera positions in a minute has gained something even if the finished frame takes just as long. No Unreal renders or timings are part of this release.

- **Interactive lighting.** [Epic’s Lumen guide](https://dev.epicgames.com/documentation/en-us/unreal-engine/lumen-global-illumination-and-reflections-in-unreal-engine) describes dynamic indirect light and reflections. It specifies mirror reflections for Single Layer Water and lower quality illumination for volumetric fog and lit translucency. Compare the moving bright track and the grey troughs together. [Single Layer Water](https://dev.epicgames.com/documentation/en-us/unreal-engine/single-layer-water-shading-model-in-unreal-engine) has its own scattering, absorption and refraction controls. The surface used here is opaque. Match its appearance from the camera before adding new optical effects.
- **Baked motion.** [Epic’s Alembic importer](https://dev.epicgames.com/documentation/en-us/unreal-engine/alembic-file-importer-in-unreal-engine) can read a changing mesh as a Geometry Cache. Check the resulting positions, normals and motion vectors at the first crest. Verify separately how to carry foam, point spray and the local material fields. The Blender Geometry Nodes cache distributed with Pika needs conversion for such a test.
- **Final image.** Compare a sequence from Lumen and one from [Unreal’s Path Tracer](https://dev.epicgames.com/documentation/en-us/unreal-engine/path-tracer-in-unreal-engine). The latter accumulates samples and can be rendered via Movie Render Queue. Budget for warm-up before the first frame. Use fixed exposure, match the output transform and test at full resolution as well as phone size. Keep the same sound and edit. A perfect still can conceal swimming texture, a broken crest or a one-frame flash.
