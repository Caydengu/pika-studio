# Read the cut before rendering every frame

[Open the picture board](https://github.com/Caydengu/pika-studio/releases/download/habakkuk-v1/Habakkuk-Board.html) from a local browser. It contains a listening copy and 114 small pictures. Everything except the original reference links works offline.

Choose **A** to see three samples per shot from the 540 × 960 rehearsal. Choose **B** to see the same instants from the 2160 × 3840 render. Both are reduced to a maximum of 360 × 640 on this page. A tap enlarges the preview. Check [fine detail separately](PREVIEW.md). These pictures come directly from Blender. For captions, graphics, the colour pass and continuous motion use the [finished film and notes](SCREENING.md).

## Follow the photograph

![The Brooklyn shot, the three camera frames and the sources used to interpret them](../review/plates/board.jpg)

1. Open **Evidence and interpretation** on shot 03. Read the sentence about the event, then open the two source records for the print. Only the central photograph records a 1942 departure. The camera above it, the page underneath and the light on it are ours.
2. Press **Play from here**. The first part of the line sits on the photograph. Listen to where the cut places the rest of the sentence. **Follow** moves the board as each shot starts. A row contains every complete line with a caption overlapping that shot. When a line spans several shots it appears on each.
3. Match the first picture in **Frame record**. Camera frame 4 is film frame 118. Camera frame 46 is film frame 160. A different illustration starts on 161. Shot 09 continues the runway move from camera frame 115.
4. Check another take with the source note still open. The order is exactly the order requested at export. An intact rehearsal will never fill in for a missing finish.

## Make a board

From the root after [setup](../README.md), make a **plan** for the rehearsal. Add `--render` to the first command when you want the 57 pictures. This invokes Blender. A checkout with no pictures can still export the lines, source notes and empty positions. The checked-in pilot already has a caption track.

```sh
python -m studio.takes --episode habakkuk@feature --scale 50 --samples 24 --bookends
python -m studio.board --episode habakkuk@feature --scale 50 --samples 24 \
  --out build/habakkuk/edits/feature/First-view.html
```

For the version in the collection, run the mix first. Use an unused output name. The second take uses the sample counts authored for each shot. Add `--compare-samples` for a different budget. Only the audio option requires a mix, FFmpeg and libmp3lame.

```sh
python -m studio --episode habakkuk@feature mix
python -m studio.board --episode habakkuk@feature --scale 50 --samples 24 \
  --compare-scale 200 --audio --out build/habakkuk/edits/feature/Board.html
```

The sound is a listening copy. Use [the sync report](SYNC.md) to measure a cue. For footage intended only for the film, check whether separate storyboard distribution is permitted. The exporter refuses archive records marked `film_only` because it creates a portable page with pictures.

## Find a hole

**Needs review** filters the selected take. A missing frame, an absent index, a changed PNG or projection, or an inconsistent frame folder gets an empty position. Check the recipe, frame manifest and local frame named on the row. An inconsistent recipe or index can leave the entire row empty. Stop concurrent writers, correct the underlying issue and regenerate the page. A set of three good pictures establishes three matches. [Inspect the complete take](FRAME_APPROVAL.md) before approving or releasing a film.

The [automated exercise](../tests/test_board.py) modifies a locator, removes a frame and overwrites a second image in a disposable folder. The other take stays intact. The test compares every input file before and after inspection. [The browser exercise](../tests/browser_board.py) switches takes with a hole in view, expands the source, listens, seeks and opens an enlarged picture without network access.

The idea of reviewing the line, action and state together came from [reading OpenMontage](../research/OPENMONTAGE.md). This implementation reads Pika's own camera indexes and evidence. It writes a single HTML document. It never creates or changes frame approvals.

### What happened on the real edit?

We fetched [the board revision](https://github.com/Caydengu/pika-studio/tree/c03c6a9401e53220728d6ceabb781d1c78d78741), unpacked its tracked sources and made an empty board. The 57 rehearsal positions were all missing, as expected. We then copied 234 files into a disposable render directory. The samples came from the same 19 shots shown in the download.

In the second take we deliberately removed the first visible photograph, substituted an earlier frame for the last shot of the wood pulp, and shifted a stored projection point on the runway. The filter returned **shots 03, 07 and 08**. All 57 rehearsal positions still matched. The altered take matched at 54 of 57 positions. No picture crossed from one take to the other. File checks found no differences in the production inputs or further edits to the test files. [The measurements](../review/benchmarks/board.json) record the affected film frames. Both sets of samples in the actual download are intact.

![A phone-width browser showing a deliberate gap for camera frame 4 in a disposable copy](../review/plates/board-gap.png)
