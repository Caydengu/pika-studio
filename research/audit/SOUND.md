# Sound for a historical Short

**Keep the pilot’s continuous performance, editable stems and ear-led fixes.** Before buying another voice, give one independent listener the dry read with the picture hidden. Ask what was planned, what was tried and what survived. If the answers blur together, fix the explanation first. In this film, “nearly two thousand feet” belongs to a proposal. “Sixty feet” belongs to something that floated. The space between those numbers matters more than a target words-per-minute rate.

This audit uses the repository at `bfe6579`, the [released minute](../../episodes/habakkuk/edits/breath/README.md) and the tools added during this review. Provider and platform references checked 16 December 2026 UTC. I remeasured existing files locally. **No new recording, inference, renders, listening panel, audience data, upload, claim check or licensing transaction.** Earlier reviewers’ judgments below come from the production log. The proposed listening trials remain open.

## Reconstruct the timing before judging the voice

The selected take is [Jules, seed 309512](../../episodes/habakkuk/edits/breath/voice/take.json), 60.000 s of mono 24 kHz FLAC. The direction asks for a soft, spontaneous American read as if telling one friend an odd discovery, varying the pace and taking time over the number. The performance text says “pie-crete” and “Habakuk.” The captions restore the historical spellings. [Earlier voice notes](../../docs/VOICE.md) and [the hard-coded audition passages](../../studio/audition.py) describe other copy. A test against “Britain once planned…” cannot isolate the performance of “How far did Britain get…?”

| Existing cut | Clock at 24 fps | Display words / expanded units | Reading / reserved time | Caption coverage |
|---|---:|---:|---:|---:|
| Source edit | 1,368 f · 57.00 s | 139 / 145 | 54.68 / 2.32 s | 96.1% |
| Shorter read | 1,080 f · 45.00 s | 104 / 110 | 42.70 / 2.30 s | 93.6% |
| Photo and lake | 1,393 f · 58.04 s | 131 / 138 | 47.38 / 10.66 s | 93.0% |
| Final minute | 1,440 f · 60.00 s | 131 / 138 | 45.86 / 14.14 s | 89.6% |
| Greenwich | 384 f · 16.00 s | 34 / 37 | 12.80 / 3.20 s | 91.1% |

The [read budget](../../docs/READ_BUDGET.md) expands English as spoken. A configured 1999 gives three units, 2,000 and 60-foot each give two. The minute has 133 aligned performance tokens and 138 expanded units. The tool projects the reviewed [word times](../../episodes/habakkuk/edits/breath/voice/timings.json) through [25 source regions](../../episodes/habakkuk/edits/breath/voice/edits.json). All five projected clocks matched the saved mix clocks by hash. This projection measures gaps between aligned words. Breathing, music and location sound can occupy those gaps.

The final reserve includes 0.25 s before speech, 16 internal gaps of at least half a second totalling 12.92 s, and about 0.98 s after the last word. Calculations use unrounded times. The two longer photo edits share the same dry performance. Forty-seven more picture frames and phrase moves took some gaps across that threshold. The apparent increase from 175 to 181 expanded units per reading minute is an effect of classification. Repeating the calculation with a 0.25 s threshold counted 24 gaps in each cut and gave the same 193.37 units per minute for both. Playback speed stayed fixed.

The earlier release notes counted 17 views by joining two continuations across 19 source intervals. [The current pacing report](../../studio/pacing.py) also separates the two 59-frame views inside `pulp` at frame 487. That yields 18 distinct views and 17 picture cuts. Twelve views last 1.5–3 s. The shortest lasts 39 frames. Keep one second as a practical warning for a new subject. Give an unfamiliar document or a change of scale the time it needs.

