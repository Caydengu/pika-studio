# Show the film with its sources

Open the downloaded `-film.html` in a browser. It contains the captioned short, the transcript and a filmstrip. Click **On screen** to see what the artists imagined, then compare it with the historical record below. Each number opens a short note about where to look in a source. Opening the original source requires an internet connection. The list follows the claims attached to the visible shots and spoken lines. An [archive record](ARCHIVE.md) adds the image credit to the programme only if the edit includes that shot.

- Click a frame or arrow to pause at the start of that shot.
- Click a transcript line to see the first caption that carries it. Two lines can share a caption. Both lines light up while that caption is on screen.
- On a phone, choose **View frame** after a jump and **Back to notes** to return to the selected line. Without the MP4 you will see a representative still from the shot.
- **Save film** writes the captioned MP4 without a transcode. **About this copy** gives the frame count, dimensions, running time and SHA-256 digest.

The smaller `-notes.html` works with the same MP4 and has the same notes. It checks the local file's size and SHA-256 before playback. A second export of the same edit can have different bytes. Use the MP4 listed in the page. If a chat, email app or file preview blocks the player, save the page and open it directly in a desktop browser with JavaScript, Web Crypto and H.264/AAC support. A large embedded file can use several times its size in browser memory. Prefer the separate movie, particularly for 4K.

## Build a programme

After [assembling the master](DELIVERY.md#assemble-the-film-and-its-review-files), run both commands from the checkout used for the edit. Keep the movie and its release and cut receipts together.

```sh
movie=build/greenwich/masters/Greenwich/Greenwich.mp4
python -m studio.screening "$movie" --out build/Greenwich-notes.html
python -m studio.screening "$movie" --out build/Greenwich-film.html --embed
```

Choose a new output name for each revision. Either version includes a small JPEG from the middle of each shot, a cover frame, the font and its licence. All playback and navigation work locally. Loading the page sends no requests to the reference sites.

## Write for a viewer

Edit [the short programme text](../episodes/greenwich/source/screening.json) or provide a separate file with `--notes`. Supply a title, place, period, logline, credit and a heading for every shot in the selected cut. Include alternate shot IDs if several cuts share this file. For a historical scene use separate sentences to say what the evidence supports and what the artists supplied. Disclose synthetic performance, composite shots and invented action.

The [evidence index](EVIDENCE.md) connects every spoken line to its own sources. A shot can illustrate a different fact, so each picture needs its own evidence and interpretation. The default display uses that interpretation verbatim. For a shorter explanation supply a shot object with `title`, `original` and `note`. Copy the exact production interpretation into `original` and write the public wording in `note`. A change to the original triggers a fresh review. This guard cannot judge a paraphrase. Read it alongside the cited passage before sharing.

Publication checks the movie, release receipts, edit, parent edit if present, captions and claims. It reads the inputs again before writing the final file. The condensed headings and public wording are separate editorial material. They can be revised without touching the movie. The embedded hashes identify the files that were used. They do not establish authenticity of an untrusted HTML page.

## Check on a phone and desktop

Test both copies with networking disabled. Try a different movie, select the right one, jump from the first shot to the last transcript line, inspect the picture and return to that line. Check a numbered reference, switch back to the film and play through a cut. Save the movie and compare its SHA-256 with the original. The offline programme is for the viewer. Use [the review player](../review/README.md) for frame-specific production notes.

## A master carrying only subtitles

For a film with captions and no corner graphics, keep its MP4, cut receipt, technical checks and passing picture report together. The programme verifies the checked picture, current claims and full script and retains the report hashes. A technical inspection alone is insufficient. The notes still distinguish a reconstruction from a source photograph even when the picture itself is clear of extra typography.

```bash
python -m studio.screening build/habakkuk/edits/breath/Habakkuk-Final.mp4 \
  --out build/habakkuk/edits/breath/Programme.html
```

The default page contains stills and the programme. Choose the exact movie locally for playback. Add `--embed` only when the film may be shared with the page. Neither path re-encodes the movie.
