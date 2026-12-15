# Portable mesh animation in Blender 4.2

Keep the entire `cache/` folder beside the shot's `.blend`. Open the scene with automatic script execution disabled. Scrub the timeline or render normally. The **Recorded motion** modifier plays the stored mesh samples, and the editable base mesh opens at frame 1. The shot's native transforms, camera keys and downstream modifiers continue to evaluate.

Keep a copy before editing the cache or node group. Deleting a bake removes its animation. To change wave timing, rebuild from the original simulation and create a new delivery. A cache can reference earlier frames for topology and unchanged arrays, so individual blobs cannot be trimmed safely.

## Record a shot from the episode

Use the same Linux build, Blender 4.2 installation and C++ ocean backend as the film. The first command scans the animated meshes and estimates the dynamic cache. The actual package also needs mesh topology and the packed project. Leave enough space for both the recording and its archive.

```bash
python -m studio.package_motion --shot island --inspect
python -m studio.package_motion --shot island --output build/habakkuk/motion/island --reserve 10
python -m studio.package_motion --verify build/habakkuk/motion/island
```

Open `build/habakkuk/motion/island/island.blend` from an extracted copy of the whole directory. Each shot has its own `cache/`. Keep them separate. The writer refuses to overwrite an existing destination. A failed attempt stays in its temporary directory for inspection. `--reserve` is an additional free-space check in GiB at recording time.

The recorder discovers registered surfaces, scans for other changing meshes and samples the original deformation. It then moves the entire recording and opens it in a fresh Blender process with automatic script execution disabled. The replay checks the unmodified mesh fields before any presentation modifiers. Whole frames, including handles, must match their reference hashes. At five half frames the reader compares up to 64 evenly spaced components of each field with the midpoint between its neighbours. The film uses the continuous solver for subframes. Shutter blur on a breaking wave can differ when rendering from a recording.

`motion.json` records the field samples and object links. `verified.json` reports the replay checks. `manifest.json` contains the SHA-256 of those files, the scene and each cache file, alongside the recipe and writer hashes. The manifest detects changes inside a trusted download. Verify the archive checksum separately before opening it.

Use `python -m studio render --shots island --frames none --blend --scale 200` for a much smaller workshop snapshot. Its ocean is a single sample. The ordinary packed delivery is also the normal choice for native animations such as the model on the lake, where there are no ocean callbacks.

## Compare rendered pictures after a move

Start with an extracted archive. Keep its folder name and all files together. These commands compare the decoded RGB against the same shot built from source. Select the same Blender version, ocean backend and device for both steps. The example uses the island shot and its local Blender frame numbers.

```sh
python -m studio render --shots island --scale 50 --samples 24 \
  --device cpu --frames 1,22,42,67
python -m studio.motion_samples build/habakkuk/motion/island --frames 42,1,67,22,42 \
  --scale 50 --samples 24 --device cpu
```

The second step rechecks the package, binds the source inputs to the full-resolution recipe and the requested proof, then opens the packed scene with scripts disabled. It renders into a temporary directory. Digests of the worker, package, selected references and render recipes travel in a small JSON report in `build/habakkuk/replay/island/`. No report is put in the package. Only the requested frames need to be rendered. A reference without a frame index entry gets the status `unindexed`. Use [source verification](FRAME_APPROVAL.md) before delivery.

Read three results separately.

- **Repeatability.** Does frame 42 give the same decoded RGB after a jump back to 1 and a trip to the end? If a frame occurs just once it supplies no repeat test. An order with no repeats has a null repeat result. Each later visit has a `repeat` record measured directly against its own first picture. `changed_pixels`, `over_two` and `over_eight` count image pixels with any channel above the given error, once per pixel. They distinguish a small rounding change from a moving patch.
- **Difference from live.** Compare mean absolute channel error, the 99th percentile of channel errors, the maximum and the worst 32 × 32 tile. Units run from 0 to 255. Tiles include partial rows and columns. Coordinates are measured in pixels from the top left. A broad tint change and an isolated missing object show up differently.
- **Acceptance.** Inspect the area of largest disagreement at adjacent frames, particularly near spray. A successful invocation writes the measurements. Add `--exact` to return an error for any RGB difference after writing the report. Use a separately recorded editorial judgment for the film.

### How the shutter is matched

