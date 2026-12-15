# The test that moved us off the runway

Follow this with [the next camera test](APPROACH.md) to see how a change of height and position relative to the sun affected the first two seconds.

Four independent GPT-6.3 Astra reviewers saw the same two candidate openings, under neutral labels, before any explanation of the story. All four chose the high view at sea. This is a production critique. There were no audience impressions, swipes or watch-time measurements.

## What they saw

Both cuts lasted six seconds at 24 fps, 540 × 960, 24 samples per pixel maximum, with a cut at frame 54. Both used identical captions, music, narration and effects. One reviewer heard the mix first. The other three started with the silent films in alternating order. They inspected timed frame samples across the clips, including checks around the edit, and heard both six-second mixes. Some reviewed specific native-size frames. None viewed each frame in real time on a physical phone. The matched lines and clock kept the question simple. The staging and sun direction varied together, so we cannot assign the result to the lens alone.

| First camera | What the image communicated by 0.5 s | Where attention faltered |
|---|---|---|
| K6 · aircraft to high view | A period plane, a wet airfield and a worker in ochre. In the absence of context, “Britain once planned to build” appeared to mean the plane. | The subject only became apparent at the second caption. Once the word “ice” arrived, the camera was still leaving the surface we most wanted to inspect. |
| R9 · high view to near wall | A runway too long and too isolated to be ordinary. Its proportions raised a question about what could be underneath it. | The second view gave the answer about a second before the spoken reveal. By 4.5 seconds the smooth approach had little left to explain. |

One cinematography reviewer assigned **5 and 6 out of 10** for camera credibility to K6, then **6.5 and 6** to the two shots in R9. These are one viewer's estimates. Glossy windows, stiff figures and little apparent wheel weight weakened K6. In R9 the rounded corners suggested a phone, the stains on the asphalt resembled clouds, the soft lips of the ice fissures looked like chalk and diagonal supports appeared to hang in the air. All signs point to scene work before grading.

## Changes to make

- **0–1.46 s** · Keep the distant geography. Separate the first line from the near end of the airfield, especially at 1.38–1.42. Preserve sentence case, steady baselines and the shadow. The reviewer could read the lettering at 288 and 360 pixels wide. Keep it out of the action instead of shrinking it.
- **2.25–3.33 s** · Keep the near plane, but place it after the aerial. Test moving off the edge within the shot. The viewer should see the support physically attach, then see the ice on the word. Compare this with delaying the cut until the clause break.
- **3.33–5.25 s** · Break the parallel strip of foam. Give a particular crest room to climb and fall against a harder and more translucent irregular face. Let a listener identify spray and draining water. Replace the generic roar and trim the second musical swell. Let a small creak pass under “ice” without implying a catastrophic crack.
- **5.25 s** · Start the historical context on the date. Test the legibility of the date over a different background. The samples end in the middle of the spoken year because the project continues.

## Reproduce this screening

The two pre-revision cuts come from revision [d5dfb03](https://github.com/Caydengu/pika-studio/tree/d5dfb03827c1de771409f9c56d17fbe215602c54). Use the [opening audition](../docs/DIRECTOR.md) with a maximum of 24 samples per pixel. The near cut used the default at that revision and the wide one used `--variant wide`. Encodes can vary with library version, GPU and driver.

| Screening label | Movie SHA-256 before stripping metadata |
|---|---|
| K6 | `99d2aaf946eb5ad5873295760f2e3e3ac229dd65b9c23e43d4b48f53e5da0fd0` |
| R9 | `38fb06f831d2b5b34a5ce89826c858c5bf02c0f2d95ec057c804467046a5e0d9` |
