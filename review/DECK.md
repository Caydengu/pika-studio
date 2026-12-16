# At the end of the runway

The first question is where the viewer thinks their feet would be. The aircraft gives a familiar scale in the aerial. The second camera drops to a deck with a worker crossing it. Just as the narrator reaches “ice,” the white edge cuts across the bottom of the frame and a wave reaches up toward the people. The two shots carry the same people, work clothes, bags, paint and working clock.

This is an imagined day on a ship that never existed. The [historical record](../episodes/habakkuk/source/NOTES.md) supports the proposal and the separate lake experiment. The parked civilian transports, two workers, weather, deck equipment and marks are staging decisions. The gallery is for inspecting the model. The edit carries the proposal label.

## A dry boot in a wet print

![Paired crops of the paint and boot prints. The altered study is on the right.](plates/wet-deck.jpg)

The first version raised the edges of each wet mark. In backlight they looked like small banks of dirt. The [revised material](../episodes/habakkuk/scenes/surface_wear.py) keeps the surface height. A sole displaces the shallow film of water, so the reflection is a little duller, the surface rougher and the dry parts of a print a little lighter. On the approach, wear breaks through the inner bars of the painted threshold at a larger scale than the fine chips in the original paint.

Heel and forefoot locations come from five planted intervals of the animated walking cycle, extended back before the first frame. Sample times were −9, −23, −37, −51 and −65 on a 24 fps clock. Those past marks stay fixed. A new step does not write another print. If the route changes, replace the coordinates by sampling the boots again. The two comparisons above used eight and sixteen Cycles samples respectively.

## A handover

![Matched tests of work clothes, loaded canvas and cabin reflections. The right column shows the revised pass.](plates/deck.jpg)

Each row isolates a change against the preceding gallery file. The working camera is 2.36 m above the deck and uses a 40 mm lens. The three rows use 24, 32 and 12 samples. These are ungraded scene tests before the layers were combined.

* **People.** The original knee folds made a regular stack of rings. [Wardrobe](../episodes/habakkuk/scenes/wardrobe.py) changes the first garment loft locally in each sleeve and trouser section, pulling creases toward elbows, adding local dampness and rubbing the cuffs. The unaltered boot and glove vertices are especially important. The tailoring study compared world transforms for 85 frames and checked the 16 altered pieces separately. A later movement test can therefore isolate the pose.
* **Luggage.** The wood rails were as pristine as the cart frame. [The revision](../episodes/habakkuk/scenes/luggage.py) gives the boards their own exposed grain and wear. The top panel sags under a strap, the end panel pulls toward its anchor and the handles follow the curve of the bag. The grip and buckle can catch narrow highlights. The 16 mesh checks in the cart test looked for open edges and inverted volume.
* **Cabin.** The window row originally repeated its reflections. Look at the sky as it crosses the last three panes in the bottom right. [Cabin materials](../episodes/habakkuk/scenes/cabin_wear.py) vary glass distortion, soften the patches of cabin light and draw rain residue below the sills in aircraft coordinates.

A subsequent independent look at the combined wide picked up the rigid torso, a level bag held mid-stride and the sun lined up with the mast. At a phone glance the small figures read more like a practical model than full-size workers. These criticisms matter most in a large print or a paused shot. We moved the ground camera sideways so that the mast and the sun no longer compete with the action.

![The original stance at left and the revised weight shift and carry at right](plates/gesture.jpg)

The [second blocking pass](../episodes/habakkuk/scenes/directed_pose.py) keeps boot and pelvis trajectories fixed, adds a glance, rolls the shoulder and lets the weight of the tool bag follow the hand. The fundamental of the bag pitch lags the grip by 2.54 frames in a 28-frame walking cycle. Across 31 overlapping frames, the world matrices of all 25 moving parts match at the cut. Sampled handle contact was within 0.016 mm on frame and 0.070 mm halfway between frames. Those figures measure the character rig. The people still have simplified faces and clothing, especially at poster scale.

## Air between camera and water