A scene can pass every integer geometry check and still look different at the shutter edges. In these Blender 4.2.9 scenes Cycles treated an ocean updated by a callback alone differently from the same mesh with a Geometry Nodes recording modifier. The modifier made Cycles sample its deformation for motion blur.

The [Pika writer](../studio/bake_artist.py) records the original modifier types and deformation switch on every selected ocean mesh. For the tested callback-only stack it switches off deformation blur before adding Geometry Nodes. For a scene with a deliberate deformation modifier the original switch stays in effect. It verifies the downstream stack and the chosen blur setting after moving the file. Camera, object transform and propeller motion retain their source settings. The standalone mesh library leaves those choices to its caller.

Inspect new kinds of modifiers before applying this convention. Use the comparison on the actual output. Disabling blur during a comparison changes the question. [Examples and controlled tests](../review/SHUTTER.md) explain the distinction.

## Build contract

Call the writer inside a fresh Blender 4.2 background process after constructing the scene, preparing the artist workspace and packing other assets. Blender's bundled Python can import the module directly from `studio/`.

```python
from pathlib import Path
from mesh_bake import install_and_bake

destination = Path("/absolute/path/to/empty-folder/shot.blend")
rows = install_and_bake(scene, [sea, spray], destination)
```

- Start the active scene at frame 1 with normal time mapping. The destination must be an absolute `.blend` path in an existing empty directory. Use a new directory for each attempt. A failed bake can leave partial cache files.
- Pass every mesh updated by the simulation, once each. In this isolated process all registered `frame_change_pre` callbacks must belong to the simulation. The writer preserves their registration order and identity while recording and removes them after successful cache checks. Other handler lists stay intact.
- Use local single-user meshes with faces and fixed vertex indices, connectivity, materials and smooth shading. Callbacks can animate position and named point attributes of type `FLOAT` or `FLOAT_VECTOR`. They must evaluate the two handle frames as well as the shot. Keep a single optional UV layer static. The writer rejects unsupported attributes, vertex groups, custom split normals, shape keys, animation on mesh datablocks and pre-existing Geometry Nodes modifiers.
- Each mesh must be selectable in the active view layer. The writer temporarily mutes ordinary viewport visibility keys and restores them after recording. Render visibility keys remain active. Hidden meshes can return stale geometry in viewport tests. Temporarily enable them in the validator process before sampling.

A shared Geometry Nodes simulation zone receives current input geometry at both initialization and update. This records independent samples for all selected objects in one timeline pass. Every modifier owns its own relative directory under `//cache/`. Blender writes topology once and can share unchanged data. Animated XYZ, foam and a three-component vector cost up to 28 bytes per vertex per sample for those fields alone. At 1.5 million vertices over 67 frames plus two handles that is about 2.90 GB before topology, metadata, other meshes and the scene file.

The return value is a JSON-compatible list in input order. Each row gives `name`, `mesh`, `vertices`, `edges`, `loops`, `polygons`, `attributes` (name to type, excluding position), `modifier`, `bake_id`, `directory`, `first` and `last`. The shared node tree can give several objects the same bake ID. Resolve each row using both directory and ID. Blender 4.2's `bpy.utils.blend_paths()` can omit these external caches.

## Timing and verification

The scene retains its original fps and shot length. Samples run from 0 through `scene.frame_end + 1` inclusive to cover shutter evaluations within one frame of either end. Blender linearly interpolates the neighboring samples for subframes. A quadratic trajectory with height `t²` evaluates to 2.5 at frame 1.5 in the cache versus 2.25 in the solver. Inspect fast spray and impacts if matching rendered motion blur is important.

Run the fixture with `BLENDER` pointing to a Blender 4.2 executable.

```bash
PIKA_TEST_BLENDER=1 pytest -q tests/test_mesh_bake.py
```

The fixture moves the entire directory before reopening it with scripts disabled. It checks integer, fractional, out-of-order and handle samples, visibility, material assignments, UVs and a downstream displacement. It also tests rejection of an unsupported point type, a callback exception and a face winding change. These checks measure evaluated geometry. Rendered comparisons require a separate shot review.

For an integrity check on Linux, run the first command inside the finished delivery directory and the second inside its relocated copy.

```bash
find shot.blend cache -type f -print0 | LC_ALL=C sort -z | xargs -0 sha256sum > SHA256SUMS
sha256sum -c SHA256SUMS
```
