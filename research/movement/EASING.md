# Give the viewer eight frames to guess

Keep the 58-second Habakkuk edit. Let the proposed runway reach its full length, clear the measurement, ask what floated and hold the answer until the roof appears. Reserve instant response for the person stepping through the cut. I would add no animation dependency to this pilot.

## What the edit already does

The [feature events](../../episodes/habakkuk/edits/feature/episode.json#L210-L249) and [caption intervals](../../episodes/habakkuk/edits/feature/edit/captions.json#L14-L19) use zero-based frames at 24 fps.

| Frames, inclusive | What the viewer can see |
|---|---|
| 556–585 | A line grows along the proposed runway. The length caption arrives at 572. |
| 586–612 | The full span lasts 27 frames, including the fade. The number remains through 615. |
| 618–659 | “So what actually floated?” |
| 660–667 | The proposal remains on screen without the question. |
| 668 | The first reconstructed model frame carries the 60-foot answer. |

The [review account](../../review/TEMPO.md#what-actually-floated) puts the voice ending 10.48 frames before the model. The eight-frame interval is the gap in captions. Follow the [review decision](../../review/TEMPO.md#what-the-cover-has-to-say) in both variants. Verify “Proposal in 3D” in both ship passages through their final frames and “Reconstruction” from 668 onward in the model reveal.

## Four claims from the [X thread](https://x.com/cryptowluha/status/2132940145829855694)

The first three projects supply written instructions and examples. Anime.js supplies executable animation code. I read the pinned files without installing or running them. The following tests are proposals.

### LottieFiles · How should the eye follow a line?

**Evidence.** The [timing table](https://github.com/LottieFiles/motion-design-skill/blob/d77a9fc8cb371cab1ba5420df5bfd232cd14c9bb/skills/motion-design/reference/timing-easing-tables.md#L43-L60) assigns linear motion to progress and ease-in-out to movement within a scene. Its [dashboard example](https://github.com/LottieFiles/motion-design-skill/blob/d77a9fc8cb371cab1ba5420df5bfd232cd14c9bb/skills/motion-design/director/choreography.md#L75-L88) lets a key number lead the supporting cards and chart. A director still has to decide whether our line represents elapsed progress or guides the eye to an endpoint. The [MIT notice](https://github.com/LottieFiles/motion-design-skill/blob/d77a9fc8cb371cab1ba5420df5bfd232cd14c9bb/LICENSE#L1-L12) covers the skill repository.

**Test.** Keep the [existing smoothstep](../../studio/graphics.py#L59-L86) as A. In B change only the tip fraction to linear, using the same 31 samples through frame 586. At 563 the tip should be about 16.5% along in A and 25.8% in B. Both must land exactly at the projected fore endpoint at 586 and disappear at 613. At 288 pixels wide, ask separate first-time viewers to point out the measured object and recall its approximate length. Keep A on a tie. The [far terminal](../../studio/graphics.py#L117-L124) grows with progress, so its appearance also shifts with the curve.

### Emil Kowalski · Can the editor change their mind?

**Evidence.** The [frequency screen](https://github.com/emilkowalski/skills/blob/8660acef2380863cd8a6f40febd208e4f396d0d2/skills/animate/SKILL.md#L39-L48) rules out motion for keyboard actions before the [curve table](https://github.com/emilkowalski/skills/blob/8660acef2380863cd8a6f40febd208e4f396d0d2/skills/animate/SKILL.md#L98-L110) recommends ease-out for both entry and exit. LottieFiles recommends ease-in for exits. The thread's promise of a universally correct curve breaks down here. The useful [interruption examples](https://github.com/emilkowalski/skills/blob/8660acef2380863cd8a6f40febd208e4f396d0d2/skills/interrupt-ui/SKILL.md#L32-L53) trace stale state to delayed callbacks and ignored input. See the [MIT notice](https://github.com/emilkowalski/skills/blob/8660acef2380863cd8a6f40febd208e4f396d0d2/LICENSE#L1-L12).

**Test.** In the [ordinary review player](../../review/README.md#review-a-cut), load two equal-length versions with distinct saved notes. Pause A at 667. Press B five times in one second, then step forward once after the seek settles. Require B selected, only B's notes visible and the readout at 668. Repeat with reduced motion enabled. Log any dropped input separately from video decode latency.

### GreenSock · Which beat owns the cut?

**Evidence.** The [position examples](https://github.com/greensock/gsap-skills/blob/aed9cfd3277740755f6bfc1155c7aa645403b760/skills/gsap-timeline/SKILL.md#L24-L42) distinguish offsets from the timeline end and offsets from the most recently added animation. [Named labels](https://github.com/greensock/gsap-skills/blob/aed9cfd3277740755f6bfc1155c7aa645403b760/skills/gsap-timeline/SKILL.md#L60-L71) give a sequence a stable reference when placed at absolute times. Someone still has to mark the spoken beat. The [MIT notice](https://github.com/greensock/gsap-skills/blob/aed9cfd3277740755f6bfc1155c7aa645403b760/LICENSE#L1-L12) is for these skills. Evaluate the runtime separately if considering adoption.

**Test and engagement hypothesis.** Anchor the roof to frame 668. Compare the current question ending at 660 exclusive with a variant extending the same card to 668 exclusive. Freeze picture, audio, disclosure and every other caption. Randomly assign muted first views, one cut per person. I expect the gap to give viewers time to form a guess and keep more of those who reach 618 watching through 706. Compare that fraction and ask what floated after viewing. Reject a retention gain accompanied by more viewers believing the full carrier floated. Report counts and uncertainty. A small screening can expose confusion, but cannot establish a platform-wide lift.

### Anime.js · Can a scrub reproduce the same picture?

**Evidence.** The [playground](https://github.com/juliangarnier/anime/blob/bfe397900d3a6309f39c82213e82b86d54a9b0bb/tests/playground/tl-seek-test/index.js#L7-L30) builds a paused timeline of 2,000 elements and maps horizontal pointer position to progress. The [public seek method](https://github.com/juliangarnier/anime/blob/bfe397900d3a6309f39c82213e82b86d54a9b0bb/src/timer/timer.js#L468-L476) forwards a callback flag. The [timer implementation](https://github.com/juliangarnier/anime/blob/bfe397900d3a6309f39c82213e82b86d54a9b0bb/src/timer/timer.js#L124-L137) temporarily pauses, updates ownership of shared properties when needed, ticks and restores playback state. An unpaused timeline can keep advancing after a seek. Star counts say little about seek accuracy or audience attention. See the [MIT notice](https://github.com/juliangarnier/anime/blob/bfe397900d3a6309f39c82213e82b86d54a9b0bb/LICENSE.md#L1-L9).

**Test.** For a browser overlay prototype, pause and seek with callbacks muted in the order 555, 586, 613, 563, 586, 555. With milliseconds as the unit, derive each target independently as frame × 1000 / 24. Compare tip coordinates and opacity to sequential evaluation at each target. Require the same state on both visits, no mark at 555 or 613 and zero new notes or audio triggers. Use [decoded frames](../../review/README.md#compare-the-same-picture-in-two-editions) to judge the underlying film. A browser video seek can land one picture away.
