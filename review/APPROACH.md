# How far should the audience see under the runway?

![Three opening aerials over the same caption](plates/direction.jpg)

*From the left, L7, S4 and N5 at 0.125 s. All three are speculative visualizations. Only a small experimental model was built.*

The [first test](OPENING.md) settled the order of shots. The next question was how much to reveal before the word “ice”. The approach lasts 54 frames. On frame 54 the camera moves down to the people on deck. Then it slips past the lamps to the wall and the sound of a wave breaking.

## Keep the second shot still in the experiment

Three editors reviewed timed samples of the same six seconds (144 frames, 24 fps, 540 × 960), under neutral labels. Both silent and mixed versions existed. We held the take, the lighting, the music, the captions and the first cut point fixed. Each frame from 54 through 143 matched byte for byte **before encoding**. The three audio tracks decoded to the same PCM hash. We changed the position, height, lens and bank together, so none of those effects is isolated.

| Label | First eye, end eye in metres | Lens | What to look for |
| --- | --- | --- | --- |
| L7 | (77, −547, 171) → (24, −486, 107) | 39.3 mm | The near plane and stripes establish the scale very early. The line of blue under the runway is a clue to the answer. |
| S4 | (55.2, −516, 231) → (46.3, −422, 137) | 30.41 mm | A stronger sense of falling. The rear edge nearly reaches the text as the camera descends. |
| N5 | (−63, −539, 142) → (−14, −490, 88) | 38 mm | A clean silhouette of the near plane. Following the sun up the deck leads the eye straight through the more distant aircraft. |

## Which direction held up?

| Review order | Preference | Objection worth keeping |
| --- | --- | --- |
| L7, S4, N5. Silent first, then with the mix. | L7, N5, S4 | At half a second the runway is unmistakable. Start the approach with more visible movement. |
| N5, L7, S4. Silent first, then with the mix. | L7, N5, S4 | At phone size the small wing shapes disappear into the centre highlight in N5. Check the second caption against the voice. |
| S4, N5, L7. With the mix. | S4, L7, N5 | Height sells the structure's scale. Preserve the delayed discovery and leave water between the near edge and the caption. |

These are independent GPT-6.3 Astra critiques from sampled frames and the soundtracks. Two of the three favored the lower camera. None is a test of how often someone will swipe. The reviewers could compare only these camera paths and this edit.

## The next take

In [framing.py](../episodes/habakkuk/scenes/framing.py), start 22 metres above L7. Drop 83 metres over a shallow arc and hold the lens at 38.84 mm. Keep the strongest reflection beyond the right shoulder of the structure. Finish high enough to see water beneath the blue line. The original, steeper camera remains selectable in the Blender scene. The aligned start of “an” is about 1.735 seconds. Move that card from frame 44 to 42 (1.75 seconds). A reviewer estimated an earlier onset. That fell on “build” in the recorded take.

This new combination also includes the ice, sea and ground crew changes in [the revision log](REVISIONS.md). It was outside the three-way screening. The next check is whether those changes remain clear in motion.

<details><summary>Screening identities</summary>

```text
da1e17d9b04fa40329d6d7211cac28fd8a6d01ba21ab8e30411ab9d2ef5ce52a  L7 mixed MP4
1236c5ca17b0085c09d5e5ab3e4e6c9683e6d9806de97696462226d64eb94c68  S4 mixed MP4
d021fbc9cf20d16fdb0b8734099424b7884ea544c5edc8f427a0106b7698d285  N5 mixed MP4
396cb2edcbc1fb3f8e2b4b504e6e447d4d52e66719800a0b20c433d0b754849b  PCM s16le 48 kHz stereo, each
```

</details>