**Before a take**, reserve real time for a witness, the question, the picture that answers it and the last image. A 20% placeholder leaves 48, 60 or 72 s over pictures of 60, 75 or 90 s. At provisional stress cases of 155 and 185 expanded units per reading minute these hold 124–148, 155–185 or 186–222 units. These are sensitivity checks from a tiny related sample, **never a target for delivery**. Names, clauses, acronyms, decimal points and emotional weight cost different amounts. Spell out ambiguous figures. Time the difficult passage and then the whole read. Include ordinary phrase rhythm in the read and count protected spaces once. Cut a redundant clause before borrowing the pause that lets the audience discover the answer.

### What actually creates suspense

- [The opening tool](../../docs/FIRST_LOOK.md) allows four source boundaries between one and twelve seconds on the final minute. Three bisect an aligned word. Frame 54 cuts through “aircraft,” 185 through “some” and 239 through “reach.” A continuous film can bridge these cuts naturally. For an isolated listen, `--through island` ends between complete lines at 121 in this cut and 118 in the earlier photo edit. Check the audio tail after encoding and compare like-for-like caption treatments.
- At frame 121 the convoy photograph arrives. The voice gives the picture half a second before “In.” The [revision record, entry 158](../../review/REVISIONS.md) reports three model reviewers preferring the revised opening, with a reservation about the pause after the year. That comparison changed multiple elements. It gives us a listening question, with no measured retention effect.
- The question about what floated finishes near frame 685.52. At 700 the picture and the spoken article “A” answer it, after 0.60 s without words. The question text clears at 689, leaving 11 frames free of type. “Sixty-foot” starts another 0.145 s into the new view. Preserve the order even if a new narrator takes longer.
- The line about surviving summer begins **two frames before** its image and caption at 980. The [hold rules](../../episodes/habakkuk/edits/breath/edit/holds.json) allow three. The final word ends near frame 1,416.56. Text clears at 1,426, leaving 14 frames of uninterrupted lake bed. Play the ending once in silence after the file stops and once across a loop, at identical gain.

## Audit event names against words and sounds

[Earlier research](../HUASHU.md) proposed comparing a chosen word occurrence with a picture event. Its old 1,308-frame examples do not describe this cut. The [current sync report](../../studio/sync_report.py) finds 35 moments combining 36 named events and 18 source boundaries. A clip boundary and a change of view can fall at different times. It shows a nearby onset and the strongest 5 ms Foley bin in the window from −125 to +175 ms. A bin can be ambience or a tail. The new [optional comparison](../../studio/read_budget.py) answers a narrower question about a specific word in a specified line.

```sh
python -m studio.read_budget --episode habakkuk@breath \
  --compare ice_break crack cracks --compare pykrete fibres pykrete \
  --compare name airfield Habakkuk --compare roof_top lake 60-foot \
  --compare steel bill steel --compare pipe end pipes --compare pipe end 'the#2'
```

| Mark | Frame / 48 kHz sample | Requested line and word | Onset minus mark | Nearby onset | Foley bin minus mark |
|---|---:|---|---:|---|---:|
| ice_break | 407 / 814000 | crack · cracks | +7 ms | cracks | +85 ms |
| pykrete | 526 / 1052000 | fibres · pykrete | −1,042 ms | The | +25 ms |
| name | 562 / 1124000 | airfield · Habakkuk | +68 ms | Habakuk | −30 ms |
| roof_top | 700 / 1400000 | lake · 60-foot | +145 ms | A | −100 ms |
| steel | 1,037 / 2074000 | bill · steel | **Absent** | keeping | −40 ms |
| pipe | 1,367 / 2734000 | end · pipes | +960 ms | found | +155 ms |

Use `#2` for the second occurrence **inside that line**. In `end` the second “the” is 1,450 ms after `pipe`. Unresolved repetitions, missing words and a second word inside a shared aligned token do not get guessed onsets. **Never snap the mix to these numbers.** Check what each mark actually controls.

