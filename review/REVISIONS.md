# Changes made after screening

Every change records something seen or heard, the response in the work, and a way to catch it earlier next time. A render passing a technical test still needs an editorial review.

## 01 · Evidence and framing

- The reference shelf mixed demonstrations, reposts and other models. Keep the viewing mode and direct source with each observation. One work counts once. Keep an explicit list of unsampled claims.
- The preproduction kit’s labels could imply measurements that its illustrative marks did not establish. The project now ties each spoken line to a claim, a publication and a locator. Graphics must pass the same test.
- A draft treated 2,000 feet as a precise runway dimension. Perutz specifies 600 m. Round with “nearly” when converting, and keep vessel and runway length separate. Names and prior estimates stay in the source notes.
- A reference image resolves the lake experiment as a timber building over a floating test structure. Keep proposal, test, laboratory demonstration and reconstruction separate in the edit list. The project checks for a visual status and purpose on every shot.

## 02 · First look development

- The first lake test contained an intersecting roof. Repaired the join, added foreground, uneven forest, haze and a small moving bird for scale. Keep the bird clear of captions. Review at the start, midpoint and end, then watch continuity at speed.
- Dark painted aircraft windows felt opaque. The model now contains actual apertures, glazing, seats, gaskets and a seated figure in the airborne version. Check geometry against the ground and inspect through the window from the intended lens before approving a silhouette.
- Ice and fibre changes need to be apparent at a glance. Both shots now meet at a common pose, volume, lens and focus. Save a pair of adjacent cut frames whenever a shape is meant to persist.
- The initial desk composition raised a contact concern. One contact was corrected. The drawing is an illustration and carries no purported archival figures or lettering. During the materials check, include every object that casts a close shadow.

## 03 · Sound and ending

- The first synthetic sea and lake textures sounded alike and the crack too metallic. Separate the surf from the smaller lake ripples and time the dry attack to the material change. Audition effects alone as well as in the score.
- The first voice pass misread a proper noun and a joined pronunciation spelling. Test the unusual words inside the entire read. Retain a written display script separately from the synthetic input. A transcript match alone cannot approve pronunciation.
- Ending above water repeated the lake information. An archaeological survey and divers’ account support a new final shot below the surface. Use the survey for what can be shown and avoid dating the visible debris to the present.

## 04 · Motion and first blind realism review

- A still of the original fracture looked convincing but it existed before the sound. Animate branching across frames 32–35, time the attack to editorial frame 319, check the mix against the corresponding decoded samples. The revised composite uses smaller, paler inclusions and an irregular frozen skin.
- The first reviewer rated water level 6/10, lake wide 7, wreck 6, ice 8, fibre 7 and desk 5, based on stills. The repeating ridges, regular conifers, toy-like bird, aligned pipe openings and coin reliefs gave away the simulation. Send the affected shots back to modelling. Inspect contact, patina, repetition and scale without captions before rating the photography.
- The revised 45-second performance was auditioned as one take. The final clip edit changes only pauses, preserving pitch. The displayed spelling remains independent. Sound cues at the runway, roof and underwater cut now read the editorial event table. Audition the material excerpt, then the complete film.

## 05 · Lake, desk and wreck reshoot

- Replaced generic ridges with a skyline built from USGS heights around Pyramid Mountain. Varied and interrupted the tree line, withdrew the overly legible bird and softened the distant shoreline. Inspect the reflection for silhouette errors. A plausible foreground asks for an equally specific background.
- Removed decorative coins that looked like tokens. The period desk now uses an original sketch on curled paper and a change of focus onto scratched brass. The sketch carries no invented cost. Check weight, paper thickness and contact under a travelling shadow.
- Removed the row of identical pipe openings. Irregular sediment covers part of the remains. A moving, diffused lamp carries the eye. The lower caption area stays quiet. Watched the two passages at half resolution with picture and sound. Preserve the distinction between a diver’s reported observation and the imagined camera view.

## 06 · Ocean, weight and light

- The first ocean showed a straight boundary. A detailed central mesh now tapers into a flat perimeter. Wind texture survives the join and the surface extends to a curved horizon. Evaluate a low camera, an oblique view and an overhead before adding a ship. In the same light, compare direction, roughness, wet contact, wake and hull motion.
- A static ship disagreed with its water. Following the [weight study](../research/CRAFT.md), a delayed response samples the animated water beneath the moving hull. In the eight-second study, the mean plane error fell from 0.207 m to 0.074 m RMS. The local edges still encounter real crests and troughs. Test at the edge as well as the center.
- A gray veil hid the sky, then a hard band replaced it at the horizon. Separate the environment pass from surface haze, converge toward a common horizon color and preserve the sunlit cloud structure. The ice face showed repeated dimples, followed by an overly soft test. Irregular split planes, abrasion, damp scoring and different fracture depths replaced the uniform pattern.
- The encoder now reads the renderer's PNG metadata without duplicate EXIF warnings. Every delivery review includes a [brightness report](../docs/LIGHT.md). Watch the largest per-frame changes even if no rapid reversal qualifies for a flag. The [voice audition tool](../docs/VOICE.md) provides a dry comparison plan while keeping the offline performance locked.

## 07 · How a successful file failed review

- Cycles reported an exhausted shader stack, returned success and wrote valid pictures with black water. Moved the individual ship wakes into a sampled field on the animated sea. The renderer now watches the log and moves suspect output into a rejected directory. An automated control reproduces the failure with a zero exit code. Inspect a rendered contact sheet as well.
- Tightened the merchant ship’s bow curve, weathering, watchkeepers and cargo. At 648 × 1152 with 14 samples, the previous and revised meshes took 2.35 and 2.36 seconds per warm frame in the test. Review a loaded waterline, cabin glass, cargo weight and silhouette repetition at the intended shot size before simplifying detail.
- FFmpeg 8 dropped the output primaries and transfer tags despite explicit settings. Stamping the parameters after conversion preserved them. A real encode and decode now cover color, time, sample count, audio levels, scale and the distinction between a proof and a master. A half-size proof needs `verify FILM.mp4 --proof-scale 50`. The regular delivery check rejects it.
- The [paper maker](../episodes/habakkuk/tools/graphite.py) reproduced both JPEGs byte for byte in a fresh output directory. An optional Blender test moves a packed scene away from its source assets before re-rendering. This catches dependencies invisible in the artist's checkout.

## 08 · First six seconds

The [independent opening screen](OPENING.md) favored the wide geography four times out of four, even though the tighter plane seemed a more tactile opening in development. A viewer initially thought Britain wanted to build the plane. The large type worked. Its position put it against the very thing a viewer wanted to inspect. Keep the type scale. Change the framing. From now on, screen proposals before naming the subject, get the silent reading first and log the exact moment the image answers the question. Compare sound against changing camera distance as well as the words.

## 09 · The rule that a cut can change a fact

The [first full screening](ROUGH_CUT.md) caught a five-frame factual error. “What actually floated” came in on the giant ship, just before the switch to the model. Hold claims inside the shot that proves them, including any caption lead or tail. Introduce the model's cooling pipes before the underwater discovery. Check scale, shape and meaning before deciding which motion graphic to keep. The [reviewer](README.md) now saves a pin as well as a time, so an artist can find a specific defect on a different-sized screen. The new [opening sound layer](../studio/surf.py) separates close machinery, structure, crest and tail. Test the crest against the picture at sound-sample and video-frame resolution.

## 10 · Time the meaning, too

Going back through the first cut frame by frame exposed three more problems. The lake-ice wording still played over the desk for three frames. The name of the material stayed up for fifteen frames of the proposed carrier. The wreck entered in type five frames before the water. Trim those ranges in the first edit. Give each [sensitive phrase a permitted shot range](../docs/CUES.md), check neighboring cues together and repeat the test for every camera variant. The editor can now lengthen the piece for a better telling without quietly invalidating the cut.

## 11 · Put the sky and sea in the same air

The low camera exposed a dark horizontal band where a single blue fog color met a warm sky. The new atmosphere shares a view-dependent sun and mist function across the two. A first pass left rectangles around spray cards. Exclude transparent surfaces and check a steep overhead angle as well as the horizon. The earlier monolithic ice face becomes broad facets with thinner blue layers, a wet foot and a single breaking wave. The wet deck gets joints, wheel rubs and directional wear. A paired control with and without the cheaper shutter updates showed identical ocean, spray and foam buffers at three shutter times on each of three frames. Retain full propeller sampling.

## 12 · Make the unanswered question visible

Two [dialogue and picture boards](TEMPO.md) challenged the fixed runtime. The longer sequence earned its time on the map. The shorter reading lost the distinction between an estimate and a bill. Keep the continuing ship, say what was under the roof and name the pipes twice. Make the cost estimate answer the obvious question about why anyone wanted ice.

## 13 · Measure the proposed runway

Two reviewers chose a warm hairline over clean and ivory versions in two orders. Its end tick extended beyond the painted threshold, which made the length ambiguous. [Track the two points](../docs/MEASUREMENT.md) from the surveyed span in the scene, move the paint to those limits and test the card at phone width. Hold the caption until the stroke has settled. Carry the angle of the runway into the next shot on the ridge of the test model. A skiff makes a useful scale cue there. Check which side can plausibly hide it in the low view.

## 14 · Leave the last pause alone

After a test of eight voices, keep the first long continuous Jules read for the clarity of the proper names and the lift in the map question. Lose some of the breath after ‘carrier’ and give the moment before ‘Decades later’ six more frames. The [conform](../studio/dialogue.py) can now trim the gain of a pause without moving the words. The second cut runs 54 seconds. Its extra time lets the script contrast the promise of cheap ice with the Canadian estimate for a steel equivalent. Say ‘might’.

## 15 · Make a new take travel with its mix

The first 54-second export left the previous mix in the audio folder. The cut now checks the sample count, stereo layout, clock, source hashes, event times and actual master bytes before using the house mix. A separate full-length alternative can be auditioned with `--external-mix`. Applying the limiter to the sum alone also left a floating-point dialogue stem peaking above unity. Apply its gain to the component stems, then check they sum back to the mastered programme. In the second edit this took the isolated voice from +2.44 to −1.58 dBTP while the master stayed at −1.86 dBTP.

## 16 · Check the words before rebuilding the sound

