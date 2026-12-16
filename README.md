# Pika Studio

**Project Habakkuk** · Britain drew up plans for an aircraft carrier made of ice. What actually floated on a Canadian lake in 1943?

[**Watch the final minute · 9.6 MB**](https://github.com/Caydengu/pika-studio/releases/download/habakkuk-v2/Habakkuk-Share.mp4) · [Full HD master · 187 MB](https://github.com/Caydengu/pika-studio/releases/download/habakkuk-v2/Habakkuk-Final.mp4) · [All final files](https://github.com/Caydengu/pika-studio/releases/tag/habakkuk-v2)

[![Imagined aerial view of Britain’s proposed runway in the North Atlantic](review/plates/atlantic.jpg)](https://github.com/Caydengu/pika-studio/releases/download/habakkuk-v2/Habakkuk-Share.mp4)

Both portrait movies run exactly 60 seconds and include the spoken English captions. The smaller copy is for sharing. Use **Habakkuk-Final.mp4** at 1080 × 1920 for publication. [Credits and suggested description](docs/UPLOAD.md) · [What we learned making the pilot](review/PILOT.md) · [Reproduce the final cut](episodes/habakkuk/edits/breath/README.md)

The [first release](https://github.com/Caydengu/pika-studio/releases/tag/habakkuk-v1) preserves the labelled 58-second and 45-second cuts, 4K masters, full scenes, motion studies and [illustrated collection](https://github.com/Caydengu/pika-studio/releases/download/habakkuk-v1/Pika-Studio.html). Those movies have different timing. Keep their audio and edit files with their own edition.

Pika Studio is a production kit for short 3D documentaries. The pilot combines an archival convoy photograph, original Blender animation, a synthetic narrator and an original score. The full-size ship was never built. [Read the historical evidence](episodes/habakkuk/source/NOTES.md) or [follow the edit](review/PILOT.md#watch-the-minute-with-an-editor).

| I want to… | Start here |
|---|---|
| Plan a 60–90 second history film | [One-command review](docs/HISTORY.md) · [Eight-page brief](research/audit/History-Shorts.pdf) · [What the studio audit changed](research/audit/README.md) · [77 repository decisions](research/audit/REPOSITORIES.md) |
| Explore the carrier | [Download the Blender set](https://github.com/Caydengu/pika-studio/releases/download/habakkuk-v1/Habakkuk-carrier.blend) · [Choose one of seven still cameras](docs/STILLS.md) · [Study the shaders](docs/MATERIALS.md) |
| Edit the film | [Open the final Blender timeline](https://github.com/Caydengu/pika-studio/releases/download/habakkuk-v2/Habakkuk-Final-edit.zip) · [Open the edit](docs/TIMELINE.md) · [Find a scene](docs/DELIVERY.md#find-the-right-blender-frame) |
| Check shots before a full render | [First release picture board](https://github.com/Caydengu/pika-studio/releases/download/habakkuk-v1/Habakkuk-Board.html) · [Make a board from the camera frames](docs/BOARD.md) |
| Prepare a post | [Cover](https://github.com/Caydengu/pika-studio/releases/download/habakkuk-v2/Habakkuk-Cover.jpg) · [Title, description and credits](docs/UPLOAD.md) · [Compare the openings](docs/FIRST_LOOK.md) |
| Study the style | [Illustrated field guide](https://github.com/Caydengu/pika-studio/releases/download/habakkuk-v1/Field-Notes.pdf) · [Film and channel studies](research/README.md) · [Directing exercises](docs/DIRECTOR.md) |
| Try the workflow | [Make a 16-second film on a single desk](episodes/greenwich/README.md) · [Plan a new story](docs/START.md) |

## Which edit am I building?

| Episode | Duration | Pictures | When to use it |
|---|---:|---:|---|
| [`habakkuk@breath`](episodes/habakkuk/edits/breath/README.md) | 60.00 s | 1,440 | **Final.** Spoken captions only. More time for the print, the answer and the last image. |
| [`habakkuk@feature`](docs/ALTERNATES.md#the-photo-and-the-lake) | 58.04 s | 1,393 | First release with upper-left context labels and a runway graphic. |
| [`habakkuk@short`](docs/ALTERNATES.md#the-45-second-edition) | 45.00 s | 1,080 | For a fixed slot. A separate read, a different opening and a Canadian cost comparison. |
| [`habakkuk`](episodes/habakkuk/episode.json) | 57.00 s | 1,368 | The earlier source edit. It owns the scenes and is the command-line default. |

The final edit keeps all 1,393 pictures from the first release in order and adds 47 frames from the same renders. The following commands use **habakkuk@breath**. Its script, captions, five timed pauses and mix travel together. [Follow the changes](review/REVISIONS.md#158--give-the-photograph-time-to-register).

The 58-second portrait edit took [10 hours 13 minutes of logged full-size frame rendering](review/RENDER.md#full-size-pictures) on the production machine. The 45-second cut needed just over four minutes for its 23 additional pictures. These sums exclude writing, modelling, recording, editing, encoding and rejected takes. Some jobs ran concurrently. Start with three frames per shot and a small-screen review before spending that time.

## Inspect a story before rendering it

Use Python 3.11 or 3.12. The locked setup uses uv. The pilot includes its dry voice recordings, word times, pause edits, original music and sound code. No API key is needed.

```sh
uv sync --frozen --extra dev
source .venv/bin/activate
```

This is enough for the [Cape Hatteras story exercise](docs/START.md#try-one-before-writing-your-own). To see the pilot’s sources, dialogue, caption checks and sound mix, continue below.

```sh
python -m studio.history --recipe examples/history/habakkuk.json
python -m studio --episode habakkuk@breath plan
python -m studio.pacing --episode habakkuk@breath
python -m studio --episode habakkuk@breath evidence --story
python -m studio --episode habakkuk@breath transcript
python -m studio --episode habakkuk@breath evidence
python -m studio --episode habakkuk@breath captions
python -m studio --episode habakkuk@breath mix
python -m studio.sync_report --episode habakkuk@breath
python -m studio.holds --episode habakkuk@breath
python -m studio.takes --episode habakkuk@breath --scale 50 --samples 24
```

Open `build/habakkuk/edits/breath/`. Read `story.md` for the brief, `evidence.md` for the timed script and citations, and `sync.html` to compare the speech, effects and cuts. The final command lists the required Blender frames without rendering them. See [how the sources follow the edit](docs/EVIDENCE.md) and the [timing guide](docs/SYNC.md).

## See five seconds in motion

The reference machine uses Blender 4.2.9 LTS with Cycles and OptiX on Linux, FFmpeg with libx264 and AAC, FFprobe, and g++ with C++17 and OpenMP. Put the executables on PATH or set `BLENDER`, `FFMPEG`, `FFPROBE` and `CXX` to executable paths. Blender’s Python builds the scenes. Linux compiles the [spectral ocean](episodes/habakkuk/scenes/swell/) into a private build cache. Other operating systems select Blender’s native sea, which changes the picture. Device support depends on the installed Blender build.

Check the tools against `habakkuk`, where the sources live. Select `habakkuk@breath` for both the 121 frames of the opening and its output directory. The renderer can choose a device automatically. For a specific device add `--device optix` or `--device cpu` to the second command.

```sh
python -m studio --episode habakkuk doctor
python -m studio.takes --episode habakkuk@breath --shots threshold,island --scale 50 --samples 24 --render
python -m studio --episode habakkuk@breath cut --no-graphics --shots threshold,island --scale 50 --samples 24 \
  --output build/habakkuk/edits/breath/opening.mp4
```

Open [review/index.html](review/index.html) locally and drop the MP4 onto it. Press **G** for the phone guides, **P** to pin a note, and **B** to switch between two loaded edits. Export your notes. The player keeps a local history and checks the file’s SHA-256 before restoring feedback.

- An excerpt works in the review player. Copied notes keep elapsed time. For an excerpt starting partway through a film, add its zero-based starting frame to locate a note on the full timeline.
- Compare two openings with the same caption treatment. Let the audio play to the end of the sentence. The [original opening tool](docs/FIRST_LOOK.md) uses labelled cuts.
- On the labelled editions, use a checked release for [sending a pin to Blender](docs/PINS.md). Recheck the placement on that exact movie and export its notes.

## Build the entire proof

Use the setup and mix above. Expect a substantial render. First [check the measured costs](review/RENDER.md). The 540 × 960 proof reuses the opening pictures if their inputs match. Each frame lasts 2,000 samples at 48 kHz.

```sh
python -m studio.takes --episode habakkuk@breath --scale 50 --samples 24 --render
out=build/habakkuk/edits/breath
python -m studio --episode habakkuk@breath cut --scale 50 --samples 24 --no-graphics --output "$out/proof.mp4"
python -m studio --episode habakkuk@breath cut --scale 50 --samples 24 --clean --output "$out/clean.mp4"
python -m studio --episode habakkuk@breath verify "$out/proof.mp4" --proof-scale 50
python -m studio.caption_parity "$out/proof.mp4" "$out/clean.mp4" --episode habakkuk@breath --out "$out/subtitles.json"
```

Use [the final delivery recipe](episodes/habakkuk/edits/breath/README.md#rebuild-the-final-film) for full-size frames, a check of the entire picture, the mobile copy and the editable timeline. The original three-layer delivery workflow remains available for labelled films.

The [full script and shots](episodes/habakkuk/edits/breath/episode.json), [narration and caption checks](docs/CUES.md#keep-the-answer-behind-the-cut) and [final delivery](episodes/habakkuk/edits/breath/README.md#rebuild-the-final-film) follow the same edit clock. To make a new story, try the separate [four-second rehearsal](docs/START.md#rehearse-four-seconds-before-recording) first. The [lighthouse exercise](docs/START.md#direct-the-last-four-seconds) takes the last shot of a 44-second brief through Blender.

## Production reference

| Job | Read |
|---|---|
| Review production decisions | [Pilot lessons](review/PILOT.md) · [Revision log](review/REVISIONS.md) · [Screening room](review/README.md) · [Send a note to Blender](docs/PINS.md) |
| Explore camera motion | [Six views of the deck](review/DECK.md#a-drop-on-the-runway) · [Moving cameras](docs/ANGLES.md) · [Exchange a lens](docs/LENS.md) · [Blender and Unreal](docs/MATERIALS.md#would-unreal-help) |
| Test what a shot means | [Picture alone, with words, then in context](docs/CONTEXT.md) |
| Organise the downloads | [Offline collection](docs/COLLECTION.md) · [Rebuild the illustrated guide](examples/field_guide/README.md) |
| Plan the next episode | [Six pitches](research/NEXT_FILMS.md) and [production workflow](research/WORKFLOWS.md) |
| Audit the script or change the performance | [Source guide](docs/EVIDENCE.md), [voice](docs/VOICE.md), [local auditions](docs/LOCAL_VOICE.md), [alignment](docs/align.md) and [sound comparison](docs/NULL_TEST.md) |
| Set type and draw a length | [House style](assets/styles/documentary.json), [caption timing](docs/CUES.md) and [projected graphics](docs/MEASUREMENT.md) · [Check moving objects against text](docs/MEASUREMENT.md#check-the-moving-wing-against-the-lettering) · [Compare three timings](docs/MEASUREMENT.md#try-three-timings-with-one-soundtrack) |
| Review actual encoded frames | [Finishing](docs/FINISH.md), [blind colour tests](review/COLOUR.md), [light changes](docs/LIGHT.md), [motion](docs/MOTION_CHECK.md), [phone-size type](docs/TYPEPROOF.md) and [caption parity](docs/CAPTION_CHECK.md) |
| Prepare a vertical cover | [Editable type and phone crops](docs/COVER.md) and the [camera comparison](review/COVER.md) |
| Screen the opening with new viewers | [Offline first impressions and comparison](docs/FIRST_LOOK.md) |
| Include a historical photograph or film extract | [Archive guide and subject check](docs/ARCHIVE.md) |
| Show the film with its sources | [Offline programme, transcript and filmstrip](docs/SCREENING.md) |
| Relate an audience report to the actual edit | [Offline retention and shot map](docs/RETENTION.md) |
| Move a cut, change a caption or listen to the separate tracks | [Open the editable Blender timeline](docs/TIMELINE.md) |
| Cut a new runtime and keep existing renders | [Alternate edits](docs/ALTERNATES.md) and [source frame approval](docs/FRAME_APPROVAL.md) |
| Listen to the master, isolate sound or check in mono | [Offline listening desk](docs/MIXROOM.md) |
| Inspect fleeting highlights in the finished picture | [Three-frame light study](docs/GLINTS.md) |
| Estimate hours and disk space | [Measure one pass at the selected settings](docs/CAPACITY.md) |
| Share a smaller viewing copy | [Make the 540p copy or compare the earlier 720p encodes](docs/PREVIEW.md) · [What a fresh checkout reproduced](review/RENDER.md#what-came-back-from-github) |
| Prepare a master | [Labelled release assembly and checks](docs/DELIVERY.md#assemble-the-film-and-its-review-files) and [Blender motion](docs/MESH_BAKE.md) |

Run `python -m pytest -q` and `ruff check studio tests episodes`. Add `PIKA_TEST_BLENDER=1` for the Blender fixtures. Keep raw reference footage and private credentials outside the checkout. Nothing here posts a film or buys a service automatically.