- The first “pykrete” ends about 287 ms before its mark. [The level automation](../../episodes/habakkuk/edits/breath/episode.json#L389) still uses that mark to shape the transition to “The plan?”
- The [earlier study](../HUASHU.md) found “steel” 43 ms after its mark. The word has disappeared. [The estimate scene](../../episodes/habakkuk/edit/foley.py#L506-L521) keeps its paper movement and paired knocks 40 ms before and 42 ms after the mark.
- In the older cut the second “pipes” began 42 ms after its mark. Here `pipe` drives [the musical motif](../../episodes/habakkuk/edit/wire.py#L273-L279), including a note 668 ms later. [Underwater Foley](../../episodes/habakkuk/edit/foley.py#L539) begins from `dive`. The 960 ms word offset and the 155 ms energy maximum do not establish a misplaced pipe effect. Check whether the audience can discover the object before the narrator names it.

A more consequential test may be [the drag and knock at lines 389–390](../../episodes/habakkuk/edit/foley.py#L389-L390). The measuring graphic disappeared from the captions-only release, yet `draw` at 588 and `span` at 618 still drive those gestures, score and motif. Try removing just the drag and knock while holding picture, speech and score fixed. Ask whether the runway now feels larger, whether anyone misses an action, and whether the listener gets both the number and unit. Preserve the original if the gestures help.


## What the mix and the exports establish

All eleven [v2 hashes](../../episodes/habakkuk/edits/breath/SHA256SUMS) match the local release set. `Habakkuk-Final.mp4` begins `5a7c3e50a591`, the sound ZIP `201d590dcf69`, the printed WAV `1284bf04df0e`. The [null test](../../docs/NULL_TEST.md) with `--exact` found the same bytes in all five packaged WAVs as in the existing local build. Summing the four float stems against the 24-bit master left at most **1.2461 PCM steps** out of an allowed two, −136.56 dBFS at left sample 626,033. This checks the supplied print and package. A fresh render was outside this audit.

| File or stem | Stereo integrated LUFS | Approx. dBTP | Mean-channel LUFS |
|---|---:|---:|---:|
| Dialogue | −15.91 | −1.63 | −18.92 |
| Orchestral score | −29.00 | −11.66 | −33.12 |
| Wire motif | −32.79 | −14.55 | −37.05 |
| Foley | −29.34 | −10.14 | −32.89 |
| WAV master | −16.22 | −1.83 | −19.25 |
| Final and Final-clean, each decoded | −16.23 | −1.83 | −19.27 |
| Share, decoded | −16.27 | −1.43 | −19.30 |

Method for reproduction. Decode audio stream zero as stereo float32 with FFmpeg. Measure the declared 2,880,000 samples per channel at 48 kHz, excluding 512 trailing decoder samples on each AAC copy. Use `pyloudnorm.Meter` for stereo and (L+R)/2, and [the studio’s 4× peak estimator](../../studio/sound.py). Full cross-correlation of those mono signals with the WAV in 0–5, 27–32 and 55–60 s windows peaked at zero lag in every case. Minimum at-zero Pearson correlations were 0.999919 for the HD copies and 0.999248 for Share, rounded. This can catch a clock shift. It cannot tell you if a consonant is clear.

The existing [mixer](../../studio/sound.py) high-passes the voice at 68 Hz, levels it to −18.5 LUFS mono, then applies phrase rides before keying the backing tracks. The minute has 14 [breath adjustments](../../episodes/habakkuk/edits/breath/voice/breaths.json) and 112 stem gain points. Score and wire allow 6.5 dB of ducking, Foley 5. A shared gain curve and linked peak control preserve summability. The −15.4 LUFS bus target precedes limiting and trim. Reaching a louder number would be a poor reason to disturb the balance. [Verification](../../studio/verify.py) uses house tolerances.

**Next listening pass.** Fold each stem to mono. Apply a causal fourth-order Butterworth bandpass design at 250–6,500 Hz with SciPy SOS filtering across the full signal. Sum the filtered backing channels before taking power. For each half-open aligned word span rounded to the nearest sample, compare mean square dialogue with mean square backing using 10 log₁₀ of their ratio. A small value queues a listening check. This rough screen models neither speech intelligibility nor a phone speaker.

| Listen around | Dialogue over backing | First reversible trial if a listener misses it |
|---|---:|---|
| “from” at 10.54 s | −1.7 dB | Play the entire air-cover explanation. Try a short score dip first. |
| “nearly” at 24.89 s and “feet” at 26.08 s | +6.3 / +3.1 dB | Ask for the number, unit and whether the runway existed. Separate the graphic gesture test from a music dip. |
| “it” at 39.28 s | −1.3 dB | Check air in the duct. Foley alone measured −37.4 dBFS against −37.9 for dialogue in this band. |
| “divers” at 56.58 s | +19.2 dB | Check pronunciation first. [An earlier alternate](../../review/REVISIONS.md) sounded like “diverse” even with matching script and timing. |

The [G1, K4 and T8 listening notes](../../review/LISTENING.md) show why sound design sometimes beats gain. Both model listeners misidentified an isolated ice fracture. A 3.82 dB lower peak in the first 300 ms left the same abrupt attack. The team tried seven procedural variations, introduced spreading splits, gave the contact a wooden surface and let the narrator establish what cracks. The [Willow and Copper comparison](../../review/TEMPO.md) also favoured leaving time to read the question before following the plane. Picture, score and timing moved together. Treat both results as clues for a new controlled listen.

For the next story keep the [original score](../../episodes/habakkuk/edit/score.py), [wire](../../episodes/habakkuk/edit/wire.py) and [Foley](../../episodes/habakkuk/edit/foley.py) **as separate jobs**. Carry one motif across a change of place only if the idea survives the cut. Change distance, room and surface at the transition. Let a quiet question interrupt the score. Reserve a distinct sound for a consequential action. [The Kevin Ngo breakdown](../CRAFT.md) is useful for those changes of perspective. Copying a provider list will not reproduce them. [Greenwich](../../episodes/greenwich/episode.json) works with a much smaller assignment. Its dial stop at frame 205, sample 410,000, has its strongest local bin right at the mark. A film can run without a score.

### Captions with room for the evidence

The [34 spoken caption cues](../../episodes/habakkuk/edits/breath/edit/captions.json) reproduce the shipped SRT exactly, including text and millisecond boundaries. They cover 1,290 frames. The v2 picture report checked all 1,440 frames. Eight cues span a distinct view change. Cue 12 starts at 484, the voice says “They” at 486 and the macro view arrives at 487 inside that word. Eight words begin on the first side of this cut and five on the second. The fastest, “sailed beyond the reach,” runs from frame 212 up to 240, at 19.71 characters/s counting spaces and replacing a line break with one space. It reaches one frame into the map. Check this transition at phone size with sound off. Keep the large lower spoken captions. Leave the upper left clear.

[House checks](../../studio/titles.py) allow 28 characters/s and half a second. A stricter **comparison** is [Netflix’s US adult limit of 20 characters/s](https://partnerhelp.netflixstudios.com/hc/en-us/articles/217350977-English-USA-Timed-Text-Style-Guide) and [five-sixths of a second minimum](https://partnerhelp.netflixstudios.com/hc/en-us/articles/215758617-Timed-Text-Style-Guide-General-Requirements). YouTube has its own delivery rules. Two in-memory tests illustrate the tradeoff. Neither changed a saved caption or received a screen review.

- “A runway” has only 18 frames. Moving its start and the preceding card’s end from 584 to 582 gives it 20, leaving 36 for “Project Habakkuk.” All 27 text guards and five spoken holds still passed. It would start three frames before “A.” Try that small change before accelerating the words.
- In Greenwich, “She checked her watch” reaches 24 characters/s. Moving the break from 77 to 82 gives 19.38 and the next card 17.25. Five guards pass, but “at Greenwich” would appear about 0.23 s after “at” starts. Compare it muted and voiced. A better statistic alone is insufficient.

Preserve the spoken-only design on the master. Offer a separate accessible track where needed, identifying speakers and meaningful sounds such as an ice fracture or a dial stopping. Follow [W3C guidance](https://www.w3.org/WAI/WCAG22/Understanding/captions-prerecorded.html) and [YouTube’s plain UTF-8 SRT support](https://support.google.com/youtube/answer/2734698?hl=en). Test with captions on and off. A clean copy with selectable captions can avoid double text. Recheck the small screen after platform controls cover the bottom.


## Choose a performer with a test the audience would notice

**Prefer a directed human when testimony, grief, dialect or a hard name carries the story.** Get a release covering the agreed uses, edits, territories, clips and any isolated distribution. Keep archive witnesses in their own words. For factual narration the existing local take is a credible baseline to challenge. There is no comparable four-way listening evidence here.

1. Choose a passage with a question, date and scale reversal, then a second passage with proper names and a soft ending. Lock identical words and an authoritative pronunciation reference before hearing auditions. Keep each provider’s pronunciation controls separate from caption text. Give everyone the same intent. *You have just seen the plans. Tell one friend why they surprised you. Let the listener picture the long runway. Ask the question quietly. Let “sixty” change the size of the story. Finish “lake bed” as a discovery.*
2. Compare at most four candidates, including the baseline. Use the [level-matched listening tool](../../studio/listening.py) for the difficult words. Its target is −18 LUFS with a common reduction if peak headroom requires it. Randomize labels and listening order. Compare a full uninterrupted passage separately, finishing each thought. Listen dry, then with the same bed, on a phone in mono and on headphones. Test the muted captions independently. Familiar listeners can locate artifacts. Reserve the first unanswered comprehension questions for fresh listeners.
3. Log verbatim answers, which word was missed and whether a breath or effect distracted. Reject a changed fact, missing qualifier or wrong name even if the voice wins on preference. If the same misconception recurs across voices, rewrite the copy. If it appears only with a bed, change one sound. If two takes work equally well, keep the reproducible one. Recut to the chosen complete performance. No automatic stretch or word-by-word assembly.

| Option | Production decision and limits |
|---|---|
| **Local Qwen3 VoiceDesign** | Retain for new factual auditions. [Model card](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign) lists Apache 2.0. [Local procedure](../../docs/LOCAL_VOICE.md) pins revision, settings and hardware history. Use an original adult description, preserve selected audio and check the last sentence. At the [reported 12.5 Hz codec rate](https://arxiv.org/abs/2601.15621), 90 s represents about 1,125 codec frames against Jules’s 1,190 generation limit. That small nominal margin warrants checking truncation and allowing a longer dry read. Codec frames are only an estimate of generation budget. |
| **Human** | Ask for two directed continuous reads and pickups with surrounding sentences. Keep the unprocessed original, room tone and pronunciation notes. Arrange fees and edit rights separately. An actor can narrate how a witness described a scene without imitating that witness. |
| **ElevenLabs** | First external challenger for names and a changing emotional register. Use [an original designed voice](https://elevenlabs.io/docs/eleven-creative/voices/voice-design) or a documented authorized performer. [Library voice availability can change](https://elevenlabs.io/docs/help-center/product/voices/voice-library/what-is-a-notice-period). Test [v4 pronunciation controls](https://elevenlabs.io/docs/overview/capabilities/text-to-speech/best-practices) with verified slash-delimited IPA on just the troublesome word. v4 and v3 lack SSML breaks. [Seed reproducibility is best effort](https://elevenlabs.io/docs/api-reference/text-to-speech/convert). The local audition asks for compressed MP3. Request a permitted lossless format at source for production. |
| **OpenAI** | The existing WAV preview supports delivery instructions and voices such as Marin and Cedar. [Speech guidance](https://developers.openai.com/api/docs/guides/text-to-speech) requires clear AI voice disclosure. [Scheduled shutdown on 6 January 2027](https://developers.openai.com/api/docs/deprecations) covers `gpt-4o-mini-tts`, `tts-1` and `tts-1-hd`. The local client stops then. A new integration would need [Realtime](https://developers.openai.com/api/docs/guides/realtime) with `gpt-realtime-2.1-mini`, collecting ordered audio deltas, checking completion, usage and exact spoken words. A model-name substitution in the Speech request will fail. [Description-generated voices](https://developers.openai.com/api/docs/guides/custom-voices) currently work with GPT-Live only. Recording-based voices need consent. Do not imitate historical figures. |
| **Kokoro-82M** | [Apache-licensed small model](https://huggingface.co/hexgrad/Kokoro-82M) worth a scratch timing comparison if local compute is the bottleneck. A different voice changes phrase durations. Never conform the final captions to scratch timings. |

**Illustrative costs.** [ElevenAPI](https://elevenlabs.io/pricing/api) lists v4 at US$0.08 per 1,000 characters. The pilot’s 789-character phonetic text would be about $0.063 per pass on that simple basis. Sound effects and music list at $0.12 and $0.15 per minute respectively. [OpenAI’s Realtime mini audio output price](https://developers.openai.com/api/docs/pricing/) of $20 per million tokens and [roughly one output token per 50 ms](https://developers.openai.com/api/docs/guides/voice-latency-cost?voice-api=realtime) imply about $0.024, $0.030 and $0.036 for 60, 75 and 90 seconds of output audio alone. These examples omit input, other tokens, subscriptions, credit rules, retakes, voice fees and labour. Check live plan access and actual usage. No provider ranking follows from these different units.

### Preserve one authoritative speech clock

[Audition](../../studio/audition.py) defaults to a request preview. The explicit submission route handles fixed samples up to 30 seconds. Retain provider, model revision, text, pronunciation map, authority to use the voice, settings, original bytes, checksum and terms privately. [Take import](../../docs/START.md) carries the performance and words, with limited metadata. Use `--for-planning` for an overlong dry take. Listen before recording transcript review. Keep the dry alignment immutable. A replacement source requires new alignment. Moving only the pauses means projecting the same source clock again.

At 24 fps, 60, 75 and 90 seconds require 1,440, 1,800 and 2,160 frames. At 48 kHz that gives 2.88, 3.60 and 4.32 million samples per channel. [The mixing review tool](../../studio/mixroom.py#L178-L182) accepts that portrait HD clock up to 90 seconds inclusive. Include the last word’s decay and final hold inside it. Only the pilot minute was checked as a complete release here.

The [English aligner](../../docs/align.md) accepts 0.1–120 s, uses [LibriSpeech-trained wav2vec 2.0](https://docs.pytorch.org/audio/stable/generated/torchaudio.pipelines.WAV2VEC2_ASR_BASE_960H.html) with a local NumPy CTC path and roughly 20 ms acoustic steps. Its padded intervals can assign a time to an omitted word. In this minute only “the” at 9.64 s scored below 0.65, at 0.2986. Review it, every proper noun, number and splice with handles. The [pause planner](../../studio/pause_plan.py) normally seeks gaps of at least 225 ms, with explicit quiet joins for 95–225 ms gaps below that limit. Listen through the eight-millisecond fades for clipped final consonants or room jumps.

[Eleven’s timestamp endpoint](https://elevenlabs.io/docs/api-reference/text-to-speech/convert-with-timestamps) gives raw and normalized character timing. Its [forced aligner](https://elevenlabs.io/docs/api-reference/forced-alignment/create) takes uploaded audio and text. Use either as a second opinion on approved material. For repeated disputes about syllables, [Montreal Forced Aligner](https://montreal-forced-aligner.readthedocs.io/en/latest/user_guide/workflows/alignment.html) adds a pronunciation dictionary and phone boundaries. Keep all three outside the default path until a test shows a material improvement in corrected onsets or review effort.


## Keep archive audio distinct from reconstruction

Apply [AP’s accuracy principles](https://www.ap.org/about/news-values-and-principles/telling-the-story/) to actuality. Do not add a synchronous sound to documentary footage and imply the camera recorded it. Keep a witness’s context, pauses and voice intact. Document consent and restrictions using the [Oral History Association’s principles](https://oralhistory.org/oha-core-principles/). Follow the [Archival Producers Alliance transparency guidance](https://www.archivalproducersalliance.com/tool-kit-for-documentaries/transparency) when an invented action could be mistaken for evidence. Build the distinction into the spoken caption itself, for example “In this reconstruction…” before a realistic invented action. Credit the narrator, archive source and recreated sound in the description. Use [YouTube’s altered-content setting](https://support.google.com/youtube/answer/14328491?hl=en) for realistic AI-generated scenes.

The [archive clip tool](../../studio/archive_clip.py#L225) deliberately strips sound. For authorized location audio preserve the original separately, including repository and item, master or transfer, stream and channel, start time, in/out points, speed, transcript, rights, credits and any processing. Check whether the track belongs to the scene, a later compilation or a dub. [The 1897 Sutro film](https://www.loc.gov/item/00694313/) is an effective test. In [the transfer study](../SUTRO.md), a splash appears under a ladder at 15.42 s while another rider is still descending. A synchronized slide impact could falsely join those actions.

### Choose sounds that can survive distribution

- The [pilot bank](../../episodes/habakkuk/assets/sound/CREDITS.md) has 17 retained FLACs whose local hashes agree with the record. [VSCO 2 CE](https://github.com/sgossner/VSCO-2-CE) uses CC0. Prefer original composition, owned recordings and documented reusable samples. Check [Freesound](https://freesound.org/help/faq/) by item and [BBC effects](https://sound-effects.bbcrewind.co.uk/licensing) for commercial permissions. [Archive access](https://www.archives.gov/research/motion-pictures/permissions) alone confers no general clearance. Check rights to [both music and recording](https://www.copyright.gov/engage/musicians/).
- If a physical sound still fails, audition one replacement. [Eleven SFX](https://elevenlabs.io/docs/overview/capabilities/sound-effects) supports 0.1–30 s. Specify `eleven_text_to_sound_v3`, since v2 is scheduled for removal on 1 March 2027. Align the actual attack, check the decay for incidental music and verify the perceived source blind. [Stable Audio Open](https://huggingface.co/stabilityai/stable-audio-open-1.0) can produce stereo textures up to 47 s, but [registration and commercial terms](https://huggingface.co/stabilityai/stable-audio-open-1.0/blob/main/LICENSE.md) need review before adoption.
- Obtain the applicable rights **when generating**. [ElevenLabs](https://elevenlabs.io/docs/help-center/legal/can-i-publish-the-content-i-generate-on-the-platform) excludes free-plan and beta generations from commercial use. Check [API terms](https://elevenlabs.io/elevenapi-terms) and the [music terms, Exhibit A and §4.2](https://elevenlabs.io/music-terms). The plan determines synchronization rights. Making music available to others as a reusable library requires express written permission. Keep restricted sources out of public stem bundles or replace them before promising editable delivery.
- Under the [OpenAI API agreement §4.1](https://openai.com/policies/services-agreement/), the customer owns output as between the two parties to the extent permitted by law. [ChatGPT Voice Output](https://openai.com/policies/service-terms/) is restricted to noncommercial use and excludes standalone audio redistribution. Do not record a ChatGPT conversation to source the channel’s narration.
- **A Short longer than one minute with any active copyright claim, including a manual claim, is blocked worldwide until resolved.** Check the actual processed duration and claims on the intended upload, even with a licence. At 24 fps the boundary is between 1,440 and 1,441 frames. The [three-minute Shorts policy](https://support.google.com/youtube/answer/15424877?hl=en) describes track-dependent 30, 60 or 90 s limits for the Shorts music library. The separate [Studio Audio Library](https://support.google.com/youtube/answer/3376882?hl=en) requires description credits for Creative Commons tracks. Verify permissions at every duration, including distribution outside YouTube. The timing report always says `claims_checked: false`.

## Transfer test without adding shots

The [Cape Hatteras brief](../../examples/hatteras/brief.json) has 77 display words and 82 expanded units in seven planned views of 5, 7, 6, 8, 8, 6 and 4 s. These are long holds for this series. With a provisional 8.8 s reserve the 44 s plan leaves roughly 3–9 s after the estimated read. At 60, 75 and 90 s with proportional reserves, spare time grows to 16–22, 28–34 and 40–46 s. **Do not pad this script to 90.** Earn extra time with verified material or keep it shorter.

| Existing picture | Proposed sound test | What to ask afterward |
|---|---|---|
| 0–5 s · roller | One restrained movement and a reset within an identified reconstruction. Leave space after “five feet.” | Was five feet the whole trip or one step? |
| 5–18 s · stripe and distance | Drop the mechanism. Leave the two ocean clearances exposed against a restrained musical bed. | What shrank from 1,500 to 120 feet? |
| 18–34 s · tower and roof | Return the movement intermittently. Pause after “twenty-nine hundred feet.” Let the house arrive before explaining it. | Was 2,900 feet a route or a distance from the sea? Which building moved first? |
| 34–44 s · neighbours and evening | Resolve the motif under the reunited station. Give the November light a quiet ending without an invented synchronized beep. | What resumed in November? |

Check the [NPS chronology](https://www.nps.gov/caha/learn/historyculture/movingthelighthouse.htm), [ocean clearances](https://www.nps.gov/places/000/historic-cape-hatteras-lighthouse-site.htm) and [five-foot moves and resets](https://www.nps.gov/caha/learn/historyculture/themovefaqs.htm). [WRAL’s contemporary coverage](https://www.wral.com/archive/18477267/) is a lead for a genuine location recording. Its audio and rights need investigation. No sound from it was inspected or used.

**A second, text-only test exposed a local timing problem.** I kept the seven views unchanged and added the NPS FAQ to the basis for `steps` in memory. These were the changes to the reading.

| Line | Trial change |
|---|---|
| opening | “That lighthouse is moving. In this reconstruction, it stops about every five feet.” |
| lift | Append “After each short move, the hydraulic jacks had to retract and reset. Getting ready took more than a year. The trip itself took twenty-three days.” |
| path | “The tower traveled twenty-nine hundred feet.” |
| first | Append “The crew had moved it months before the tower.” |

Calling `read_budget.brief(doc, pause_seconds=12)` yielded 115 display words and 121 units, roughly 39–47 seconds of reading. This exceeds the current 44-second slot by about 7–15 seconds including pauses. A minute would leave 1–9 seconds. Yet the 38 units of `lift` alone need roughly 12–15 seconds at the two stress rates against an eight-second tower view. Try the reset explanation while the roller is in view or drop the preparation statistic. Rehearse the new line against the movement before extending the clock. The saved brief and shots are unchanged.

## Measure attention only after release

At `bfe6579` the captions-only picture passed its own check yet could not enter the retention and mixing tools that expected a different release receipt. [The current receipt reader](../../studio/checked_picture.py) now handles this delivery. I verified that the same final hash feeds 1,440 frames, 34 captions, seven full-or-section listening choices and 100 retention intervals. These are timing references only.

[Retention](../../docs/RETENTION.md) uses [100 elapsed-time intervals](https://developers.google.com/youtube/analytics/dimensions#elapsedVideoTimeRatio) of 0.60, 0.75 or 0.90 s respectively. The pilot’s 49th interval spans 28.8–29.4 s. Its midpoint still shows the runway, but it includes the lake cut, the answer caption and `roof_top`. `pipe` is in interval 95 and the noun in 97. Never assign an exit to a precise sound from one point.

Keep the exact upload hash, dates and traffic segment. Since March 2025 [raw Shorts views include starts and replays](https://support.google.com/youtube/answer/10059070?hl=en). Compare [stayed to watch, engaged views and duration among stayers](https://support.google.com/youtube/answer/12220281?hl=en) alongside the curve. [Audience watch ratios can exceed 100%](https://developers.google.com/youtube/analytics/metrics#audienceWatchRatio). [A spike may indicate confusion](https://support.google.com/youtube/answer/9314415?hl=en). Revisit the whole preceding phrase, ask a new listener what changed, then test one revision at a time.
