# When the moving shot changes the decision

The last shot above Patricia Lake kept winning as a still. In motion its dark foreground and sharp roof drew attention away from the distance between the house and the far shore. That difference changed one part of the finish. Watch the mist behind the trees as the lens comes down to the water.

## The comparison

Three independent model reviewers each saw fifteen cards from the same twelve shots. Each card showed three separate finishes on one frame, with a phone-width view and a detail beneath it. They could call a tie. The positions changed between the three reviewers. The original finish is preserved at [d8442fe](https://github.com/Caydengu/pika-studio/blob/d8442fe/episodes/habakkuk/episode.json#L984). We also tried a softer response with less colour bias and a denser version with stronger local contrast, a brighter middle, slightly heavier grain and lower saturation. Two new reviewers then saw short moving excerpts with opposite viewing orders.

**First arrival.** Softer, original, denser. All three favoured the left frame. At full height, the grain of the rock on the right can make the distant mountain compete with the building. We took a small step back from the softest choice when cutting it into the sequence.

![Three finishes of the floating structure under the mountain](plates/colour-R08.jpg)

**Wood pulp.** Original, softer, denser. All three preferred the one on the right. The little pale shard reads through the middle. In motion the change helps distinguish the brown threads from the opaque white ice in the preceding shot.

![A vertical drop and fibres frozen into a block, in three colour treatments](plates/colour-R10.jpg)

**Summer.** Original, denser, softer. All three chose the middle. Watch the green leaves and the strip of water below the rope. Both motion readers also favoured the quieter water.

![Roof, flowers, lake and a low angle on the timber in three grades](plates/colour-R14.jpg)

**Return.** Original, denser, softer. Again all three chose the middle. In playback the second finish made the wet roof more prominent, but the older haze better separated the trees and the mountain. We kept the original response and dropped the chroma setting from 0.887 to 0.809. These comparisons precede the subsequent water study.

![Same roof lower in a misty lake, with three finishes](plates/colour-R12.jpg)

The denser option also won the submerged frame. Keep the whole underwater passage under review for contrast. Some sea views changed rank between first and last frames. We retained the original response for those moves. The actual [settings](../episodes/habakkuk/episode.json) propagate from the source episode to its recuts.

## What the controls caught

On card six all three images of the compass were identical. Two readers called a tie, one gave a weak preference to one column. On card fifteen the same denser treatment of the aircraft flanked the original. Two readers tied the outer pair and one gave an edge to one side. A fine distinction from a single viewer would have changed the film on the strength of an imaginary difference.

The second pass used two 306-frame, 1080 × 1920 silent cuts from the same 2160 × 3840 renders. Both were encoded at 24 fps using H.264, CRF 14 and BT.709. The table gives the mean saturation of the decoded image after area reduction to 126 × 224 and OpenCV conversion to eight-bit HSV. This describes what changed. It does not score quality. The three matching shots also give a sense of how little the separate encodes affected the measurement.

| Source shot | Local frames, inclusive | Original | Alternative | Decision |
|---|---|---:|---:|---|
| Ice | 35–58 | 76.57 | 76.56 | Control |
| Pulp | 26–102 | 66.59 | 59.35 | Take the alternative |
| Long deck | 3–20 | 101.95 | 101.95 | Control |
| Lake | 1–42 | 39.40 | 36.49 | Take the alternative |
| Pipes | 85–112 | 65.03 | 65.04 | Control |
| Summer | 1–52 | 94.83 | 85.75 | Take the alternative |
| Return | 1–65 | 72.31 | 65.49 | Mix the two choices |

Both cuts cleared the [brightness](../docs/LIGHT.md) and [motion](../docs/MOTION_CHECK.md) screens. Neither tool tests whether a lake looks real. The comparisons are qualitative model judgements about these frames, with several controls. Actual viewer performance is unmeasured.

[Prepare the same test for a different scene](../docs/FINISH.md#compare-finishes-without-showing-the-key)
