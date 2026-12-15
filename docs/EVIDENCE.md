# If the source changes

The steel estimate comes from a paragraph in a Canadian history. An editor correcting its page number should be able to find the sentence, read the caption, and check the drafting table on screen without commissioning new pictures.

```sh
python -m studio evidence
python -m studio evidence --source stacey
cp build/habakkuk/evidence.json build/habakkuk/before.json
python -m studio --variant wide evidence --against build/habakkuk/before.json
```

The first command makes a readable script with links and an index under `build/habakkuk/`. A source filter narrows the reading copy and terminal summary. The JSON always describes the entire cut. In the 57-second cut, `stacey` reaches the steel comparison on card 26 and the decision on card 29. The `nrc` entry reaches the decision on card 29. It also reaches the drawing on the desk through the shot’s own scale-up claim. Switch to `--episode habakkuk@short` and those same two lines now fall on cards 21 and 24. Check the evidence attached to a line as well as the adjacent pictures when moving it.

The last command demonstrates a change of camera instead of a correction. The alternate opening touches the review lists for Perutz and the Alberta Aviation Museum. It leaves the steel paragraph alone. For an actual correction, save the prior index, edit the locator in `source/claims.json` and run the last command without `--variant wide`. Read `evidence.changes.json` produced by that comparison. Both old and new targets are preserved, including for removed sources. Supply a separate snapshot as the baseline each time. A run without `--against` leaves any previous comparison file alone.

## How to read it

* The index hashes the actual script and edit file, source register and caption sheet. Card numbers start at one, matching SRT. Frames start at zero and the stop is exclusive. A card may overlap two shots for as little as one frame.
* Compare the ordered words before assigning ownership. Punctuation, apostrophes and thousands separators use the same rules as the phrase checks. A card crossing a sentence boundary belongs to both lines. Repeated words stay in their original positions.
* Each line carries all its claims. The review list deliberately includes the whole line. Inspect the original passage, voiced words, visible wording and the picture. A dependency is a reason to check something. It cannot establish whether a source is accurate, independent or sufficient.
* A change to a locator affects the release receipt. It leaves the frame recipes alone. Review, then conform again from the existing image cache. A changed duration, projection or shot input can require new pictures.
* A source change report compares reference records, named claims, linked lines, timed cards and overlapping shot descriptions for this episode. A change confined to a Blender material is outside its scope. Use the [release checks](DELIVERY.md) to catch changes to rendering inputs and encoded media.

The [pinned repository study](../research/OPEN_TOOLS.md) explains the design choices.


## Trace what the camera adds

An optional `pictures` object in `source/claims.json` links a shot directly to reported facts. It follows the shot even if it falls in silence or another line is on screen. Put unverified details and deliberate changes of scale in the accompanying `interpretation`. The pilot includes all the active and alternate shots. Only the shots in the selected edit appear in the reading copy.

```json
{
  "pictures": {
    "match": {
      "claims": ["model"],
      "interpretation": "The boat gives a sense of scale. The matching camera angle hides a large change in distance."
    }
  }
}
```

A source may lead to a shot through a spoken line, the picture notes or both. Keep sources that supply only a prop’s appearance separate from sources for reported speech. Changing a picture note updates the reading copy and final cut receipt. It leaves the render cache intact.
