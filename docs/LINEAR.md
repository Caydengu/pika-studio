# Protect detail in bright water, windows and snow

An editor cannot reliably dim a white display pixel and recover its texture. Keep the scene-linear result for a few difficult frames before committing a whole shot. The [OpenEXR technical introduction](https://openexr.com/en/latest/TechnicalIntroduction.html) describes its wide range and half precision. [Blender’s color management guide](https://docs.blender.org/manual/en/3.6/render/color_management.html) explains the distinction between scene data and a display transform. The numbers here come from the installed **Blender 4.2.9 LTS** with its bundled colour configuration.

## Safe checks before any scene render

```sh
python -m studio.linear --episode habakkuk --shot threshold --frames bookends
python -m studio.linear --calibrate
```

The first command computes a plan for the **source** episode. It doesn't launch Blender. The second runs a 64 × 4 numerical signal through Blender’s image I/O in a temporary directory. It uses zero render calls and no scene assets. Remove any custom `OCIO` environment override before calibration. This check assumes AgX on the sRGB display and linear Rec.709 in the file. It makes no assumption that a different configuration has the same response.

All 16 chosen neutral values, from zero to 512, are exactly representable as half floats. All survived reload, across three colour channels and the full patch. The ordinary proof collapsed the seven levels from 8 through 512 to one white code. With the same EXR read three stops lower, contrast returned in part of that range.

| Input in linear light | Normal 8-bit code | At −3 EV |
|---:|---:|---:|
| 1 | 208 | 94 |
| 2 | 229 | 139 |
| 4 | 244 | 178 |
| 8 | 255 | 208 |
| 16 | 255 | 229 |
| 32 | 255 | 244 |
| 64 | 255 | 255 |
| 128 / 256 / 512 | 255 | 255 |

[Saved numerical result](../research/audit/calibration.json). Dither is disabled in this control. The check compares the lower proof with the corresponding ⅛-intensity patches of the regular proof to within one code. A black lower file or two identical proofs fail. Arbitrary scene values still round to half precision. This experiment establishes the file path and the display response only. It cannot recover the original scene values from the pilot’s display PNGs.

## When a new production is approved

Start with opening, middle and end, then add a **specific risk frame** and its neighbours. Make a new study name for each change. The following explicit `--capture` command invokes Cycles. It was deliberately excluded from the stack audit.

```sh
python -m studio.linear --episode habakkuk --shot threshold --frames 1,26,27,28,54 --capture sky_trial
python -m studio.linear --verify build/habakkuk/linear/threshold/sky_trial
```

- The study writes a half RGBA ZIP EXR and two RGB display PNGs for each selected frame. The lower exposure is relative to the authored view. Use `--bracket -5` for an especially bright source. Select a supported `--device` or keep the default automatic selection. Check the recorded backend before comparing performance.
- The worker reopens the EXR, checks finite values and alpha, and records extrema, pixels above one, negative values, transform, config hashes and file digests. A transparent intermediate is compatible with a sky recomposited to an opaque result. A partly transparent final is rejected. Values at the half limit need investigation.
- The worker checks the active scene, engine, sample setting and configured device after the frame updates and again after rendering. The parent checks resolution, half channels, ZIP format, proof integrity, file digests, source recipe, presence of build and configuration records, backend consistency and stability of the Blender executable. Those records describe the configured device. They cannot detect every driver fallback or prove GPU utilization. Verification recomputes the plan and file hashes. Failure can leave a partial directory for diagnosis. Always verify before relying on it. The full EXR decoder is the Blender worker, while later checks use the header and hashes.
- Inspect **what** comes back in the lower proof. If the recovered pattern tracks the water as the camera moves, revisit exposure and grade. If no structure appears, check the material, light size, sampling, compositor and sky. A single isolated white sun is very different from an entire white runway. Review both eyes-on movement and the [glint inspection](../studio/glints.py).

At 2160 × 3840 the raw sample payload is **66.36 MB per frame**, 199.07 MB for three, 3.58 GB for the 54-frame opening, 95.55 GB for 60 seconds or 143.33 GB for 90 seconds at 24 fps. These are decimal units before compression, overhead and either display copy. The pilot’s 1,440 full-size display PNGs before edit grading occupy 12.26 GB. Keep the pilot cache intact. A future full-linear edit would also need a compositor and grade that consume these values, a display conversion exactly once and a fresh end-to-end check. No real-scene capture, final EXR grade or GPU speedup has been demonstrated here.
