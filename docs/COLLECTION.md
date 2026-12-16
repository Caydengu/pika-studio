# Put a film collection in one folder

Open **Pika-Studio.html** beside the files you want to watch. In **This folder** mode the guide will play the adjacent MP4s, display the still previews and open documents by name. Enlarge a still by tapping it. Use Close or press Escape to return. To get a missing file or a larger version, select **GitHub** at the top. Research chapters always lead to the project repository.

The page carries the typography, written guide and small JPEGs. It needs no server, account or network to play local films. The actual films and large scene files remain separate. Keep them in the same folder as the HTML under their original file names. On a phone that restricts local HTML, open the MP4 directly.

## Rebuild the full guide

The [release plan](../episodes/habakkuk/art/collection.json) lists 98 files and the reading links. The guide itself is separate. Follow the [large file instructions](DELIVERY.md#large-ocean-shots-on-github) for the two split ZIPs first. Put the whole files together in `build/delivery`. The exporter computes the part hashes from the large files, so you do not need to keep a second copy in pieces.

```sh
python -m studio.collection episodes/habakkuk/art/collection.json build/delivery \
  --out build/delivery/Pika-Studio.html
python -m pytest -q tests/test_reading_paths.py
```

Use a new output path if you already have the HTML. This test checks local Markdown references, section names and download names against the plan. It works in a source archive with no Git history. A working link to a name is only a first check. Compare the actual bytes using the checksums below.

## Make an edition

The [small plan](../examples/collection.json) uses five files. Download the two captioned HD films, the Atlantic and Alongside PNGs, and the upload text into a new `build/selection` folder. After [setup](../README.md), run

```sh
python -m studio.collection examples/collection.json build/selection \
  --out build/selection/Films.html
```

Only explicitly named files appear. The exporter will refuse a missing source, a symbolic link, a repeated name or an existing destination. Keep private screeners, transcripts and unpublished sources out of any public plan. A small illustration from **each** selected picture and secondary film is embedded in the page.

To publish another episode, copy the JSON and edit it.

- **repository** and **tag** refer to the GitHub release. Each reading link uses the same tag so the linked text stays with that edition. If there is no release yet, use **This folder** until the tag and assets are available.
- **title**, **kicker** and **intro** are the opening copy. Use the **hero** filename for a landscape view with space around the subject. Give it a descriptive caption in **stills**, including the status of any reconstructed scene. Stills take a label and an image name.
- Put the featured film first in **films**. The first row’s display text is its running time. For each later row enter the title, MP4 name, a sentence, the time in seconds to sample a frame and its vertical position in percent. A position of 50 centers a portrait frame in the wide preview. In this film 21 keeps the little plane above the ice in view. Values run from 0 at the top to 100 at the bottom.
- **links** puts shortcuts directly below the first film. Choose unsplit files. **resources** takes a heading, repository path with optional anchor, and one sentence. **files** is the complete list, each with a group for searching. List a whole ZIP just once, even if its download is split. Use the default [part size](DELIVERY.md#large-ocean-shots-on-github) when preparing a release.

## Check the handoff

Every export reads the files locally and records their lengths and SHA-256 values. The page records the digests of the original ZIPs and any individual pieces. Optionally supply `--receipts FILE.json` to compare the release assets during export. That file is an object mapping the exact uploaded names, including numbered pieces, to their 64-character lowercase SHA-256 values. Use digests from the host. A wrong hash or missing entry stops the build. Extra remote assets are allowed for a smaller curated edition.

**Save checksums** writes a plain file for the whole selection, including groups hidden by search. In **This folder** mode it lists the whole ZIPs. **GitHub** mode lists the numbered pieces. From a download directory run `sha256sum -c RELEASE.sha256` before joining the pieces. For a complete local set use `sha256sum -c LOCAL.sha256`. On macOS use `shasum -a 256 -c` with the appropriate file. If you have a single download, reveal its digest with the **SHA-256** button and compare that one file.

The index does not upload anything or test file integrity on playback. File names alone cannot establish that a video is the approved cut. Keep the [movie verification reports](DELIVERY.md) and screen the final versions. Use the [offline review programme](SCREENING.md) to read the source material while watching.

## Check the software

```sh
python -m pytest -q tests/test_collection.py
# Optional, with Playwright and a Chrome build supporting H.264
PIKA_CHROME=/path/to/chrome python -m pytest -q tests/browser_collection.py
```
