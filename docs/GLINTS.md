# Find a bright spot that lasts one frame

Play through the shot. If something catches your eye, check the normal [brightness report](LIGHT.md) for broad exposure changes and [motion report](MOTION_CHECK.md) for cuts and holds. This extra pass looks for small transients at the native size of the checked encode. It is useful for foam, hard reflections, moving cloud and denoised surfaces.

## Make the comparison

Keep the MP4 beside its `.cut.json` and `.checks.json` from [master assembly](DELIVERY.md). Pick the clean release to inspect surfaces, the graphics copy to include editorial labels or the captioned movie to include all type.

```sh
python -m studio.glints build/greenwich/masters/Greenwich/Greenwich-graphics.mp4 \
    --out build/Greenwich-Glints.html

python -m studio.glints build/habakkuk/edits/feature/masters/Habakkuk-4K/Habakkuk-4K-graphics.mp4 \
    --out build/Habakkuk-Glints.html
```

Use a fresh HTML name. Open it locally. The page embeds the centre frame at reduced size and the same native crop from three consecutive frames. Turn on **Outline the measured square** to see which part of the centre crop was measured. Source frames count from one in the Blender scene. The three movie frame numbers count from zero.

A high value sends the editor to a particular place. It cannot determine whether the lighting is convincing, distracting or safe for any viewer. Watch the larger picture and listen at normal speed. Look for a cause that can continue across frames. A droplet can catch the sun once. A white fleck on a dark, even surface may warrant a second render with more samples.

## How it selects a moment

1. Check the film, edit receipt and release report. Take continuous sections from the reported camera changes, including the internal macro cut. Keep a rolling window of three frames. Skip triples crossing those cuts. A section shorter than three frames has no sample.
2. Convert each full-resolution decoded BGR picture to a grey byte image with OpenCV. For each pixel in the centre frame, find the lightest and darkest value in the nearby area of both neighbours combined. Measure the distance outside that range. Ignore the first ten levels. This keeps a slow edge from triggering a strong response.
3. Average that excess over every complete square. Take the strongest square in this triple. At 2160 × 3840 the square is 64 pixels wide and the neighbourhood radius is eight. At HD those dimensions halve.
4. Try translating both neighbouring pictures using a context three times the square width. Match within 9.5% of the short side. Require at least four grey levels of standard deviation, correlation of 0.76 in each neighbour and opposite offsets that cancel to within two neighbourhood radii. If either match fails, retain the original reading. Otherwise measure again with those translations and use the smaller reading for selection. The displayed crops stay fixed so that the movement remains visible.
5. Keep the strongest selection per camera section. The JSON holds the candidate from every triple, both readings when available, coordinates, match offsets, strongest single pixel and movie and receipt hashes. The page uses JPEGs for presentation. Inspect the film or original images for exact pixel values.

## Two decisions

In a trial on the ungraded 4K flight render, the strongest 64-pixel square in local frame 5 scored 32.23. The same reflection in successive frames moved about 21 pixels to the right and 63 pixels up. Accounting for that motion brought the reading below 0.01. We kept the reflection. In the ice experiment the fracture still changed after alignment. That is the action the viewer needs to see.

In the Greenwich graphics master, 384 frames across four shots gave 376 comparisons. At movie frame 184 a hole in the moving telephone dial crossed the printed number below. The change was visible in all three crops and the peak had no confident match. We kept that motion as well.

Local matches can confuse repeated texture, occlusion and fast camera moves. A large change can hide a smaller one in the same triple. The pass intentionally omits the boundary frames of each section, and gentle exposure drift across many frames can escape it. The original motion and brightness checks remain part of delivery.

## The Atlantic picture

The 4K [study of the long edition](https://github.com/Caydengu/pika-studio/releases/download/habakkuk-v1/Habakkuk-Glints.html) uses the graphics export without dialogue captions. Twenty continuous sections supply 1,353 triples from 1,393 pictures. The strongest 64-pixel area (90.92) at frame 56 belongs to a passing painted stripe. Other high readings lie on the coast of the chart at 1093 and roof timber at 806. Look at the aircraft at 557, and at the moving reflections in the flight at 1107, before lowering specular response on the whole scene. The abrupt crack at 378 is still easy to miss in a film-wide ranking, which is why the study retains a candidate from each section. We kept those movements after viewing the context and the adjacent exposures. The [underlying measurements](https://github.com/Caydengu/pika-studio/releases/download/habakkuk-v1/Habakkuk-Glints.json) use zero-based movie frames.
