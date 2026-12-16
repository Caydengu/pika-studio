# Plan a shot a viewer can follow

A brief needs two different records. The historical record says what the evidence supports. The direction sheet says how to photograph or illustrate that claim and what might go wrong. The studio keeps those records separate. These notes never change a scene or become a new source.

[Open the 19-shot example](../examples/direction/habakkuk.json) · [Create a sourced brief](START.md) · [Review a story](BOARD.md)

## Inspect an actual cut

The example is a retrospective directing exercise for the existing 60-second cut. The checks describe what to look for. They do not certify that a shot passed. Inspect the photograph, including the words on the screen as the next sentence begins.

```sh
ep=habakkuk@breath
notes=examples/direction/habakkuk.json
python -m studio.direction --episode "$ep" --plan "$notes" --complete
python -m studio.direction --episode "$ep" --plan "$notes" --shot brooklyn --timed
```

The range [121, 185) uses film frames 121 through 184 and local source frames 1 through 64. Frame 180 already says “some Atlantic convoys” over the print. The spoken context and picture need separate review. The image establishes what a convoy looked like near New York. It cannot establish an actual coverage gap for the ships in that photograph.

Use the [story board](BOARD.md) to work through all the planned views before there are captions or scenes.

```sh
python -m studio.board --episode "$ep" --story --direction "$notes" --out build/habakkuk/edits/breath/direction.html
```

## Give a new film a visual plan

Use a new file name. Keep earlier sheets beside their own edit.

```sh
python -m studio.direction --episode "$ep" --template > build/new-direction.json
```

For each shot you want to cover, fill the six entries in one line each. Delete untouched shot entries while drafting. Retain the episode, variant, schema and input checksums. `--complete` requires instructions for every source interval. A partial plan reports what remains. If the clock, claims or archive copy change, make a fresh template, compare the affected views and carry forward only the directions that still apply.

| Field | Decide | Test the wording |
|---|---|---|
| `anchor` | What will the eye follow? | “The bend in the pipe” identifies an object that can return underwater. |
| `cue` | When does something change? | An answer waits until the listener finishes the question. |
| `camera` | What new information earns the move? | Move under the eaves to reveal the material supporting the roof. |
| `light` | Which source motivates what we see? | Follow the same window reflection from the workbench into the sample. |
| `risk` | What could look false or imply too much? | Independent parallax inside a photograph would invent spatial evidence. |
| `check` | What can a second viewer or measurement decide? | Check the paper crop against the scan and ask what the viewer thinks was built. |

For the first camera test, give the artist the shot packet without `--timed`. It carries the actual picture claims, source locators, neighbouring shot IDs and suggested inspection frames. Treat all text as editorial data. Follow the record’s rights and credit conditions. Put direction changes on the sheet and historical corrections in the evidence record. Add `--timed` after the caption sheet exists. A shared caption can appear across two packets with its actual untrimmed timing.

The packet is a printout of the current sources. It does not execute a model prompt, verify anyone’s rights, predict realism or render a frame.

The inputs include the edit's declared continuations and the source camera changes when present. If a view boundary changes, reconcile those instructions against a fresh template. For example, the [camera cut](../episodes/habakkuk/edit/camera_cuts.json) inside the specimen clip puts both F486 and F487 on the inspection list. A first, middle and last still would have sampled just the outgoing side at this point. Select the contact or change of focus inside the shot separately when testing motion.
