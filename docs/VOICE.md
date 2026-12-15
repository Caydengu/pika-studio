# Voice and effects auditions

**Keep the local take for this edit.** The production source is [a locked, original synthetic performance](../episodes/habakkuk/voice/README.md). Its exact audio, phonetic script and edit timings already travel together. A fresh generation would need another pronunciation review, word alignment, caption pass and mix. The film can be rebuilt offline without any provider credentials.

The following observations come from listening to the [dry recording](../episodes/habakkuk/voice/take.flac). Times refer to the source, before editing silence.

| Source window | What to check against a challenger |
|---|---|
| 0–5 s | The reader gives the material reveal its own short phrase after a distinct pause. Judge whether the pause earns its time on a phone. |
| 21–30 s | The voice separates the explanation of wood pulp from the name of the material. Listen closely to the stresses in “pykrete” and “Habakkuk.” Compare with the pronunciation references in the recording notes. |
| 57.3–65.12 s | The reader stretches “eventually” in the line about the melting ice. Listen to the quiet before “Decades later” at 60.58 seconds. Check the transition again in the final mix. |

No external provider audio was generated or heard for this comparison. The optional OpenAI and ElevenLabs clients were tested with simulated responses only. The contrasts below are proposed tests based on published capabilities. All narrator directions describe a fictional adult. The effects are creative reconstructions. No historical speaker or archival sound recording is being presented.

[Direct a new voice locally](LOCAL_VOICE.md) with the same pinned model and a different written script. The optional program checks the model and tokenizer before loading them and keeps each new audition outside the source folder.

For a finished cut, [compare the performance with the other layers](MIXROOM.md) in the local sound desk. It plays the original stereo master and can isolate the voice at its level in the mix.

## Compare a few words without seeing the provider

In the Habakkuk trials, an alternate voice pronounced “divers” like “diverse.” The aligner matched all the words in its prompt. Check everyday words near a story's payoff along with names, numbers and specialist terms.

```sh
python -m studio.listening \
  --take Original episodes/habakkuk/voice \
  --word divers --word pykrete --word "Habakkuk=Habakuk,Habakuk's" --word Patricia \
  --draw lake --out build/listen.html
```

Add another `--take Other path/to/voice` before running to compare recordings. Each directory needs `take.flac`, `timings.json` and `take.json` with the performance text, sample rate and duration. The tool checks these against one another. If a transcript receipt exists, it also checks all three file hashes. The page takes up to four performances and twelve words. Use `--word 'ice#2'` for the second occurrence. Aliases affect the search only. Each named word has to be present in every take.

Open the HTML offline. The letter for a take stays the same between words. Use A through D to listen, Escape to stop and the arrow keys to move between words. The gold waveform marks the selected word. Record what you heard, then reveal the names. **Save notes before leaving.** The download includes the source hashes, exact excerpts in sample coordinates, ratings, number of complete plays and notes. It contains no sound. Treat the HTML as audio when sharing it. The take names are present in the file even while hidden in the interface.

The tool listens in mono with up to a second of context on either side. One fixed gain per take matches the integrated loudness of the full dry recordings. All takes use the same target, at most −18 LUFS, reduced together to leave at least 1.5 dB of true-peak headroom by the studio’s four-times oversampled estimate. A five-millisecond edge fade stays outside the word. No time stretch or compression is applied. The neighboring words may be truncated by the excerpt. Always listen through the full delivery in context, especially the breaths on either side of a splice.

