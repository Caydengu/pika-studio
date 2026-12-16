# Pika Studio

An independent production kit for short 3D documentaries. The pilot follows **Project Habakkuk** from a proposed runway on the Atlantic to a roof on a Canadian lake and the pipes divers found on the lake bed.

![An imagined aerial view of the proposed runway in the North Atlantic](review/plates/atlantic.jpg)

[Illustrated field guide](examples/field_guide/README.md) · [Research library](research/README.md) · [Director’s exercises](docs/DIRECTOR.md) · [Historical notes](episodes/habakkuk/source/NOTES.md) · [Blender camera set](docs/STILLS.md) · [Shader comparisons and Unreal](docs/MATERIALS.md) · [Moving cameras](docs/ANGLES.md) · [Review player](review/README.md) · [Pins to Blender](docs/PINS.md) · [Frame finder](docs/DELIVERY.md#find-the-right-blender-frame) · [Offline collection](docs/COLLECTION.md) · [Upload copy](docs/UPLOAD.md) · [Revision log](review/REVISIONS.md)

**For a first build, try [The Woman Who Sold Time](episodes/greenwich/README.md).** This 16-second exercise uses one desk, two period objects and a separate narrator. You can reframe the four cameras, listen for the moment the ticking changes and reuse the edit with a new story. It needs no ocean simulation or asset downloads after setup.

To start your own film, [turn a sourced brief into an episode](docs/START.md). A [four-second camera exercise](docs/START.md#rehearse-four-seconds-before-recording) lets you move the keeper’s house before the lighthouse and read the captions in silence. A [second exercise](docs/START.md#direct-the-last-four-seconds) carries the 44-second brief through one actual shot. Turn the light past the bronze frame and watch from the sea.

Start with the [58-second documentary](docs/ALTERNATES.md#the-photo-and-the-lake). It combines the 1942 convoy photograph with original scenes of the proposed ship and the much smaller Canadian test. A complete [script and shot list](episodes/habakkuk/edits/feature/episode.json) and the [voice and caption checks](docs/CUES.md#keep-the-answer-behind-the-cut) travel with this edit.

The [45-second edition](docs/ALTERNATES.md#the-45-second-edition) and the 57-second source cut share all fifteen Blender shots. Each has its own narration, captions and mix. The [listening and picture notes](review/TEMPO.md) explain the cuts. Use [the trim-aware render command](docs/ALTERNATES.md#ask-blender-for-the-frames-that-survive-the-edit) to produce just one edition.

## Inspect a story before rendering it

Use Python 3.11 or 3.12. The locked setup uses uv. The pilot includes its dry fictional narration, word times, pause edits, original music and sound code. No API key is needed.

```sh
uv sync --frozen --extra dev
source .venv/bin/activate
```

This is enough for the [Cape Hatteras story exercise](docs/START.md#try-one-before-writing-your-own). To see the pilot’s sources, dialogue, caption checks and sound mix, continue below.

```sh
python -m studio plan
python -m studio evidence --story
python -m studio transcript
python -m studio evidence
python -m studio captions
python -m studio mix
python -m studio.sync_report
```

Start with `build/habakkuk/story.md` for a review before recording. Open `build/habakkuk/evidence.md` for the timed script and citations, then `build/habakkuk/sync.html` to compare speech, effects and planned cuts. A reference can be followed to every card and shot it affects. The [source index](docs/EVIDENCE.md) and the [sync report](docs/SYNC.md) also work with alternate edits.

## See five seconds in motion

The reference machine uses Blender 4.2.9 LTS with Cycles and OptiX on Linux, FFmpeg with libx264 and AAC, FFprobe, and g++ with C++17 and OpenMP. Put the executables on PATH or set `BLENDER`, `FFMPEG`, `FFPROBE` and `CXX` to executable paths. Blender’s Python builds the scenes. Linux compiles the [spectral ocean](episodes/habakkuk/scenes/swell/) into a private build cache. Other operating systems select Blender’s native sea, which changes the picture. Device support depends on the installed Blender build.

```sh
python -m studio doctor
python -m studio render --shots threshold,island --scale 50 --samples 24
python -m studio cut --shots threshold,island --scale 50 --samples 24 --output build/opening.mp4
```

Open [review/index.html](review/index.html) locally and drop the MP4 onto it. Press **G** for the phone guides, **P** to pin a note, and **B** to switch between two loaded edits. Export your notes. The player keeps a local history and checks the file’s SHA-256 before restoring feedback.

- An excerpt works in the review player. Copied notes keep elapsed time. For an excerpt starting partway through a film, add its zero-based starting frame to locate a note on the full timeline.
- Use checked full proofs or releases for the [opening comparison](docs/FIRST_LOOK.md). It makes its own excerpts.
- Use a checked release for [sending a pin to Blender](docs/PINS.md). Recheck the placement on that exact movie and export its notes.

## Build the entire proof

```sh
python -m studio render --scale 50 --samples 24
python -m studio cut --scale 50 --samples 24 --output build/proof.mp4
python -m studio cut --scale 50 --samples 24 --graphics-only --output build/graphics.mp4
python -m studio verify build/proof.mp4 --proof-scale 50
python -m studio.typeproof --episode habakkuk --movie build/proof.mp4 --out build/type.html
python -m studio.caption_parity build/proof.mp4 build/graphics.mp4 --episode habakkuk --out build/subtitles.json
```

A proof is half resolution. Use the same flags throughout. A repeat render resumes from complete frames whose recipe still matches. The script, shot list, assumptions and alternate opening are in [episode.json](episodes/habakkuk/episode.json). The 57-second edit has 1,368 frames at 24 fps and a 48 kHz mix. One frame spans 2,000 samples per channel.

| Job | Read |
|---|---|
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
| Prepare a master | [One-command assembly and delivery checks](docs/DELIVERY.md#assemble-the-film-and-its-review-files) and [Blender motion](docs/MESH_BAKE.md) |

Run `python -m pytest -q` and `ruff check studio tests episodes`. Add `PIKA_TEST_BLENDER=1` for the Blender fixtures. Keep raw reference footage and private credentials outside the checkout. Nothing here posts a film or buys a service automatically.
