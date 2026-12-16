# Where should the viewer look next?

A close reading of all 20 repositories in [Wluha’s animation list](https://x.com/cryptowluha/status/2132940145829855694). Five independent source reviews, four repositories each. We checked all 97 linked line ranges again against the exact GitHub revisions. [The source index](sources.json) keeps the commit, path, line range and blob ID in the original order. No packages, skills, effects or icons from the list are installed in the studio.

**For this film I would keep the captions still, let one line travel and make the review controls respond immediately.** These choices serve three different kinds of attention. A viewer reading “nearly 2,000 feet” needs the whole phrase. A viewer tracing the deck needs a clear endpoint. An editor stepping back a frame needs to know which picture is selected before making a note.

| Evidence | Repositories covered | First practical question |
|---|---|---|
| [Easing and cue placement](EASING.md) | LottieFiles Motion Design Skill, Emil Kowalski’s skills, GSAP Skills, Anime.js | When should that line reach the end of the deck? |
| [Input and spring motion](RESPONSE.md) | Motion, react-spring, Sakuga VFX, Rive WASM | Can a quick change of mind leave an old message or an old frame on screen? |
| [Drawing and changing form](DRAWING.md) | Motion Canvas, Manim, Anidoodle, Kubai Icons | Can someone identify what was measured and what was actually built? |
| [Cameras and particles](DIMENSION.md) | Inkworks, React Spline, Blender Skills, tsParticles | Does the wing obscure the label? Does cold air read as smoke? |
| [Film and interface effects](INTERFACES.md) | Transitions.dev, React Bits, EffectCraft, After Effects MCP | What action would repay the time a transition takes? |

The [linked guide](https://x.com/cryptowluha/status/2132157242031931727) makes one particularly useful point. Describe what has to stay fixed as the rest of the picture moves. That accords with the [official guidance on code-driven animation](https://developers.openai.com/api/docs/guides/latest-model?model=gpt-6.3-astra&site_locale=en#code-driven-animation). For our pilot, the far end of the stroke has to meet the **same point on the runway** even while the camera travels. In the [deck study](../../docs/ANGLES.md) it is a boot on the deck or a hand on a bag. Check the intervening images. A plausible first and last image can hide a foot that slips.

## One change we shipped

When we compared the two actual films and tried to switch on the 1942 photo, the old player displayed a floating message for 4.8 seconds. The warning still covered the top controls after we stepped back to an image shared by both cuts. A viewer could see the right roof under a message claiming there was no match.

The [player](../../review/README.md#compare-the-same-picture-in-two-editions) now keeps the explanation at the point of use. It offers the last matching picture before the gap and the first one after it. The buttons take the place of the ordinary match status. The image stays the same size. There is no animation to interrupt, and an old timer cannot bring the warning back.

<img src="../../review/plates/match.png" width="324" alt="The 1942 photograph and two jump buttons in the comparison player.">

At frame 129 of the longer cut, go back 13 frames to the last shared view of the deck, or forward 32 to meet the convoy. The jump stays in the current movie. **B** then changes films on that picture. This matters in a historical film. A jump to an approximation could make a genuine photograph and a reconstruction look like two treatments of the same source.

We checked all 1,057 shared positions in the two HD films, switched slots five times in less than one second and stepped forward. The roof at 668 in the longer film matches 553 in the shorter. The [browser test](../../tests/browser_match.py) also uses two little films with a different shot order. It checks the ends of the timeline, per-film notes, the Play icon on hover, immediate switching and reduced motion. These are playback results. They tell us nothing about how long a public audience will stay.

## A small decision a viewer can settle

Start the shot with the plane above the ship. Let the line travel either at a constant speed, with the present gentle acceleration and deceleration, or with the same acceleration curve beginning six frames later. Lock the near and far anchors, first full frame 586, first absent frame 613, all captions, voice and score. In a first viewing, ask which object the length describes and how long it was. Ask what floated after the answer. A variant that earns a replay by making the proposal harder to distinguish from the experiment is a poor choice.

Hold the cut to the roof at 668 while testing the line. If a reader needs more time for the question, test the caption exit **on a separate pass**. Use the [review notes](../../review/TEMPO.md#what-actually-floated) to keep a change to timing separate from a change to narration.


## What the timing test changed

We kept the original line. [Try the three versions](../../docs/MEASUREMENT.md#try-three-timings-with-one-soundtrack) before reading the results. The length caption starts on film frame 572. At that point the delayed line has more work to do while someone reads the number.

| Version | First sample | Fraction drawn at frame 563 | At frame 572 | Reaches the end |
|---|---:|---:|---:|---:|
| R6 · original, easing in and out | 556 | 16.5% | 57.2% | 586 |
| K7 · constant speed | 556 | 25.8% | 54.8% | 586 |
| V3 · ease in and out, six frames later | 562 | 1.8% | 41.0% | 586 |

![A comparison of line travel on the same picture](../../review/plates/line.png)

The [timing file](https://github.com/Caydengu/pika-studio/releases/download/habakkuk-v1/Habakkuk-Line.json) records all 57 frames with a mark. These three treatments share the 238 pictures from frame 514 through 751 and a single cut from the master WAV. Their first 42 pictures and the pictures from film frame 586 onward match before video compression. The largest full-picture mean difference outside the timing change in the decoded phone comparisons was 1.09 levels out of 255 per colour channel. The source renders, grade, type, projected points, exit and cut to the roof stayed fixed.

Three independent GPT-6.3 Astra reviewers received separate, neutrally named clips. Each recorded a first impression before seeing the other two. All three described a proposed runway nearly 2,000 feet long and a 60-foot test model on Patricia Lake. They used sampled frames, two with the audio. The [review record](../../review/benchmarks/runway-timing.json) identifies the viewing copies and decoded audio.

| Order | Viewing method | Decision |
|---|---|---|
| V3, K7, R6 | Silent, 2 fps at 204 pixels across. 10 fps over the draw. | R6 narrowly over K7. The late version moved too much while the number was on screen. The bracket alone might mean the whole ship. Keep “A runway.” |
| R6, V3, K7 | With sound. Up to eight pictures per second over the draw. | R6. The small first mark let the aircraft go before the eye followed the line. The spoken number and the end of the draw sounded connected. |
| K7, R6, V3 | With sound at phone size, then individual frames. | V3. Let the plane clear completely before drawing. R6 had the gentlest movement. Watch the shadow under the reconstruction label against bright sky. |

The silent reviewer felt the time from the disappearing line to the lake could be shorter. With sound the question runs through that interval. Only 0.44 seconds separate the last spoken word from the roof, with eight frames clear of the question caption. We kept the space. For a future test, try an earlier **picture** change under the spoken question separately, and check whether a viewer guesses the answer before seeing the model. Shortening the VO, changing the grade and retiming the line together would obscure what helped.

This resolves a small editing decision. Three model readings do not predict audience response or establish which version gets more views. For an audience test, collect a separate first impression for each participant and keep the two facts in the scoring sheet.

## What to revisit on the next story

1. Put the cold-air, smoke and reflection tests side by side only after deciding which phenomenon the viewer needs to see. For cold airflow, halve the visible haze first. Adding particles before that test risks making an ambiguous effect more conspicuous.
2. On a match between two different historical objects, keep a visible cut. A drawing can guide the eye across it. A continuous morph can suggest a physical continuity that the historical record never established.
3. For an interactive exhibit, revisit Rive or Spline if manipulating the model helps answer a question. Test a local cold start with the network disabled, pause during motion and return from another tab. The offline film needs to work on its own.
