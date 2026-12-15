# When an identical sea renders differently

An ocean can arrive at every recorded position and still produce a different picture. We noticed it in the spray during the opening. Each selected frame was rendered twice, once from a live simulation and once from its relocated, editable Blender file. We also returned to the first selected frame after seeking through the scene.

## Isolate the exposure

These are diagnostic renders of the eighth opening, in a clean Blender 4.2.9 process, CPU, 216 × 384, three samples. The numbers are mean absolute errors over all RGB channels on a 0–255 scale. They measure the scene before grading, type, captions and compression.

| Change | Approach, local 1 | Deck, local 67 |
| --- | ---: | ---: |
| Recorded Geometry Nodes motion compared with callback-only motion | 0.778216 | 0.491910 |
| Turn off deformation blur on recorded surfaces, leave camera and transform blur in place | 0.000137 | 0.002431 |
| Ask Cycles to sample the live surface throughout the exposure as well | 0.113277 | 0.164693 |
| Same as above, substituting the recorded shutter endpoint positions for the live solve | 0.000137 | 0.000129 |

How to read this comparison

1. Both original meshes arrived at the same positions at the middle of the exposure. Switching off all blur for the first approach frame gave a mean error of 0.000338. This isolated the exposure.
2. In the original live scene changing only the positions at the shutter endpoints had no measurable effect in the approach test. Adding the recording modifier made the deformation matter. Switches were set before the first render, since Cycles can reuse scene data.
3. To make the live deformation visible we added a displacement modifier. With no texture and a midpoint of one it displaces by zero. Its presence tells Cycles to sample the changing mesh. The remaining difference shown in the third row is consistent with the archived file interpolating between integer samples. The fourth row checks that by holding endpoint positions equal.
4. Review movement on screen. We compared the 19 consecutive images from local 37 through 55, 324 × 576 at nine samples. The visible difference in the wave is small at this size. The bottom 216 rows had a mean absolute channel change of 0.65, with 99% at or below four codes. The faster parts of the spray can move several pixels at larger sizes.

The [writer](../studio/bake_artist.py) preserves the intended exposure of the source stack. A small fixture checks the two paths, a deliberately disabled object, a downstream displacement, unchanged scene motion blur and a rejected change on reopening. The [render comparison](../docs/MESH_BAKE.md#compare-rendered-pictures-after-a-move) measures the delivered settings without overriding them.

## Check a second shot family

The following are separate, newly built 216 × 384 CPU tests at three samples. They include the same workflow on moving ships and on the flight above the clouds. The last seek is a repeat.

| Source | Local frame order | Exact decoded RGB vs live | Same on return |
| --- | --- | --- | --- |
| Convoy | 27, 1, 54, 38, 27 | Yes | Yes |
| Flight | 53, 1, 106, 76, 53 | Yes | Yes |

Do not extrapolate the low-sample CPU numbers to a different renderer, a complete shot or an encoded film. The CPU and GPU denoisers also differ. On the earlier approach a GPU proof returned two different RGB hashes at frame 42 despite both pictures having nearly the same mean error against the live reference. This prompted a direct measurement from visit to visit, alongside the comparison with live.

## A repeat visit on the GPU

Reopen the two opening archives from the eighth cut and visit 42, 1, the last frame, 22, 23, 24 and 42. At 540 × 960 with 24 OptiX samples the second visit to frame 42 gave these differences against the first. Channels are eight-bit RGB. Count a pixel once if any channel exceeds the threshold.

| Shot | Mean absolute change per channel | Pixels with any change | More than two levels | Largest channel change |
| --- | ---: | ---: | ---: | ---: |
| Approach | 0.0157864 | 21,998 | 8 | 5 |
| Side | 0.0103427 | 15,775 | 0 | 1 |

The larger comparison is the archived render against the live surface. Across these visits the highest mean absolute differences per channel were 0.6271 and 0.6274 respectively. One edge on the approach differed by 185 levels. An average can conceal a shifted bright edge. Keep the high-percentile and tile figures with the averages.

For the next version we ask Cycles to sample deformation during the camera exposure in **both** the live and artist scenes. [The helper](../episodes/habakkuk/scenes/wave_sampling.py) adds a displacement modifier with nonzero strength and a constant input equal to its midpoint. This leaves the coordinates alone but prompts Cycles to evaluate the subframes. Only the listed wave and spray meshes receive it. Check a continuous sequence and a return visit after changing Blender versions.

## Repeat on the ninth approach

Same OptiX resolution, samples and visit order. The source simulation, including the return wash, also changed between editions. These measurements describe agreement within each edition. The controlled tests above isolate the effect of sampling.

| Shot | Peak frame mean vs live | Worst frame P99 | Worst tile mean | Largest channel difference | Mean on return to 42 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Approach | 0.11698 | 2 | 1.862 | 122 | 0.0157440 |
| Side | 0.29702 | 3 | 1.684 | 26 | 0.0104726 |

Of 518,400 pixels, one changed by more than two levels on returning to the approach. None did on returning to the side view. The largest individual changes between live and recorded motion remain much higher. The film uses the live simulation. The archive provides editable animation with sampled ocean movement.

## Final side view and flyover

Reopen the recorded shots after updating the two workers on deck and the receding light on the airfield. Sample the side at 42, 1, 67, 22, 23, 24 and 42. Sample the full length at 57, 1, 114, 34, 35, 36 and 57. The instrument settings are unchanged from the ninth approach. Values are in channel levels out of 255.

| Shot | Peak frame mean vs live | Worst frame P99 | Worst tile mean | Largest channel difference | Mean on repeat |
| --- | ---: | ---: | ---: | ---: | ---: |
| Side | 0.28742 | 3 | 1.299 | 20 | 0.0102070 |
| Flyover | 0.00789 | 0 | 0.082 | 9 | 0.0068911 |

On the repeat, the side changed by at most one level. Six pixels in the flyover changed by more than two. The live flyover comparison used the saved PNGs before retroactive source-frame approval. The artist files reproduce the sampled images closely at this proof scale. These tests exclude the separate long-lens camera set.
