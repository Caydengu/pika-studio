# Keep a caption on the right picture

Use `caption_guards` in `episode.json` when a shot change would change the meaning of a claim. Choose the shortest distinctive phrase and list only pictures that can carry it. The field is optional.

```json
{
  "caption_guards": {
    "Here's what actually floated": "lake",
    "Canadian lake ice": "lake",
    "pykrete": "pulp",
    "an aircraft carrier": ["threshold", "island", "establish", "flyover"]
  }
}
```

- A phrase must occur exactly once across the displayed words. It can cross a line break or consecutive caption cards. If it repeats, include enough surrounding words to distinguish the instance.
- Matching ignores case, straight or curly internal apostrophes, and thousands separators. Hyphens separate words. Accents matter. Use the displayed number, e.g. `2000` for `2,000`.
- Each matched card must stay entirely on approved shots. Frames are zero-based and the end is exclusive. Blank time between cards is free. A single visible frame outside the list fails.
- For a replacement shot in an alternate edit, explicitly include its ID after reviewing the picture. In the example, `wide` replaces `threshold` and `island` with `establish` and `flyover`. Unknown IDs fail even if another ID covers the card. Run the check for each edit.

## Habakkuk R1

From the current checkout, load the first cut’s shot ranges and captions from Git. This keeps the current guard checker and leaves the working tree untouched. The full history needs to include commit `d5dfb03`. The expected output lists the three overlaps below.

```sh
python - <<'PY'
import json, subprocess
from types import SimpleNamespace
from studio.cuecheck import check_guards
from studio.titles import Cue

def old(file):
    return json.loads(subprocess.check_output(
        ["git", "show", "d5dfb03:episodes/habakkuk/" + file]))

shots = [SimpleNamespace(**item) for item in old("episode.json")["shots"]]
rules = {
    "Here's what actually floated": "lake",
    "Canadian lake ice": "lake",
    "pykrete": "pulp",
}
cues = [Cue(*row) for row in old("edit/captions.json")]
try:
    check_guards(SimpleNamespace(shots=shots, data={"caption_guards": rules}), cues)
except ValueError as problem:
    print(problem)
else:
    raise AssertionError("Expected the three historic overlaps")
PY
```

| Phrase | R1 card | Unapproved frames |
| --- | --- | --- |
| Here's what actually floated | [595,634) | `match` [595,600), 5 frames of the proposed ship |
| Canadian lake ice | [711,747) | `cost` [744,747), 3 frames on the desk |
| pykrete | [433,471) | `long` [456,471), 15 frames on the proposed runway |

Retime or rebreak the card, or move the cut, then check reading speed and voice sync again. The guard checks shot IDs and timing. A reviewer still needs to verify the pictures and the claim.

## Mark the first image of a reconstruction

The pilot’s `episode.json` includes two independent fields. `editorial_labels` sets what appears and for how long. The optional `context_rules` maps an image kind to the exact words the viewer needs to see when that kind first appears. For example, `{"proposal":"Proposal in 3D","reconstruction":"Reconstruction"}` makes the first lake image carry “Reconstruction”. The same rule applies after a different kind of picture interrupts the sequence.

The label begins at the cut and remains for at least one second. In the pilot, hold “Proposal in 3D” across the measurement and through the final frame before the answer. When the roof appears, change to “Reconstruction” on that frame. At 66 pixels on the 1080-wide canvas, the shorter phrase leaves room for the moving wingtip. The gold rule ties it to the measurement. A label covered by a rule cannot spill onto a different kind of image. Ungoverned labels such as a place name can still have their own timing.

These rules validate editorial intent. Watch the actual encoded frame on a phone to judge attention, legibility and platform controls. The clean export omits every label and belongs in an editor, where the context can be restored.

## Keep an outcome on the right object

“The carrier was never built” used to continue for five frames over the collapsing lake structure. Both pictures illustrated the same story, but the sentence belongs to the proposal. Restrict it to the departing aircraft shot, `flight`. Hold a short gap after that cut before introducing the model’s ice. Only the model existed.

Keep a short question together when the whole thing fits on two lines. On the map, “What if you put / a runway here?” holds for 42 frames, so the viewer can follow the landing instead of reading the last two words as a separate cue. Check every line at the proxy and final widths. Test the small role labels over both the brightest sky and the darkest water. Their shadow now sits just under the lettering.

## Keep the answer behind the cut

A viewer in the first lake screening could see the rowboat while the narrator was still asking the question. Checking the caption against a list of permitted shots caught several earlier mistakes, but those checks did not listen for the end of the question. When the timing of a reveal matters, add an optional `edit/holds.json` to **that edit**.

```json
[
  {
    "before": "What actually floated?",
    "shot": "match",
    "answer": "A 60-foot test model",
    "min_frames": 8,
    "max_frames": 18,
    "tolerance_frames": 2
  },
  {
    "before": "on the lake bed",
    "min_frames": 12,
    "max_frames": 24
  }
]
```

The first row protects three moments. The final sound of “floated” must land 8–18 frames before the first frame of the roof. The “60-foot” card must appear on that cut or up to two frames after it. The spoken answer can start up to two frames on either side. At 24 frames per second, eight frames are a third of a second. The second row measures from the last word to the end of the film, so the viewer can examine the pipes.

Choose these ranges by watching a rehearsal. A joke, a troubling photograph and a closing credit may warrant quite different waits. The application imposes no default speech rate or hold length.

After a mix, run `python -m studio.holds --episode NAME` with the episode or edit name. The reader does four things.

1. Checks the current stereo master and reproduces the word clock in a scratch directory from the original performance and its edit points.
2. Finds the phrases once each in the performance and in the display script. The English matching rules understand quantities such as “60-foot”, common hyphens and declared pronunciations. Choose a longer phrase if the same words recur.
3. Requires the two phrases to be adjacent in the narration. The previous card must clear by the change of picture. There is a separate check against an answer card that appears even one frame early. A final hold must follow the last words. List checks in time order.
4. Prints measured endpoints in frames, with fractions for speech. A master built with this file includes the same report in its review ZIP. Changing the timing directions during a build invalidates it.

Listen with the picture. These checks rely on aligned speech estimates. They cannot tell whether the composition reveals the answer earlier within a shot, whether the name sounds right or whether the pause feels natural.

For example, the [two overflights](../review/TEMPO.md#when-should-the-plane-enter) differ by less than half a second. In the chosen cut “The plan?” finishes 3.56 frames before the aircraft appears. Its printed question clears on the cut, the name appears immediately and the spoken answer starts six frames later. In the other version the aircraft appears 2.44 frames before the question ends. The first rule in [the photo edit](../episodes/habakkuk/edits/feature/edit/holds.json) checks that handoff. The [regression test](../tests/test_holds.py) rebuilds the word positions from the recording and reintroduces the early cut.
