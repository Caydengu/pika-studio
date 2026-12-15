# Prepare a portrait cover

For this film, keep the ice face, the runway markings and open sea around both ends of the structure. A viewer should be able to tell it is a proposal at the same moment they see the image.

Open **Habakkuk-Cover.html** locally in a current browser, or make a new desk with the commands below. The selected camera and headline came from [two rounds of review](../review/COVER.md). The editor works offline with embedded Source Serif 4 and Source Sans 3. It never uploads a picture or stores a draft.

## Set the type

1. Write a short context line. For this cover, **Britain’s proposal** keeps a realistic image from passing for news footage.
2. Write a question over two lines. The [pilot settings](../episodes/habakkuk/art/cover.json) give “A carrier” and “made of ice?” one line each. Check the change in meaning if the first line is all a viewer reads.
3. Look at the small square and 4∶5 crops as well as the full portrait. They are stress tests, independent of a particular app view. Move the title away from the edge. Keep a space between the type and the ice.
4. Save the JPG and settings separately. **Load settings** can apply the lettering to another picture. **Reset type** restores the original design on the current picture. A settings file contains just text, position, size and the name of the type treatment.

Use the serif for a cover question and the sans for its context. The [Source Serif 4](../assets/fonts/source-serif/README.md) and [Source Sans 3](../assets/fonts/OFL.txt) licences travel in the HTML. The browser keeps the dimensions of the input image. Font rasterization, colour management and JPG encoding can vary across devices. Retain the exported JPG when you need the same bytes.

## Generate a desk

From the repository root, after [setup](../README.md), the small version needs no source picture.

```sh
python -m studio.cover --out build/desk.html
```

Choose a local 9∶16 PNG or JPG between 270 and 4320 pixels wide. To embed a checked print in the HTML, first [render the north view](STILLS.md#try-a-portrait-lens-on-the-completed-set). Keep `cover.png` and its matching `cover.json` together. Put the typography settings in another folder to avoid a name collision with that receipt.

```sh
python -m studio.cover --layout episodes/habakkuk/art/cover.json \
  --still build/cover.png --out build/portrait.html
```

Embedding requires a metadata-stripped, 16-bit [print](STILLS.md#prepare-the-print-for-sharing). The exporter checks its dimensions, chunk integrity and byte identity against its receipt. The browser rechecks the embedded SHA-256 before enabling export. A replacement picture chosen in the browser is labelled as a local picture. The file picker does not certify its origin.

## Read a warning

- **Size.** The guide is 1080 pixels wide. Headline size is a ceiling. The type scales down to fit each line until it reaches the 120-pixel minimum. Shorten the copy if it remains too long. The 74-pixel context size is fixed.
- **Spacing.** Text measurements include ascenders and descenders. Long lines, overlapping words and text beyond the portrait margins stop export. A square crop warning leaves the decision to the editor.
- **Contrast.** Before adding the shadow, the desk samples a 540 × 960 grid. It compares the linear-light luminance of the ink with the background under letter strokes with at least 220 of 255 opacity. For each sampled point it divides the higher luminance plus 0.05 by the lower plus 0.05. If at least 4% of a line samples below 3 to 1, try moving the type. This is an editing heuristic. Inspect small letters in the actual exported JPG.

## Test it

```sh
python -m pytest -q tests/test_cover.py
```

For the optional browser run, use the Python Playwright package and its Chromium browser or set `PIKA_CHROME` to a local Chrome executable. The proof was checked with Playwright 1.66.0. This check is separate from the standard test suite.

```sh
python -m pytest -q tests/browser_cover.py
```

The test changes the type, simulates a tight crop, checks bright and dark pictures, opens the mobile preview, downloads the JPG, restores settings and checks rejection of a changed print with networking disabled.

## Prepare for YouTube

YouTube describes [custom Shorts covers for a verified account](https://support.google.com/youtube/answer/72431?hl=en) in desktop Studio and recommends a 2160 × 3840 portrait image. It also describes [choosing an existing frame](https://support.google.com/youtube/answer/10343433?hl=en) in the YouTube app. Check which option the account shows. Keep text and the core promise consistent with the actual Short. The [thumbnail and title guide](https://support.google.com/youtube/answer/12340300?hl=en) is a useful check on accuracy and readability.
