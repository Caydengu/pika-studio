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

The pilot’s `episode.json` includes two independent fields. `editorial_labels` sets what appears and for how long. The optional `context_rules` maps an image kind to the exact words the viewer needs to see when that kind first appears. For example, `{"proposal":"The proposal","reconstruction":"Reconstruction"}` makes the first lake image carry “Reconstruction”. The same rule applies after a different kind of picture interrupts the sequence.

The label begins at the cut and remains for at least one second. In the pilot, hold “The proposal” across the measurement and through the final frame before the answer. When the roof appears, change to “Reconstruction” on that frame. At 66 pixels on the 1080-wide canvas, the shorter phrase leaves room for the moving wingtip. The gold rule ties it to the measurement. A label covered by a rule cannot spill onto a different kind of image. Ungoverned labels such as a place name can still have their own timing.

These rules validate editorial intent. Watch the actual encoded frame on a phone to judge attention, legibility and platform controls. The clean export omits every label and belongs in an editor, where the context can be restored.

## Keep an outcome on the right object

“The carrier was never built” used to continue for five frames over the collapsing lake structure. Both pictures illustrated the same story, but the sentence belongs to the proposal. Restrict it to the departing aircraft shot, `flight`. Hold a short gap after that cut before introducing the model’s ice. Only the model existed.

Keep a short question together when the whole thing fits on two lines. On the map, “What if you put / a runway here?” holds for 42 frames, so the viewer can follow the landing instead of reading the last two words as a separate cue. Check every line at the proxy and final widths. Test the small role labels over both the brightest sky and the darkest water. Their shadow now sits just under the lettering.
