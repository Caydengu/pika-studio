# Looking for abrupt brightness changes

Use this report to choose moments for editorial review. Watch each candidate at normal speed and then inspect the adjacent frames. Look for an accidental white frame, a harsh exposure jump at a cut, a repeated sparkle that steals attention or a sustained loss of detail in highlights.

For a small bright spot that comes and goes within a shot, [compare a native crop across three frames](GLINTS.md). This is a separate pass on the checked encode.

## Running the audit

Feed the actual decoded delivery in presentation order. Use full-size OpenCV BGR byte frames, with captions and grading already baked in. Frame 0 is the first image. A cut marks the first image of the new shot. Supply only internal boundaries.

```python
from studio.brightness import BrightnessAudit

audit = BrightnessAudit(ep.fps, cuts=[shot.start for shot in ep.shots[1:]])
for frame in decoded_frames:
    audit.push(frame)
brightness = audit.summary()
```

The result can be serialized directly to JSON. Each reported time equals the zero-based frame number divided by the constant frame rate. A difference at frame 72 compares frames 71 and 72. Tied peaks keep the first occurrence. A peak with no observations is omitted.

## Reading the report

- **events** lists fast reversals. A rise followed by a fall qualifies, as does the inverse. The maximum separation is roughly a quarter second, six frames at 24 fps. Both transitions must change the picture mean by at least 40 byte levels in opposite directions for a global event. Localized events require opposite changes of at least 72 levels in the same cells, covering either a connected 0.6% patch or a distributed 4% of the image. Bounding boxes use normalized left, top, right and bottom coordinates from the upper left. The right and bottom edges are exclusive. The box covers the largest connected component.
- **review_count** counts at most one event per reversing transition. For several matching earlier steps the audit chooses the largest reversing area, then the strongest global reversal, then the latest onset. An alternating sequence can produce several overlapping entries. **densest_second** identifies the first one-second window with the largest count by its first and last reversal. Use those times to inspect the whole passage together.
- **peaks** includes the largest one-frame rise and fall, absolute change of the picture mean, and strongest average absolute change inside a sliding box about one tenth of the picture width and height. The local maximum includes its normalized center. Check these even with zero reversals. A single sustained exposure jump can dominate a cut without changing back.
- **cuts** lists each declared boundary. Cuts remain eligible for events. The near-cut peaks include the transition immediately before and after each boundary. The within-shot peak excludes only the actual boundary. Short inserts can be deliberate and still deserve attention.
- **near_white_runs** lists inclusive sequences with at least 2% of full-resolution pixels at or above 250 in all three channels. Full-white peaks count all three channels at 255. The any-channel ceiling counts pixels reaching 255 in at least one channel, including saturated colors. These are area fractions from 0 to 1. Reaching a byte ceiling alone cannot establish where detail was lost.

## What can fool it

The thresholds are house editing choices. Bright captions, moving edges, lightning in source images, a pan past a window or a quick cutaway can all cause genuine reversals without a production defect. The global mean can reverse as different regions change. Local matches use fixed screen coordinates and do not track objects. Judge the picture before changing the edit.

The temporal analysis uses area reduction to a maximum dimension of 160 pixels and a Rec.709-weighted approximation of gamma-encoded luma. Very small effects, gradual changes, hue alternation at similar luma and transitions outside the time window can escape it. The full-resolution white counts remain separate. Always play the final export, including shots without any cues.
