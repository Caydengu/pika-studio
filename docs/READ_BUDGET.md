# Does the story have time to land?

Give the viewer time to inspect the evidence, guess the answer and hear the final noun. For the ice carrier, the question ends about 0.60 seconds before the lake appears. For a different film that space might belong to a witness or a silent demonstration. Protect it before deciding how many more lines will fit.

## Before recording

Use an existing [story brief](START.md) or a new episode without a take. These commands read local files and print JSON. They create no episode, audio or approval.

```sh
python -m studio.read_budget --brief examples/hatteras/brief.json
python -m studio.read_budget --brief examples/hatteras/brief.json --read-seconds 35 --pause-seconds 6
```

The [Cape Hatteras draft](../examples/hatteras/brief.json) has 77 displayed words and 82 expanded English units in 44 seconds. In the second example a timed 35-second reading and six seconds reserved for the picture leave three seconds. Both numbers are illustrative. With only `--pause-seconds 14`, the estimated read could finish four seconds early or two seconds late. The tool flags that only the faster part of the range fits. Time a real reading of the hard passage before expanding the story.

Use `--read-seconds` for an estimate including ordinary speech rhythm, excluding the time separately reserved with `--pause-seconds`. Include the opening, intended breaks and final hold once. If a stopwatch reading already includes all planned space, use that reading with `--pause-seconds 0`. This changes the denominator for pace comparisons. The two options can be supplied independently, only before a take.

With an in-memory brief, call `studio.read_budget.brief(doc, read_seconds=35, pause_seconds=6)` where `doc` is the original dictionary for [studio.start](../studio/start.py). Both time estimates are optional. The helper validates the outline, leaves the dictionary untouched and returns the same JSON-compatible structure as the CLI. It does not inspect source media. A requested word comparison reports `needs_alignment`.

### What counts as a unit?

The report uses the same year and pronunciation rules as the [reading draft](../studio/start.py), together with the word expansion in the [English aligner](../studio/align.py). For example, a configured `1999` becomes three units (“nineteen ninety nine”), `2,000` becomes two and `60-foot` becomes two. The pilot spelling `pie-crete` also contributes two. Standalone punctuation contributes none. The same display spelling can take different times to say. Resolve abbreviations, fractions, decimals and signs in the performance script and review numerical claims by ear. The warning catches only some ambiguous forms.

**155 and 185 units per reading minute are provisional stress cases.** The range brackets the approximate rates in the five local edit clocks below. Those clocks include two uses of one recording. They give a rough scale for this studio, with no claim about audience preferences or a platform target. English units measure neither syllables nor familiar words per minute.

Without a supplied reading, divide the unit count by each rate and multiply by 60. The report calculates time left from these unrounded values, then rounds both estimated intervals outward to whole seconds. For example, the [four-second brief](../examples/first/brief.json) leaves 3.2 seconds to read eight units. The slower case takes about 3.1 seconds, so even though the reported range is 2–4 seconds, the time left is 0–1 seconds.

Without an explicit pause estimate, a draft reserves one fifth of **each** slot. This is a starting assumption for planning. Its value falls between the pauses in the tighter pilot and the final minute. Try a second estimate based on the actual reveal.

| Draft length | Assumed reserve | Left for reading | Capacity at the two stress rates |
|---|---:|---:|---:|
| 60 s | 12 s | 48 s | 124–148 units |
| 75 s | 15 s | 60 s | 155–185 units |
| 90 s | 18 s | 72 s | 186–222 units |

These are arithmetic scenarios. For Hatteras, the first one leaves 16–22 seconds outside the estimated read and the reserved 12 seconds. Keep a shorter cut if the story already answers its question.

## After recording

```sh
python -m studio.read_budget --episode habakkuk@breath
python -m studio.read_budget --episode greenwich
```

In Python, call `studio.read_budget.report(ep)` with a [studio.project.Episode](../studio/project.py). The optional keyword arguments are `read_seconds`, `pause_seconds` and `compare`. The CLI also accepts `--variant` for an episode that defines variants.

With a reviewed take, the report validates the [transcript receipt](VOICE.md), then projects the dry word times through the current pause edits in memory. A partial or stale take stops the report. The report ignores generated word exports. The audio and edit hashes identify the inputs. The `words_sha256` fingerprint can be compared with [the hold check](../studio/holds.py) on the same edit. The report does not verify the movie or mix.

Count all time before the first word, between adjacent words at least 0.50 seconds apart, and after the final word. All shorter gaps stay inside the reading. The half-second boundary is a counting convention, separate from a creative decision about a breath or a cut. These are intervals on an estimated word clock. They can contain inhalations, music, effects or unassigned picture time. `after_voice_region_seconds` identifies picture time beyond the last placed recording region. An overlong take includes its full tail in the budget and reports the overrun separately.

| Clock | Display words | Units | Reading | Head, longer gaps and tail | Units per reading minute¹ |
|---|---:|---:|---:|---:|---:|
| [Final minute](../episodes/habakkuk/edits/breath/README.md) | 131 | 138 | 45.86 s | 14.14 s | 181 |
| [Photo and lake](../episodes/habakkuk/edits/feature/episode.json) | 131 | 138 | 47.38 s | 10.66 s | 175 |
| [45-second read](../episodes/habakkuk/edits/short/episode.json) | 104 | 110 | 42.70 s | 2.30 s | 155 |
| [Source edit](../episodes/habakkuk/episode.json) | 139 | 145 | 54.68 s | 2.32 s | 160 |
| [Greenwich](../episodes/greenwich/episode.json) | 34 | 37 | 12.80 s | 3.20 s | 174 |

