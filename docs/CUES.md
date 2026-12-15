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

The example above catches three spills on the original cut. To reproduce in memory from the project root, use the R1 checkout and run the following.

```sh
python - <<'PY'
from studio.cuecheck import check_guards
from studio.project import Episode, read
from studio.titles import Cue

ep = Episode("habakkuk")
ep.data["caption_guards"] = {
    "Here's what actually floated": "lake",
    "Canadian lake ice": "lake",
    "pykrete": "pulp",
}
cues = [Cue(*row) for row in read(ep.home / "edit/captions.json")]
check_guards(ep, cues)
PY
```

| Phrase | R1 card | Unapproved frames |
| --- | --- | --- |
| Here's what actually floated | [595,634) | `match` [595,600), 5 frames of the proposed ship |
| Canadian lake ice | [711,747) | `cost` [744,747), 3 frames on the desk |
| pykrete | [433,471) | `long` [456,471), 15 frames on the proposed runway |

Retime or rebreak the card, or move the cut, then check reading speed and voice sync again. The guard checks shot IDs and timing. A reviewer still needs to verify the pictures and the claim.
