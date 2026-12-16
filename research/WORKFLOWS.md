# From a prompt to a directed cut

For the decisions that survived production, see [what we learned from the pilot](../review/PILOT.md). For the next film, start with [the production steps](../docs/START.md). This page records the earlier reference studies.

**Recommendation for Pika Studio** · Keep [Kundel’s launch film](DIRECTION.md) as the directing reference. Use Wood’s course to specify how to test the director’s choices. Use the basement short linked by Isagi for one lesson in explanation. A surprising action raises a question, a smaller demonstration lets us predict the answer, and the return to the original scene tests our prediction.

[Open the working prompts](../docs/DIRECTOR.md) · [Read the pilot’s historical notes](../episodes/habakkuk/source/NOTES.md)

## What the sources actually contain

I inspected the public post records on 14 December 2026 Pacific time. Direct X pages were unavailable to the web reader. The [Wood record](https://api.fxtwitter.com/woodxbt/status/2132507125611893195) included the article body, embedded code and prompt fields, ten illustrated cards and four post references. I checked those references against their post text. The film timing observations below come from the public video in the [Isagi record](https://api.fxtwitter.com/isagi1000x/status/2132426206830088466). Third-party material remains with the publishers.

### Wood · a useful way to commission work

[Wood’s post](https://x.com/woodxbt/status/2132507125611893195) leads to a [course on building worlds](https://x.com/i/article/2132470891820744704). The strongest part is the difference between the opening pitch and the worked examples. The pitch discourages naming tools. The examples specify exact rendering systems, test methods and export constraints. For this production, leave the *staging* open. Specify Blender, the approved source record, clock, rights, delivery format and time allowance up front. An inventive answer is welcome inside those constraints.

The ten closing prompts form a menu. Here is my adaptation in their order. The right column gives a result a director can inspect.

| Exercise in the course | Pika assignment | Evidence for the decision |
|---|---|---|
| 1 · Concepts | Pitch the same fact through scale, material or a human choice. | Two six-second openings with the same first sentence. |
| 2 · Brief | Describe the feeling through movement, name one uncertainty and define a failure. | A viewer can say which object was only planned. |
| 3 · Playable trial | Replace the game test with one complete moving passage. | Play the first six seconds on mute, then with voice and effects. |
| 4 · Historical building | Match the documented view before inventing unseen angles. | Compare the waterline, gable and footprint against [Langley, plate 2](https://www.erudit.org/fr/revues/scientia/1986-v10-n2-scientia3221/800233ar.pdf#page=7). Flag inferred surfaces. |
| 5 · Large environment | Give the ocean, aircraft and deck distinct builders and repeatable seeds. | A camera fix leaves the aircraft geometry unchanged. Repeat one frame outside sequence order. |
| 6 · Reference lighting | Assign each reference one property. | Trace the glint on the ice through a moving shot. An attractive still cannot establish that the fracture stays visible. |
| 7 · Programmed film | Read time from the edit. Resolve local animation and audio against that clock. | The crack has an inspectable picture frame and an onset in samples. |
| 8 · Motion collection | Save the outgoing and incoming poses, lens and reason for a successful cut. | Reuse the corner match on a different pair of objects and inspect the result. |
| 9 · Critique | Review with timestamps, one correction per attempt. | A matched before and after, an actual playback observation and any unchecked risks. |
| 10 · Long run | Give expensive work a stop time and a fallback. | A playable partial cut, exact missing frames and a restart command if time runs out. |

The article’s architecture and review diagrams make a useful pair. A reference comparison asks whether the object could plausibly have looked like this. A playback review asks what the viewer thinks happened to it. A convincing roof can still mislead if a cut implies a full ship shrank into a scale replica. A match in position and a deliberate change of surroundings help make that distinction.

The embedded [launch announcement](https://x.com/OpenAI/status/2131466959531442389), [early film preview](https://x.com/xikhar/status/2131710174582960467), [destruction game](https://x.com/mattshumer_/status/2131474253505573013) and [swinging game](https://x.com/earthtojake/status/2131870709098107222) are examples selected by the author. They supply no controlled evidence about prompt wording. I would leave the article’s pricing, settings, throughput estimates, installation commands and claims about model rankings out of production defaults. Its launch-film section retells [Kundel’s account](https://x.com/dkundel/status/2131522632688291959). Count that evidence once.

### Isagi · study the return shot

[Isagi](https://x.com/isagi1000x/status/2132426206830088466) points to [Innopro’s video](https://x.com/innopro_/status/2131537021906604100/video/1). The [earlier post](https://x.com/innopro_/status/2131537021906604100) repeats the same minimum-view claim and identifies the explainer format. The [catalogue](https://dsrx.vercel.app/) contains several kits. Its likely match, [Deser’s 3D story reel](https://dsrx.vercel.app/r/zack-style-explainer-skill), advertises about $2.60 per video and requires an X follow. I stopped at the public description. The underlying prompts, costs, rights and claim that the kit produced the example remain unverified.

The 71-second composite carries the handle **@mildly.elsewhere**. Its left panel shows a single vertical story with a 20M badge. The nine thumbnails on the right display figures from 4.8M to 13.1M. The same grid persists across sampled times. This is a curated display with no upload history, date range or count of omitted videos. It cannot establish a floor, a typical result or a causal benefit from a particular workflow.

I sampled pictures across the 30 fps video and listened to the opening, the explanation and the ending. The observations describe its storytelling. Its flood scenario is unsuitable as practical advice.

| Sample | What changes | What to try here |
|---|---|---|
| 0–8 s | A rushing sound leads into speech. The camera finds a yellow hose, swings past neighbours preparing for a flood, then finds the hose again. The narration makes its use sound absurd. | Make the aircraft a recognizable unit of size before and after the runway reveal. Keep the proposal conditional in speech and captions. |
| 14–35 s | Furniture goes upstairs. A float appears on the stairs. A wall indicator gives the eye a smaller target. | Allow a familiar object to answer a question about scale. The deck needs one readable aircraft more than another label. |
| 40–52 s | A cutaway shows soil against a wall. A truck gives the load a shape. A quick empty and full can comparison interrupts the scene. The cutaway returns as the voice explains the opposing force. | Leave the Atlantic for two comparable blocks. Return immediately to the long deck. Make clear that the blocks illustrate a material principle. They cannot prove a full ship would work. |
| 62–71 s | Water sounds and a level floor give way to a neighbour, a pump and a fallen kitchen. The outcome is visible at the last instant. | Let the final pipes and timber resolve what survived. Avoid an end card that takes their place. |

## What the pilot test changed

**Earlier 13-shot draft.** For today's 15-shot, 57-second source exercise, the versions share the timeline from frame 121. See the [event table](../docs/DIRECTOR.md#7--give-picture-and-sound-the-same-clock) or run `python -m studio events`. The fracture moved to frame 445, sample 890,000. Use `python -m studio --episode habakkuk@feature events` for the longer photo edit. The following example preserves the original diagnosis.

I ran both edit plans and compared the [episode](../episodes/habakkuk/episode.json), [scene](../episodes/habakkuk/scenes/fibres.py), [effects](../episodes/habakkuk/edit/foley.py) and an early 540 × 960 contact sheet. Both plans had 13 shots. The opening pair changed, and the remaining eleven shared a timeline from frame 144. The draft’s last clear block and first brown block kept the bench and upper edge nearly fixed. The same sheet could not tell us when the crack started. Its earlier scene recipe differed from the working script, so the sheet could only support a composition note.

**A real timing catch.** In the draft inspected, the fracture code selected local frame 32 of 72. That resolves to global frame 319, or 13.292 s. The first designed noise began at 12.380 s, about 22 frames earlier. This was a discrepancy between authored times, before any judgment of the finished mix. The first fix gave `ice_break` frame 319. The effects code read that event, placing its attack at sample 638,000 per channel (319 × 48,000 ÷ 24). Check the mix against the first *visible* branch. The scheduled change and perceived onset can differ.

### Priorities for the studio

1. **Link events across departments.** Keep the manifest’s global event frame authoritative. Derive its shot ID and local frame for each variant. Let effects and score use signed offsets in samples. Resolve from the selected variant and reject missing shots or out-of-range local frames. For example, a lake lap starting at 24.900 s leads the frame-600 reveal by 4,800 samples per channel. Preserve that intentional lead.
2. **Inspect transitions in motion.** Keep the existing first, middle and last frames per shot. Add a short loop across each important cut, with twelve frames on either side and the relevant sound. Include the actual source frame numbers, shot IDs and render identity. A nine-picture grid spread over 45 seconds can miss a whole two-second shot.
3. **Bank decisions after review.** Save a successful pair of camera poses, outgoing object anchor, incoming object anchor and a one-sentence explanation beside a short example. First candidates are the specimen swap and the deck-to-roof cut. Promote them only after seeing them at speed. A successful isolated render says little about their reuse.

Judge the first release by what viewers understood. Ask what floated, how large it was and which part was imagined. If viewers remember a 2,000-foot carrier sailing on a Canadian lake, fix the narration and cut even if they watched through the end.