For a new episode, [import its first uncut reading](START.md#bring-in-the-first-voice) before considering any new pause edits.

## Place a fresh take on an existing cut

In the [pilot's anchors](../episodes/habakkuk/voice/anchors.json), each row has a one-based word number, the exact dry token with its punctuation, and its desired start in seconds on the film clock. Count every row in the alignment, including any standalone punctuation. Choose a spoken word for the anchor. “Sixty-foot” has its own single entry. Use the same script review as the mixer before asking for a plan.

```sh
python -m studio transcript
python -m studio.pause_plan
```

The new suggestions go to `build/habakkuk/pause-plan/`. The original performance, edit and mix remain untouched. The planner keeps the leading room tone and the tail of the take. Across an existing pause it searches for two quiet places for the fades. For incoming pauses under 205 ms it can add space at the middle. With less than 65 ms available it leaves the phrase together or asks for a different anchor. The automatic planner leaves at least 225 ms for a new pause. If the difference is under 12 ms, it leaves the pause alone. These are adjustable editorial choices in [the planner](../studio/pause_plan.py).

The output directory contains three files.

- `report.json` records source hashes and the difference between each requested and resulting onset. A changed word or moved anchor deserves another listen.
- `edits.json` gives source in, source out and destination in, all in seconds. The mixer fades for eight milliseconds on each side of a cut. It does not resample the words to fit the interval.
- `breaths.json` suggests a gain reduction and taper inside some dry pauses. A sound between two words could be the end of an “s”, a breath or the start of the next word. Review each in isolation and again in the score. Delete individual moves that harm the performance.

An editor can keep a short breath decision across rebuilds with [touchups.json](../episodes/habakkuk/voice/touchups.json). Each row gives the one-based index of the left word, both adjacent tokens with punctuation, dry start and end seconds, gain in dB and fade length in seconds. The pilot trims a brief inhale after “planned” by 6.1 dB. It stays audible. A note replaces any suggested gain move for that pair without moving either word. Changed words, overlaps and invalid fades stop the preview. The mixer reads the approved `breaths.json` after review.

Compare the proposed files with the ones in `episodes/habakkuk/voice/`. For a new reading, copy the chosen edits and breath moves into that episode, then mix and inspect the [synchronization report](SYNC.md). Listen to the original passage and its edited counterpart at matched level before accepting an edit. Anchors are a record of direction and a way to regenerate a suggestion. Only the chosen edit and breath files control the final sound.

### Keep a close join on the right picture

In one reading, “Without cooling” began six frames before we saw the lake. Moving the start of the phrase to the first lake frame pushed the last syllable into the dive. Two stretches of clean room tone in the middle gave us the time back. Check a dry recording as well as the edited playback. A waveform alone cannot tell you whether the pause sounds natural.

For a gap from 95 ms up to but excluding 225 ms, set the new onset in `anchors.json` and give explicit cut points in `voice/joins.json`. Use this only after listening to the dry pause. Here is the first decision from that trial.

```json
[[114, "cooling,", "the", 53.4295, 53.7205]]
```

The index identifies the **right** word, counted from one. Supply the exact left and right tokens, then the dry time to cut out and the dry time to resume. The planner checks the neighbouring spoken tokens, at least 20 ms of handle on each word and at least 3 ms of space between the edited regions. It checks every sample between the two cuts plus 12 ms on both sides. An amplitude above 0.002 of full scale, about −54 dBFS, stops the proposal. Check the original eight-millisecond fades for missing consonants and noise changes. If speech is crowded, allow a longer shot or try another read.

## Which experiment is worth running?

1. **First test the hardest phrase.** Use the same names passage with an original, authorized adult ElevenLabs voice and the local take. The [speech quickstart](https://elevenlabs.io/docs/eleven-api/guides/cookbooks/text-to-speech) demonstrates `eleven_v4` with the [speech conversion API](https://elevenlabs.io/docs/api-reference/text-to-speech/convert). The [model catalog](https://elevenlabs.io/docs/overview/models/) describes its expressive control. The audition sends only the phrase and the model ID. It uses the selected voice's default delivery. Review the actual account's access before spending.
2. **Test individual effects only if the mix needs them.** Compare the existing synthesized ice crack, timber lap or submerged creak against a single generated effect. The [sound-generation endpoint](https://elevenlabs.io/docs/api-reference/text-to-sound-effects/convert) can default to v2. The [sound effects guide](https://elevenlabs.io/docs/overview/capabilities/sound-effects) lists v2 as deprecated with removal scheduled for March 1, 2027. The command explicitly chooses `eleven_text_to_sound_v3`, with no looping. Listen for an inappropriate musical tail, a late transient or an implausible change of space. Keep the original frame markers when comparing. Align the actual onset of the replacement sound to the picture.
3. **Treat the OpenAI speech example as time-limited.** The [Speech API reference](https://developers.openai.com/api/reference/resources/audio/subresources/speech/methods/create) and [speech guide](https://developers.openai.com/api/docs/guides/text-to-speech) document `gpt-4o-mini-tts`, built-in voices `marin` and `cedar`, and delivery instructions. The [deprecation schedule](https://developers.openai.com/api/docs/deprecations) lists January 6, 2027 for shutdown. This command blocks submissions starting on that date in UTC. OpenAI recommends `gpt-realtime-2.1-mini` through the Realtime API, which requires a different integration. This tool makes no automatic substitution. For a recurring channel, prioritize a voice with a stable, reproducible production path.

For a fair comparison, match perceived loudness, hide the provider name and play each take against the same music and picture. Ask a first-time listener what was proposed, what actually floated and what remained. Mark mispronunciations, distracting breaths and any line that forces the cut to wait. Keep the local version if the alternative offers no clear improvement. For the chosen full-length reading, record a continuous performance, [realign the words](align.md), review the timing manually, then update captions and sound cues together.

## Preview the exact requests offline

Run from the project root. Each command prints a single planned POST with fixed nonpersonal copy and a placeholder for any private voice ID. It does not look up credentials, write files or contact a service.

```bash
python -m studio.audition openai hook --voice marin
python -m studio.audition openai ending --voice cedar
python -m studio.audition eleven names
python -m studio.audition sfx crack
python -m studio.audition sfx roof
python -m studio.audition sfx dive
```

Speech accepts `hook`, `names` or `ending`. The text matches excerpts from the locked phonetic script. The three effects request 1.6, 3.0 and 3.5 seconds respectively. OpenAI requests WAV. ElevenLabs requests MP3 at 44.1 kHz and 128 kbps. Treat these as auditions. Re-encoding MP3 as WAV cannot restore lost quality.

## Explicit submission only

A real request may incur charges or consume credits. Check the current provider account, model access, rights, retention terms and budget first. Use the provider’s secret manager or a protected shell environment. Never paste credentials into command arguments, transcripts, receipts or source files.

| Target | Environment needed for a live request |
|---|---|
| `openai` | `OPENAI_API_KEY` |
| `eleven` | `ELEVENLABS_API_KEY` and `ELEVENLABS_VOICE_ID` for an authorized original synthetic voice |
| `sfx` | `ELEVENLABS_API_KEY` |

Only the operator who has authorized the cost should append both `--submit` and `--out PATH` to one reviewed command. PATH must be a **new directory** inside an existing private parent outside the film assets. The command sends one HTTPS request to the fixed provider host. Credentials are passed in headers. The ElevenLabs speech voice ID goes in the URL path. No voice samples, documents, source files, personal biographies or microphone audio are accepted. The software cannot verify a voice's provenance from its ID. Use a voice whose rights and origin you can document. Do not use cloned or impersonated speakers.

Redirects, retries and cross-provider fallback are disabled. A successful audition saves a separate preview and a receipt containing the public request, audio properties, UTC timestamp and SHA-256. The receipt omits secrets and the actual voice ID. Keep the approved voice identity and license evidence separately in private production records. On failure the destination may exist without a complete preview and receipt. A timeout or failed local validation can occur after a provider has processed a request. Check usage before trying again. Never use the same destination twice.

## Public-channel release check

Provider guidance checked December 14, 2026. Recheck on publication and whenever the generation plan changes.

- Give viewers a clear disclosure such as **“AI-generated narration. Visuals and sound effects are reconstructions.”** The [OpenAI speech guide](https://developers.openai.com/api/docs/guides/text-to-speech) requires clear disclosure for its TTS voices. Present it where a viewer will encounter it with the film.
- For OpenAI API output, check the applicable [Services Agreement](https://openai.com/policies/services-agreement/) and [Service Terms](https://openai.com/policies/service-terms/). The agreement addresses output ownership between the parties to the extent permitted by law. ChatGPT Voice Output has separate restrictions. Use the appropriate API rights for a public production and retain provenance.
- For ElevenLabs, verify the plan **at generation time** and confirm the specific voice and feature are cleared for your use. [Publishing guidance](https://help.elevenlabs.io/hc/en-us/articles/13313564601361-Can-I-publish-the-content-I-generate-on-the-platform), [terms](https://elevenlabs.io/terms-of-use) and [service-specific conditions](https://elevenlabs.io/service-specific-terms) distinguish noncommercial free-plan content from eligible paid-plan content. The guidance excludes beta services from commercial use and production, and describes attribution requirements for noncommercial sharing. For a monetized or sponsored channel, retain evidence of eligibility before choosing a take.
- Review the script, model, voice and effects separately. A provider's terms alone do not establish historical accuracy or clear unrelated third-party rights. A receipt confirms what came back from an audition. Editorial approval and publication clearance are separate decisions.

## Review a replacement performance

Read [the word timing guide](align.md) and listen through the dry take alongside its word timings. Check place names, years, breaths, late consonants and any words carried into a pause. Audition the cut again against the score. An aligner can assign times to the wrong words.

```sh
# Inspect the current recording. Read-only.
python -m studio transcript
# After listening and correcting the take, explicitly pin the changed files.
python -m studio transcript --record
python -m studio mix
```

The review receipt links the English display script and claim IDs, the performance prompt, its pronunciation exceptions, the dry FLAC and the alignment. The checker expands written numbers and compares every word in order. A single spoken name can have a phonetic spelling in the episode’s `transcript.pronunciations`. Timing rows refer to the prompt. For years read as a pair of numbers, use a list such as `"transcript": {"required": true, "years": [1936, 1940]}`. This allows “nineteen thirty-six” in the dry prompt while the caption says “1936”. A grouped quantity like “2,000” keeps its normal expansion. The aligner already knows the pilot’s 1942 and 1943 spellings. The receipt detects later changes. It cannot tell who listened or prove the recording says what was intended.

The `mix` map names each score or effect generator and sets its working level and ducking depth. Use `level_rides` for local changes. A row contains an event name or zero, a signed offset in seconds and a gain adjustment in decibels. The first and last values hold at the edges. Between them the fader moves linearly in decibels. Check how the master and the mono fold sound after moving a cut.

## Audition a return to the opening

The last line ends underwater. A short swell can bridge that shot and the opening aerial view on a loop. [The listening trial](../review/TEMPO.md#stay-underwater-or-come-up-for-air) favoured leaving the ordinary ending quiet. To try the return in a separate copy of the 45-second edit, use a new name.

```sh
python -m studio.remix --episode habakkuk@short --name surfacing \
  --layer tide --level -34.25 --duck 2.2
python -m studio --episode habakkuk@surfacing mix
```

The first command creates `episodes/habakkuk/edits/surfacing/`. It copies the voice, timings, captions and cut, verifies each file and adds a reference to [the parent layer](../episodes/habakkuk/edit/tide.py). The new audio lives in `build/habakkuk/edits/surfacing/audio/`. The 45-second mix stays where it was. To compare a different level, change the new edit's `mix.tide` pair, then mix again.

The same command accepts any new parent layer with the ordinary `render(sr, n, at)` function. Use trusted source modules. The copy step does not run the layer. Mixing runs it as local Python. Supply a target in LUFS before ducking and a maximum speech-triggered reduction in dB. Check the measured level after mixing. For very short sounds the loudness gate can exclude much of the track.

The sea effect has 0.69 seconds at the end and 0.48 at the start. It expects room between the first frame and `deck` and between `dive` and the last frame. Both file edges return to zero within 8 ms. Listen to the last line alone, the opening alone and a replay through the cut. Try a phone speaker as well as headphones.

Use the [WAV comparison](NULL_TEST.md) to check gain and timing after exporting your edit or rebuilding from the local recording.