A listener can miss a small change in a familiar voice. The audit found that a revised display script could pass the caption test while an older performance still played. [Review the take](../docs/VOICE.md#review-a-replacement-performance) before recording its receipt. The clock now checks the prompt, display words, alignment, take metadata and audio bytes. The mix rejects edits which reorder spoken words. The score and effects have independent gain curves anchored to picture cues, so a burst of spray can give a quiet phrase room.

## 17 · Separate a playable review copy from a checked release

A technical decode passed for a synthetic short fixture made with an unrelated mix. A second test left a zero-byte Blender package in an otherwise healthy frame directory. Preserve superseded artist files, hash the scene before reusing it, and distinguish the native ocean from the compiled solver. The [delivery check](../docs/DELIVERY.md) can now bind each finished movie to the complete timeline, actual picture hashes, sample budgets, editorial graphics, font, script and sound. A fresh source checkout can check a release with the matching audio package. Add `--check-frames` on a machine that still has the renders.

## 18 · Show what was proposed and what was built

In a silent screening, the first ocean image could be mistaken for an actual voyage. A second viewer wondered if the roof enclosed pykrete. The third cut begins with “Britain once planned” and a top-left **Proposed design** credit until the convoy. It says the model used ordinary lake ice and names the model again at the melt. The final lake and submerged scenes carry **Reconstruction**. Of three treatments, the short rule with mixed case left the most open water. A heavy strip competed with the aircraft. Smaller capitals suffered at phone size. Test the first frame and the first frame after every time jump on mute.

## 19 · Remove the repeated ice cuts and the lamp flare

Across six ice and ocean passes the repeating triangular cuts gave away the hull. Break the lip in different directions, let slush collect in patches, interrupt the deck reflections and space the lamp row so the camera never passes through a large hot light. The macro ice now has internal fractures and trapped bubbles. The cold chamber has frosted clamps and a bend that reappears underwater. The bend is invented. The aircraft shadow now moves over a convoy with different headings and speeds. Check a close crop, the first two frames after the cut and a moving proof. A single poster frame hid the lamp problem.

## 20 · Keep the question quiet and give the lake the last word

The orchestral version made the cut to the small test model land. Keep the strings through the cancellation, then pull them below the water. A pitched wire and air moving through pipes connect the chamber to the submerged remains. Keep the separation between the first ice knock and the fracture. Listeners split over four additional readings. They agreed on the importance of the word “ordinary” and the space before “Decades later”. Take 17 keeps those, qualifies the steel estimate and removes the distracting “Ice seemed cheap”. The third edit runs 54½ seconds with a breath of room after “lake bed”.

## 21 · Keep the ice cue and the wave in the same review

A [source reading of Huashu Motion](../research/HUASHU.md) led to a test of our own excerpt index. Frame 99 has a word and a crest. Frame 729 is a cut and the roof cue. Overwriting the key hid the earlier label. Store all 38 labels at 24 moments. Use the [voice and Foley report](../docs/SYNC.md) to hear which attacks should lead the cut. A 95 ms lag to the strongest sound in the ice break is consistent with the layered fracture. Aligning all peaks automatically would spoil the double sound. The [picture check](../docs/MOTION_CHECK.md) now separates planned cuts from possible stray frames.

## 22 · Follow a correction all the way to the picture

The [OpenCreator and UI study](../research/OPEN_TOOLS.md) exposed an editorial hole. Changing a page locator could escape review. Map each reference to its claims, spoken lines, displayed cards and shots. Pin the source register in the cut receipt. Keep the image cache reusable. Compare every encoded caption against an export with the same graphics and no captions. Share [type and colour roles](../assets/styles/documentary.json). In the [review room](README.md) bind feedback to the actual movie bytes and carry note history through edits, reopens and explicit transfers. A matching filename alone was unsafe.

## 23 · Keep the waves when the animation leaves the machine

The artist file retained the camera and props, yet a normal reopen could lose the painted foam and the animated water. A static sample works for lighting. An editor timing a breaker needs the full motion. Register the sea and secondary moving meshes, preserve the first and last shutter handles and record the complete set in a [portable directory](../docs/MESH_BAKE.md). After moving it, reopen with scripts disabled, compare every integer geometry field against the simulation and check probes halfway between samples.

The first two-shot trial matched all 497 field checks on the deck reveal and 464 on the approach. The eight image comparisons exposed small differences in motion blur on moving water. Interpolation between cached samples approximates the simulation. Keep the live solver as the source for the film. Include the verification report in the package checksum list and reject moved cache links, stale topology and mismatched clocks.

## 24 · Mark the first reconstruction and let the experiment have an outcome

The third cut’s first roof looked like footage. Two independent screenings flagged the same problem. [Context rules](../studio/project.py) now check each change from one image status to another. A proposed design can lose its label when the measurement begins. The lake, interior and summer views carry one continuous reconstruction label.

The 7-second convoy beat needed a reason to stay. Bring the map in 21 frames earlier. Give the project name a whole clause, keep the measurement out of the label, and let the model’s roof lead into the ice inside. A summer view and a documented survival line answer what the experiment showed. Preserve the disagreement about when cooling stopped in [the source notes](../episodes/habakkuk/source/NOTES.md).

## 25 · Listen to each phrase against the swell in the score

The audio reviewer preferred the later read on its own and in a filtered mono check of the middle. The sequence from “much less brittle” through “Project Habakkuk” still had three hard accents in a row. Give the project line 165 milliseconds more space, pull the score back around those words and reduce the initial stress on the spoken stem. Individual dialogue gain moves are now tied to events, tested against the recorded waveform and included in the receipt. They leave the approved take and clock intact. Let the sound of the cooling fan give way to open air when the camera moves out to the shore.

## 26 · Keep the exception that caused a rejected frame

A failed test scene produced only the first line of a Python traceback. Waiting for the entire render to end would waste time when a frame callback failed. The renderer now gives a split traceback up to 750 milliseconds to finish, retains the cause beside the quarantined images and still stops on a Cycles or GPU error immediately. A delayed test reproduces the original lost message.

## 27 · Verify that a material sees the data the simulation wrote

Against identical white control patches, the field named `density` came back black on a mesh in Blender 4.2.9. Its values existed and were correctly cached. The shader ignored them. Changing just the name to `mist_coat` revealed the missing fine spray on both CPU and OptiX. The first correction was too opaque. In the final trial, cluster the remaining drops nearer the crest and let translucent wisps break against the wall.

Run [the shader check](../studio/mask_check.py) before committing the full sequence. It draws white and black patches for each literal field name the pilot’s shader builders use. This tests Cycles lookup on CPU. It cannot judge the amount of mist or the shape of the wave.

## 28 · Fix the tell before changing the grade

Two viewers compared anonymous aerials and waterline frames. Both picked the broken edge over the smooth blue border. They split on the aircraft. Retain the better window reflections, put the irregular oxide back into the metal skin and shift weight from a planted toe. Taper angular shelves into sheltered parts of the wet edge. Let the camera move more slowly as it leaves the two figures and meet the same wave on frame 99.

After comparing three print responses, add a restrained [shot look](../studio/look.py) to the plates. Control highlight roll-off, grain and corner attenuation once per shot. Preserve the original render cache. Apply type afterward. Check the daylight view, submerged pipe and high-contrast glints for changes at phone size and full resolution.

## 29 · Check the bytes as well as Blender’s visible paths

The Shading workspace remembered a local home directory. Shortening the File Browser path and the two texture path fields to relative names left parts of the old names after their string terminators. A new fixture adds distinctive long names, saves an uncompressed file and checks for residual text. Clear the entire field first and verify the portable paths after a move. Rebuild the affected scene packages, retaining the rendered plates.

## 30 · Allow room for both the aeroplane and the title

At 24⅓ seconds the camera looked down on an exceptionally long deck. “Proposed design” just touched the bow and an approaching wing passed its last letter. Moving the type up would put it in the phone controls. Instead, widen the measuring camera from 28.014 to 26.17 mm and change both shifts. Nine test frames verify the exit of the wing and leave the gold terminal clear of the words. Inspect the actual projected line again in the full cut.

At water level a straight seam appeared diagonally through the spray as it drained. A test from this camera found faces turning over. The new mist follows a continuous surface with a softer broken edge. The same UHD crop at local frame 60 went from 415 compact highlights to 32. Keep the distant swells and the darker draining edge visible through the layer. Count clusters only in a fixed view and inspect the retreat as well as the impact.

## 31 · Say what the experiment tested

A first-time viewer asked why a story about pykrete led to a roof full of lake ice. [Langley, p. 121](https://www.erudit.org/fr/revues/scientia/1986-v10-n2-scientia3221/800233ar.pdf#page=4) identifies the tests of ice and refrigeration. Record “They tested a cooling system on ordinary lake ice.” The fifth reading in the edit runs 59.68 seconds before pause changes. A blind listener preferred its clarity and connected explanation of cost and aircraft range, and wanted more room after “closing the gap.” Give the decision a 424 ms beat. Keep the acoustic tail across the roof cut and ease the two loud accents near the flight.

Save the word anchors, cut suggestions and their [review method](../docs/VOICE.md). Keep the map question together. End “never built” on the frame before the partly submerged roof, and guard that association for the next edit. Check 34 cards and all four context transitions. A four-way label comparison over six backgrounds favored the smaller, lower shadow on bright sky.

## 32 · Let the aircraft pass through cloud

The tracking view held the whole aeroplane in sharp relief while every ship below it crossed mist. Compare twelve matched frames of the same trajectory with a second wisp crossing the near wing. Make the bank a little gentler and vary the strength and length of the turbulent water. At local frames 24–33 part of the fuselage goes soft in the cloud and clears again. At 84 and 98 the two ships leave noticeably different wakes. Rebuild the recorded Blender motion and check it again.

For any layer intended to pass between subject and camera, compare the image just before, inside and after it. Check the actual moving render as well, especially on the first bright metal reflection after the layer clears.

## 33 · Recognize the pipe twice

A reviewer could read a shiny pipe in isolation and still miss how the lake experiment worked. In the third trial, the camera starts high enough to see a second run between the ice blocks. The air bends down through the gap. The collar has more frost than the bore. Inspect the little particles at both sides of the junction when a block moves.

At the end, keep the matching curve but tip it further. Move the light across the foreground first. The second test left a near-perfect dome of silt. The third breaks the mound up into a lower bank. Leave the last half-second to the drifting sediment. All the underwater geometry remains illustrative. The survey supports surviving ductwork without identifying this particular elbow.

## 34 · Show what the water touched

The running melt drop took on so much colour from the fibres it read as amber. In three tests the strongest cue for water was a very thin film left behind the moving drop, with shifting window reflections. Reduce the glint at the tail so it stays a wet surface.

A separate test found timber ends floating short of the model. Seat the crosspieces on the logs, connect the near ends to the wall and break up their reflections. Leave the outer ends in open water. Keep the camera and water level unchanged when judging summer staining. The sunlight should reveal grain through the marks.

## 35 · Try a new episode without the pilot’s effects

A cold start on a second story made a technically valid MP4 with a level tone and a placeholder URL. The file check now identifies its limits in the report. Delivery separates source review, viewing and clearance from the decode result. This also uncovered assumptions about sound and alignment. A voice-only timeline now produces a single measured plot and ignores stale effects. Optional marks can be absent, alternate edits carry through the caption comparison, and punctuation-only tokens retain their dry indices without becoming pause anchors. The guide starts with the unedited performance and maps each word once. The 57-second master rebuilt with the same SHA-256.

## 36 · Trace the frame independently of the subtitle

A source change used to reach a picture only when a related line was visible. That missed props, silent inserts and an image whose explanation comes after the cut. Each of the fifteen shots and both alternate opening shots now has a link to the relevant claims and a separate note on interpretation. The source report follows the active version and includes the full shot interval. The test case assigns a visual reference to a shot with no corresponding spoken claim and changes the frame rate without changing the script.

## 37 · Give the rain somewhere to collect

The first wet apron study was attractive at ankle height. From above the large dark puddles looked painted on. The next pass kept abrasions and subtle shifts in roughness across the whole deck. A shallow depression by the crew now catches just their reflections. Before accepting any surface, compare the same material from both working distances and in the direction of the light. The final tests checked three approach frames, four views with people and the moving 600 m bracket. All three water recordings reopened away from the render directory.

## 38 · Look between the foam and the ship

A fresh reviewer spotted daylight between a band of churn and the side of the leading merchant ship. In close view the contact itself was an unbroken line. A fine sheet now follows the displaced sea and rises against the moving paint. The first attempt produced regularly spaced teeth. The second varies their phase with the passing water and sheds short groups of droplets. The new layer is keyed natively in the low view. The higher flight uses its own treatment for old foam. Compare the two sides of the bow in the early trough and the rising swell near the end.

## 39 · Keep a direction that survives a second story

The pilot mixed from a checked-in take, but a new script still depended on the original workstation's voice experiment. The [local voice tool](../docs/LOCAL_VOICE.md) verifies the tokenizer and model, accepts a fresh performance direction and writes a separate reading. A second film also exposed a date error. In a script, 1940 can be a year or a count. The editor now marks the years meant to be spoken as pairs. I regenerated the two original performances and compared all 1,432,320 and 370,560 dry samples. Both FLAC checksums matched on this machine. Save a chosen recording and listen again after every script change.

## 40 · Keep the question in the blue edge

[Three approaches](APPROACH.md) used the same six seconds of sound and the same frames after the first cut. Two reviewers preferred the shallow view. The third wanted to feel the height of the aircraft. The new approach starts a little higher than the shallow one and preserves a band of clear water for the captions. Keep the rejected camera in the editable set. The word alignment also moved “an aircraft carrier” two frames earlier. Test candidate openings on the same soundtrack and inspect the second before the cut as carefully as the first frame.

## 41 · Give scale to the people in the aerial

A pair of isolated figures could look like markers on a miniature. The signaler now stands beside a cart with a load and two wheel chocks. The person with the bag crosses the wet strip at an angle. Both shots refer to the same positions and animation clock. Check the walk from toe to toe, with the shadows and the reflection in the frame, then watch the cut. The staging test sampled the two adjoining shots and compared 56 transforms on the matching clock.

## 42 · Break the pattern at two distances

The distant wall had a repeated comb of deep notches. Large shelves now peel away on irregular planes, leaving the waterline and the close contact bay alone. In the close view the expanses between dark crevices were too uniform. Subtle grain and breaks in the horizontal layers give the runoff a different surface to cross. Test the illuminated and shadow faces side by side. On the next shot, look for a grid where horizontal grain crosses vertical melt tracks.

## 43 · Give whitecaps a reason to move

The cover view exposed isolated white ellipses, an abrupt horizon and false points of light high on the ice. The camera now sees more sea air in the distance. Wind streaks break up the near surface, and small splashes follow twelve groups of crests in the approach. These are animated ballistic droplets around selected marks on this specific take. Their timing needs to change if the wave clock changes. Collapse the drops in place at birth and death to keep the shutter from painting a streak. The film uses a separate breaking-wave treatment near the deck.

## 44 · Move the file before trusting a second camera

Two useful failures came from [the editable camera set](../docs/STILLS.md). A scene with no remaining users could disappear on save. A headless check could also read an inactive camera's unevaluated identity transform. Preserve each scene explicitly, retarget its compositor and check the evaluated pose after switching scenes. The delivery test builds two differently shaped views, moves the file to an empty folder and renders each in a fresh Blender process. The base file stays byte-identical.

## 45 · Let the subscriber explain the business

Two people listening to [the Greenwich exercise](../episodes/greenwich/) could follow the words and still reach different conclusions about what the customers bought. The new voice says Londoners paid to set their clocks by the checked watch. We also took the handset off its cradle, started the dial at T, and timed eight pulses and the hard stop to the return of the finger wheel. The second film now tests a moving prop, an internal frame marker and a line about a service that viewers have never used. When a new audience can repeat a phrase, ask them to explain the transaction.

## 46 · Reserve air around the name

A blind listener caught “Habakkuk called” as one rush of consonants. The sixth edit pulls the swell back after its first impact and gives the name more voice level. A softer bass hit and a separately seeded plume of air connect the vapour and the draft in the cooling scene. Audition the proper nouns with no picture, then compare their landing against the captioned cut. Change one noise layer without resetting the random events downstream.

## 47 · Let the sentence finish on the chart

“So far” on a new card forced an extra glance away from the little planes. It now stays on the second line with “convoys” through their approach. The 57-second comparison drops from 34 to 33 cards. A slightly darker, closer shadow separates the reconstruction tag and pale captions over open sky and sunlit water. Repeat the review at phone width over bright frames. Regenerate the source index whenever a card moves because references downstream can change numbers.

## 48 · Retire the shortage line

A new reading briefly joined two different ideas. Pyke argued that other wartime work already claimed conventional materials. The [Minister of Production’s answer on 16 December 1942](https://api.parliament.uk/historic-hansard/commons/1942/dec/16/shipbuilding-steel) specifically denied a shortage of shipbuilding steel. “Steel was scarce” went out of consideration. Test why the idea sounded economical against [the original account](https://doi.org/10.3189/S0022143000007796) and keep the later Canadian comparison separate. A concise motivating sentence needs its own evidence even when the rest of the surrounding script has already been checked.

## 49 · Measure the overtake on screen

The cloud crossing looked good and the aircraft still seemed to hover. In the second half of the shot, the leading merchant moved only 82 pixels left relative to the aircraft at 540-pixel width. With a new camera curve it moves 337 pixels, crossing at 48.51 seconds on the 57-second clock. Those numbers come from 106 projected frame centres. The aircraft and leading merchant keep their paths and speeds. Two background ships shift for clearance. One cloud moves so the audience can still see the wake. Plot relative motion in the picture before increasing a vehicle’s speed. Check the result in the actual fog, water and captions.

## 50 · Keep the people in the shot when the water hits

The angle on the deck let a plane disappear at the very moment its size mattered. The revised descent ends 7.1 metres higher. Crew and aircraft stay against the sky as the wave strikes the ice. The first contact remains on frame 99, while a second crest breaks farther along the wall and the darker sea shows through two gaps in the foam. On the return to Patricia Lake in summer, a closer angle and a moving patch of sunlight let the audience recognize the wall and notice the season. A comparison at small phone width revealed the improvement more plainly than a texture inspection.

## 51 · When the prettiest view loses a viewer

The first listener to object to the cabin wanted the explanation earlier. The picture reviewer wanted to protect the lake image. The [section study](SECTION.md) keeps the arrival at water level and lets the camera look into the test. Angling the section across the boards avoids a one-frame change. The gold trace and “Illustrative cutaway” distinguish an editorial view from a moving roof. The source index now describes the ice floor, the central chamber, the insulation omitted and the uncertainty in the individual fittings.

## 52 · Show the flow inside the metal

The first pipe study let vapour spill into the room. A check against Niven’s description placed the flow inside enclosed ducts. We continued the bend and opened a graphic window into the metal. A second accidental opening at the bottom of the bend disappeared once the section was confined to the upper run. Two events on the review clock now cover the roof and the flow, and a regression test carries the label through both scales. Play the air sound in motion and watch for a flash when the line opens or crosses another surface.

## 53 · Reuse photographed frames on a new clock

A shorter reading needs a new edit decision list. Each selected interval has its own output time, with the source camera, animation beats, measured points and grain still indexed to the original frame. A 54-frame fixture that begins two frames into the take reads PNG 0003 first. The edit has its own transcript, sound, context graphics and receipts. Initial integration passed 347 tests including Blender and left the paths for all 15 current UHD shots unchanged. The separate release audit found gaps in alias handling, inherited disclosures and provenance checks. Track those independently before using this path for delivery.

## 54 · Trace images back to their rendering

In a disposable edit an earlier PNG replaced the last frame before assembly, and the assembly receipt accepted those new bytes. Successful renders now record a per-frame digest and any matching projection under the source recipe. An older stage gets an explicit review and approval step. Release checks require the recorded rows. The stricter caption comparison checks that both encodes come from the same cut. We also reproduced two accidental write hazards with linked files, moved sound and JSON writes to unique temporary files, and preserved the parent’s transcript policy, context rules and graphic clearances. The new cue report shows how trimming moved the original event against the new sound clock. All 368 tests passed including Blender. Both full and half-size shot addresses remained stable.

## 55 · Keep a frame fixed while switching lengths

A switch at the same timestamp makes a shorter edit look like a different shot. In the offline [review player](README.md) the new [comparison exporter](../studio/compare_edits.py) requires both release reports, cut receipts, movie hashes, parent episode revision and picture rate. It maps a frame by original shot, recipe, offset and PNG digest. Repeated stills can now be distinguished, and a removed frame pauses the switch. The elapsed-time mode remains useful for assessing pace.

The standalone browser trials covered both loading orders, the two hashing paths, changed and duplicate files, isolated review notes, mobile widths down to 320 CSS pixels and a decoded color check at different timestamps. The integrated suite passed 393 tests with Blender enabled. A paired production export will need its own release records.

## 56 · Give the wet runway a history

A matte footpath exposed the parked figures and repeated paint. Four isolated [paired studies](DECK.md) changed the clothing folds on 16 garment meshes, the loading of canvas bags on a wooden cart, the reflection from each cabin pane, and the rain film. Five previous heel contacts left fixed sole impressions. A trial that raised their edges was rejected. The first combined gallery still drew criticism for a stiff stride and a raised arm that disappears at phone scale. These become the next pose tests.

## 57 · Make the spray survive reopening

The low haze and whitecaps now break at different scales in the [wide test](DECK.md#air-between-camera-and-water). A separate frame callback prevented the wind-driven spray from joining the portable animation. The approach now registers the falling drops and lifting mist together, even when a layer is invisible at the sampled frame. Two new archives were extracted and reopened with automatic scripts disabled. They reproduced 870 and 639 exact integer field checks. The full test run passed 393 cases.

## 58 · Let the picture and voice explain the split

In two blind passes through [three readings and mixes](LISTENING.md), the shorter hook held attention. Both listeners heard a possible gunshot in the isolated fracture even after a 3.8 dB reduction. Bring back the spoken ice problem. Break the resistance of the whole block into smaller contacts, follow the branch positions and hear the response of the wooden surface. The explanation of lost air cover and the distinction between lake ice and a proposal also survived the cut.

## 59 · Keep a breath that belongs to a word pair

The 141-token take puts a close breath between “planned” and “to.” Its gap is too short for a pause cut. A [gain note](../episodes/habakkuk/voice/touchups.json) attenuates the middle by 6.1 dB. The pause planner checks both neighboring words and the exact dry times before printing the chosen move. The original timing stays intact. The planner reproduced the approved silence edits and breath moves. The script, chart, narration, [audition phrases](../studio/audition.py) and 35 caption cards now share one reading.

## 60 · Keep two clocks and one repeatable mix

The earlier wind and score automation ran backward in two different 45-second test cuts. Tie their interior points to the interval between story events. Both shorter clocks now pass a full scan and the long mix retains the same samples. The float WAV writer also added a changing date to the peak metadata. The new stem writer kept every sample and matched all five SHA-256 digests across repeat prints. [Listening notes and signatures](LISTENING.md#full-length-comparison-print).

## 61 · Test a turn of the dial and a jump in the waves

A cold reopen and an integer mesh check leave two questions. Does a return to the same frame give the same picture? How different is that picture from the live simulation? [The comparison](../docs/MESH_BAKE.md#compare-rendered-pictures-after-a-move) reports both. At just three CPU samples and 216 × 384, revisiting frame 42 matched each first visit on the two opening scenes. Across four distinct frames per shot, the largest frame mean absolute RGB differences from live were 0.78 and 0.49 on the eight-bit scale. Small regions can differ more. In the separate [watch exercise](../episodes/greenwich/README.md#reproduce-the-finished-short), both complete 1080p files passed source checks, all 384 caption frames passed comparison and all four native scenes reopened after extraction.

## 62 · Match the shutter as well as the mesh

A camera exposure spans a fraction of a frame. [A controlled test](SHUTTER.md) found a change in how Cycles sampled a recorded surface after a Geometry Nodes modifier was added. For the callback-only case, matching the effective blur reduced average differences by over 99% on both test images. Preserve the original shutter settings on other objects, check every recorded stack after relocation and measure direct pixel changes on repeat visits. Repeat visits to the new convoy and flight packages matched the selected live CPU proofs exactly.

## 63 · Let the bag lag behind the hand

The crew read as figurines and the mast competed with the sun. [Move the ground camera and direct the upper body](DECK.md#a-handover). Test boot plants, grip, overlapping poses and the view of the gesture at both print and phone scale. The two shots now share 31 matching frames of action and the printable scene adds a low waterline view.

## 64 · Break up the ice in silhouette

A long glint turned repeated grooves into vertical ribs. A blind comparison of four treatments preferred [broken reflections and patches of cloudy ice](DECK.md#two-kinds-of-foam) at the lower angle. From higher up the original was competitive. Check both the distant silhouette and the grazing view before accepting a surface close-up. Test the shape at the deck and the unchanged contact ring.

## 65 · Keep a trace of the wave that just passed

The spray landed on a dark strip of water. [Read the recent history of the spectral surface](../episodes/habakkuk/scenes/backwash.py) to time a fading film under the impact. Test the trail with still water, one isolated wave and jumps backward through the same half frame. The [shutter study](SHUTTER.md) records the separate effect of the renderer on motion.

## 66 · Keep the direction legible when the camera pulls back

The angle that made a good match with the previous ship appeared to send the miniature south once the chart filled the frame. The bottom row [keeps the entry angle and turns the miniature](plates/course.jpg) as the camera rises. The ship then follows the visual line between the two aircraft. Test the opening and geographic reading independently. The map remains an illustration, with no claim about a specific voyage.

## 67 · Compare frost across the cut

White gravel tracked every pipe through the cutaway. [A fourth trial](plates/in-the-ice.jpg) replaces the loose fragments with a thin crust on the actual zinc, varies the rolled joints, corrects the metal face direction and lets some bends vanish beneath the ice. The textures now travel with the model. Verify continuity against the following close-up and preserve the roof, camera and lighting keys.

## 68 · Leave dark water between the hits

The low tracking shot looked like a cliff in heavy surf. The general edge wash and the local impact material were both painting white water. [Four matched moments](plates/hits.jpg) compare the edited wash with the earlier view. Keep this adjustment local to the side view. Check the visible wave pattern and measure whether camera and motion inputs actually changed.

## 69 · Read each hold over its weakest background

Two reviewers found a faint label over bright sky. One preferred a compact treatment and one wanted a heavier shadow. Both saw the halo around the darkest version. The [selected lettering](../docs/TYPEPROOF.md) uses an intermediate size, leaves the main caption scale alone and combines two pairs of short cues. A new report scans the decoded movie and presents the most difficult moment of each label and caption for review.

## 70 · Measure each kind of frame separately

A single film-wide average was too sensitive to which shots happened to finish first. [The render survey](../docs/CAPACITY.md) isolates the chosen size and samples, uses only current source frames and shows blank estimates for untested shots. On an alternate cut it counts the frames actually kept. Do a second check after the expensive reveals have been sampled.

## 71 · Check the file behind the photograph

Blender saved the private source path inside a print without a visible stamp. [Export a publication copy](../docs/STILLS.md#prepare-the-print-for-sharing) and verify the compressed picture before and after. Thirteen chunks were removed from the 6144 × 3012 Atlantic print. The compressed image payload stayed identical.

## 72 · Check the read before committing to the move

The first drop was lost against wet highlights. A 12.3 cm lateral move separated the ripple from the tyre. On the reverse view, moving alongside the walker kept the bag and the second person legible. [Six new camera moves](../docs/ANGLES.md) share a 54-frame sea recording. The installation now reopens the scene and compares every keyed camera to its plan.

## 73 · Keep a bounce light local to its subject

From the tyre the extra light looked natural. From above it painted a conspicuous white patch under the wing. The [paired images](plates/local-light.jpg) match the two camera poses, size and sample count. The lower row links the light only to the rubber. Inspect light receivers in the reloaded scene as well as the camera keys.

## 74 · Let the wall break into planes

The full-size side looked like scored plaster. Two reviewers ranked six versions. They agreed on their second choice and disagreed on the winner. [The side study](DECK.md#the-side-view-at-full-size) keeps broad, interrupted planes, a few deep joints and patches of rime along the toe. The new geometry is shared by the collision profile and the material and leaves the lowest contact band alone.

## 75 · Look below the lights

The deck rims read as a string of identical bright pixels over black brackets. [Paired crops](plates/lenses.jpg) show the new retaining lips, spray residue and reflected light under the walkway. Compare the peaks in fixed lamp windows at equal samples. Inspect a whole-frame match too, in case the change alters where the eye goes.

## 76 · Give each hit a different shape and time

The exposed spray had three equally spaced fingers. [Four crops](plates/three-waves.jpg) show a taller central plume, a shoulder losing lift and a lower last splash. Inspect the turn through a full second at speed. The revised side view needs its own motion package because the wave geometry changed. The other fourteen shot recipes stay the same.

## 77 · Ship the pictures a camera depends on

The extra cameras play the same water as the original take. Installing the camera file alone would strand those recordings. [The new export](../docs/ANGLES.md#send-a-copy-to-another-artist) reopens the scene, checks the clock and render recipe, and packages the six lenses with their cache. In the extracted test, 679 files matched the list and all six cameras passed the 54-frame check.

## 78 · Review the whole image when the screen turns

The phone review excludes captions and platform controls. It lost useful picture area when used for unlettered widescreen footage. [Motion review](../docs/MOTION_CHECK.md#how-it-works) now scans the full wide image at 256 × 128. Its test encodes and decodes a moving example with the real cut and audio checks.

## 79 · Keep the worked examples on the current clock

A handoff review found the previous 59.68-second voice in the dry recording table and older timings for the change to the lake. The 57-second source film draws from a 65.12-second take. [Examples now under test](../tests/test_published_examples.py) cover the current recording’s samples, checksum, excerpt clock, event table and measurement anchors. Keep the first cut’s failed caption example reproducible by reading its actual files from Git.

## 80 · Catch a valid package from the wrong cut

A previous flyover ZIP could still pass all its own checksums after a change to the sea. The handoff now compares a whole archive with the active episode using `studio.archive --check … --current`. The first pass matched 3,227 entries across ten new archives for two films. Tests change individual stems, scenes, cache files, lens plans, receipts and credits while preserving a valid internal list. The separate shot playback check still matters.

## 81 · Decide where the people need close-up detail

The two workers read at phone size. At print size a folded rim, distinct curled fingers and seams materially changed their silhouettes. Three independent modelling studies became one [optional print pass and camera preset](DECK.md#two-figures-at-print-size). Both preserve the original animation. The moving package now rejects earlier costume writers at export, and a Blender check tests the two free hands against the body parts and carried bag at every whole frame.

## 82 · Listen to a word before trusting the alignment

The alternate reading numbered 51 put the wrong stress on “divers.” It sounded like “diverse” even though its time marks and script agreed. The [listening test](../docs/VOICE.md#compare-a-few-words-without-seeing-the-provider) compares matched-level excerpts from up to four takes. A first level adjustment capped peaks separately and left a 0.74 LU difference. The common target now follows the most restrictive peak. Browser playback, input, switching and the downloaded notes passed in an offline Chrome test.

## 83 · Put the time jump on the wreck

In the 45-second comparison a [muted screening](TEMPO.md#three-cuts-with-the-same-pictures) made a problem clear. Putting “Decades later” above the half-submerged roof implies the model floated for decades. We moved the dive 12 frames earlier and gave that caption a guard on the underwater shot. The wind envelope adapts to the shorter surface shot with the roof creak intact. Separate local adjustments on the two shorter edits reduce repeated breaths and protect the ice fracture line.

## 84 · Check the shader log before releasing a print

One foam test produced a valid file with black water. Cycles ran out of room for the material and exited successfully. Our film renderer already rejected this diagnostic, but the hand-rendered stills followed a different path. [The print command](../studio/prints.py) now uses the same diagnostic check, verifies the scene and camera settings, and publishes a metadata-stripped 16-bit PNG with a receipt. Tests cover a real Blender render as well as altered and failed inputs.

## 85 · Test each layer of close water at print size

Two reviewers found faceted spray at the wall. Isolated trials identified three causes. We replaced the folded splash with soft mist, split the airborne marks into irregular droplets, and added a small area of shorter waves with a [pinned edge and a boundary test](DECK.md#the-crest-by-the-wall). Two fresh reviewers picked the same balance of mist and droplets. Both still saw a smooth crest. The selected pass adds a short, broken ridge under the crosswind. The final scene passed 59 geometry checks including a repeated visit.

## 86 · Keep the brightest wet highlights small

Increasing roughness broadened the white patch by the wheel. A separate [linked sunlight for the puddle](../docs/ANGLES.md#control-the-hot-reflection) and two local bounces brought back the surface and tread. Compare shadows at the point of contact and the highlight on the ripple before accepting a different exposure.

## 87 · Finish the cost sentence on the plans

In one timing trial, the last words about refrigeration remained over the plane. A viewer reading without sound could attach the expense to the aircraft. The revised trial delays that cut nine frames. “Would be expensive” has a single allowed shot, and at the start of the next sentence the audience can see the plane. Preserve the first underwater frame when making up the difference.

## 88 · Show the whole interval when reviewing a drop

A still from the middle of a YouTube retention interval can conceal a cut. Join every overlapping shot and caption on an integer clock and anchor the still to its original frame. The [retention page](../docs/RETENTION.md) checks the master and release report, starts with viewing data empty, and retains the video ID, period, traffic filter and movie hash when saving a linked report. In an offline Chrome exercise on Greenwich, a mismatched saved report was rejected. Its error initially disappeared when the confirmation box changed. Keep file errors visible until the user selects another report. Recheck at 320 through 1440 pixels, with the keyboard and with invalid, missing and repeated intervals. Synthetic rows were used only for tests. No episode has measured retention here.

## 89 · Keep the subject of a short sentence on screen

In three blind silent edits, “Wood pulp” disappeared in under a second. A reader glancing up at the change in material could miss what made the ice less brittle. The 45-second edit now sets the whole sentence on two lines at frames 353–401, a 49-frame hold. The voice and the cut are unchanged. Check the filmed action and the captions together at phone size. The first comparison against an encode with only graphics passed on all 1,080 frames. Check the same grouping in the longer performance.

## 90 · Give the sky label contrast without widening it

The silent screen found that the small label could get lost over bright sky. [Four matched versions](plates/label-phones.png) put 58 and 62 pixel type over the same ten moments. The 62 pixel line touched a passing wingtip at 20 seconds plus 13 frames in V5, although the bow clearance check passed. With 58 pixel type the closest tracked point of the bow stayed 38.75 design pixels away. The second column keeps that width and deepens the shadow. At 270 pixels wide the difference between the letter cores and their sky surround at 26 seconds plus 14 frames went from 142 to 166 on an eight-bit grey scale. The dark pipe scene changed by two. Test all three labels on white and black at proof, HD and UHD sizes. Both new Greenwich exports and its review page matched the prior checked files byte for byte.

## 91 · Bundle matched encodes and preserve the handoff after a restart

Individual commands left room to mix files from two cuts. The [master command](../docs/DELIVERY.md#assemble-the-film-and-its-review-files) checks approvals and house audio, encodes, reopens, compares and writes a folder with checksums. In the short test an interruption after movie one required two more encodes. The existing movie was checked again. An altered CRF, linked plan file and occupied destination were refused. A full Greenwich build matched the previous captioned and graphics files, SRT and retention map. The compact review download includes the cut receipts, reports, source index, separate film hashes and the SRT. Technical success still leaves the film to be screened.

## 92 · Read the drop clock from the animated puddle

The four drop times lived in two files. A test noticed a change, but an edit could still reach a mixer with stale cues. The [score](../episodes/habakkuk/art/tide.py) now reads the literal table in the Blender source without running the script. Retain the fractional part through the edit, even on the last visible frame. Store the source digest and the output sample for each action. The [cut](../studio/reel.py) checks the recorded source, crop and sample. Rebuilding after this change gave the same bytes for all five stems and the stereo master. A stale camera recording and a one-sample slip were both rejected.

## 93 · Check a heel against the runway before mixing its sound

The original steps landed on the passing swing of a boot. They were early by 6.544 frames. A [Blender check](../docs/ANGLES.md#check-the-footsteps) now follows both soles through the 54 poses in the saved animation. The revised mix passed all four brackets. A synthetic replay with the original last step failed. The first step plays quietly to the left and the toe of the last one trails across the cut. Compare the [walking frames](DECK.md#find-the-footfall) and listen all the way into the waterline camera.

## 94 · Distinguish the hope for cheap ice from a later steel comparison

An early read asserted a saving and a second version made steel the original benchmark. A historical review separated three questions. Perutz describes cheap construction and the energy to make equal weights of the two materials. The Canadian study found a need for insulation, refrigeration and steel. Mackenzie’s preliminary comparison favored steel for a structure of similar size. Use “Ice looked cheap” at the start, leave cost estimates conditional and avoid claiming a cost breakdown. The [source file](../episodes/habakkuk/source/NOTES.md#why-the-ship-stayed-on-paper) and the [shot index](../episodes/habakkuk/source/claims.json) link both cost claims to the desk view. A separate review found the ordinary lake ice and summer lines supportable.

## 95 · Keep the source shot number when comparing two resolutions

A private pass over matching 540-pixel and 2160-pixel images became a [reusable rehearsal comparison](../docs/FRAME_APPROVAL.md#compare-the-finish-to-the-rehearsal). A subset originally displayed its own order as if it were the original shot list. The first nine completed shots now keep their original positions, even if requested backwards. Their 795 frame pairs showed no repeated small finishing images, displaced locator marks or neighbouring frames ahead by more than 0.25 code values. The table sent us to the surface of the clear cube at 36. Its tiny highlights were different, and in both passes the fracture was visible at 38. A separate test with a stale picture, a repeated frame and an offset projected mark caught all three. Offline viewing exercised five widths between 320 and 1440 pixels, including the links between shots.

## 96 · Test the background source case without freezing an earlier script

The Canadian council’s account became a live source for the cost decision. Three old checks still treated it as background. Trace the change through the [worked example](../docs/EVIDENCE.md) first. In the 57-second cut, Stacey now reaches cards 26 and 29, and the council reaches 29 plus the drawing. In the 45-second cut the corresponding cards are 21 and 24. The [tests](../tests/test_evidence.py) assert the live links and still exercise background-only and silent-picture references in an isolated copy. This edit leaves the rendered pictures alone.

## 97 · Check the colour of wet faces at two distances

An unbroken blue belt made the visible ice look painted. A stronger chalk treatment lost the sheen at wave height. Two separate model reviews chose [the middle trial](DECK.md#blue-under-the-ledge) at both distances. Thin aerial mist also made arcs near the horizon. Fade the contribution at grazing angles, and leave all the native geometry linked. The still and moving scenes measured the same 2,028,265 wall points and the same field. A 59-evaluation sweep over the first revised recording kept the fine wave boundary within 0.032 mm per coordinate and the spray centres within 0.009 mm. These are continuity checks. The appearance still needs review in motion.

## 98 · Protect the original recording when revising an exterior

The first revision check could accept a scene paired with an older material report after someone updated the inventory. It also offered writable shared cache links. The [new workflow](../docs/ANGLES.md#revise-the-exterior-while-keeping-the-deck) copies the cache independently, checks the saved scene and embedded report, and binds their digests. Keep the original under the deck shots and the revised unit under the exterior shots. Reject stale reports, wrong recordings and a revised unit supplied as the primary. A two-camera test exercised these checks through the actual editor and decoder. The rebuilt motion package contains 672 separate recording files and the revised scene.

## 99 · Let a viewer check what they see

A spoken sentence and the picture underneath can have different sources. The [offline programme](../docs/SCREENING.md) gives each a separate path to the record. A phone check revealed tiny repeated captions in the filmstrip. Crop the thumbnails toward the centre of the action. A second reviewer caught an inaccurate heading, technical wording and the distance between transcript and player on narrow screens. A jump now returns to the line that prompted it. A browser simulation at seven widths from 320 to 1,440 pixels verified navigation offline on Greenwich and a private Habakkuk proof. The two Greenwich versions returned the exact 30,943,581-byte movie. The smaller one rejected a different file. Check the displayed picture after seeking as well as the counter, since the browser can paint it a moment later.

## 100 · Ask how far Britain got

A 50-second version won three of four independent [editorial comparisons](TEMPO.md#four-openings-one-question). One reviewer preferred the direct opening and a reference to the roof. On the winning cut the answer to the question comes at the change of scale. A complete sentence about ordinary lake ice holds across the cut to the pipes. The decision about the ship finishes on the plane. Let the picture and the voice agree on the object before returning to the model. For a follow-up try assigning the materials separately, testing the ocean sound on repeat and explaining why the ice finally melted. Leave the disputed date out.

## 101 · Ask the first question before showing the other openings

A side-by-side preference cannot recover the first impression. [First look](../docs/FIRST_LOOK.md) now plays one anonymous clip up to a shared story beat, locks the viewer’s expectation and keeps comparisons separate. The four cuts stop at 92, 100, 108 and 121 frames. Played and heard the exports, then checked rotation, a deliberate pause, muted viewing, review-only mode and response round trips in offline Chrome at widths from 320 to 1,280 pixels. The four simulated responses were interface tests. No audience response has been measured.

## 102 · Let the lake bed go quiet

Two listeners preferred an ending that settles in the water. One preferred a swell into the opening on repeat. Kept the rest in the picture and made the swell an [optional mix layer](../docs/VOICE.md#audition-a-return-to-the-opening). Reproduced the original 50-second trial WAV byte for byte with the new command. Tested silent sample edges, mono energy, local duration, independent copied inputs, refusal of an existing edit name and retention of the approved transcript.

## 103 · Make the outline and the proposal legible together

A close view of the ice could be read as the side of a lake. A high view hid the ice itself. Tried 29 portrait positions on the same set. Two reviewers preferred nearby whole-hull views. Two fresh reviewers pointed out the ambiguity in “built on ice” and preferred “A carrier made of ice?” under “Britain’s proposal.” [Check the crop test](COVER.md) for the 71-pixel correction. Added separate camera lists to the print command, verified on a relocated Blender set and kept the original file unchanged.

## 104 · Make title placement survive a new photograph

An editorial line can clear the edge on a full portrait and still lose letters in a tight crop. [Cover desk](../docs/COVER.md) keeps live phone views beside the type, checks glare under the letter strokes, preserves the number of pixels and separates a checked print from a local replacement. The desktop and phone trials covered widths from 320 to 1,340 pixels. The saved settings reproduced the pilot layout, the bright-field warning cleared on the dark fixture and a changed embedded picture failed before download.

## 105 · Check picture sources while a rewrite is cheap

A trial run as a new producer exposed a circular dependency. The source index needed final caption timing before it could say whether a scene had a basis in the record. The [story review](../docs/EVIDENCE.md#before-recording) checks every planned picture and spoken claim without reading any caption or voice file. It keeps timings explicitly provisional and gives its index a separate name. Both films passed from a script and source file alone. Missing and misassigned picture records failed. The timed index still required the caption sheet.

## 106 · Return to the roof before saying what melted

The 51.29-second trial started “Without cooling” over an aircraft. Moving both the caption and the audio to the first lake frame left two pauses to shorten. The [manual join](../docs/VOICE.md#keep-a-close-join-on-the-right-picture) kept each spoken word intact. Including margins for the fades, the peak levels in the removed sections were −60.91 and −61.06 dBFS. The mix replay matched byte for byte. The editor now checks exact dry times and word pairs and rejects even a single transient in those intervals. Leave the automatic 225 ms threshold alone. Listen to both joins and check the decoded picture across the cut.

## 107 · Leave the last film’s credits on the last film

A producer following the old directions could inherit the previous episode’s transcript, programme copy, credits and breath cuts. The [new starter](../docs/START.md) takes a blank or supplied brief, checks its sources and writes only the episode plan and claim file. The Cape Hatteras test exposed a date reading and a missing shot description. The spoken draft now uses the year reading and the picture review names both status and purpose. In a separate test a five-second take first failed a four-second clock. Importing it for pause planning, reviewing the words and fitting the silence let the mixer deliver four seconds without borrowing an old anchor. The first import creates no transcript approval.

## 108 · Control the grade comparison, then play it

A denser picture won on wood, summer water, the submerged remains and a disappearing roof. The last preference weakened when two new readers saw motion. Keep the mist from the original response, trim saturation on the return, soften the first view of the lake and carry the denser finish on the fibres, summer and wreck. The [review](COLOUR.md) preserves the comparisons, a false distinction on identical pictures and the moving controls. [Unlabelled cards](../docs/FINISH.md#compare-finishes-without-showing-the-key) now carry an independent key for future edits. A second export from six 4K frames reproduced all six card hashes.

## 109 · Find the Blender picture after a recut

A timestamp copied into a different edition can point at the wrong ship. Keep the film and note identities together. The [handoff](../docs/PINS.md) pairs shot ID, local render, full recipe and PNG digest, including an explicit result when no picture survives. A missing or unverified set of landmarks never moves a pin. Review exposed two further cases. Recovered notes may carry a null source and a new render recipe can yield identical PNG bytes. Both now have separate messages. The Greenwich check exports three real browser notes and compares the decoded frames across the captioned and graphics passes.

## 110 · Keep the last partial AAC block

The 1,237-frame edit needs 2,474,000 samples per channel. MP4’s default millisecond clock shortened the edit list and the decoder returned 16 fewer samples than required. The same failure is now exercised in an 85-frame fixture. For durations between milliseconds use the sample clock for the edit list. A recut declares the exact duration and decodes the final block. The [verification limit](../docs/DELIVERY.md#understand-the-check) is unchanged. A fresh 16-second build reproduced both Greenwich MP4s and the subtitle file byte for byte.

## 111 · Keep the shower in scale with the roof

The first comparison split. One reviewer liked the softer gable reflection, another saw little dark dots crossing the foreground. A third version turned down the centres of the new ripples and damped the shortest waves. Two fresh readers independently preferred it by a small margin. Its [surface](../episodes/habakkuk/scenes/rainfall.py) varies both impact time and wind, and the [finishing notes](../docs/FINISH.md#check-the-sense-of-scale-in-rain) now ask whether the shower diverts attention from the subject at phone size. Only the return to the lake changed.

## 112 · Trace a photograph all the way to its cut

A print could make the Atlantic crossing feel contemporary to the viewer, but the first insert came just after the ice reveal. One silent reviewer reasonably wondered whether the photograph showed the proposed carrier. Show “1942 convoy photo” from the first frame and carry the word “convoys” in the lower caption. Keep the print's movement on the tabletop. The still image contains no invented action. Cut the label before the illustrated merchant ships appear.

[The source notes](../episodes/habakkuk/source/NOTES.md#the-convoy-print) distinguish the official exposure from a later caption and another press photograph whose federal attribution was unreliable. An archival record now follows the exact copy, credit, subject, treatment, links and use through [brief creation and delivery](../docs/ARCHIVE.md). A film-only record stops source packaging. The first offline programme included unused archive references in every edit. It now computes the list from that edit’s visible pictures and spoken claims. A test checks that both the credit and the extra references come and go with the shot.

## 113 · Keep the answer out of the question

In a 55.7-second cut the rowboat appeared just after “What” and before the narrator got to “floated?” Three reviewers preferred that take overall, but the edit gave the surprise away. Build a longer source take of the overflight. Continue at the old velocity from local frame 114, clear the measurement before the question and keep the water moving. In the 540 × 960 test the mean absolute change across the join was 2.04 code values per channel versus about 1.84 in nearby frames. Check the join again in the final picture.

A second camera holds at the end of the dive. The lamp and focus stop but the particles keep moving. Let the last noun finish before taking away the picture. A return to the original chart shows a plane reaching the ship, so the viewer can infer why the runway lost its appeal. [Additional takes](../docs/ALTERNATES.md#add-footage-without-disturbing-the-source-edit) remain available without lengthening the parent cut.

## 114 · Test the complete thought and check what the reviewer saw

A four-way comparison placed the earlier cut last in every review. Two reviewers favoured the new reading that ends on “those same cooling pipes.” Two preferred a last line that locates them on the lake bed. Both approaches show the elbow. Use the [timed comparison and screening digests](TEMPO.md#let-the-audience-ask-how-far-britain-got) to preserve the disagreement. One reviewer sampling every two seconds missed the moving convoy after the photograph. Confirm apparent omissions against the selected ranges before making another cut.

## 115 · Render from an edit without manually translating the frame numbers

The longer take that extends the runway starts with 114 frames a returning editor need not render again. The new [source command](../docs/ALTERNATES.md#ask-blender-for-the-frames-that-survive-the-edit) resolves both main shots and pickups back to one-based Blender frames. Test it against the 1,080-frame cut, then exercise two trimmed pickups on a cold 216 × 384 CPU pass. It rendered Brooklyn 7, 25 and 44 and the chart return 1, 26 and 52. Repeating it reused all six. A changed indexed plate in a later shot blocks the batch before the first write.

## 116 · Keep the proposal visible until the test appears

[Silent viewing](TEMPO.md#keep-a-location-in-the-last-line) exposed a gap between the measurement and the cut. Keep the qualifier on the whole overflight. A longer phrase at the new size touched the wingtip. Use “The proposal” at 66 pixels per 1080-wide frame, up from 58. Set the centre at 12.1% of height, inspect the wing crossing and check all three bow landmarks. Repeat the flight pass with captions off. Verify the shadow and colour at 540, 1080 and 2160 pixels across, including the photo label.

## 117 · Check both routes to a premature reveal

The image could arrive during the question even when the answer caption was correctly timed. Set [a pause on an individual cut](../docs/CUES.md#keep-the-answer-behind-the-cut) using the spoken words, the shot and the answer. Rebuild the edited word clock before measuring. Check the outgoing and incoming cards as well as the voice. Archive the measurements with the master and keep the chosen range an editorial decision. In the 1,402-frame trial the pause measured 10.48 frames. The last picture ran 18.44 frames beyond the final word.

## 118 · Distinguish the photo, the illustration and the cooling test

The [three final independent readings](TEMPO.md#put-the-question-the-answer-and-the-evidence-in-order) preferred the separate project name and the steadier ending. Reuse that performance. On the edit following the archival photo, explicitly label the 3D illustration. Name the cooling test when the roof opens and repeat the material the team omitted. Show the summer result on the exterior and clear “melted” at the underwater cut. Bake the longer overflight, open a relocated copy, verify the archive and rejoin the two uploaded parts against the whole-file digest. Test the documented frame ranges against the actual cuts.

## 119 · Keep the last intended picture when trimming for review

Trimming the lake scene by packet count alone dropped presentation frame 319 and replaced it with frame 320. The stream still reported 320 pictures. Inspect timestamps before copying any H.264 prefix. Compare the decoded result to the same number of source frames. The [excerpt command](../docs/DELIVERY.md#take-a-clean-excerpt) only shortens when the editor gives a frame allowance. On the lake encode 321 consecutive pictures fit before the next line. Use the original mix, ensure neither end cuts speech and listen again.

## 120 · Keep the photograph credit attached to the right cut

The two narratives share the aircraft and ice reveal. One contains a real convoy photograph and the other goes directly to a reconstructed convoy. Give each a [separate description](../docs/UPLOAD.md) and its own thumbnail time. Both captions land beside the same plane on local frame 51. Keep the word “plan” in the title, disclose the invented scene, and leave the final discovery out of the title and first lines.

## 121 · Deliver the cut before the entire production folder

The director’s folder held more than a hundred working files. A viewer needs one title and a play button. [The collection](../docs/COLLECTION.md) opens on the selected film, then offers the short slot, the deck study and the second episode. A first tablet preview cropped the near corner of the carrier. Widening the plate and placing the 45-second thumbnail higher kept both the aircraft and the ice. Checked eight viewport widths from 322 to 1920, local playback, missing media, separate whole-file and split-piece hashes and the two pieces of the long overflight against the draft release. Run the selection again on the actual masters before publishing.

## 122 · Price the extra frames in each cut

Quoting a whole second render for an alternate length hid 1,057 reused pictures in a 1,080-frame edit. Count the exact parent-frame ranges across an ordered list of cuts. Show missing and unindexed files separately, retain measured seconds for the matching timings only and keep overlapping CPU and GPU jobs distinct from elapsed time. Twenty-three extra frames account for 243.564 seconds of 4K render work when the longer film comes first. See [the three-way experiment](RENDER.md).

## 123 · Follow the clock in the actual viewing copy

The [Sutro Baths study](../research/SUTRO.md) found 404 pool pictures inside a longer digital transfer, with a different rate from the catalogue note. A centred phone crop hid the chute’s exit. Review the full picture against a 9∶16 guide and sample with exact source timestamps. A variable-rate trial exposed negative skip counts on repeated samples. A one-second extract touched another picture for 1/3000 second. The [archive tool](../docs/ARCHIVE.md#trace-a-film-insert) now distinguishes complete omissions, repeated selections and partial edges, checks a second decode and keeps the source soundtrack out of the insert. The Habakkuk pilot uses its credited photograph only. This exercise adds no unrelated footage to it.

## 124 · Compare the editor’s export with the approved mix

Two clean environments reproduced the 58-second master, while the 3.11 build changed a few low bits in individual float tracks. A separate four-input export with normalization on lost 12.04 dB. Check the actual sample sum of a verified package, compare the full stereo export and report local rebuild differences separately from damaged files. The [worked comparison](../docs/NULL_TEST.md) covers the four sound packages and two export settings.

## 125 · End the viewing test on the last shared image

Stopping both short films before the moving convoy would expose the historical photograph in one version, long enough to hear the next line. A [last included shot](../docs/FIRST_LOOK.md#when-the-edits-part-company) now keeps 118 and 97 frames and records the next scene separately. Both preview clips end on “ice.” Tested film selection, a rotated assignment, an interrupted session, answer download and editor comparison with the browser offline. A [separate mute and mono screening](TEMPO.md#what-comes-through-on-a-poor-connection) marked the project name as a moment to investigate with viewers.

## 126 · Let the question finish before the aircraft appears

In a [new timing comparison](TEMPO.md#when-should-the-plane-enter), the shorter pause sent the plane across the screen while the final word of the question was still audible. All three independent reviewers preferred the original spacing. The first check in the photo edit now protects the pause and a test recreates both timings from the actual voice. The following roof reveal and underwater ending remain unchanged.

## 127 · Let the editor change a line without reopening a 3D scene

The separate film, caption and sound files made a small timing change feel like a new project. [The Blender edit](../docs/TIMELINE.md) opens on a working timeline with shot markers, unity stems, finished transparent caption cards and a muted pair of editable text tracks. A homemade workspace switch failed to reopen consistently, so the exporter now builds inside the Video Editing template. Importing relative names from the start keeps old directory strings out of the project. The exporter relocates the files, reopens the scene with scripts off, validates strip and marker positions, renders across cuts and caption centres and compares the full audio range with the stem sum. Greenwich passed 18 picture samples within one code value and the float mix within a quarter of a 24-bit step. A graphical save and reopen also preserved a rewritten caption. The picture strips share one encoded movie. Use the original scenes for new camera movement.

## 128 · Give the picture editor the source of the print

The historical claim, catalogue URL and rights were already in the notes, the native scene package and the viewing programme. A person working with just the editable film could miss them. [The editorial package](../docs/TIMELINE.md) now includes the credit and treatment in the Blender readme and a record with the catalogue locator, link, original file hash and terms in Picture/Records. Only the edited picture travels on the timeline. The 58-second cut carries 80-G-2411. The 45-second and Greenwich edits leave the record out. A film-only permission test omits the original photograph and catches a changed hash.

## 129 · Print the shot that answers the question

A reader of the first [field guide](../examples/field_guide/README.md) saw a highlight where the ordinary ice should have cracked. The selected frame was early. Moving from 370 to 380 exposed the fracture. Page 8 now shows the first frame of the lake. Page 9 enlarges both pipe views and gives the return its own time. The cover labels the unbuilt proposal even when detached and the listening prompt keeps the ending a surprise. The revised proof printed twice from the same film, photographs, sound and pinned type environment with identical bytes. The check found 16 pages, 21 pictures, 37 internal jumps and 40 web links. We also inspected the rendered sheets.

## 130 · Follow the reflection before treating it as a defect

A moving patch of reflected sun can look like an isolated flash in a numerical check. [The light study](../docs/GLINTS.md) now shows the same native crop on either side of every selected frame, searches for matching movement, and reports both readings. A flight reflection at local frame 5 dropped from 32.23 to less than 0.01 grey levels after translation. A crack remained visible on the ice. A fast disappearance keeps its original reading. The Greenwich graphics check inspected 376 triples and opened with working controls at 1,440, 390 and 320 pixels wide, offline. These leads still need a viewing at normal speed.

## 131 · Start a new film without inheriting a shot or a mix

An independent reader followed the creation guide into the pilot’s default render and found an exercise that assumed a previous sound pass. We added a [four-second tabletop scene](../examples/first/) with a cited brief, explicit episode and shot selection, a silent check of the disclosure, then two cards. The first cottage move hid the tower. Reversing it exposed two smaller problems during the camera push. The eave left the safe area and a sliver of the background appeared above the board. Shorter travel, a wider lens and a deeper board fixed them. A Blender test projects both models and intersects all four camera rays with the board on all 96 frames. A separate checkout produced two silent movies at 324 × 576. The exercise on brittle ice now builds its own mix. We also distinguished elapsed-time notes from release pins and marked the earlier timing study as a draft.

## 132 · Let the photograph be the exception

A fresh historical review of the 45-second edition found five lifelike illustrations with no explicit status on screen. The convoy, two material views, drafting desk and aircraft now carry the same upper label as the longer cut, with a single hold through each pair. A test inspects every such interval in both films. The maps keep their own lettering. Across the two 45-second rehearsal exports all 1,080 background PNG hashes and projection records match, and the AAC packets have the same SHA-256. The new 540 × 960 caption comparison passed. The [two descriptions](../episodes/habakkuk/art/upload.txt) identify the created bend as an interpretation of documented cooling pipes and cite the separate Canadian assessment on steel in the shorter one. We checked the site report on printed p. 127 and the official history on printed p. 511, conclusion 5. The [source notes](../episodes/habakkuk/source/NOTES.md) distinguish the estimates.

## 133 · Hear the pause without a timeline editor

The sync pages could identify a peak without letting a listener judge the line against each layer. A sound director proposed complete phrases for the [listening desk](../docs/MIXROOM.md). It follows a 48 kHz stereo clock, with individual mutes, grouped solos, mono, a dark screen and passage loops. Tap to enlarge the picture on a narrow display. Every layer shares one conservative listening gain. The original master plays when all tracks are active. In Chrome, all decoded channels of the Greenwich files matched the intended 24-bit samples. The repeated passage, voice, effects and mono matched the expected signals away from the edge fades. The browser tests use an offline audio graph, so they cannot tell us how a phone speaker sounds. Sorting the WAV list made two independent Greenwich builds byte-identical.

## 134 · Keep footsteps on the camera clock

The ten-second reel has its own picture plan, five stereo layers and no dialogue. A film archive intended for spoken episodes could not identify its footfalls. The [widescreen handoff](../docs/ANGLES.md#hand-the-sound-to-an-editor) now verifies the camera plan, four rain contacts, four heel plants and WAVs. Its CSV puts samples, edit frames and fractional Blender frames side by side. One negative test slips a cue by a single sample. Another substitutes a track and changes the hash in its receipt. Both are rejected. All six WAVs matched a fresh export, and the sum of the stems differs from the master by at most 1.151 steps at 24 bits. The dedicated credit identifies the chamber sample bank and this study’s own effects writer.

## 135 · Follow the camera after a trim

The comparison page assumed every image sequence began with camera frame one. That excluded the new longer edit, where only the tail of the extended overflight is visible. The [updated command](../docs/FRAME_APPROVAL.md#check-a-shortened-or-reordered-shot) compares only the frames that survive the edit, reads the full camera recipe and projects the film and Blender numbers together. A regression test reverses two scenes, deletes their unused frames and checks both ends of the new timeline, including projected marks. On the real photo insert, film 118–160 mapped to Blender 4–46 with no suspected shift or repeated frame. The highest mean absolute difference between scales was 0.747 of 255 at film frame 150.

## 136 · Measure the same finished film at two sizes

HD and 4K use the same pictures but apply type and grain at different sizes. The [phone comparison](../docs/DELIVERY.md#compare-the-two-sizes-on-a-phone) now requires two checked releases with the same sources, edit, audio and finishing choices. It compares decoded stereo sample for sample, then finds the strongest local colour difference in each shot after reduction to a common width. Tests paired both sizes of a two-shot, 36-frame recut. They caught changed audio and conflicting settings, and located a moving square at the very edges of the picture. The ranking points an editor to a place to look. It makes no judgement about legibility.

## 137 · Give the material comparison a clean start

I followed the [director’s exercise](../docs/DIRECTOR.md#6--make-the-demonstration-earn-the-cut) in an isolated export of the repository. CPU Cycles completed the 176-frame pair. Listening exposed an editorial mistake in the instructions. The two-shot excerpt started in “cheaper” and ran into “Under”. The new example isolates the picture. The opaque wood fibres replace the clear fracture at frame 58 without moving the leading corner. The voice remains intact in the full edit. Future exercises should choose different boundaries for a geometric comparison and a spoken passage when the narration bridges a cut.

## 138 · Connect the two sides of the runway

The aircraft profile looked like another time of day. Two independent reviewers looked at [three grades across the cuts](DECK.md#turning-away-from-the-light) in different orders. Both put the original last. I kept the middle treatment for the red trim and blue cloud detail after comparing the same camera at 3840 pixels wide. The cut length and audio are unchanged. The sound delivery now carries the updated picture plan. Only that JSON, the mix receipt and the ZIP checksum list changed inside the package.

## 139 · Find the source of a frame in the widescreen film

A rehearsal and a later iteration shared the camera order. The later sound file followed a revised walk. Giving it to the [camera review command](../docs/ANGLES.md#match-a-finished-study-to-its-sources) with the first recording stopped the check. Restoring the original recording’s own sound allowed all 240 frames and the repeated media inspection to match. A new CSV locates every cut, Blender frame and audio sample. Tests change the soundtrack, selected image, camera, sample budget, movie, technical metadata and a PNG during the check. This camera report stays separate from the labelled documentary’s release checks.

## 140 · Check the water at the smallest familiar object

All four [full-length reviews](TEMPO.md#when-the-boat-looks-too-small) cleared the first 45-second HD screening. The pullback over the test model still looked small. Two further reviewers independently chose the revised ripples across 39 frames. A trial with a bright oval around the boat was discarded. The revised scene uses a displaced lake and short local waves around wood. All 13 native Blender scenes reopened in a fresh folder. The scene and its receipt were the only two members to change in the internal inventory. The [retake check](../docs/DELIVERY.md#replace-one-camera-after-screening) compares a changed camera against an earlier release. It caught an extra picture outside a test replacement, altered type, moved projections and a changed soundtrack.

## 141 · Give an editor the correct clock

A handoff reviewer opened the shot packages and found that “film frames” meant the original 57-second cut. The convoy starts at frame 121 there. In the feature the picture starts at 161 and the first Blender frame is 7. [Scene guides](../docs/DELIVERY.md#find-the-right-blender-frame) now label the source cut and can carry tables for every edition. The offline frame finder also converts a video editor strip position and identifies an omitted shot or a frame outside the trim. An offline browser pass traversed all 3,841 film positions and checked controls from 320 to 1,366 pixels. The [download instructions](../docs/TIMELINE.md#work-from-the-downloaded-movies) now keep the original source-frame reports intact and use the exact printed stems to rebuild a timeline without a render cache.

## 142 · Stage an actual camera from the next story

A first-time reader found two timelines in the lighthouse lesson. In one, **first** is the only shot. In the 44-second brief, **first** is a line spoken well after the opening. The [revised setup](../docs/START.md#direct-the-last-four-seconds) now takes the last camera from the full brief through Blender and into a silent four-second cut. The National Park Service record for the [lamp](https://www.nps.gov/caha/planyourvisit/chls.htm) is separate from the [move account](https://www.nps.gov/caha/learn/historyculture/movingthelighthouse.htm). One pass hid the emitting surface behind the rim. Another clipped the distant water and put the spire beside the label. Shifted the lens, moved the far clip beyond the horizon and checked all 96 positions for clear sky and steady light output. The two-headed unit turns at a constant rate. The time of day, weather and proportions are illustrative. A second run reused 96 images and produced the same movie bytes. The [completed 4K survey](RENDER.md#full-size-pictures) also gives a real time and size comparison for the first three pilot lengths.

## 143 · Say what the viewer is looking at

A final silent read caught a problem in the opening. “The proposal” could sit just as easily on an archive image. Three readers compared four shorter wordings in different orders. Two favoured “Proposal in 3D”. Check the gap between the letters and the moving wing, then watch the caption clear before the test model appears. The [new comparison](../docs/DELIVERY.md#change-a-disclosure-after-screening) checks the episode plans, the underlying frames and the decoded sound. Use it on each export. A change to a picture credit must also leave the clean movie intact.

## 144 · Put a missing picture in context

The 1942 photograph belongs only to the longer edit. A warning still covered the upper controls on a 320-pixel display when the viewer reached the next shared frame. The [review player](README.md#compare-the-same-picture-in-two-editions) now shows exact distances back and forward to the nearest matching picture. No warning follows the editor into the next shot. Checked 1,057 shared positions, both movie orders in a reordered fixture, five rapid switches, the selected note, the Play button and a phone with reduced motion selected. [Five reviewers](../research/movement/README.md) examined all 20 additional repositories. No external animation code was installed.

## 145 · Keep the number still while the line moves

We tested a constant speed, a six-frame delay and the existing gentle acceleration. In the [offline comparison](../docs/MEASUREMENT.md#try-three-timings-with-one-soundtrack), the three views share one picture clock and one soundtrack. At the length caption the marker had covered 54.8%, 41.0% and 57.2% of the distance respectively. [Two of three independent reviewers](../research/movement/README.md#what-the-timing-test-changed) narrowly preferred the existing motion. Keep the noun “runway” because the bracket alone could indicate hull length. Increased picture width on the 390-pixel phone from 242 to 338 pixels and kept the controls visible in landscape. Tested play, mute, repeat seeks, eight switches during playback and replay.

## 146 · Include the light at the wingtip

A reviewer followed the passing wing through 22 pictures and noticed the lamp was a separate mesh. [Projecting complete triangles](../docs/MEASUREMENT.md#check-the-moving-wing-against-the-lettering) from sibling objects moved the nearest point a frame earlier. We kept the more legible credit. Check both shutter ends, the centre and the actual printed result before moving the type. Fourteen regression cases cover edge crossings, clipping, degenerate triangles and reused source frames. The [twelve comparisons](benchmarks/disclosure.json) also confirm the words changed at the intended frames while the decoded sound stayed the same.

## 147 · Look through the glass at print size

At the original distance an angular shadow passed for a person. In the large aircraft print the figure looked cut out. Added a [separate, editable close study](DECK.md#behind-two-panes). Compare the head shape before shading the glass. Test the opposite pane and the pane closest to the lens independently, then together. Reopen the packed scene and inspect both the crop and the full print. Keep the small-screen character in the approved film until a shot justifies the added work.

## 148 · Separate surface detail from the wave

The [interactive sheet](../docs/MATERIALS.md) keeps geometry, camera, seed and light together when a shader input changes. Wind ripples broke broad highlights into short glints. Removing the two foam fields left some spray, and removing subsurface scattering did little to the blue base. The largest change on deck came from wet roughness and coat. Check the unparented basis of inactive print cameras against the shot plan. The first inventory reported the identity matrix twice. Compare the exported pixels and inspect the mobile layout in both orientations.

## 149 · Test physical distance as well as framing

One frame late displaced a fixed point by almost seven pixels. Removing the shift cost more than 243 pixels. A reviewer then proposed a test that would leave every projected point in place. Scaling camera positions and the world together by 100 did exactly that. The [moving camera handoff](../docs/LENS.md) now includes a known distance, the camera displacement and two focus distances. Verify a new import in a clean file before moving on to the material work. Blender reimport and the independent projection cover 54 frame centres. A receiving engine still needs its own test.

## 150 · Ask what is cooling what

Reading the direction of a moving light does not prove a viewer knows what it means. Eight independent model reviewers looked at [four different treatments](../docs/CONTEXT.md) before hearing the words. Two separate readings in context confirmed the story. Kept the full volume and added an offline test that separates silent picture, captioned line and finished extract. The four spoken extracts share the same decoded soundtrack. Checked a forced version, the anonymous notes download, comparison without a response and playback at five window sizes.

## 151 · Follow the first page from a fresh checkout

A new checkout exposed three traps. A reader could build the earlier 57-second version, check the tools on an edit that did not own the scenes, or put the excerpt outside its protected directory. The [first page](../README.md) now follows the recommended film all the way from story to proof. The command line suggests the matching source or edit when the selection is wrong. The two lighthouse exercises use separate project names. A [fresh rebuild](RENDER.md#what-came-back-from-github) reproduced both complete WAVs, the 118-frame opening and the desk film, with small measured differences in the individual PNGs. Rehearsed the Hatteras plan, two Blender scenes, three 96-frame exports and blank brief in the same checkout.

## 152 · Keep the wave detail when the download gets smaller

Nine encodes of the same film show why the largest frame can lose fine water detail under a tight bit budget. [The comparison](../docs/PREVIEW.md) includes four display widths for the last three candidates. Keep H, the 720 × 1280 copy, for sharing. The new exporter reads the two reports from the review ZIP, lets the editor weight difficult sections and rechecks the picture clock and decoded soundtrack. Running it with the delivery files reproduced the exact 14,275,497-byte result.

## 153 · Keep reading links stable as the film changes

Three timing notes pointed to line numbers within Markdown files. Replaced them with the section names in the rendered guides. The [reading path check](../tests/test_reading_paths.py) now checks the documentation, the [collection plan](../episodes/habakkuk/art/collection.json) and release file names together. The plan also records the offline film order, framing of the previews, gallery, reading list and download groups. The full file check happens separately, against the uploaded bytes.

## 154 · Listen before lifting the quieter effect

In the first widescreen mix a listener could follow the steps but lost the bag clasp. Added a local control over the music, engine and step tracks during the walk. [Two blind comparisons](DECK.md#the-reverse-angle) gave no clear advantage to either lift. Kept zero as the default, checked the shape and range of the gain envelope and matched all six audio files against the first pass.

## 155 · Change one camera without losing the approved recording

The bright turn from shade to sun made the workers hard to see. [Six blocking tests and three finishes](DECK.md#the-reverse-angle) led to a new 35 mm move. The [replacement camera](../studio/reframe_camera.py) has a distinct recipe and folder. The edit uses the recorded original for every other angle. A [Blender check](../episodes/habakkuk/art/check_boot_contacts.py) remeasured all 54 poses in both cuts. The first landing remains off screen and all three visible feet land at the same samples.

## 156 · Keep a blank where a picture is missing

Reading [OpenMontage](../research/OPENMONTAGE.md) suggested a board that joins the sounded line and the shot before a complete render. The [offline page](../docs/BOARD.md) reads the selected recipes in order and checks the retained frames at both ends and in the middle. Falsified a projection, removed one image and changed another in disposable rehearsals. No missing position borrowed from the other take. All 114 positions matched on the pilot. The page opened in offline Chrome at widths from 320 to 1,440 pixels, switched takes, played the mix, followed the cut, preserved the source note, and displayed the correct camera frame after a trim.

## 157 · Follow the engine across the cut

Widening the lens softened the flash at the cut but left the next action far to the right. Three independent model reviewers chose [a 44 mm move](DECK.md#from-the-engine-to-the-raised-hand) from three sampled edits. The glove begins almost under the engine rim, then overlaps the cap. A [projection check](../docs/ANGLES.md#check-the-silhouette) now locates the strongest overlaps before rendering. All 60 measurements agreed with a separate OpenCV calculation within 0.005 percentage points. Look at the whole shot as well as its first frame.

## 158 · Give the photograph time to register

A request for just the spoken captions led to two exports. The first keeps the 58.04-second picture and mix. The [60-second edit](../episodes/habakkuk/edits/breath/README.md) makes room for the date by using more of the original photograph move. The voice begins a quarter second into the picture. The surf carries the pause after the first question.

Three model reviewers heard both opening proofs and sampled the pictures in two viewing orders. All preferred the new opening. One would shorten the pause after the year. We kept it so that the photograph has a moment before the next line of text. Both proofs stopped during a sentence, so check the transition to the ice sample in the complete cut. For future comparisons let an audio excerpt continue until the end of a phrase, even when a visual change comes earlier.

Use the shorter of the two exports to judge the removal of labels independently. For timing changes compare the two versions with the same caption treatment. Keep the source notes and credits with any captions-only copy.

The full cut carries “Ice looked cheap” from the chart into the ice sample. The pause before the answer on Patricia Lake lasts 0.60 seconds. Both caption-only exports passed the picture check. When comparing a graded RGB source against a compressed frame, extract the stored BT.709 luma and expand its video range. Automatic grayscale conversion changed the apparent brightness of the blue-green water in the check.

## 159 · Publish the minute and keep it editable

The 60-second captions-only cut is the final film. The earlier 58.04-second version stays available to compare the opening. Keep the HD file approved by the editor byte for byte. A shorter filename or a smaller download can otherwise hide which timing was chosen.

- [Check pacing](../docs/START.md) on the first storyboard. Record a continuation only when the viewer sees one uninterrupted move. The initial count of 17 views and ten in range missed a camera change within a clip. See revision 160 for the corrected count. Review sub-second views individually. A longer look at an action can help the next cut.
- [Compare the entire delivered picture](../episodes/habakkuk/edits/breath/README.md#assemble-and-check-the-picture) against the graded source, including frames between captions. The 1,440 frames and 34 cues passed. A clean movie underneath transparent caption cards lets the editor turn every word off without covering a label.
- [Send a small screening copy](../docs/PREVIEW.md) with the final aspect ratio, tempo and sound. Making the 540 × 960 encode twice from HD and the house WAV gave the same 9,565,559 bytes on the production host. Keep the spoken performance at its original speed unless a listening test supports a change.
- [Carry the lessons forward](PILOT.md). Model reviewers helped choose between openings. The first audience measurements still have to come from the film that gets posted.

## 160 · Review the change the audience actually sees

The [stack audit](../research/audit/README.md) left both released films untouched. These are workflow changes for the next production.

- Joining two continuous passes across 19 clips missed an internal view change at frame 487. The [camera record](../episodes/habakkuk/edit/camera_cuts.json) puts it back on every retained edit. The minute contains **18 views, 17 picture cuts and 12 views in the 1.5–3 s range**. Watch the fast changes inside the second view, too.
- At frame 700 the test model appears with the answer. At 1084, a cost caption continues over a new picture for 17 frames. Check both sides in [the cut sheet](../docs/CUT_SHEET.md). Keep speech, caption and picture times separate.
- Some review tools accepted only a labelled master. They now distinguish the [full-picture and technical checks](../docs/CHECKED_PICTURE.md) and can examine the approved captions-only file. A 540 px copy is still a preview.
- A close fit on six marks sometimes missed the remaining building. Reserve independent [camera checks](../research/audit/CAMERAS.md) before fitting. Compare the [texture scale](../docs/MATERIAL_CHECK.md), [water response](../docs/WATER_FIT.md) and [exposure](../docs/LINEAR.md) before allocating another full-size sequence.
- A catalogue match could refer to an interview, a different transfer or the same file under another title. Check acquisition, date, rights, exact bytes and chosen interval. The [new review command](../docs/HISTORY.md) brings these decisions together before rendering and again at delivery.

Independent follow-up found three traps. Comparing words alone missed a lost percent sign or changed currency. The evidence check now retains those marks. The 58-second alternate needed the same two continuity annotations as the minute. And a shared caption could hide a change of claim between its two lines. The review now identifies each line and discloses words it cannot place. The camera study separately reports the initial errors and paired changes, since the number of landmarks changes how easy it is for every fit point to pass.

### Checks added after independent review

- Show every line and card over an [archival record](../docs/HISTORY.md#5-inspect-the-actual-master). The pilot’s five-frame caption lead at F180–184 matters even though the next picture fits that line. A claim match at the end of a cut can hide an implication on the first side.
- Compare the magnitude, sign, currency, percentage and measurement marks in captions. Check shared cards line by line and name any voice spans that could not be placed. A plausible timing offset for the wrong amount is still wrong.
- Connect [100 review intervals](../docs/RETENTION.md) to exact cuts and the reviewed performance. The midpoint picture can miss the most important moment in its interval. Listen to the voice and inspect the incoming and outgoing frames. Keep the report empty of metrics until the owner supplies measured data.
- A camera solve can be convincing only in the middle of the picture. Reserve additional landmarks near the edges and at another depth. Validate the live water surface before coupling and check wake size independently. Verify the configured backend and colour data in an exposure study. Numerical controls do not approve a rendered shot.