¹ Rounded up as in `required_units_per_minute`. Figures use unrounded times internally. The 58.04- and 60-second films share the dry performance. Some gaps cross the half-second threshold after the recut. The calculated reading rate changes even though the playback rate stays fixed.

## Find a line that needs room

An entire read can fit while a dense explanation overruns its picture. Use `lines` in script order. Each entry keeps the line `id`, its `claims`, the associated `references` by ID, and counts for `display_words` and `spoken_units`. Those IDs describe the declared evidence. They provide no judgment on the historical claim. Decide which pictures to compare yourself. The Hatteras draft has eight narration lines and seven views.

| Line mode | Time fields and meaning |
|---|---|
| `estimate` | `estimate_seconds` gives the two rough stress cases, rounded outward. The Hatteras `site` line takes 14 units, about 4–6 s. A stopwatch estimate for the whole script supplies no line timings. Avoid summing the rounded intervals. |
| `aligned` | `start_seconds` and `end_seconds` run from the first projected word through the last. The pilot’s `lake` spans about 27.08–32.27 s, including the pause before the answer. The stored decimals preserve the alignment, whose real precision is coarser. |
| `shared_token` | A line boundary bisects one performance token. No separate time is available for that boundary. |
| `no_speech` | A punctuation-only line has zero units and no interval. |

## Check the actual noun at a sound cue

An event name can survive a rewrite. In the final minute, `steel` still marks a sound but the narrator never says “steel.” Compare a named event with an explicit [narration line](../episodes/habakkuk/edits/breath/episode.json) and one displayed word. The comparison normalizes case, ordinary punctuation and pronunciations, matching the entire token. For numbers, keep the displayed magnitude and any attached sign, currency or unit. A reference to the year `1942` cannot be found by asking for `$1942`. Thousands separators can vary. These checks compare text and cannot certify spoken accuracy. Use `#2` for the second occurrence **within that line**.

```sh
python -m studio.read_budget --episode habakkuk@breath \
  --compare steel bill steel --compare pipe end pipes \
  --compare pykrete fibres pykrete --compare pipe end 'the#2'
```

| Event | Requested word | Result |
|---|---|---|
| `steel` at frame 1,037 | steel, in `bill` | Missing. No estimate is substituted. |
| `pipe` at frame 1,367 | pipes, in `end` | The spoken word starts 960 ms later. |
| `pykrete` at frame 526 | pykrete, in `fibres` | The word starts about 1,042 ms earlier. |
| `pipe` at frame 1,367 | second the, in `end` | The word starts 1,450 ms later. |

In Python, supply `compare=[("pipe", "end", "pipes")]`. Each `comparisons` entry reports the signed offset in milliseconds, word onset minus event time, when a unique match exists. Timing has the precision of the reviewed alignment. The event has an exact frame and sample. The tool reports missing events, lines, words, ambiguous repeats, missing alignment and a second word sharing one aligned token without inventing an onset. Check the [actual effects against the picture](SYNC.md). A lead can be intentional. These diagnostics never shift a cue or decide whether a mix works.

## Choose a safe stopping point for a listen

On an aligned take, `continued_word` appears on a view that starts inside a performance token. The edit can intentionally carry speech across the picture cut. An excerpt ending there could lose the last syllable. In the [opening comparison](FIRST_LOOK.md) only the stop before `brooklyn` at frame 121 of the minute lies between complete narration lines. Stopping before `island`, `convoy` or `gap` would divide “aircraft,” “some” or “reach.” Inspect the end of the line and listen to the excerpt even when no word straddles the cut.

## Read the result

- **Current and candidates.** `current` uses the declared picture clock. `candidates` compares 60, 75 and 90 seconds, keeping the measured or explicitly supplied reserve fixed. `reading_seconds` is an interval with identical endpoints for an aligned or supplied reading. Signed `room_seconds` subtracts the reading and reserve from the slot. A negative value means more time is needed. `capacity_units` rounds available seconds times the two rates divided by 60 down to whole units. If no reading time remains, the required rate is null.
- **Shots.** Times refer to actual or planned views, with zero-based start and exclusive end frames. [Pacing](../studio/pacing.py) groups continuations and splits declared internal cuts. The minute has 19 source intervals and 18 distinct views. `word_starts` counts each aligned token in the view where it starts. Boundaries use the four-decimal precision of the projected word clock. “They” starts on frame 486 and continues across the cut at 487 inside `pulp`. Its two views contain eight and five starts. The 133 tokens of the final minute expand to 138 units. Briefs have no timed speech. Check the [caption rules](CUES.md) separately.
- **Warnings.** Check a read that would overrun, exceeds the quick stress case or contains ambiguous numbers. A clear report can still hide one rushed name, a clipped consonant or an awkward hold. Try a shorter line, an earlier setup or more time. The report never changes speed or edits.
- **Rights.** `claims_checked` is always false. At 24 fps, frame count 1,440 is exactly one minute and 1,441 is over it. [YouTube says an active copyright claim of any kind](https://support.google.com/youtube/answer/15424877?hl=en), including a manual claim, blocks a Short longer than one minute worldwide until resolved. Check permissions for every sound, music cue and archive excerpt at every duration. Confirm the processed duration and actual claims on the intended upload before publication. Permission to use sound in a film can differ from permission to distribute stems.

See the [sound audit](../research/audit/SOUND.md) for the pilot measurements, listening questions and the seven-view Hatteras timing exercise.
