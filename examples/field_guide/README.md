# What actually floated?

A 16-page director’s notebook for Project Habakkuk. Its pictures come from the film, the studio stills and the original convoy scan. The waveform on page 12 uses the mix’s dialogue stem. Select the cover to open the contents and the page number to return. The links under the pictures lead to the evidence, scene studies or the tools used to make the cut.

## Use it in a first screening

1. Keep the notebook closed for the first viewing. The title and the picture pairs give away a lot.
2. Ask the viewer to tell the story. Write down their first description of the roof and the last thing they remember seeing.
3. Compare the cut at the beginning of page 8 with the gap on page 12. Check where the listener thinks the answer began.
4. Give the editor one change to try. [The two-hook comparison](../../docs/FIRST_LOOK.md) and [the editable timeline](../../docs/TIMELINE.md) make small timing changes inexpensive.

## Print another copy

From the repository after [setup](../../README.md#inspect-a-story-before-rendering-it), collect these seven files in a single folder. Keep the names unchanged.

* `Habakkuk.mp4`, the captioned 1,393-frame portrait movie.
* `Habakkuk-feature-sound.zip`, the sound package with the aligned stereo dialogue.
* The five PNG stills `Habakkuk-North`, `Habakkuk-Atlantic`, `Habakkuk-Alongside`, `Habakkuk-Handover` and `Habakkuk-Ripple`.

The original print and the two font families are in the checkout. The optional typesetting tools run separately from the render environment. Run with Python 3.12. Give each build a new output path.

```sh
uv run --no-sync --with reportlab==5.1.3 --with fonttools==4.69.1 --with pypdf==7.4.0 \
    python examples/field_guide/guide.py build/delivery build/Field-Notes.pdf
uv run --no-sync --with reportlab==5.1.3 --with fonttools==4.69.1 --with pypdf==7.4.0 \
    python examples/field_guide/check.py build/Field-Notes.pdf
pdftoppm -png -scale-to 1200 build/Field-Notes.pdf build/field
```

The released edition checks all eight media hashes in `edition.json`, including the scan. Use `--proof` while the film is still being made. This bypasses the edition list, marks the cover as a preview and keeps the source check for the historical picture. The frame selections and timing text apply to the specific 58.04-second edit. When adapting the notebook for another film, change the page copy and frame selections together. Never use the preview switch to pass off a different edit as the released one.

The check reads the printed text and inspects all destinations, including the repository paths and headings. It does not test the availability of external sites or measure visual quality. Render every page for inspection. Look at the crack in the ordinary ice, the first frame of the lake, both pipe openings and the gap on the waveform. Compare those details against the movie at normal playback speed.

## What changed in review

A first reader spotted that the frame selected to show a fracture came just before it happened. Ten frames later the crack is visible. The next pass moved the roof example to the cut itself, labelled the carrier illustration on the cover, replaced four small samples with two large pipe views and removed a leading question about the underwater sound. The cover now makes sense even if it travels without its caption.
