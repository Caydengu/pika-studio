# Review motion in the decoded cut

Use the picture report's `motion` section to choose moments to watch at normal speed and then step through frame by frame. A deliberate return to a familiar picture, a moment to read a measurement and a single-frame rendering glitch call for different editorial decisions. Every finding is advisory.

## Finding a moment

Frame numbers start at zero. A transition at frame 54 enters that frame from frame 53. Intervals include `start` and exclude `end`. Divide the frame number by `fps` for movie time.

- **pops** lists possible one-frame inserts. Look at the frame immediately before, the named frame and the one after. Compare the incoming and outgoing changes with `across_change`, the direct difference between the neighbors. Check for an unrelated image, a briefly missing object or an intentional glint.
- **unexpected_cuts** lists sudden picture changes inside one continuous shot. Inspect the transition, including the preceding frame. Fast motion or a deliberate camera change can also trigger this review.
- **quiet_holds** lists intervals of very low change. Play each with sound. Time to take in scale or read a line can justify a hold. If a subject appears frozen mid-action, inspect the original frames.
- **authored_cuts** gives the measured change entering each new shot and the internal camera switch at the `macro` event when present. These boundaries split the analysis, even where the same view returns later. Other event marks remain eligible for review. The `rank` of any onset compares it with all transitions in the movie, including authored cuts. Rank 1 is the largest change. Earlier frames win exact ties.
- **shots** gives each shot's median and 95th percentile change, peak onset and a compact curve of mean change. Each `mean_by_second` bin starts at the shot's first frame plus a whole number of seconds. The last bin can be partial. These measurements omit transitions across authored cuts. A bin with no eligible steps is null.

The report keeps at most five examples per review list, ordered by strongest local reversal, largest unexpected change or longest hold. Overall and per-shot `review_counts` include every candidate before truncation. A pop consumes both of its transitions so that it cannot also produce two surprise cuts.

## How it works

For a vertical short the audit reuses the area-reduced, 126 × 224 BGR byte image in the verification loop. The crop covers x from 8 through 108 and y from 38 through 139. It leaves room for the top label, subtitle band, right controls and bottom interface. Check the rest of the picture separately. A measurement graphic or a moving label inside the crop can still affect the readings.

The [unlettered camera study](ANGLES.md) is 2:1. Its audit uses the full 256 × 128 reduced frame. An earlier approach cropped the edges as though they contained phone controls. Inspect the reported region before comparing values. Review motion within the same aspect ratio and sample size.

For each pixel, the audit takes the absolute change in each color channel and averages the three values, rounded to byte levels. `change` is the mean over the crop. A local peak is the largest mean in a moving 10 × 10 box. The baseline is the median change in up to a quarter second on either side of a candidate within the same continuous segment. It excludes the candidate transitions and defaults to zero when no neighbors remain.

| Review | House thresholds |
| --- | --- |
| Pop | Both changes must reach 2.5 times baseline and at least 0.35 levels. Either the weaker change reaches 10 with an across-change at most 45% as large, or the local reversal reaches 50. The reversal at a pixel is the smaller of the two changes minus the direct neighbor difference, floored at zero. |
| Unexpected cut | Mean change reaches 18 levels and three times baseline, with at least one quarter of pixels changing by more than 12 levels. |
| Quiet hold | At least half a second of frames, with a minimum of three frames. Each step has a mean change of at most one level and local peak of at most five. |

The metrics describe picture differences at fixed screen positions. They cannot tell whether a change comes from an actor, camera, lighting, compression or an overlay. Subtle movement, tiny inserts, gradual dissolves and errors outside the crop can escape the thresholds. A one-frame anomaly touching a planned cut lacks two neighbors in a continuous segment. Inspect the authored boundaries as well.

## Calling the audit

```python
from studio.motion_audit import MotionAudit

motion = MotionAudit(ep)
for small in decoded_phone_frames:
    motion.push(small)
report = motion.summary()
```

Supply exactly `ep.total` images in presentation order, each with shape `(224, 126, 3)` and dtype `uint8`. Input buffers can be reused. Run `python -m pytest -q tests/test_motion_audit.py` for the offline controls.