![Horizon, dark water and reflected sun crops. Each revised test is on the right.](plates/glare.jpg)

The first horizon vanished into the sky. Eight variations of low sky and haze led to a narrow band of cooler water below the warm mist. Contrast falls by half after about a kilometre beyond the start of the haze at 671 m. [The marine layer](../episodes/habakkuk/scenes/marine_layer.py) also varies the shadow of the upper cloud deck. This approximation is directed for the approach and the wide camera.

The two lower rows are trials along the way to the final water material. The early whitecaps looked like a line of cotton balls. At the same camera and wave phase the replacement breaks up the crest across the direction of travel, leaves a wake of smaller bubbles and opens up calmer patches. The [surface](../episodes/habakkuk/scenes/swell/) is animated geometry. [Short waves and broken froth](../episodes/habakkuk/scenes/sea_light.py) change the reflections on that surface. Patchy rime reduces the long bright reflection at the toe of the ice. Separate wind-driven sheets and small groups of droplets share the times and positions of visible breakers. The drops follow arcs. Contact spray is directed by eye against the waves.

## Two kinds of foam

![Matched waterline and high-angle tests. The treatment changes in the right column.](plates/undertow.jpg)

From the water, a repeated pattern of vertical scratches flattened the side. [Weathering](../episodes/habakkuk/scenes/undercut.py) changes the depth and the rime around individual bays. This is an artistic interpretation informed by [Environment Canada's discussion of iceberg erosion](https://www.canada.ca/en/environment-climate-change/services/ice-forecasts-observations/publications/iceberg-melt/chapter-4.html). The chosen test broke up the waterline reflection without changing the upper rim or the contact vertices below 1.17 m. The top pair shows the change. The lower pair shows the combined effect in the distance. The exact shape and wear of the proposed airfield are unknown.

The middle pair isolates a second defect. A wave hit the wall but the image went dark immediately below the spray. [The new surface pass](../episodes/habakkuk/scenes/backwash.py) samples the rise of the sea along the visible side eight times a second, starting six seconds before the take. A steep rise leaves foam that travels outwards, shears and fades. With the same wave history a jump to an earlier frame recovers the same values. [Tests](../tests/test_coast.py) try flat water, a single passing wave, a half-frame jump and the return to an earlier moment. The effect predicts a layer of entrained air for shading. It does not feed forces back into the ocean.

![Four moments in the side view. The bottom row separates the impacts.](plates/hits.jpg)

The low side view had the opposite problem. A continuous white bank sat under the individual waves. The local [breaker material](../episodes/habakkuk/scenes/breakers.py) now reduces the general edge wash in troughs, keeping the separate impact spray and spectral foam. At frame 48 the fraction above a luma threshold of 103 in a fixed strip fell from 45.8% to 19.1%. At frame 67 it went from 27.1% to 15.8%. The comparison used 376 × 668, 13 CPU samples. The two runs gave matching camera transforms, focus, topology and 675 motion field digests at 69 integer and six fractional times. This is a visual continuity test of those two shots. The percentages are diagnostic measurements for those particular crops.

## The side view at full size

Viewed at 4K, a second regular pattern appeared. The bright waterline traced an almost continuous glassy joint under a wall scored in vertical stripes. We looked at [the Greenland Sea photograph in Lu et al., figure 2a](https://arxiv.org/pdf/2608.09965#page=4) for the broken overhang, recesses and broad surfaces just above a wave-cut notch. The photograph is of natural ice. An engineered hull with insulation could have looked quite different. Exposing the ice here lets a viewer see the premise of the film.

![Three directions for the side profile at the same three instants](plates/shore.jpg)

From top to bottom these are **H2**, **Z7** and **M1** from a six-way comparison. The columns show frames 67, 46 and 55, rendered 422 pixels wide at 16 samples each. The film reviewer put H2 first. The reference reviewer preferred M1. Both chose Z7 second. The [final geometry](../episodes/habakkuk/scenes/glaze.py) combines broad, quieter planes with some of the original narrow grooves and patches of salt-white rime at the foot. The profile is applied once, before the motion of the breaking water is evaluated. The shader uses the same mesh. Its new colour channels store wet pockets, rime, softened joints and the blend weight.

The [coast tests](../tests/test_coast.py) deliberately run the two steps against the same surface. On a fresh copy the vertices and the colour and fracture attributes must repeat exactly. The new relief can move the exposed side in depth only. It leaves the top, the reverse side and the lowest contact band through 46 cm above the mean surface in place. This correction belongs only to this particular view.

![The same two moments before and after a change in the inspection walk finish](plates/lenses.jpg)

The dark strip along the edge looked like identical, clean boxes with bright white dots on top. The revised [walkway finish](../episodes/habakkuk/scenes/edge_weather.py) softens the glass, varies residue on the retaining ring and approximates a little of the ice reflection under the brackets. The bottom row shows the revised pass at 32 samples. The top row comes from larger comparison renders, so use these for the appearance of the metal. For a like-for-like check we used seven fixed 14 × 12 pixel boxes at frame 46 and two 540 × 960 renders at 24 samples. The peaks went from 212–239 to 177–227 on a 0–255 luma scale. They are still among the brightest parts of this shot.

![Breaking water at the early and late impacts. Top row before the timing change, bottom row after.](plates/three-waves.jpg)

A final change separates the spray into a near shoulder, main impact and shorter last splash. In the component test, the three groups had peak integrated weights at local frames 49.25, 56.75 and 64.0. The first crest still reaches the edge near frame 46. Check the speed at normal playback and allow dark water between the groups. Denoising and sample counts differ between the two image rows. The comparison illustrates timing and shape. The contact sheet alone cannot establish continuity or verify fluid physics.

## Reopen in a clean scene

An early attempt to save the spray failed. The new mist had a separate callback outside the portable writer’s supported effects. [Spindrift](../episodes/habakkuk/scenes/spindrift.py) now registers both meshes with one simulation clock. This keeps a transparent sheet in the cache even when it happens to be invisible during discovery.

The previous relocated approach archive passed 870 exact integer field checks. The side view passed 639. Five half-frame probes per scene measured a maximum absolute difference of 0.0000611 or less. Those are comparisons of stored motion fields. The [separate image check](../docs/MESH_BAKE.md) and the phone edit answer different questions. A silhouette that looks posed in the render can still reproduce perfectly.

The study used Blender 4.2.9, Linux, Cycles and the spectral ocean. See [print cameras](../docs/STILLS.md) for the full scene and [opening studies](APPROACH.md) for the earlier camera comparison.

## Two figures at print size

In the vertical film the deck crew sets the scale of an enormous runway. Move to a camera near the wheels and you can see the square ends of a glove and the plastic ridges around a cap. For [the extra lenses](../docs/ANGLES.md) and [the prints](../docs/STILLS.md) two people get their own [portrait pass](../episodes/habakkuk/art/portraits.py). Each pair below shows the earlier test on the left. The crops isolate individual changes made with the original light, before combining them.

![The two cap profiles before and after changing the knit and anatomy](plates/knit.png)

The first ear separated from the jaw in low sun. The [revised profile](../episodes/habakkuk/art/head_finish.py) moves the ear into the jawline, tapers the hair, softens the mouth and pinches the cap away from the light. The narrow raised ribs became a turned hem. At this size most of the individual fibres disappear. The difference to look for is the broken silhouette.

![Two pairs of glove tests enlarged to show the tips and thumb](plates/hands.png)

The [glove pattern](../episodes/habakkuk/art/glove_finish.py) has a different resting curl for each free hand. The thumb separates clearly in silhouette. The poses belong to those two particular gestures. The fingers hold their shape as the arms move.

![Matching lighting and stride with altered pocket, cuffs and boot heels](plates/oils.png)

The [last layer](../episodes/habakkuk/art/costume_finish.py) adds seams, a pocket flap, turn-ups and leather at the heel. Stronger mottling looked like spots on the coat. The chosen version lets the low light describe the seams. These clothes follow the moving body parts without a separate cloth simulation.

The [intersection check](../episodes/habakkuk/art/check_gloves.py) reopened the combined camera file. At each of 54 positions it tested 1,552 vertices’ worth of glove surfaces against 11 other parts on the signaler and 12 on the walker, including the bag. No mesh crossings were found for the two free hands in those samples. They are fictional figures, and the choreography is imagined.

## The crest by the wall

![Same part of the original print at left and a test of the new moving surface at right](plates/foam-and-ice.jpg)

Two independent reviewers saw diamonds in the white spray at about (800, 1270) in the 4096 × 2016 print. Three things occupied the same pixels. The original points were tiny octahedra, a thin folded layer added mist and the ordinary wave grid showed long straight edges in profile. At a distance these read as froth. At this lens they resolved into geometry. Hide each component separately before judging the next.

1. **Water.** [Short waves](../episodes/habakkuk/art/short_waves.py) add six frequencies with deep-water phase speeds and a smaller disordered crest. The camera sees one part of the ocean at a high sampling density. Keep the original face selection fixed across the shutter. Initially only the edge crease was pinned. On frame 9 the largest mismatch in the sampled perimeter reached 15.6 cm. Fixing the boundary vertices too brought the maximum below 0.032 mm over the saved camera test.
2. **Air.** [The surface material](../episodes/habakkuk/art/near_sea.py) mixes existing foam, the recorded return surge and a network of smaller strands. The thin sheet at the wall now supplies positions and relative activity for points. The other sea mist stays a thin layer at reduced grazing angles. [Each moving mark](../episodes/habakkuk/art/drop_finish.py) carries one central drop and two groups of three smaller drops.
3. **Ice.** [The near face](../episodes/habakkuk/art/ice_finish.py) has inclined ledges, rougher surfaces and scattered wet faces that interrupt a long stripe near the foot. The low and high rows stayed in place. We kept 2,028,265 wall vertices. The carved edge is conjectural.
4. **Choose at the intended size.** Two more reviewers independently chose C6 out of four anonymized trials. They liked the mist near the burst. One compared the brighter drops in R3 with snow. Both flagged a smooth upper contour. The picture at right is the subsequent crest test, with the C6 spray and a further change to the lower ledge. The comparison uses the same crop but different sample counts and finishing. It does not isolate any one change.

The [saved scene test](../docs/ANGLES.md#check-the-waterline) sampled 54 whole frames and four additional times and revisited frame 27. The 321,993 droplet positions followed their original 45,999 parcels to a maximum per-axis centroid difference below 0.009 mm. The sea and spray hash repeated exactly at frame 27. This checks the edits to the recorded motion. The short-wave addition is an artistic model. It has no feedback into the recorded sea or the ship.

## Find the footfall

![The walking worker at frames 33, 36, 39, 40 and 42 above, and 47, 50, 52, 53 and 54 below.](plates/landings.jpg)

In the first sound pass, the boot hit on the **leftmost** frame in each row. The walking foot is still in the air. In these enlarged 640-pixel rehearsal frames, the front heel settles between columns three and four on the top row and four and five on the bottom row. The clearest clue in motion is the sharp slowdown just before contact.

The [loaded walk](../episodes/habakkuk/scenes/crew.py) starts a 28-frame stride at frame 55 of the saved loop. The [walker](../episodes/habakkuk/scenes/apron.py) leads by 0.552 cycles. A heel plant falls at `55 − 28 × (1 + 0.552)`, then every 14 frames. The foot is sampled at whole frames and interpolated between them. The decimal point gives the intended phase of the sound. The mesh supports a one-frame bracket.

| Local interval | Change of view | Sound at 48 kHz | Time in the cut | Peak offset |
| --- | --- | ---: | ---: | ---: |
| 11–12 | Offscreen to the left under the wing | 113088 | 2.3560 s | +3 ms |
| 25–26 | Worker steps into the reverse view | 141088 | 2.9393 s | +3 ms |
| 39–40 | Bag swings forward | 169088 | 3.5227 s | +10 ms |
| 53–54 | Toe roll trails into the cut to water | 197088 | 4.1060 s | +1 ms |

In the [saved scene](../docs/ANGLES.md#check-the-footsteps), measure the sole against the plane of the runway in metres. During the approach to each of these four intervals the gap fell from 2.0 to 0.3 to 0.1 mm and forward displacement went from 74 to 12 mm per frame. At the old times the passing boot was 38 mm above the deck. Moving each step **13,088 samples later** fixed the slip. We also softened the sound to the left before the cut and damped the very last toe sound. The last column gives the strongest 1 ms stereo RMS block of the isolated effects stem within −20 to +35 ms of contact. Judge the transition across the cut in the full mix.

## Blue under the ledge

![Matched shore and ledge trials in three rows](plates/shore-study.jpg)

Each row shows the same two views at 20 samples on CPU. The first column looks along the side at wave height. The second looks down across the broad end. These crops are for judging the material before final colour and atmosphere.

* **Top** shows the starting material. The shallow and deep faces shared a dark blue belt. The eye could follow it continuously beneath the ice, particularly on the right.
* **Middle** measures local relief across three distances along the actual upper rim. Protruding patches scatter more nearly white light. Recesses retain some blue. Breaks in the surface also affect roughness, sheen, subsurface scattering and glow. The thin cracks remain visible.
* **Bottom** tries a shorter, stronger pale pattern. It breaks up the belt, but the nearest rounded surfaces turn waxy, and several separate shelves merge into a line of chalk at the broad end.

Two independent model reviewers saw the six unlabeled crops in different orders. Each ranked the middle first for both cameras. They split on the other two in the nearer view. One flagged repeating scallops and sparse contact foam. The other flagged broad highlights high on the wall. Watch those areas in motion. These are judgments on the appearance of an invented exposed section. The ship was never built and the test does not establish what the real material would have looked like at sea.

![Double arcs in the sky at left and the corrected view at right](plates/smoke-study.jpg)

Near the horizon, the camera could see through several folds of the thin aerial mist geometry. Removing the mist in a diagnostic shot isolated the cause. The [chosen material](../episodes/habakkuk/art/shore.py) now fades its contribution toward horizontal views. The same object stays linked to all seven scenes. The rising spray, ocean, sun and sky keep their own settings. These crops use 24 samples at 100% resolution.

The point attribute in the Blender file is named **Draining ledges**. Both the still and motion versions measured 2,028,265 points, with 190,686 above a mix weight of 0.25 before the fine shader detail. The wall coordinates and material field matched by digest. [Rebuild either set](../docs/ANGLES.md#revise-the-exterior-while-keeping-the-deck) and check the surface, then judge the pictures at delivery size.

## Turning away from the light

![Three consecutive angles in each column. The middle row compares the profile view in three finishes.](plates/turning.jpg)

Read **down** each column. In the first camera, water catches a low sun. The second faces the shadow side of the plane. The third sees the sun again past the walking deck crew. A reviewer thought the blue in the second shot had moved the story to another hour. The wet surface also looks drier when the sun is behind the viewer.

Two more automated reviewers saw sampled sequences from the same 100-frame rehearsal in different orders, without the key. The left column came last for both of them. One preferred the middle version for the colour of the engine trim and the bags. The other favoured the nearly grey pavement on the right. Both expressed more confidence rejecting the first version than separating the other two.

The **middle column** is the [rehearsal grade](../episodes/habakkuk/art/reel.json). It keeps a little red on the engine and enough blue in the cloud to tell which way the camera turned. The image here comes from frames 4, 8 and 31 of the respective full-size cameras with those settings applied. The same timing preserves the four drops and the four footsteps. The second shot lasts one second. Its flatter reflection and the orderly spacing of the runway lights remain visible. The aircraft wing and a moving bag connect it to the following view.

For a new shot like this, watch the contact between three successive views before correcting the sky in isolation. Lock the clock, camera and sound while comparing the grades. A later change to the look still changes the picture plan. Rebuild the sound package against that plan and compare the resulting waveforms. All six WAV files in this pass matched their earlier SHA-256 digests.

## Behind two panes

![Three studies of the left side window, first silhouette, shaped profile and glazed version](plates/cabin.png)

At the scale of the handheld film the original figure served as a shadow under the roof. An independent review of the 4K aircraft camera exposed a flat ochre cheek and a sharply cut earphone. We kept the framing and remade the figure on a separate copy of the glazing mesh. One continuous surface shapes the brow, eye socket, bridge, cheek and lips. A collar turns under the ear. A cable returns to the shoulder. Two small area lights move with the window. These choices are inventions for this angle.

The middle crop was the preferred pose in the first set of four variations. The blue behind the pilot still looked empty. In the next set of comparisons one reviewer picked the sky visible through the opposite pane, the other preferred the reflection in the near pane. A stronger reflection made the figure harder to read. An earlier assignment also caught an adjacent face that did not belong to the forward pane. The [final window](../episodes/habakkuk/art/cabin.py) checks 84 faces on each side, combines the two effects at different strengths and softens the collar. The strip shows development render borders. See the [full print and editable study](../docs/STILLS.md#look-through-the-forward-window) for the assessment at its intended size.

We reopened a relocated copy, checked 666 objects and the added figure with 28,117 vertices and 26,807 faces, and rendered the full 3840 × 2160 image in Cycles on the CPU. The PNG exporter removed metadata while retaining all compressed picture bytes. The profile, clouds and water on the pane are convincing at the size of the window in this composition. Enlarging the crop further reveals the sculpted eyelids and the simplified earphone. A closer shot deserves another pass on the face and the interior.

## The reverse angle

The rehearsal lost the actor’s scale as the camera turned towards the sun. Several things happened in one second. The view cut from a deep shadow to the bright end of the runway, a nearly white reflection ran down the right edge of frame and an island structure sat in the brightest part of the sky. An independent review of the 3840-pixel edit picked up the exposure jump.

![Six moments across three treatments of the deck](plates/deck-light.jpg)

Read each column from top to bottom. The left column is the first cut. The two columns to its right share a new 35 mm camera. It rises above the original eyeline and keeps the person carrying the bag clear of the other person, the far aircraft and the bright horizon. It leaves the near plane in the frame, giving the eye a useful comparison for scale. For the new view we tested six paths at three poses each and adjusted the height and aim of the 35 mm pass.

The centre treatment lifts the shade and lets the reverse stay warmer. The right treatment brings the two decks even closer in brightness but loses some of that warm reflection. They are small working previews. Judge the transition again at full resolution.

The [sole check](../episodes/habakkuk/art/check_boot_contacts.py) replayed the unchanged wing view and both ground views. The footsteps remained at samples 113088, 141088, 169088 and 197088. In the new ground view the measured sole positions moved from about 51%, 51% and 55% of the image width to 66%, 66% and 69%. The first step is heard out of shot in both edits.

We tried two further sound mixes in which the orchestra and engines make room for the case latch. The first reviewer preferred the original by a small margin and found the more prominent squeak distracting. A second listener heard little difference. These are two model readings, a useful warning against making a minor effect louder just to make it measurable. The unchanged master and five stems matched the six previous WAVs byte for byte. The archive carries the new picture plan.

## From the engine to the raised hand

![Three edits side by side. Read down from the engine to the walking crew and then the Atlantic.](plates/three-sightlines.jpg)

Cover the bottom two rows. Look at the red edge of the engine, then let your eyes drop one row without moving them sideways. In the middle column you have to search to the right for the raised hand. In the right column the hand appears almost where the engine was.

Two of three independent model reviewers preferred the **left** version to the middle one in the first comparison. The wider view helped the light but made the two people look small. We tried five more paths. The **right** version raises the camera and brings it back towards the crew. The lens, position, aim and finish all contribute.

| Version | Mean luma on engine shot | First frame of reverse | Change | Horizontal distance from engine rim to glove |
|---|---:|---:|---:|---:|
| [48 mm](../episodes/habakkuk/art/reel.json) | 89.72 | 141.92 | +52.20 | ≈96 px |
| [35 mm](../episodes/habakkuk/art/handover.json) | 93.66 | 117.68 | +24.02 | ≈460 px |
| [44 mm](../episodes/habakkuk/art/signal.json) | 93.66 | 108.81 | +15.15 | ≈32 px |

The rows show study frames 69, 70, 85 and 100, counting from zero. The luma columns use the first two rows, area averages at 160 × 80 and Rec. 709 weights on the graded 8-bit images before encoding. The last column uses points picked by eye on the 3,840-pixel images. These are guides for the cut. We did not track anyone’s gaze.

Three fresh model reviewers saw frames 69, 70, 75, 85, 90 and 100 in strips with the candidates in different orders. All three chose the **44 mm** pass. Two noticed the hand merging with the cap. One also found the aircraft silhouettes hard to separate. The samples show which detail to inspect in playback. They cannot measure attention or audience retention.

![Four native crops showing the glove descending past the edge of the wool cap](plates/signal.png)

Here are ungraded crops from frames 70, 76, 86 and 96. On entry the spread fingers stand out against the runway. The forearm soon runs into the line of the head. The [projection check](../docs/ANGLES.md#check-the-silhouette) puts the greatest overlap with the whole head at frame 86 and with the cap at 96. The overlap is substantial in the latter half of this 1.25-second shot. Keep the early, clear gesture and follow the person with the bag as the arm comes down. For a longer close-up stage the arm farther out. A collision check cannot catch this problem.

For a shot about the hand itself the choice would be different. Running the same test on the [48 mm rehearsal](benchmarks/rehearsal-48.csv) found no glove overlap with the head at the 30 frame centres. In the [35 mm rehearsal](benchmarks/rehearsal-35.csv) the highest overlap was 5.16% of the glove. The [selected shot](benchmarks/signal.csv) reaches 68.28%. Here the gesture draws the eye across the cut and yields to the approaching bag. If a later story depends on reading the fingers, favour the separated poses.

The three visible heel plants are now 46.3%, 47.6% and 50.6% of the way across the frame. All four footfalls retain their original timing. The new sound archive contains the selected 44 mm plan. Its six WAVs match the previous ones byte for byte.

## A drop on the runway

![Six shots in order from the first puddle under a tyre to the distant outline of the imagined carrier](plates/runway.jpg)

[Play the ten-second camera study](https://github.com/Caydengu/pika-studio/releases/download/habakkuk-v1/Habakkuk-runway.mp4) with sound. Start with the tyre touching the wet deck. At the end you can still pick out a white plane on the long deck, but the people have disappeared into the distance. This is an imagined morning on the proposed carrier. The six views reuse a short stretch of animation. The study has no voice or captions. The [portrait film](../README.md) tells the historical story.

The strip samples the exported movie at frames 21, 58, 81, 135, 175 and 223. The edit lasts 240 frames at 24 fps and 3,840 × 1,920 pixels. The [render log](benchmarks/six-cameras.json) covers every selected picture and adds up to **6 h 9 min 14 s**. That sum includes overlapping jobs on one graphics card. Rehearsals and rejected views are separate. The 30 pictures of the selected walk account for 43 min 42 s.

The decoded stereo track measured −16.01 LUFS and an estimated peak of −3.57 dBTP. Neither the rapid brightness reversal check nor the motion check flagged a frame for inspection. The overlap of hand and hat is one example of a problem these checks can miss.

[Open the camera plan and rebuild the edit](../docs/ANGLES.md#revise-the-exterior-while-keeping-the-deck) · [Five stems and master](https://github.com/Caydengu/pika-studio/releases/download/habakkuk-v1/Habakkuk-runway-sound.zip) · [Frame list, timings and technical report](https://github.com/Caydengu/pika-studio/releases/download/habakkuk-v1/Habakkuk-runway-review.zip)
